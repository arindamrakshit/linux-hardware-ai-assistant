"""Parsers for `free -b`, `/proc/meminfo`, and `dmidecode -t memory`."""

import re
from typing import Any

from app.schemas.hardware import MemorySlotInfo

_SIZE_UNIT_MULTIPLIERS = {
    "b": 1,
    "kb": 1000,
    "kib": 1024,
    "mb": 1024**2,
    "mib": 1024**2,
    "gb": 1024**3,
    "gib": 1024**3,
    "tb": 1024**4,
    "tib": 1024**4,
}


def _bytes_to_gb(num_bytes: int | None) -> float | None:
    if num_bytes is None:
        return None
    return round(num_bytes / (1024**3), 2)


def _parse_size_to_bytes(text: str) -> int | None:
    if not text:
        return None
    lowered = text.strip().lower()
    if any(token in lowered for token in ("no module installed", "not installed", "unknown", "none")):
        return None
    match = re.match(r"^([\d.]+)\s*([a-z]+)?$", lowered)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2) or "b"
    mult = _SIZE_UNIT_MULTIPLIERS.get(unit)
    if mult is None:
        return None
    return int(value * mult)


def _parse_speed_mts(text: str | None) -> int | None:
    if not text:
        return None
    lowered = text.strip().lower()
    if "unknown" in lowered or "configured" in lowered:
        return None
    match = re.search(r"(\d+)\s*(mt/s|mhz)?", lowered)
    return int(match.group(1)) if match else None


def parse_free_bytes(raw_text: str) -> dict[str, Any]:
    """Parse `free -b` output into byte-accurate memory summary."""
    result: dict[str, Any] = {}
    for line in raw_text.splitlines():
        parts = line.split()
        if not parts:
            continue
        label = parts[0].rstrip(":").lower()
        if label == "mem" and len(parts) >= 4:
            total = int(parts[1])
            used = int(parts[2])
            free = int(parts[3])
            buff_cache = int(parts[5]) if len(parts) >= 6 else None
            available = int(parts[6]) if len(parts) >= 7 else None
            result.update(
                {
                    "total_bytes": total,
                    "used_bytes": used,
                    "free_bytes": free,
                    "buffers_cache_bytes": buff_cache,
                    "available_bytes": available,
                    "total_gb": _bytes_to_gb(total),
                    "used_gb": _bytes_to_gb(used),
                    "available_gb": _bytes_to_gb(available),
                }
            )
        elif label == "swap" and len(parts) >= 4:
            result.update(
                {
                    "swap_total_bytes": int(parts[1]),
                    "swap_used_bytes": int(parts[2]),
                    "swap_free_bytes": int(parts[3]),
                }
            )
    return result


