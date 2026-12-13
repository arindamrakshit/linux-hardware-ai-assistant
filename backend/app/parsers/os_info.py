"""Parsers for `/etc/os-release`, `uname`, and `/proc/uptime`."""

from typing import Any


def parse_os_release(raw_text: str) -> dict[str, str]:
    """Parse `/etc/os-release` key=value pairs."""
    data: dict[str, str] = {}
    for line in raw_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return {
        "distro_name": data.get("NAME"),
        "distro_pretty_name": data.get("PRETTY_NAME"),
        "distro_version": data.get("VERSION_ID") or data.get("VERSION"),
        "distro_id": data.get("ID"),
    }


def parse_uname(raw_text: str) -> dict[str, str | None]:
    """Parse `uname -s -r -v -m -n` (POSIX fixed order: sysname nodename release version machine)."""
    parts = raw_text.strip().split()
    if len(parts) >= 5:
        return {
            "hostname": parts[1],
            "kernel_release": parts[2],
            "kernel_version": " ".join(parts[3:-1]),
            "architecture": parts[-1],
        }
    return {}


def parse_proc_uptime(raw_text: str) -> float | None:
    """Parse first float (seconds) from `/proc/uptime`."""
    parts = raw_text.strip().split()
    if not parts:
        return None
    try:
        return round(float(parts[0]), 1)
    except ValueError:
        return None


def combine_os_info(
    os_release_raw: str | None = None,
    uname_raw: str | None = None,
    uptime_raw: str | None = None,
) -> dict[str, Any]:
    """Merge parsed OS release, uname, and uptime fields."""
    result: dict[str, Any] = {}
    if os_release_raw:
        result.update(parse_os_release(os_release_raw))
    if uname_raw:
        result.update(parse_uname(uname_raw))
    if uptime_raw:
        result["uptime_seconds"] = parse_proc_uptime(uptime_raw)
    return result
