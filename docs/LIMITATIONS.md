# Known Limitations

1. **SMBIOS/DMI Privilege Requirement**:
   `dmidecode -t memory` and `dmidecode -t baseboard` require read access to `/dev/mem` or `/sys/firmware/dmi/tables/DMI`. Without `CAP_SYS_RAWIO` or explicit `sudo -n` configuration, `get_memory_topology()` returns `permission_denied` and the assistant honestly reports that RAM slot count and maximum supported capacity cannot be verified.

2. **Firmware DMI Accuracy**:
   Some laptop OEMs report inaccurate `Maximum Capacity` or `Number Of Devices` in SMBIOS tables, or mark soldered LPDDR5 memory as `Row of Chips`. The assistant reports what firmware exposes and does not guess beyond it.

3. **Non-Linux Hosts**:
   System inspection tools target Linux utilities (`lscpu`, `lsblk`, `free`, `lspci`, `dmidecode`, `/proc`, `/sys`). On non-Linux hosts (such as Windows or macOS), the backend starts cleanly without crashing and reports utilities as `unavailable` rather than fabricating hardware data.

4. **Local LLM Tool-Calling Quality**:
   Structured tool calling requires an instruction-tuned model that supports Ollama's `tools` API (e.g., `qwen2.5:7b-instruct` or `llama3.1:8b`).
