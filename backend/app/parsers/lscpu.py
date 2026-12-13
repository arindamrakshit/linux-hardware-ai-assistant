"""Parsers for lscpu (JSON and text) and /proc/cpuinfo."""

import json
import re
from typing import Any


def _to_int(val: Any) -> int | None:
    if val is None:
        return None
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return None


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(str(val).strip().split()[0])
    except (ValueError, TypeError, IndexError):
        return None


def parse_lscpu_json(raw_json: str) -> dict[str, Any]:
    """Parse `lscpu -J` output into normalized CPU fields."""
    data = json.loads(raw_json)
    entries = data.get("lscpu", [])
    mapping: dict[str, str] = {}
    for item in entries:
        field = str(item.get("field", "")).rstrip(":").strip().lower()
        value = str(item.get("data", "")).strip()
        if field:
            mapping[field] = value

    return _normalize_lscpu_mapping(mapping)


def parse_lscpu_text(raw_text: str) -> dict[str, Any]:
    """Parse plain-text `lscpu` output into normalized CPU fields."""
    mapping: dict[str, str] = {}
    for line in raw_text.splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        mapping[key.strip().lower()] = val.strip()
    return _normalize_lscpu_mapping(mapping)


def _normalize_lscpu_mapping(m: dict[str, str]) -> dict[str, Any]:
    cores_per_socket = _to_int(m.get("core(s) per socket"))
    sockets = _to_int(m.get("socket(s)")) or 1
    threads_per_core = _to_int(m.get("thread(s) per core"))
    logical_cpus = _to_int(m.get("cpu(s)"))

    physical_cores = None
    if cores_per_socket is not None:
        physical_cores = cores_per_socket * sockets
    elif logical_cpus is not None and threads_per_core:
        physical_cores = logical_cpus // threads_per_core

    flags_raw = m.get("flags", "")
    flags = flags_raw.split()[:20] if flags_raw else []

    return {
        "model_name": m.get("model name"),
        "vendor_id": m.get("vendor id"),
        "architecture": m.get("architecture"),
        "physical_cores": physical_cores,
        "logical_processors": logical_cpus,
        "sockets": sockets if m.get("socket(s)") is not None else None,
        "threads_per_core": threads_per_core,
        "base_mhz": _to_float(m.get("cpu mhz")),
        "max_mhz": _to_float(m.get("cpu max mhz")),
        "min_mhz": _to_float(m.get("cpu min mhz")),
        "l1d_cache": m.get("l1d cache"),
        "l1i_cache": m.get("l1i cache"),
        "l2_cache": m.get("l2 cache"),
        "l3_cache": m.get("l3 cache"),
        "virtualization": m.get("virtualization"),
        "flags_sample": flags,
    }


def parse_proc_cpuinfo(raw_text: str) -> dict[str, Any]:
    """Fallback parser for `/proc/cpuinfo`."""
    processors: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in raw_text.splitlines():
        if not line.strip():
            if current:
                processors.append(current)
                current = {}
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            current[k.strip().lower()] = v.strip()
    if current:
        processors.append(current)

    if not processors:
        return {}

    first = processors[0]
    core_ids = {
        (p.get("physical id", "0"), p.get("core id", str(idx)))
        for idx, p in enumerate(processors)
    }
    physical_cores = len(core_ids) if any("core id" in p for p in processors) else None
    mhz_match = re.search(r"[\d.]+", first.get("cpu mhz", ""))
    base_mhz = float(mhz_match.group(0)) if mhz_match else None

    flags = first.get("flags", "").split()[:20]
    return {
        "model_name": first.get("model name"),
        "vendor_id": first.get("vendor_id"),
        "logical_processors": len(processors),
        "physical_cores": physical_cores,
        "base_mhz": base_mhz,
        "flags_sample": flags,
    }
