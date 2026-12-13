#!/usr/bin/env bash
# Native Linux verification helper (read-only) to check available hardware inspection tools.
set -euo pipefail

echo "=== Linux Hardware AI Assistant: Host Verification ==="
for cmd in lscpu free lsblk lspci dmidecode nvidia-smi uname; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "[OK] $cmd -> $(command -v "$cmd")"
  else
    echo "[MISSING] $cmd"
  fi
done

echo ""
echo "Checking /etc/os-release:"
grep -E '^(PRETTY_NAME|NAME|VERSION_ID)=' /etc/os-release || true

echo ""
echo "Checking dmidecode read access (without modifying sudoers):"
if dmidecode -t memory >/dev/null 2>&1; then
  echo "[OK] dmidecode accessible unprivileged"
else
  echo "[INFO] dmidecode requires CAP_SYS_RAWIO or explicit sudo -n"
fi
