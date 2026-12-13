# Design Decisions

1. **Tool-Allow-List Instead of Code/Command Generation**:
   Rather than letting the LLM generate Bash commands and filtering them with regexes (which is notoriously bypassable), the LLM only selects from 8 zero-argument JSON-schema tools mapped to immutable `CommandSpec` definitions.

2. **Local-First LLM via Ollama**:
   `OllamaProvider` is the default and requires zero API keys. `CloudOpenAIProvider` is strictly opt-in (`CLOUD_LLM_ENABLED=true`) so hardware telemetry never leaves the user's laptop by default.

3. **Provenance Metadata on Every Schema**:
   Every hardware response embeds `ToolResultMetadata` (`sources`, `status`, `verified`, `cached`, `collected_at`, `errors`). This allows both the LLM orchestrator and the React UI to distinguish verified hardware data from `permission_denied` or `unavailable` states.

4. **SQLite TTL Cache + Conversation Persistence**:
   `HardwareService` caches tool outputs in SQLite for `HARDWARE_CACHE_TTL_SECONDS` (default 60s) so multi-turn follow-up questions do not repeatedly spawn `dmidecode` or `lscpu`, while `?refresh=true` forces a fresh inspection.