def parse_proc_meminfo(raw_text: str) -> dict[str, Any]:
    """Parse `/proc/meminfo` (values in kB) into byte-accurate memory summary."""
    kb_map: dict[str, int] = {}
    for line in raw_text.splitlines():
        if ":" not in line:
            continue
        key, rest = line.split(":", 1)
        match = re.search(r"(\d+)", rest)
        if match:
            kb_map[key.strip()] = int(match.group(1))

    if "MemTotal" not in kb_map:
        return {}

    total = kb_map["MemTotal"] * 1024
    free = kb_map.get("MemFree", 0) * 1024
    available = kb_map.get("MemAvailable", free // 1024) * 1024
    buffers = kb_map.get("Buffers", 0) * 1024
    cached = kb_map.get("Cached", 0) * 1024
    used = max(total - available, 0)
    swap_total = kb_map.get("SwapTotal", 0) * 1024
    swap_free = kb_map.get("SwapFree", 0) * 1024

    return {
        "total_bytes": total,
        "available_bytes": available,
        "used_bytes": used,
        "free_bytes": free,
        "buffers_cache_bytes": buffers + cached,
        "swap_total_bytes": swap_total,
        "swap_free_bytes": swap_free,
        "swap_used_bytes": max(swap_total - swap_free, 0),
        "total_gb": _bytes_to_gb(total),
        "available_gb": _bytes_to_gb(available),
        "used_gb": _bytes_to_gb(used),
    }


def parse_dmidecode_memory(raw_text: str) -> dict[str, Any]:
    """Parse `dmidecode -t memory` for Physical Memory Array and Memory Device blocks."""
    blocks = re.split(r"\n(?=Handle 0x)", raw_text.strip())
    max_capacity_bytes: int | None = None
    total_slots_declared: int | None = None
    slots: list[MemorySlotInfo] = []

    for block in blocks:
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        header = " ".join(lines[:2])

        fields: dict[str, str] = {}
        for line in lines:
            if ":" in line and not line.strip().startswith("Handle "):
                k, v = line.split(":", 1)
                fields[k.strip().lower()] = v.strip()

        if "Physical Memory Array" in header:
            if "maximum capacity" in fields:
                cap = _parse_size_to_bytes(fields["maximum capacity"])
                if cap is not None:
                    max_capacity_bytes = (max_capacity_bytes or 0) + cap
            if "number of devices" in fields:
                try:
                    num = int(fields["number of devices"])
                    total_slots_declared = (total_slots_declared or 0) + num
                except ValueError:
                    pass

        elif "Memory Device" in header and "Mapped Address" not in header:
            size_bytes = _parse_size_to_bytes(fields.get("size", ""))
            populated = size_bytes is not None and size_bytes > 0
            form_factor = fields.get("form factor")
            mem_type = fields.get("type")
            manufacturer = fields.get("manufacturer")
            part_number = fields.get("part number")

            if manufacturer and manufacturer.lower() in ("not specified", "unknown", "no dimm"):
                manufacturer = None
            if part_number and part_number.lower() in ("not specified", "unknown", "no dimm"):
                part_number = None

            slots.append(
                MemorySlotInfo(
                    locator=fields.get("locator"),
                    bank_locator=fields.get("bank locator"),
                    populated=populated,
                    size_bytes=size_bytes,
                    size_gb=_bytes_to_gb(size_bytes),
                    memory_type=None if mem_type in ("Unknown", None) else mem_type,
                    form_factor=None if form_factor in ("Unknown", None) else form_factor,
                    speed_mts=_parse_speed_mts(fields.get("speed")),
                    configured_speed_mts=_parse_speed_mts(fields.get("configured memory speed")),
                    manufacturer=manufacturer,
                    part_number=part_number,
                )
            )

    total_slots = len(slots) if slots else total_slots_declared
    populated_slots = sum(1 for s in slots if s.populated) if slots else None
    empty_slots = (total_slots - populated_slots) if (total_slots is not None and populated_slots is not None) else None

    installed_bytes = sum(s.size_bytes or 0 for s in slots)
    upgrade_possible: bool | None = None
    assessment = "Unable to verify memory upgradeability."

    soldered = any((s.form_factor or "").lower() in ("row of chips", "on board") for s in slots if s.populated)

    if empty_slots is not None and empty_slots > 0:
        upgrade_possible = True
        assessment = f"{empty_slots} empty memory slot(s) detected."
    elif max_capacity_bytes is not None and installed_bytes > 0 and installed_bytes < max_capacity_bytes and not soldered:
        upgrade_possible = True
        assessment = (
            f"All {total_slots} slot(s) are populated, but installed RAM "
            f"({_bytes_to_gb(installed_bytes)} GB) is below reported maximum supported "
            f"capacity ({_bytes_to_gb(max_capacity_bytes)} GB); higher-capacity modules may be supported."
        )
    elif soldered and (empty_slots == 0 or empty_slots is None):
        upgrade_possible = False
        assessment = "Memory appears soldered on-board (Row of Chips) with no empty slots."
    elif max_capacity_bytes is not None and installed_bytes >= max_capacity_bytes and empty_slots == 0:
        upgrade_possible = False
        assessment = "All slots are populated and installed RAM meets the reported maximum capacity."

    return {
        "max_capacity_bytes": max_capacity_bytes,
        "max_capacity_gb": _bytes_to_gb(max_capacity_bytes),
        "total_slots": total_slots,
        "populated_slots": populated_slots,
        "empty_slots": empty_slots,
        "slots": slots,
        "upgrade_possible": upgrade_possible,
        "upgrade_assessment": assessment,
    }
