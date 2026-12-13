# Linux Hardware AI Assistant

[![CI](https://github.com/arindamrakshit/linux-hardware-ai-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/arindamrakshit/linux-hardware-ai-assistant/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB.svg)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6.svg)](https://www.typescriptlang.org/)
[![Ollama](https://img.shields.io/badge/LLM-Ollama%20%2F%20Qwen2.5-black.svg)](https://ollama.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A security-first, local-first AI assistant that answers natural-language questions about your Linux laptop's **actual hardware** using allow-listed read-only system inspection tools, normalized Pydantic schemas, SQLite conversation memory, and structured tool calling via Ollama.

> **Assignment Context:** Built for **Asama.ai — Problem 2: A Hardware Q&A Assistant for Your Linux Laptop**.

---

## Table of Contents

- [Problem & Solution](#problem--solution)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [LLM Tool-Calling Workflow](#llm-tool-calling-workflow)
- [Hardware Inspection Tools & Parsers](#hardware-inspection-tools--parsers)
- [Security & Anti-Hallucination Design](#security--anti-hallucination-design)
- [Handling Missing Utilities, Permissions & Non-Linux Hosts](#handling-missing-utilities-permissions--non-linux-hosts)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Installation & Setup](#installation--setup)
- [Configuration](#configuration)
- [API Documentation](#api-documentation)
- [Usage Examples](#usage-examples)
- [Testing & CI](#testing--ci)
- [Limitations & Troubleshooting](#limitations--troubleshooting)
- [Planned Improvements](#planned-improvements)
- [Documentation](#documentation)

---

## Problem & Solution

### The Problem
General-purpose LLMs have no visibility into the user's physical machine and frequently hallucinate hardware specifications (e.g., guessing RAM upgradeability or inventing GPU VRAM). Conversely, giving an LLM unrestricted Bash access to inspect a Linux host introduces severe command-injection and privilege-escalation risks.

### The Solution
**Linux Hardware AI Assistant** decouples natural-language reasoning from OS inspection:
1. The LLM never generates shell commands—it only selects from **8 zero-argument, allow-listed tools** exposed via JSON Schema.
2. Each tool delegates to `SecureCommandExecutor`, which runs immutable `CommandSpec` definitions with `shell=False`, strict timeouts, output caps, and read-only `/proc` and `/sys` path validation.
3. Dedicated domain parsers normalize raw outputs into Pydantic v2 models carrying `ToolResultMetadata` (`sources`, `status`, `verified`, `cached`, `collected_at`, `errors`).
4. The orchestrator feeds verified JSON back to the local LLM (`qwen2.5:7b-instruct` via Ollama) and enforces strict anti-hallucination rules so unverified or permission-gated fields are never guessed.

---

## Key Features

- **8 Independent Hardware Inspection Tools**: Covers CPU, RAM usage, physical DIMM slot topology & upgradeability, block storage (NVMe/SATA/HDD), GPUs, motherboard/BIOS, OS/kernel, and full system overview.
- **Zero-Shell Execution Engine**: `asyncio.create_subprocess_exec(..., shell=False)` with a frozen command allow-list, sanitized `PATH`/`LC_ALL=C` environment, and no dynamic CLI arguments.
- **Anti-Hallucination & Provenance Tracking**: Every response attaches `ToolCallRecord` provenance badges in the UI and `warnings` when any underlying utility is unavailable or permission-denied.
- **Multi-Turn Conversation & TTL Caching**: Async SQLite (`aiosqlite`) persists chat sessions (`conversation_sessions`, `conversation_messages`) and caches hardware telemetry (`hardware_cache`, default 60s TTL) so follow-up questions (*"How much RAM do I have?"* → *"Can I upgrade it?"*) reuse context efficiently.
- **Startup Capability Discovery**: Probes `/etc/os-release`, Linux utilities, `sudo` availability, and Ollama `/api/tags` at startup, dynamically registering available tools without crashing when optional utilities are missing.
- **Developer-Focused React UI**: Three dedicated views—**System Overview** dashboard, **AI Assistant** chat with suggested prompts and tool-execution badges, and **Hardware Details** subsystem tables.
- **Local-First by Default**: Runs 100% locally via Ollama with zero API keys required; optional OpenAI-compatible cloud fallback is disabled unless explicitly enabled.

---

## Architecture

```mermaid
flowchart TB
    User["User (Browser)"] --> FE["React 18 + TypeScript + Tailwind UI"]
    FE -->|REST / JSON| API["FastAPI Backend (app/main.py)"]

    subgraph Backend["Backend Services"]
        API --> Orch["HardwareAssistantOrchestrator"]
        Orch <--> DB["SQLite (Sessions, Messages & TTL Cache)"]
        Orch <--> LLM["LLMProvider (Ollama / Optional Cloud)"]
        Orch -->|Zero-Arg Tool Call| Reg["ToolRegistry (Allow-List)"]
        Reg --> Tools["8 Hardware Inspection Tools"]
        Tools --> Exec["SecureCommandExecutor (shell=False)"]
        Exec --> Parsers["Domain Parsers -> Pydantic v2 Schemas"]
        Parsers --> Reg
    end

    Exec -->|Allow-Listed Commands & Paths| Host["Linux Host: lscpu, lsblk, free, lspci, dmidecode, nvidia-smi, /proc, /sys"]
```

---

## LLM Tool-Calling Workflow

```mermaid
sequenceDiagram
    participant U as User
    participant O as HardwareAssistantOrchestrator
    participant DB as SQLite Repository
    participant L as Ollama (qwen2.5:7b-instruct)
    participant H as HardwareService / ToolRegistry
    participant E as SecureCommandExecutor

    U->>O: "Can I upgrade my RAM?"
    O->>DB: Load recent session messages
    O->>L: System Prompt + History + Active Tool Schemas
    L-->>O: ToolCall("get_memory_topology")
    O->>H: run_tool("get_memory_topology")
    H->>DB: Check hardware_cache (TTL 60s)
    alt Cache miss or refresh=true
        H->>E: execute("dmidecode_memory", shell=False)
        E-->>H: stdout or permission_denied
        H->>DB: Update hardware_cache
    end
    H-->>O: MemoryTopology JSON + ToolCallRecord
    O->>L: Tool result JSON (with verified/status metadata)
    L-->>O: Grounded natural-language answer
    O->>DB: Persist user & assistant messages + tool_calls
    O-->>U: ChatResponse (answer, tool_calls, warnings)
```

---

## Hardware Inspection Tools & Parsers

| Tool Name | Primary Source(s) | Fallback Source(s) | Parser Module | Normalized Schema |
| --- | --- | --- | --- | --- |
| `get_cpu_info` | `lscpu -J` | `lscpu`, `/proc/cpuinfo` | `app/parsers/lscpu.py` | `CPUInfo` |
| `get_memory_summary` | `free -b` | `/proc/meminfo` | `app/parsers/memory.py` | `MemorySummary` |
| `get_memory_topology` | `dmidecode -t memory` | — | `app/parsers/memory.py` | `MemoryTopology` |
| `get_block_devices` | `lsblk -J -b -o ...` | — | `app/parsers/storage.py` | `StorageInfo` |
| `get_gpu_info` | `lspci -vmm -nn`, `nvidia-smi` | — | `app/parsers/gpu.py` | `GPUInfo` |
| `get_motherboard_info` | `dmidecode -t baseboard\|bios\|system` | `/sys/class/dmi/id/*` | `app/parsers/motherboard.py` | `MotherboardInfo` |
| `get_os_info` | `/etc/os-release`, `uname` | `/usr/lib/os-release`, `/proc/uptime` | `app/parsers/os_info.py` | `OSInfo` |
| `get_system_overview` | Aggregates all 7 domains concurrently | Per-tool fallbacks | `app/tools/hardware_tools.py` | `SystemOverview` |

---

## Security & Anti-Hallucination Design

### Command & Path Security (`backend/app/security/`)
- **Frozen Allow-List (`allowlist.py`)**: Only 11 immutable `CommandSpec` entries exist (`lscpu_json`, `lscpu_text`, `free_bytes`, `lsblk_json`, `lspci_verbose`, `nvidia_smi_query`, `dmidecode_memory`, `dmidecode_baseboard`, `dmidecode_bios`, `dmidecode_system`, `uname_all`). No shell binary (`sh`, `bash`, `zsh`, `dash`) is allowed.
- **Zero Extra Arguments**: `SecureCommandExecutor.execute()` raises `CommandInjectionError` if any unexpected `extra_args` or shell metacharacters (`; | & $ \` > < \ \n \r \x00`) are supplied.
- **Read-Only Path Validation**: `validate_read_path()` restricts file reads to `/proc/cpuinfo`, `/proc/meminfo`, `/proc/uptime`, `/etc/os-release`, `/usr/lib/os-release`, `/sys/block/<safe_dev>/queue/rotational`, and `/sys/class/dmi/id/<safe_field>`. Path traversal (`..`) raises `SecurityViolationError`.
- **Scoped Privilege Handling**: The application never runs as root by design and never modifies `/etc/sudoers`. `dmidecode` is attempted directly first (for `CAP_SYS_RAWIO` setups); non-interactive `sudo -n` is only attempted if `ALLOW_SUDO_NONINTERACTIVE=true`.
- **Resource Bounds**: Subprocess calls are capped by `COMMAND_TIMEOUT_SECONDS` (default `5.0s`, killing timed-out processes) and `max_output_bytes` (`512 KiB`).

### Hallucination Prevention (`backend/app/orchestrator/`)
- **Grounded System Prompt (`prompts.py`)**: Instructs the model to call inspection tools before answering and forbids inventing specs or estimating missing values (e.g., never guessing max RAM from installed RAM).
- **Explicit Provenance (`ToolResultMetadata`)**: Every tool returns `status` (`available`, `partial`, `unavailable`, `permission_denied`, `error`), `verified` (`bool`), `sources`, and `errors`.
- **Audit Warnings**: When any tool returns `verified=False` or an unauthorized tool is requested by the model, `HardwareAssistantOrchestrator` records a warning in `ChatResponse.warnings` and feeds the explicit error back to the LLM.

---

## Handling Missing Utilities, Permissions & Non-Linux Hosts

| Condition | System Behavior |
| --- | --- |
| **Missing Linux utility** (e.g., `nvidia-smi` absent) | `CapabilityDiscoveryService` detects absence at startup without crashing; tools use `/proc` or `/sys` fallbacks where available or return `status="unavailable"`. |
| **Permission denied** (e.g., `dmidecode` without `CAP_SYS_RAWIO`) | `SecureCommandExecutor` catches permission markers and returns `status="permission_denied"`. `get_memory_topology()` sets `verified=False` and `upgrade_possible=None`. |
| **Non-Linux host** (e.g., Windows / macOS) | Backend starts cleanly, sets `is_linux=False` in `/api/system/capabilities`, and reports Linux utilities as unavailable instead of fabricating hardware data. |
| **Ollama offline / unreachable** | `POST /api/chat` raises `LLMServiceError`, mapped to HTTP `503 Service Unavailable` with diagnostic details; `/api/hardware/*` endpoints continue working independently. |

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, SQLAlchemy 2 (AsyncIO), `aiosqlite`, `httpx` |
| **AI / LLM** | Ollama (`/api/chat` structured tool calling, default `qwen2.5:7b-instruct`), optional OpenAI-compatible cloud provider |
| **Frontend** | React 18, TypeScript 5.6, Vite 5, Tailwind CSS 3, Lucide React |
| **Quality & CI** | `pytest`, `pytest-asyncio`, `ruff`, Vitest, Testing Library, GitHub Actions |
| **Containers** | Docker & Docker Compose (optional backend deployment) |

---

## Project Structure

```text
linux-hardware-ai-assistant/
├── backend/
│   ├── app/
│   │   ├── api/                # FastAPI routers: chat.py, hardware.py, system.py
│   │   ├── core/               # config.py, capabilities.py, exceptions.py
│   │   ├── orchestrator/       # assistant.py (multi-turn loop), prompts.py
│   │   ├── parsers/            # lscpu.py, memory.py, storage.py, gpu.py, motherboard.py, os_info.py
│   │   ├── schemas/            # hardware.py, chat.py, system.py
│   │   ├── security/           # allowlist.py, executor.py
│   │   ├── services/           # hardware_service.py, llm_service.py
│   │   ├── storage/            # database.py (SQLite ORM), repository.py
│   │   ├── tools/              # hardware_tools.py (8 tools), registry.py
│   │   └── main.py             # FastAPI app & lifespan wiring
│   ├── tests/                  # conftest.py + 5 test modules (37 tests)
│   ├── pyproject.toml          # pytest & ruff configuration
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/         # Sidebar, StatCard, StatusBadge, ToolExecutionBadge
│   │   ├── hooks/              # useHardware.ts, useChat.ts
│   │   ├── pages/              # DashboardPage, ChatPage, HardwareDetailsPage
│   │   ├── services/           # api.ts
│   │   ├── test/               # setup.ts, App.test.tsx
│   │   ├── types/              # api.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   └── vite.config.ts
├── docs/                       # ARCHITECTURE.md, SECURITY.md, API.md, DESIGN_DECISIONS.md, LIMITATIONS.md
├── scripts/
│   └── verify_linux_hardware.sh
├── .github/workflows/ci.yml
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── LICENSE
└── README.md
```

---

## Installation & Setup

### Prerequisites (Linux Runtime)
- **Python 3.11+** and **Node.js 22+** (or 20+)
- **Ollama** running locally with a tool-capable model:
  ```bash
  ollama pull qwen2.5:7b-instruct
  ollama serve
  ```
- Standard Linux inspection utilities (`util-linux` for `lscpu`/`lsblk`, `procps` for `free`, `pciutils` for `lspci`, and `dmidecode` for SMBIOS/DMI tables).

### 1. Backend Setup
```bash
git clone https://github.com/arindamrakshit/linux-hardware-ai-assistant.git
cd linux-hardware-ai-assistant

cp .env.example .env
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
The Vite dev server runs on `http://localhost:5173` and proxies `/api/*` requests to `http://localhost:8000`.

### 3. Optional Docker Compose (Backend)
```bash
docker compose up --build
```

---

## Configuration

All settings are loaded via `pydantic-settings` from `.env` (see [`.env.example`](.env.example)):

| Variable | Default | Description |
| --- | --- | --- |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed CORS origins |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/hardware_assistant.db` | SQLite database path for sessions & cache |
| `COMMAND_TIMEOUT_SECONDS` | `5.0` | Subprocess timeout (`1.0`–`30.0` seconds) |
| `HARDWARE_CACHE_TTL_SECONDS` | `60` | Cache TTL in seconds (`0` disables caching) |
| `ALLOW_SUDO_NONINTERACTIVE` | `false` | Allow `sudo -n` retry for `dmidecode` when unprivileged |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama server URL |
| `OLLAMA_MODEL` | `qwen2.5:7b-instruct` | Local Ollama model for tool calling & chat |
| `OLLAMA_TIMEOUT_SECONDS` | `60.0` | Ollama HTTP request timeout |
| `CLOUD_LLM_ENABLED` | `false` | Opt-in OpenAI-compatible cloud fallback |
| `CLOUD_LLM_BASE_URL` | `""` | Cloud API base URL (only used if enabled) |
| `CLOUD_LLM_API_KEY` | `""` | Cloud API key (never required for local mode) |
| `CLOUD_LLM_MODEL` | `""` | Cloud model name |

---

## API Documentation

All `/api/hardware/*` endpoints accept `?refresh=true` to bypass the SQLite cache.

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/chat` | Multi-turn hardware Q&A (`503` if LLM unreachable) |
| `GET` | `/api/chat/history/{session_id}` | Retrieve persisted messages & tool call records |
| `DELETE` | `/api/chat/history/{session_id}` | Delete a conversation session |
| `GET` | `/api/hardware/overview` | Aggregated `SystemOverview` across all 7 domains |
| `GET` | `/api/hardware/cpu` | Normalized `CPUInfo` |
| `GET` | `/api/hardware/memory` | Combined `MemorySummary` and `MemoryTopology` |
| `GET` | `/api/hardware/storage` | `StorageInfo` with NVMe/SATA/HDD classification |
| `GET` | `/api/hardware/gpu` | `GPUInfo` (PCI controllers + `nvidia-smi` telemetry) |
| `GET` | `/api/hardware/motherboard` | `MotherboardInfo` (board, system, BIOS) |
| `GET` | `/api/hardware/os` | `OSInfo` (distro, kernel, architecture, uptime) |
| `GET` | `/api/system/capabilities` | Startup-discovered utilities, permissions & Ollama models |
| `GET` | `/api/health` | Service health and readiness status |

Interactive OpenAPI documentation is available at `http://localhost:8000/docs` when the backend is running. See [docs/API.md](docs/API.md) for full details.

---

## Usage Examples

### Ask a Multi-Turn Question via API
```bash
# Turn 1: Ask about installed RAM
curl -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "How much RAM do I have?"}' | jq .

# Turn 2: Follow-up using the returned session_id
curl -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Can I upgrade it?", "session_id": "<SESSION_ID>"}' | jq .
```

### Example `POST /api/chat` Response
```json
{
  "session_id": "a7f3c2d1-...",
  "answer": "Your system has 15.62 GB of installed RAM (16 GB DDR5 SODIMM at 5600 MT/s in DIMM 0). There is 1 empty SODIMM slot (DIMM 1) and the motherboard reports a maximum supported capacity of 64 GB, so you can upgrade it.",
  "model_used": "qwen2.5:7b-instruct",
  "provider": "ollama",
  "tool_calls": [
    {
      "tool_name": "get_memory_topology",
      "arguments": {},
      "status": "available",
      "sources": ["dmidecode -t memory"],
      "verified": true,
      "cached": false,
      "duration_ms": 14.2,
      "error": null
    }
  ],
  "warnings": [],
  "created_at": "2026-12-13T12:00:00Z"
}
```

---

## Testing & CI

All automated tests use deterministic mocked Linux command outputs (`backend/tests/conftest.py`) and mocked API responses (`frontend/src/test/App.test.tsx`), requiring neither a physical Linux laptop nor root privileges.

### Run Backend Tests & Linter
```bash
cd backend
ruff check app tests
pytest -v
```
- **Verified Results**: `37 passed` across `test_security.py`, `test_parsers.py`, `test_tools.py`, `test_orchestrator.py`, and `test_api.py`; `ruff check` passed with `0` errors.

### Run Frontend Checks, Tests & Build
```bash
cd frontend
npm run typecheck
npm test
npm run build
```
- **Verified Results**: `tsc --noEmit` passed, `vitest run` passed (`1 passed`), and `vite build` succeeded.

### Native Linux Host Check
On a real Linux laptop, run the read-only verification script to check available utilities and `dmidecode` access:
```bash
bash scripts/verify_linux_hardware.sh
```

---

## Limitations & Troubleshooting

- **`dmidecode` returns `permission_denied`**: Reading SMBIOS tables (`/dev/mem` or `/sys/firmware/dmi/tables/DMI`) typically requires `CAP_SYS_RAWIO` or `sudo -n`. Without it, `get_memory_topology()` honestly reports `status="permission_denied"` and `upgrade_possible=null`.
- **Inaccurate OEM SMBIOS tables**: Some laptop vendors report incomplete `Maximum Capacity` values or use soldered `Row of Chips` memory; the assistant reports firmware data as-is without guessing.
- **Ollama `503 Service Unavailable`**: Ensure `ollama serve` is running at `OLLAMA_BASE_URL` and the configured model (`qwen2.5:7b-instruct`) is pulled.

See [docs/LIMITATIONS.md](docs/LIMITATIONS.md) for more details.

---

## Planned Improvements

- Server-Sent Events (SSE) token streaming for `/api/chat`.
- Read-only SMART drive health inspection (`smartctl`) under the command allow-list.
- Battery wear and thermal sensor inspection (`/sys/class/power_supply`, `upower`).

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Security Threat Model](docs/SECURITY.md)
- [API Reference](docs/API.md)
- [Design Decisions](docs/DESIGN_DECISIONS.md)
- [Known Limitations](docs/LIMITATIONS.md)
