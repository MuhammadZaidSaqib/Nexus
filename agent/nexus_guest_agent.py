"""Lightweight NEXUS Cloud Guest Worker Agent.

Install and run inside a registered VMware/Linux guest OS.
- Exposes authenticated REST endpoints:
    GET  /health
    GET  /metrics
    POST /jobs/execute
    POST /jobs/<attempt_id>/cancel
- Requires NEXUS_AGENT_TOKEN environment variable (Bearer token auth).
- Executes ONLY controlled allow-listed Python workloads (no arbitrary shell commands).
- When NEXUS_AGENT_USE_DOCKER=1, executes the ACTUAL requested computation inside a
  security-hardened Docker container (cap-drop=ALL, no-new-privileges, read-only root,
  pids-limit, network=none, CPU & memory limits, job-scoped workspace, timeout, cleanup,
  image digest inspection, and sampled container CPU/RAM stats).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import platform
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

try:
    import psutil  # type: ignore[import-not-found]
except ImportError:
    psutil = None

AGENT_HOST = os.environ.get("NEXUS_AGENT_HOST", "0.0.0.0")
AGENT_PORT = int(os.environ.get("NEXUS_AGENT_PORT", "7100"))
AGENT_TOKEN = os.environ.get("NEXUS_AGENT_TOKEN", "")
USE_DOCKER = os.environ.get("NEXUS_AGENT_USE_DOCKER", "0") == "1"
DEFAULT_DOCKER_IMAGE = os.environ.get("NEXUS_DOCKER_DEFAULT_IMAGE", "python:3.11-slim")
ALLOWED_DOCKER_IMAGES = frozenset(
    img.strip()
    for img in os.environ.get(
        "NEXUS_DOCKER_ALLOWED_IMAGES",
        "nexus-python-worker:stable,python:3.11-slim",
    ).split(",")
    if img.strip()
)
MAX_LOG_BYTES = int(os.environ.get("NEXUS_DOCKER_LOG_LIMIT_MB", "10")) * 1024 * 1024
STATS_INTERVAL_SEC = max(0.2, float(os.environ.get("NEXUS_DOCKER_STATS_INTERVAL_SECONDS", "1")))

ALLOWED_WORKLOADS = frozenset(
    {"prime_count", "matrix_multiply", "sort_benchmark", "hash_compute", "sleep_probe", "fail_probe"}
)

# Active Docker containers tracked for explicit cancellation
_ACTIVE_CONTAINERS: dict[str, str] = {}
_ACTIVE_LOCK = threading.Lock()


def _docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        proc = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _docker_version() -> str | None:
    if shutil.which("docker") is None:
        return None
    try:
        proc = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _get_image_digest(image: str) -> str | None:
    """Inspect immutable image digest if available locally."""
    try:
        proc = subprocess.run(
            ["docker", "image", "inspect", "--format", "{{index .RepoDigests 0}}", image],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _parse_mem_bytes(text: str) -> float | None:
    """Parse docker stats MemUsage like '14.2MiB / 512MiB' -> MB."""
    if not text:
        return None
    first = text.split("/")[0].strip()
    match = re.match(r"^([0-9.]+)\s*([KMG]?i?B)$", first, re.IGNORECASE)
    if not match:
        return None
    val = float(match.group(1))
    unit = match.group(2).lower()
    if unit in ("b",):
        return val / (1024 * 1024)
    if unit in ("kb", "kib"):
        return val / 1024.0
    if unit in ("mb", "mib"):
        return val
    if unit in ("gb", "gib"):
        return val * 1024.0
    return None


def _parse_pct(text: str) -> float | None:
    if not text:
        return None
    cleaned = text.strip().rstrip("%")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _build_container_workload_script(workload_type: str, params: dict[str, Any]) -> str:
    """Generate a self-contained Python script executing the ACTUAL requested workload."""
    if workload_type not in ALLOWED_WORKLOADS:
        raise ValueError(f"Unsupported workload_type: {workload_type}")

    params_json = json.dumps(params or {})
    return (
        "import hashlib, json, os, random, time\n"
        f"workload_type = {json.dumps(workload_type)}\n"
        f"params = json.loads({json.dumps(params_json)})\n"
        "t0 = time.monotonic()\n"
        "output = {}\n"
        "exit_code = 0\n"
        "if workload_type == 'prime_count':\n"
        "    limit = min(max(int(params.get('limit', 10000)), 10), 200000)\n"
        "    count = 0\n"
        "    for n in range(2, limit + 1):\n"
        "        is_p = True\n"
        "        d = 2\n"
        "        while d * d <= n:\n"
        "            if n % d == 0:\n"
        "                is_p = False\n"
        "                break\n"
        "            d += 1\n"
        "        if is_p:\n"
        "            count += 1\n"
        "    output = {'limit': limit, 'primes_found': count}\n"
        "elif workload_type == 'matrix_multiply':\n"
        "    size = min(max(int(params.get('size', 32)), 2), 96)\n"
        "    rng = random.Random(int(params.get('seed', 42)))\n"
        "    a = [[rng.random() for _ in range(size)] for _ in range(size)]\n"
        "    b = [[rng.random() for _ in range(size)] for _ in range(size)]\n"
        "    checksum = 0.0\n"
        "    for i in range(size):\n"
        "        row_a = a[i]\n"
        "        for j in range(size):\n"
        "            checksum += sum(row_a[k] * b[k][j] for k in range(size))\n"
        "    output = {'size': size, 'checksum': round(checksum, 4)}\n"
        "elif workload_type == 'sort_benchmark':\n"
        "    n = min(max(int(params.get('count', 50000)), 100), 500000)\n"
        "    rng = random.Random(int(params.get('seed', 42)))\n"
        "    arr = [rng.randint(0, 1000000) for _ in range(n)]\n"
        "    arr.sort()\n"
        "    output = {'count': n, 'min': arr[0], 'max': arr[-1]}\n"
        "elif workload_type == 'hash_compute':\n"
        "    rounds = min(max(int(params.get('rounds', 20000)), 100), 200000)\n"
        "    digest = b'nexus-cloud'\n"
        "    for _ in range(rounds):\n"
        "        digest = hashlib.sha256(digest).digest()\n"
        "    output = {'rounds': rounds, 'digest_prefix': digest.hex()[:16]}\n"
        "elif workload_type == 'sleep_probe':\n"
        "    secs = min(max(float(params.get('seconds', 1.0)), 0.1), 60.0)\n"
        "    time.sleep(secs)\n"
        "    output = {'slept_seconds': secs}\n"
        "elif workload_type == 'fail_probe':\n"
        "    import sys\n"
        "    sys.stderr.write('Deliberate failure probe executed.\\n')\n"
        "    sys.exit(int(params.get('exit_code', 1)))\n"
        "elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)\n"
        "payload = {'workload': workload_type, 'output': output, 'execution_time_ms': elapsed_ms}\n"
        "out_dir = '/output'\n"
        "if os.path.isdir(out_dir):\n"
        "    try:\n"
        "        with open(os.path.join(out_dir, 'result.json'), 'w', encoding='utf-8') as fh:\n"
        "            json.dump(payload, fh)\n"
        "    except OSError:\n"
        "        pass\n"
        "print(json.dumps(payload))\n"
    )


def _sample_container_stats(
    container_name: str,
    stop_event: threading.Event,
    samples: list[dict[str, float | None]],
) -> None:
    """Poll `docker stats --no-stream` while container is running."""
    while not stop_event.is_set():
        try:
            proc = subprocess.run(
                [
                    "docker",
                    "stats",
                    "--no-stream",
                    "--format",
                    "{{.CPUPerc}}|{{.MemUsage}}|{{.MemPerc}}",
                    container_name,
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                parts = proc.stdout.strip().split("|")
                if len(parts) == 3:
                    samples.append(
                        {
                            "cpu_pct": _parse_pct(parts[0]),
                            "ram_mb": _parse_mem_bytes(parts[1]),
                            "ram_pct": _parse_pct(parts[2]),
                        }
                    )
        except (OSError, subprocess.SubprocessError):
            pass
        stop_event.wait(STATS_INTERVAL_SEC)


def _build_docker_run_args(
    container_name: str,
    image: str,
    cpu_limit: float,
    ram_limit_mb: int,
    workspace_dir: str,
    script: str,
    network_policy: str = "none",
) -> list[str]:
    """Construct security-hardened `docker run` argument list (never shell=True)."""
    net = "none" if network_policy not in ("none",) else "none"
    return [
        "docker",
        "run",
        "--rm",
        "--name",
        container_name,
        f"--network={net}",
        "--cap-drop=ALL",
        "--security-opt",
        "no-new-privileges",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",
        "--pids-limit",
        "64",
        f"--cpus={cpu_limit}",
        f"--memory={ram_limit_mb}m",
        "-v",
        f"{workspace_dir}:/output:rw",
        image,
        "python",
        "-c",
        script,
    ]


def _execute_in_docker(
    workload_type: str,
    params: dict[str, Any],
    image: str | None = None,
    attempt_id: str | None = None,
    timeout_sec: int = 300,
    cpu_limit: float | None = None,
    ram_limit_mb: int | None = None,
) -> tuple[int, dict[str, Any]]:
    """Run the actual requested allow-listed computation inside Docker."""
    chosen_image = (image or DEFAULT_DOCKER_IMAGE).strip()
    if chosen_image not in ALLOWED_DOCKER_IMAGES:
        return 400, {
            "status": "failed",
            "isolation_mode": "docker_container",
            "error": f"Docker image '{chosen_image}' is not in the allowed image policy.",
        }

    if not _docker_available():
        return 503, {
            "status": "failed",
            "isolation_mode": "docker_container",
            "error": "Docker daemon is unavailable on this worker.",
        }

    eff_cpu = min(max(float(cpu_limit or params.get("cpu_limit", 1.0)), 0.25), 4.0)
    eff_ram = min(max(int(ram_limit_mb or params.get("ram_limit_mb", 512)), 128), 4096)
    eff_timeout = min(max(int(timeout_sec), 1), 600)
    job_attempt = attempt_id or uuid.uuid4().hex[:12]
    container_name = f"nexus-job-{re.sub(r'[^a-zA-Z0-9_-]', '', job_attempt)[:40]}"
    script = _build_container_workload_script(workload_type, params)
    image_digest = _get_image_digest(chosen_image) or chosen_image

    workspace_dir = tempfile.mkdtemp(prefix="nexus_job_")
    stop_event = threading.Event()
    stats_samples: list[dict[str, float | None]] = []
    sampler_thread: threading.Thread | None = None
    t_start = time.monotonic()

    try:
        cmd = _build_docker_run_args(
            container_name=container_name,
            image=chosen_image,
            cpu_limit=eff_cpu,
            ram_limit_mb=eff_ram,
            workspace_dir=workspace_dir,
            script=script,
        )
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        with _ACTIVE_LOCK:
            _ACTIVE_CONTAINERS[job_attempt] = container_name

        sampler_thread = threading.Thread(
            target=_sample_container_stats,
            args=(container_name, stop_event, stats_samples),
            daemon=True,
        )
        sampler_thread.start()

        timed_out = False
        try:
            stdout, stderr = proc.communicate(timeout=eff_timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            subprocess.run(["docker", "rm", "-f", container_name], capture_output=True, check=False)
            stdout, stderr = proc.communicate(timeout=10)

        wall_ms = round((time.monotonic() - t_start) * 1000.0, 2)
        stdout_bounded = (stdout or "")[:MAX_LOG_BYTES].strip()
        stderr_bounded = (stderr or "")[:MAX_LOG_BYTES].strip()

        cpu_vals = [s["cpu_pct"] for s in stats_samples if s.get("cpu_pct") is not None]
        ram_mb_vals = [s["ram_mb"] for s in stats_samples if s.get("ram_mb") is not None]
        ram_pct_vals = [s["ram_pct"] for s in stats_samples if s.get("ram_pct") is not None]

        telemetry = {
            "cpu_peak_pct": round(max(cpu_vals), 2) if cpu_vals else None,
            "ram_peak_mb": round(max(ram_mb_vals), 2) if ram_mb_vals else None,
            "ram_peak_pct": round(max(ram_pct_vals), 2) if ram_pct_vals else None,
            "samples_collected": len(stats_samples),
            "telemetry_source": "docker_stats_sampled_peak" if stats_samples else "unavailable",
        }

        # Collect output artifact safely from workspace directory
        artifacts: list[str] = []
        result_obj: dict[str, Any] | None = None
        result_file = Path(workspace_dir) / "result.json"
        if result_file.is_file() and result_file.resolve().parent == Path(workspace_dir).resolve():
            artifacts.append("result.json")
            try:
                parsed_file = json.loads(result_file.read_text(encoding="utf-8"))
                result_obj = parsed_file.get("output") if isinstance(parsed_file, dict) else parsed_file
            except (OSError, json.JSONDecodeError):
                pass
        if result_obj is None and stdout_bounded:
            try:
                parsed_out = json.loads(stdout_bounded.splitlines()[-1])
                result_obj = parsed_out.get("output") if isinstance(parsed_out, dict) else parsed_out
            except json.JSONDecodeError:
                pass

        if timed_out:
            return 504, {
                "status": "timed_out",
                "isolation_mode": "docker_container",
                "image": chosen_image,
                "image_digest": image_digest,
                "attempt_id": job_attempt,
                "exit_code": proc.returncode,
                "execution_time_ms": wall_ms,
                "logs": stderr_bounded or stdout_bounded or f"Container timed out after {eff_timeout}s.",
                "artifacts": artifacts,
                "telemetry": telemetry,
                "error": f"Execution exceeded timeout of {eff_timeout}s.",
            }

        ok = proc.returncode == 0
        return (200 if ok else 500), {
            "status": "completed" if ok else "failed",
            "isolation_mode": "docker_container",
            "image": chosen_image,
            "image_digest": image_digest,
            "attempt_id": job_attempt,
            "exit_code": proc.returncode,
            "execution_time_ms": wall_ms,
            "logs": stdout_bounded if ok else (stderr_bounded or stdout_bounded),
            "result": result_obj if ok else None,
            "artifacts": artifacts,
            "telemetry": telemetry,
            "error": None if ok else (stderr_bounded or f"Container exited with code {proc.returncode}"),
        }
    finally:
        stop_event.set()
        if sampler_thread is not None:
            sampler_thread.join(timeout=2)
        with _ACTIVE_LOCK:
            _ACTIVE_CONTAINERS.pop(job_attempt, None)
        # Ensure container and workspace cleanup on all terminal paths
        subprocess.run(["docker", "rm", "-f", container_name], capture_output=True, check=False)
        shutil.rmtree(workspace_dir, ignore_errors=True)


def cancel_active_job(attempt_id: str) -> tuple[int, dict[str, Any]]:
    """Stop and remove a running Docker container matching attempt_id."""
    with _ACTIVE_LOCK:
        container_name = _ACTIVE_CONTAINERS.get(attempt_id)
    if not container_name:
        return 404, {"status": "not_found", "message": f"No active job for attempt '{attempt_id}'."}
    proc = subprocess.run(["docker", "rm", "-f", container_name], capture_output=True, text=True, check=False)
    if proc.returncode == 0:
        return 200, {"status": "cancelled", "attempt_id": attempt_id, "container": container_name}
    return 500, {"status": "error", "message": (proc.stderr or "Failed to stop container").strip()}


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

    with _ACTIVE_LOCK:
        active_count = len(_ACTIVE_CONTAINERS)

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
        "docker_version": _docker_version(),
        "active_containers": active_count,
        "source": source,
    }


def _run_allowlisted_workload(workload_type: str, params: dict[str, Any]) -> dict[str, Any]:
    """Execute one of the permitted deterministic Python workloads directly."""
    start = time.monotonic()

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
                checksum += sum(row_a[k] * b[k][j] for k in range(size))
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

    elif workload_type == "fail_probe":
        raise RuntimeError("Deliberate failure probe executed.")

    else:
        raise ValueError(f"Unsupported workload_type: {workload_type}")

    elapsed_ms = round((time.monotonic() - start) * 1000.0, 2)
    return {"output": output, "execution_time_ms": elapsed_ms}


def execute_job(
    workload_type: str,
    params: dict[str, Any],
    require_docker: bool = False,
    image: str | None = None,
    attempt_id: str | None = None,
    timeout_sec: int = 300,
    cpu_limit: float | None = None,
    ram_limit_mb: int | None = None,
) -> tuple[int, dict[str, Any]]:
    """Run controlled workload inside Docker (when required/enabled) or allowlisted Python."""
    if require_docker or USE_DOCKER:
        return _execute_in_docker(
            workload_type=workload_type,
            params=params,
            image=image,
            attempt_id=attempt_id,
            timeout_sec=timeout_sec,
            cpu_limit=cpu_limit,
            ram_limit_mb=ram_limit_mb,
        )

    # Documented non-Docker fallback only when Docker is NOT required
    isolation_mode = "allowlisted_subprocess"
    try:
        res = _run_allowlisted_workload(workload_type, params)
    except ValueError as exc:
        return 400, {"status": "failed", "error": str(exc), "isolation_mode": isolation_mode}
    except RuntimeError as exc:
        return 500, {
            "status": "failed",
            "exit_code": 1,
            "error": str(exc),
            "isolation_mode": isolation_mode,
        }

    return 200, {
        "status": "completed",
        "isolation_mode": isolation_mode,
        "exit_code": 0,
        "execution_time_ms": res["execution_time_ms"],
        "logs": f"Executed allow-listed workload '{workload_type}' in {res['execution_time_ms']} ms.",
        "result": res["output"],
        "telemetry": {
            "cpu_peak_pct": None,
            "ram_peak_mb": None,
            "ram_peak_pct": None,
            "samples_collected": 0,
            "telemetry_source": "unavailable",
        },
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
                    "docker_version": _docker_version(),
                    "hostname": socket.gethostname(),
                    "agent_version": "2.0",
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

        cancel_match = re.match(r"^/jobs/([a-zA-Z0-9_-]+)/cancel$", self.path)
        if cancel_match:
            code, resp = cancel_active_job(cancel_match.group(1))
            self._send_json(code, resp)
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

        code, resp = execute_job(
            workload_type=workload_type,
            params=params,
            require_docker=bool(body.get("require_docker", False)),
            image=body.get("image"),
            attempt_id=body.get("attempt_id"),
            timeout_sec=int(body.get("timeout_sec", 300)),
            cpu_limit=body.get("cpu_limit"),
            ram_limit_mb=body.get("ram_limit_mb"),
        )
        self._send_json(code, resp)

    def log_message(self, fmt: str, *args: object) -> None:
        sys.stderr.write(f"[nexus-guest-agent] {fmt % args}\n")


def main() -> None:
    if not AGENT_TOKEN:
        sys.stderr.write(
            "WARNING: NEXUS_AGENT_TOKEN is not set; authenticated endpoints will return 401.\n"
        )
    server = ThreadingHTTPServer((AGENT_HOST, AGENT_PORT), AgentHandler)
    print(f"NEXUS Guest Agent v2.0 listening on http://{AGENT_HOST}:{AGENT_PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
