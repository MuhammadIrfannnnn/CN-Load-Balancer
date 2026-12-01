#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "ERROR: Run with sudo."
    exit 1
fi

for ns in router1 router2; do
    ip netns list | awk '{print $1}' | grep -Fxq "$ns" || {
        echo "ERROR: Namespace $ns does not exist."
        exit 1
    }
done

ip netns exec router1 tc qdisc del dev eth1 root 2>/dev/null || true
ip netns exec router2 tc qdisc del dev eth0 root 2>/dev/null || true

echo "Transit-link impairment removed."
