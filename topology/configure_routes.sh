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

for container in Load-Generator Load-Balancer; do
    docker inspect -f '{{.State.Running}}' "$container" | grep -qx true || {
        echo "ERROR: Container $container is not running."
        exit 1
    }
done

# Router-to-router routes.
ip -n router1 route replace 10.20.3.0/24 via 10.20.2.3
ip -n router2 route replace 10.20.1.0/24 via 10.20.2.2

# Endpoint routes.
docker exec Load-Generator ip route replace 10.20.3.0/24 via 10.20.1.254
LB_PID=$(docker inspect -f "{{.State.Pid}}" Load-Balancer)
nsenter -t "$LB_PID" -n ip route replace 10.20.1.0/24 via 10.20.3.254

echo "Static routes configured successfully."
