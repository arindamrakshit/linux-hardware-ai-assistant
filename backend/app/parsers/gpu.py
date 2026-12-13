"""Parsers for `lspci -vmm -nn` and `nvidia-smi` GPU inspection output."""

from app.schemas.hardware import GPUDeviceInfo

GPU_CLASS_KEYWORDS = ("vga compatible controller", "3d controller", "display controller")


def parse_lspci_gpus(raw_text: str) -> list[GPUDeviceInfo]:
    """Parse `lspci -vmm -nn` stanzas and extract display/GPU controllers."""
    stanzas = [s.strip() for s in raw_text.strip().split("\n\n") if s.strip()]
    gpus: list[GPUDeviceInfo] = []

    for stanza in stanzas:
        fields: dict[str, str] = {}
        for line in stanza.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                fields[k.strip().lower()] = v.strip()

        dev_class = fields.get("class", "").lower()
        if not any(kw in dev_class for kw in GPU_CLASS_KEYWORDS):
            continue

        vendor = fields.get("vendor")
        device = fields.get("device")
        is_discrete = "3d controller" in dev_class or (
            vendor is not None and "nvidia" in vendor.lower()
        )
        gpus.append(
            GPUDeviceInfo(
                vendor=vendor,
                name=device,
                pci_slot=fields.get("slot"),
                driver=fields.get("driver"),
                is_discrete=is_discrete,
            )
        )
    return gpus


def parse_nvidia_smi(raw_csv: str) -> list[GPUDeviceInfo]:
    """Parse `nvidia-smi --query-gpu=... --format=csv,noheader,nounits` output."""
    gpus: list[GPUDeviceInfo] = []
    for line in raw_csv.strip().splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 6:
            continue

        def _num(val: str) -> float | None:
            try:
                return float(val)
            except ValueError:
                return None

        vram_total = _num(parts[2])
        vram_used = _num(parts[3])
        gpus.append(
            GPUDeviceInfo(
                vendor="NVIDIA",
                name=parts[0],
                driver=parts[1],
                vram_total_mb=int(vram_total) if vram_total is not None else None,
                vram_used_mb=int(vram_used) if vram_used is not None else None,
                temperature_c=_num(parts[4]),
                utilization_percent=_num(parts[5]),
                is_discrete=True,
            )
        )
    return gpus
