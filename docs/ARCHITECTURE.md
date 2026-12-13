# Architecture Overview

## High-Level Design

The Linux Hardware AI Assistant separates natural-language reasoning from host system inspection through a strict capability-based tool layer:

```mermaid
flowchart LR
    UI["React + TypeScript UI"] -->|HTTP / JSON| API["FastAPI Backend"]
    API --> Orch["HardwareAssistantOrchestrator"]
    Orch <--> DB["SQLite (History + TTL Cache)"]
    Orch <--> LLM["Ollama (Qwen2.5 Instruct)"]
    Orch -->|Allow-listed Tool Name| Reg["ToolRegistry"]
    Reg --> Tools["8 Hardware Inspection Tools"]
    Tools --> Exec["SecureCommandExecutor (shell=False)"]
    Exec --> OS["Linux Utilities & /proc /sys"]
    Exec --> Parsers["Pydantic Parsers"]
    Parsers --> Reg
```

## Layers

1. **API Layer (`backend/app/api/`)**: FastAPI routers exposing `/api/chat`, `/api/hardware/*`, `/api/system/capabilities`, and `/api/health`.
2. **Orchestrator (`backend/app/orchestrator/`)**: Manages multi-turn conversation history, tool-calling loops (capped at 4 rounds), and strict anti-hallucination prompting.
3. **Tool Registry & Hardware Tools (`backend/app/tools/`)**: Registers only tools whose underlying Linux utilities or `/proc`/`/sys` fallbacks are available on the host.
4. **Security Engine (`backend/app/security/`)**: Enforces a frozen command allow-list (`ALLOWED_COMMANDS`), fixed arguments, `shell=False`, timeouts, and read-only path validation.
5. **Parsers (`backend/app/parsers/`)**: Dedicated normalizers for `lscpu`, `free`, `dmidecode`, `lsblk`, `lspci`, `nvidia-smi`, `/proc`, `/sys`, and `/etc/os-release`.
6. **Storage (`backend/app/storage/`)**: Async SQLAlchemy + SQLite (`aiosqlite`) for conversation sessions, message audit trails, and TTL-based hardware caching.
