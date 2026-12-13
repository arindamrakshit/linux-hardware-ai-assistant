# API Reference

## Health & Capabilities

- `GET /api/health` — Returns service health, OS platform flag, Ollama reachability, database readiness, and registered tool count.
- `GET /api/system/capabilities` — Returns startup-discovered Linux utilities, permission status, Ollama models, and active tool names.

## Hardware Inspection

All hardware endpoints accept `?refresh=true` to bypass the SQLite TTL cache.

- `GET /api/hardware/overview` — Aggregated `SystemOverview` across all 7 domains.
- `GET /api/hardware/cpu` — `CPUInfo` (model, vendor, cores, threads, frequencies, caches).
- `GET /api/hardware/memory` — `{ summary: MemorySummary, topology: MemoryTopology }`.
- `GET /api/hardware/storage` — `StorageInfo` (block devices, NVMe/SATA/HDD classification, mountpoints).
- `GET /api/hardware/gpu` — `GPUInfo` (PCI display controllers + `nvidia-smi` metrics when available).
- `GET /api/hardware/motherboard` — `MotherboardInfo` (board, system, BIOS metadata).
- `GET /api/hardware/os` — `OSInfo` (distro, kernel, architecture, uptime).

## Conversational Chat

- `POST /api/chat`
  - Request: `{ "message": "Can I upgrade my RAM?", "session_id": "optional-uuid", "refresh_hardware": false }`
  - Response: `{ "session_id": "...", "answer": "...", "model_used": "qwen2.5:7b-instruct", "provider": "ollama", "tool_calls": [...], "warnings": [...] }`
  - Returns `503 Service Unavailable` if the configured LLM provider is unreachable.
- `GET /api/chat/history/{session_id}` — Returns persisted conversation turns and tool audit records.
- `DELETE /api/chat/history/{session_id}` — Deletes a conversation session.
