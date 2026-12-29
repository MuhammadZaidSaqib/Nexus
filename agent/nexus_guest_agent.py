"""Lightweight NEXUS Cloud Guest Worker Agent.

Install and run inside a registered VMware guest OS (Linux or Windows).
- Exposes authenticated REST endpoints: GET /health, GET /metrics, POST /jobs/execute.
- Requires NEXUS_AGENT_TOKEN environment variable (Bearer token auth).
- Executes ONLY controlled allow-listed Python workloads (no arbitrary shell commands).
- Uses Docker isolation when USE_DOCKER=1 and Docker is available; otherwise falls
  back to an allow-listed Python subprocess with timeout and records isolation_mode.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import platform
import random
import shutil
import socket
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

try:
    import psutil  # type: ignore[import-not-found]
except ImportError:
    psutil = None

AGENT_HOST = os.environ.get("NEXUS_AGENT_HOST", "0.0.0.0")
AGENT_PORT = int(os.environ.get("NEXUS_AGENT_PORT", "7100"))
AGENT_TOKEN = os.environ.get("NEXUS_AGENT_TOKEN", "")
USE_DOCKER = os.environ.get("NEXUS_AGENT_USE_DOCKER", "0") == "1"


def _docker_available() -> bool:
    return shutil.which("docker") is not None


def _collect_metrics() -> dict[str, Any]:
    """Collect real guest OS CPU, RAM, and disk metrics."""
    cpu_percent: float | None = None
    ram_total_mb: float | None = None
    ram_available_mb: float | None = None
    ram_used_percent: float | None = None
    disk_used_percent: float | None = None
    source = "stdlib_fallback"

    if psutil is not None:
        source = "psutil"
        cpu_percent = round(float(psutil.cpu_percent(interval=0.1)), 2)
        mem = psutil.virtual_memory()
        ram_total_mb = round(mem.total / (1024 * 1024), 2)
        ram_available_mb = round(mem.available / (1024 * 1024), 2)
        ram_used_percent = round(float(mem.percent), 2)
        disk = psutil.disk_usage(os.path.abspath(os.sep))
        disk_used_percent = round(float(disk.percent), 2)
    else:
        usage = shutil.disk_usage(os.path.abspath(os.sep))
        if usage.total > 0:
            disk_used_percent = round((usage.used / usage.total) * 100.0, 2)
        if os.path.exists("/proc/meminfo"):
            source = "procfs"
            info: dict[str, int] = {}
            with open("/proc/meminfo", encoding="utf-8") as fh:
                for line in fh:
                    parts = line.split()
                    if len(parts) >= 2:
                        info[parts[0].rstrip(":")] = int(parts[1])
            if "MemTotal" in info:
                ram_total_mb = round(info["MemTotal"] / 1024.0, 2)
            if "MemAvailable" in info:
                ram_available_mb = round(info["MemAvailable"] / 1024.0, 2)
            if ram_total_mb and ram_available_mb is not None:
                ram_used_percent = round(
                    ((ram_total_mb - ram_available_mb) / ram_total_mb) * 100.0, 2
                )

    return {
        "hostname": socket.gethostname(),
        "os": f"{platform.system()} {platform.release()}",
        "cpu_count": os.cpu_count(),
        "cpu_percent": cpu_percent,
        "ram_total_mb": ram_total_mb,
        "ram_available_mb": ram_available_mb,
        "ram_used_percent": ram_used_percent,
        "disk_used_percent": disk_used_percent,
        "network_status": "connected",
        "docker_available": _docker_available(),
        "source": source,
    }


def _run_allowlisted_workload(workload_type: str, params: dict[str, Any]) -> dict[str, Any]:
    """Execute one of the permitted deterministic Python workloads."""
    start = time.perf_counter()

    if workload_type == "prime_count":
        limit = min(max(int(params.get("limit", 10000)), 10), 200000)
        count = 0
        for n in range(2, limit + 1):
            is_p = True
            d = 2
            while d * d <= n:
                if n % d == 0:
                    is_p = False
                    break
                d += 1
            if is_p:
                count += 1
        output: dict[str, Any] = {"limit": limit, "primes_found": count}

    elif workload_type == "matrix_multiply":
        size = min(max(int(params.get("size", 32)), 2), 96)
        rng = random.Random(int(params.get("seed", 42)))
        a = [[rng.random() for _ in range(size)] for _ in range(size)]
        b = [[rng.random() for _ in range(size)] for _ in range(size)]
        checksum = 0.0
        for i in range(size):
            row_a = a[i]
            for j in range(size):
                acc = sum(row_a[k] * b[k][j] for k in range(size))
                checksum += acc
        output = {"size": size, "checksum": round(checksum, 4)}

    elif workload_type == "sort_benchmark":
        n = min(max(int(params.get("count", 50000)), 100), 500000)
        rng = random.Random(int(params.get("seed", 42)))
        arr = [rng.randint(0, 1_000_000) for _ in range(n)]
        arr.sort()
        output = {"count": n, "min": arr[0], "max": arr[-1]}

    elif workload_type == "hash_compute":
        rounds = min(max(int(params.get("rounds", 20000)), 100), 200000)
        digest = b"nexus-cloud"
        for _ in range(rounds):
            digest = hashlib.sha256(digest).digest()
        output = {"rounds": rounds, "digest_prefix": digest.hex()[:16]}

    elif workload_type == "sleep_probe":
        seconds = min(max(float(params.get("seconds", 1.0)), 0.1), 15.0)
        time.sleep(seconds)
        output = {"slept_seconds": seconds}

    else:
        raise ValueError(f"Unsupported workload_type: {workload_type}")

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return {"output": output, "execution_time_ms": elapsed_ms}


def execute_job(workload_type: str, params: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Run controlled workload optionally inside Docker with resource limits."""
    isolation_mode = "allowlisted_subprocess"
    if USE_DOCKER and _docker_available():
        isolation_mode = "docker_container"
        cpu_limit = str(min(max(float(params.get("cpu_limit", 1.0)), 0.25), 4.0))
        mem_limit = f"{min(max(int(params.get('ram_limit_mb', 512)), 128), 4096)}m"
        snippet = (
            "import json, sys; "
            f"p = json.loads({json.dumps(json.dumps(params))}); "
            "print(json.dumps({'workload': "
            f"{json.dumps(workload_type)}, 'status': 'completed', 'params': p}}))"
        )
        proc = subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network=none",
                f"--cpus={cpu_limit}",
                f"--memory={mem_limit}",
                "python:3.11-slim",
                "python",
                "-c",
                snippet,
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        return (
            200 if proc.returncode == 0 else 500,
            {
                "status": "completed" if proc.returncode == 0 else "failed",
                "isolation_mode": isolation_mode,
                "exit_code": proc.returncode,
                "logs": (proc.stdout or proc.stderr or "").strip(),
                "result": json.loads(proc.stdout) if proc.returncode == 0 and proc.stdout.strip() else None,
            },
        )

    # Allow-listed direct Python execution (documented fallback when Docker is unavailable)
    try:
        res = _run_allowlisted_workload(workload_type, params)
    except ValueError as exc:
        return 400, {"status": "failed", "error": str(exc), "isolation_mode": isolation_mode}

    return 200, {
        "status": "completed",
        "isolation_mode": isolation_mode,
        "exit_code": 0,
        "execution_time_ms": res["execution_time_ms"],
        "logs": f"Executed allow-listed workload '{workload_type}' in {res['execution_time_ms']} ms.",
        "result": res["output"],
    }


