#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "ERROR: Run with sudo."
    exit 1
fi

DELAY="${1:-50ms}"
LOSS="${2:-1%}"

if [[ ! "$DELAY" =~ ^[0-9]+(\.[0-9]+)?ms$ ]]; then
    echo "ERROR: Delay must be a value such as 50ms."
    exit 1
fi

if [[ ! "$LOSS" =~ ^[0-9]+(\.[0-9]+)?%$ ]]; then
    echo "ERROR: Loss must be a percentage such as 1%."
    exit 1
fi

for ns in router1 router2; do
    ip netns list | awk '{print $1}' | grep -Fxq "$ns" || {
        echo "ERROR: Namespace $ns does not exist."
        exit 1
    }
done

ip netns exec router1 tc qdisc replace dev eth1 root netem delay "$DELAY" loss "$LOSS"
ip netns exec router2 tc qdisc replace dev eth0 root netem delay "$DELAY" loss "$LOSS"

echo "Transit-link impairment applied."
echo "Delay: $DELAY | Packet loss: $LOSS"
