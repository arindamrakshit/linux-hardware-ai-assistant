# Linux Hardware AI Assistant

A security-first, local-first AI assistant that answers natural-language questions about your Linux laptop's actual hardware using allow-listed read-only system inspection tools, structured Pydantic schemas, SQLite conversation memory, and Ollama (`qwen2.5:7b-instruct`).

## Introduction

General-purpose LLMs cannot see your physical machine and frequently hallucinate specifications. The **Linux Hardware AI Assistant** bridges a local instruction-tuned LLM with deterministic, read-only Linux inspection utilities (`lscpu`, `lsblk`, `free`, `lspci`, `dmidecode`, `nvidia-smi`, `/proc`, and `/sys`) so every answer is grounded in verified host telemetry.

## Problem Statement

Users frequently need accurate answers about their Linux laptop's hardware—such as RAM capacity, whether RAM is upgradeable, whether an SSD is NVMe or SATA, CPU core/thread topology, GPU driver/VRAM status, or BIOS version—without memorizing low-level CLI flags or risking unsafe AI-generated shell commands.

## Features

- **8 Independent Hardware Inspection Tools**:
  - `get_cpu_info()`
  - `get_memory_summary()`
  - `get_memory_topology()`
  - `get_block_devices()`
  - `get_gpu_info()`
  - `get_motherboard_info()`
  - `get_os_info()`
  - `get_system_overview()`
- **Secure Execution Engine**: Strict command allow-list, fixed executable arguments, `shell=False`, subprocess timeouts, output size limits, and read-only `/proc` and `/sys` path validation.
- **Anti-Hallucination Guarantees**: Every tool result carries `ToolResultMetadata` (`sources`, `status`, `verified`, `collected_at`, `errors`). Missing or permission-gated values (e.g., `dmidecode` without elevated read access) are explicitly reported as unverified—never estimated or fabricated.
- **Multi-Turn Conversation & Caching**: SQLite-backed conversation history and TTL hardware cache so follow-up questions (e.g., *"How much RAM do I have?"* → *"Can I upgrade it?"*) preserve context.
- **Startup Capability Discovery**: Detects Linux distribution, installed utilities, permissions, and available Ollama models at startup without crashing on missing optional tools.
- **Developer-Focused React UI**: System Overview dashboard, AI Assistant chat with tool-execution badges and suggested questions, and per-subsystem Hardware Details view.

## Technology Stack

- **Backend**: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2 (AsyncIO + `aiosqlite`), `httpx`
- **AI / LLM**: Ollama (`/api/chat` structured tool calling with `qwen2.5:7b-instruct`), optional opt-in OpenAI-compatible cloud adapter
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Lucide React
- **Testing & CI**: `pytest`, `pytest-asyncio`, `ruff`, Vitest, GitHub Actions

## Architecture Diagram

```mermaid
flowchart TB
    User["User (Browser)"] --> FE["React + TypeScript + Tailwind UI"]
    FE -->|REST / JSON| API["FastAPI Backend"]
    API --> Orch["HardwareAssistantOrchestrator"]
    Orch <--> SQLite["SQLite (Sessions + TTL Cache)"]
    Orch <--> Ollama["Ollama (qwen2.5:7b-instruct)"]
    Orch -->|Allow-listed Tool Call| Reg["ToolRegistry"]
    Reg --> Tools["8 Hardware Tools"]
    Tools --> Exec["SecureCommandExecutor (shell=False)"]
    Exec --> Linux["lscpu / lsblk / free / lspci / dmidecode / nvidia-smi / proc / sys"]
    Exec --> Parsers["Dedicated Parsers -> Pydantic Schemas"]
    Parsers --> Reg
```

## Tool-Calling Workflow

```mermaid
sequenceDiagram
    participant U as User
    participant O as Orchestrator
    participant L as Ollama LLM
    participant R as ToolRegistry
    participant E as SecureCommandExecutor

    U->>O: "Can I upgrade my RAM?"
    O->>L: System Prompt + History + Tool Schemas
    L-->>O: ToolCall("get_memory_topology")
    O->>R: Validate & Execute("get_memory_topology")
    R->>E: execute("dmidecode_memory", shell=False)
    E-->>R: Raw output or permission_denied
    R-->>O: MemoryTopology (verified / unverified metadata)
    O->>L: Tool JSON result
    L-->>O: Grounded natural-language answer
    O-->>U: Answer + ToolExecutionBadge provenance
```

## Security Architecture