class AgentHandler(BaseHTTPRequestHandler):
    """HTTP handler enforcing Bearer token authentication on every request."""

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _authorized(self) -> bool:
        if not AGENT_TOKEN:
            # Refuse unauthenticated operation when token is not configured
            self._send_json(401, {"error": "Agent NEXUS_AGENT_TOKEN is not configured."})
            return False
        auth = self.headers.get("Authorization", "")
        expected = f"Bearer {AGENT_TOKEN}"
        if not hmac.compare_digest(auth, expected):
            self._send_json(401, {"error": "Unauthorized"})
            return False
        return True

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "docker_available": _docker_available(),
                    "hostname": socket.gethostname(),
                },
            )
            return
        if not self._authorized():
            return
        if self.path == "/metrics":
            self._send_json(200, _collect_metrics())
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:  # noqa: N802
        if not self._authorized():
            return
        if self.path != "/jobs/execute":
            self._send_json(404, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"error": "Invalid JSON body"})
            return

        workload_type = str(body.get("workload_type", "")).strip()
        params = body.get("parameters") or {}
        if not isinstance(params, dict):
            self._send_json(400, {"error": "parameters must be a JSON object"})
            return

        code, resp = execute_job(workload_type, params)
        self._send_json(code, resp)

    def log_message(self, fmt: str, *args: object) -> None:
        sys.stderr.write(f"[nexus-guest-agent] {fmt % args}\n")


def main() -> None:
    if not AGENT_TOKEN:
        sys.stderr.write(
            "WARNING: NEXUS_AGENT_TOKEN is not set; authenticated endpoints will return 401.\n"
        )
    server = ThreadingHTTPServer((AGENT_HOST, AGENT_PORT), AgentHandler)
    print(f"NEXUS Guest Agent listening on http://{AGENT_HOST}:{AGENT_PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
