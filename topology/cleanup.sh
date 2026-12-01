#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "ERROR: Run with sudo."
    exit 1
fi

# Remove router namespaces if they exist.
for ns in router1 router2; do
    if ip netns list | awk '{print $1}' | grep -Fxq "$ns"; then
        ip netns delete "$ns"
        echo "Removed namespace: $ns"
    fi
done

# Remove host-side veth interfaces if they exist.
for iface in r1-client r1-transit r2-transit r2-app; do
    if ip link show "$iface" >/dev/null 2>&1; then
        ip link delete "$iface"
        echo "Removed interface: $iface"
    fi
done

echo "Routed topology cleanup completed."