- **No LLM-Generated Bash**: The LLM never generates shell commands; it only selects from 8 zero-argument JSON-schema tools.
- **Frozen Allow-List**: `backend/app/security/allowlist.py` maps command IDs to immutable `CommandSpec` tuples (`executable`, `fixed_args`, `timeout_seconds`, `max_output_bytes`).
- **`shell=False` Subprocesses**: `SecureCommandExecutor` uses `asyncio.create_subprocess_exec` with a sanitized `PATH` and `LC_ALL=C`.
- **Path Traversal Prevention**: File reads are restricted to `/proc/cpuinfo`, `/proc/meminfo`, `/proc/uptime`, `/etc/os-release`, `/sys/block/<dev>/queue/rotational`, and `/sys/class/dmi/id/<field>`.
- **Scoped Privilege Handling**: Never runs the full app as root and never modifies `/etc/sudoers`. `dmidecode` is attempted directly first (for `CAP_SYS_RAWIO` setups), with optional `sudo -n` only when `ALLOW_SUDO_NONINTERACTIVE=true`.

See [docs/SECURITY.md](docs/SECURITY.md) for the full threat model.

## Hardware Inspection Workflow

1. **Startup Discovery**: `CapabilityDiscoveryService` probes `/etc/os-release`, trusted `PATH` utilities, `sudo`, and Ollama `/api/tags`, registering available tools.
2. **Cache Check**: `HardwareService` checks SQLite `hardware_cache` (default TTL: 60s) unless `?refresh=true` is requested.
3. **Execution & Parsing**: `SecureCommandExecutor` runs the allow-listed command and passes stdout to the domain parser (`lscpu`, `memory`, `storage`, `gpu`, `motherboard`, `os_info`).
4. **Normalization**: Results are validated into Pydantic models with `ToolResultMetadata`.

## Anti-Hallucination Approach

- System prompt enforces zero guessing or extrapolation (e.g., never estimating max supported RAM from installed RAM).
- Missing utilities or `permission_denied` errors set `verified: false` and `status: "unavailable" | "permission_denied"` in the JSON returned to the LLM.
- The orchestrator attaches `warnings` whenever an unverified tool result is returned.

## API Documentation

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/chat` | Multi-turn natural-language hardware Q&A |
| `GET` | `/api/chat/history/{session_id}` | Retrieve conversation history |
| `DELETE` | `/api/chat/history/{session_id}` | Clear conversation session |
| `GET` | `/api/hardware/overview` | Aggregated hardware overview |
| `GET` | `/api/hardware/cpu` | CPU specifications |
| `GET` | `/api/hardware/memory` | RAM usage summary & slot topology |
| `GET` | `/api/hardware/storage` | Block devices & NVMe/SATA/HDD type |
| `GET` | `/api/hardware/gpu` | GPU controllers & NVIDIA metrics |
| `GET` | `/api/hardware/motherboard` | Motherboard, system, & BIOS info |
| `GET` | `/api/system/capabilities` | Host utilities & Ollama readiness |
| `GET` | `/api/health` | Service health check |

See [docs/API.md](docs/API.md) for request/response schemas.

## Installation Instructions

### Backend (Linux Host)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env
```

### Frontend
```bash
cd frontend
npm install
```

## Ollama Configuration

Install Ollama on your Linux machine and pull a tool-capable lightweight model:
```bash
ollama pull qwen2.5:7b-instruct
ollama serve
```
No API keys are required for local execution. Optional cloud fallback is disabled by default (`CLOUD_LLM_ENABLED=false`).

## Execution Instructions

Start the backend:
```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Start the frontend:
```bash
cd frontend
npm run dev
```

Or run the backend container via Docker Compose:
```bash
docker compose up --build
```

## Testing Instructions

All tests use mocked Linux command outputs and require neither a physical Linux laptop nor root privileges:

```bash
# Backend unit, security, parser, orchestrator, and API tests
cd backend
pytest -v
ruff check app tests

# Frontend typecheck, component tests, and production build
cd frontend
npm run typecheck
npm test
npm run build
```

On a real Linux machine, you can also run the read-only host check script:
```bash
bash scripts/verify_linux_hardware.sh
```

## Limitations

- `dmidecode` requires `CAP_SYS_RAWIO` or explicit non-interactive `sudo` to inspect physical RAM slots and motherboard DMI tables.
- Some OEMs report incomplete SMBIOS `Maximum Capacity` fields or use soldered `Row of Chips` memory.
- See [docs/LIMITATIONS.md](docs/LIMITATIONS.md) for details.

## Future Improvements

- Server-Sent Events (SSE) token streaming for `/api/chat`.
- SMART drive health (`smartctl`) read-only integration under the allow-list.
- Thermal & battery wear (`upower` / `/sys/class/power_supply`) inspection tools.
