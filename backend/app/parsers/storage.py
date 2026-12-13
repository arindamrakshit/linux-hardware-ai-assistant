"""Parser for `lsblk -J -b -o ...` block device output."""

import json
from typing import Any

from app.schemas.hardware import BlockDeviceInfo


def _to_bool(val: Any) -> bool | None:
    if isinstance(val, bool):
        return val
    if val in (0, "0", "false", "False", False):
        return False
    if val in (1, "1", "true", "True", True):
        return True
    return None


def _to_int(val: Any) -> int | None:
    if val is None:
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _classify_media_type(name: str, tran: str | None, rotational: bool | None) -> str:
    tran_l = (tran or "").lower()
    name_l = name.lower()
    if tran_l == "nvme" or name_l.startswith("nvme"):
        return "NVMe SSD"
    if rotational is True:
        return "HDD"
    if rotational is False:
        if tran_l == "sata":
            return "SATA SSD"
        if tran_l:
            return f"{tran_l.upper()} SSD"
        return "SSD"
    return "Unknown"


def parse_lsblk_json(raw_json: str) -> dict[str, Any]:
    """Parse `lsblk -J -b` output into normalized BlockDeviceInfo list."""
    data = json.loads(raw_json)
    raw_devices = data.get("blockdevices", [])
    devices: list[BlockDeviceInfo] = []
    total_physical_bytes = 0

    for dev in raw_devices:
        dev_type = dev.get("type")
        name = str(dev.get("name", ""))
        # Skip loop/ram virtual block devices unless nothing else exists
        if dev_type in ("loop", "ram"):
            continue

        size_bytes = _to_int(dev.get("size"))
        if dev_type == "disk" and size_bytes:
            total_physical_bytes += size_bytes

        rotational = _to_bool(dev.get("rota"))
        transport = dev.get("tran")
        mountpoints = [m for m in (dev.get("mountpoints") or []) if m]

        devices.append(
            BlockDeviceInfo(
                name=name,
                path=dev.get("path") or (f"/dev/{name}" if name else None),
                model=(dev.get("model") or "").strip() or None,
                serial=(dev.get("serial") or "").strip() or None,
                size_bytes=size_bytes,
                size_gb=round(size_bytes / (1024**3), 2) if size_bytes is not None else None,
                device_type=dev_type,
                transport=transport,
                media_type=_classify_media_type(name, transport, rotational)
                if dev_type == "disk"
                else None,
                rotational=rotational,
                removable=_to_bool(dev.get("rm")),
                mountpoints=mountpoints,
                filesystem=dev.get("fstype"),
            )
        )

        # Include child partitions if present
        for child in dev.get("children", []) or []:
            c_name = str(child.get("name", ""))
            c_size = _to_int(child.get("size"))
            c_mounts = [m for m in (child.get("mountpoints") or []) if m]
            devices.append(
                BlockDeviceInfo(
                    name=c_name,
                    path=child.get("path") or (f"/dev/{c_name}" if c_name else None),
                    size_bytes=c_size,
                    size_gb=round(c_size / (1024**3), 2) if c_size is not None else None,
                    device_type=child.get("type"),
                    mountpoints=c_mounts,
                    filesystem=child.get("fstype"),
                )
            )

    return {
        "devices": devices,
        "total_physical_bytes": total_physical_bytes or None,
        "total_physical_gb": round(total_physical_bytes / (1024**3), 2)
        if total_physical_bytes
        else None,
    }
