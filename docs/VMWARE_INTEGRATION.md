# VMware Integration Guide — NEXUS Cloud

## 1. Overview

NEXUS Cloud integrates **VMware Workstation (`vmrun`)** as an **optional execution backend** alongside the existing simulated VM environment.

```text
VMManager
  ├── SimulatedVMBackend   (always available, default fallback)
  └── VMwareBackend        (VMware Workstation vmrun + authenticated Guest Agent)
```

All existing DAA algorithms (`EDF`, `SJF`, `Priority`, `Multi-Resource Knapsack DP`, and `DAG CPM`), datasets, simulator engines, and dashboard pages remain intact.

---

## 2. Detected Environment

During repository audit on this Windows host:
- **Installed:** `VMware Workstation 17.6.4 build-24832109`
- **CLI Path:** `C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe`
- **Running VMs observed:** `0` (`vmrun -T ws list` succeeded)

---

## 3. Configuration (Environment Variables)

Copy `.env.example` to `.env` and set optional values (never commit `.env`):

```env
VMWARE_ENABLED=1
VMWARE_VMRUN_PATH=C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe
VMWARE_SEARCH_PATHS=C:\Users\YOU\Documents\Virtual Machines
VMWARE_HOST_TYPE=ws
VMWARE_COMMAND_TIMEOUT_SEC=30
VMWARE_AGENT_TIMEOUT_SEC=15
VMWARE_AGENT_TOKEN=replace-with-a-strong-random-token
```

Credentials/tokens are read strictly on the Flask backend and are **never** exposed to frontend JavaScript or browser responses.

---

## 4. Guest Worker Agent Setup (Inside the VMware Guest VM)

Copy `agent/nexus_guest_agent.py` into your guest OS (Ubuntu/Linux or Windows):

```bash
# Optional for real psutil CPU/RAM metrics inside guest:
pip install psutil

# Set matching Bearer token (must match VMWARE_AGENT_TOKEN on host)
export NEXUS_AGENT_TOKEN="replace-with-a-strong-random-token"
export NEXUS_AGENT_PORT=7100

# Optional: enable Docker container isolation when Docker is installed in guest
# export NEXUS_AGENT_USE_DOCKER=1

python3 nexus_guest_agent.py
```

Ensure host-only/NAT port forwarding allows the NEXUS host to reach `http://<GUEST_IP>:7100`.

### Security & Isolation
- Unauthenticated requests are rejected with HTTP `401`.
- Only **allow-listed Python workloads** are executed (`prime_count`, `matrix_multiply`, `sort_benchmark`, `hash_compute`, `sleep_probe`). No arbitrary shell execution is allowed.
- When `NEXUS_AGENT_USE_DOCKER=1` and Docker is available inside the guest, workloads execute in a resource-limited `--network=none` container. Otherwise, the agent falls back to an allow-listed Python subprocess and logs `isolation_mode: "allowlisted_subprocess"`.

---

## 5. Registering & Executing a Real Workload

1. Open `/vms` → **VMware Virtual Machines** section.
2. Click **Discover Host VMs** (discovery never auto-registers or alters any VM).
3. Enter or click **Use** on a `.vmx` path, provide the Guest Agent URL (e.g., `http://192.168.152.128:7100`), and click **Register VMware VM**.
4. Click **Refresh** to query live power state (`vmrun`) and real guest CPU/RAM metrics (`agent /metrics`).
5. Under **Execute Controlled Python Workload**, pick a workload type (`prime_count`, `matrix_multiply`, etc.) and DAA policy (`EDF`, `SJF`, `Priority`), then click **Dispatch Job**.

---

## 6. REST API Endpoints

- `GET /api/vmware/status` — backend availability & counts
- `GET /api/vmware/discover` — discover host VMs without registering
- `POST /api/vmware/register` — explicitly register & authorize a VM
- `GET /api/vmware/vms` — list registered VMware VMs
- `GET /api/vmware/vms/<id>` — single VM detail & recent jobs
- `POST /api/vmware/vms/<id>/refresh` — refresh power state & guest metrics
- `POST /api/vmware/vms/<id>/lifecycle` — `power_on`, `power_off`, `shutdown`, `reboot`, `suspend`, `resume` (disruptive actions require `"confirm": true`)
- `PATCH /api/vmware/vms/<id>/scheduling` — toggle `scheduling_enabled`
- `POST /api/vmware/jobs/dispatch` — validate resources & execute controlled workload
- `GET /api/vmware/jobs` — list recorded VMware job executions

---

## 7. Known Limitations

- `vmrun` on VMware Workstation does not expose host physical CPU/RAM utilization directly; those fields are explicitly reported as `null` rather than fabricated.
- Real end-to-end VMware guest execution requires a powered-on VMware guest running `agent/nexus_guest_agent.py`.
- All pytest tests in `tests/test_vmware.py` use **mocked** `vmrun` and guest-agent HTTP calls.
