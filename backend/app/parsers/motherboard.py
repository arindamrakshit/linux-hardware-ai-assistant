"""Parsers for `dmidecode -t baseboard|bios|system` and `/sys/class/dmi/id`."""

from typing import Any


def parse_dmidecode_kv(raw_text: str) -> dict[str, str]:
    """Parse key-value fields from a single `dmidecode -t <type>` section."""
    fields: dict[str, str] = {}
    for line in raw_text.splitlines():
        if ":" in line and not line.strip().startswith("Handle "):
            k, v = line.split(":", 1)
            val = v.strip()
            if val and val.lower() not in ("not specified", "to be filled by o.e.m.", "none"):
                fields[k.strip().lower()] = val
    return fields


def normalize_motherboard_data(
    baseboard_raw: str | None = None,
    bios_raw: str | None = None,
    system_raw: str | None = None,
    sysfs_dmi: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    """Combine dmidecode outputs with /sys/class/dmi/id fallback."""
    bb = parse_dmidecode_kv(baseboard_raw) if baseboard_raw else {}
    bios = parse_dmidecode_kv(bios_raw) if bios_raw else {}
    sys_info = parse_dmidecode_kv(system_raw) if system_raw else {}
    dmi = sysfs_dmi or {}

    return {
        "manufacturer": bb.get("manufacturer") or dmi.get("board_vendor"),
        "product_name": bb.get("product name") or dmi.get("board_name"),
        "version": bb.get("version") or dmi.get("board_version"),
        "system_vendor": sys_info.get("manufacturer") or dmi.get("sys_vendor"),
        "system_product": sys_info.get("product name") or dmi.get("product_name"),
        "bios_vendor": bios.get("vendor") or dmi.get("bios_vendor"),
        "bios_version": bios.get("version") or dmi.get("bios_version"),
        "bios_release_date": bios.get("release date") or dmi.get("bios_date"),
    }
