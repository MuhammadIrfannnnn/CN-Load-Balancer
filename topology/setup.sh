#!/usr/bin/env bash
set -Eeuo pipefail

# CN Load Balancer - CLO-3 Routed Topology
# Creates two Linux routers connected through Docker bridges.

if [[ $EUID -ne 0 ]]; then
    echo "ERROR: Run this script with sudo."
    exit 1
fi

R1="router1"
R2="router2"

# Ensure the Docker transit network exists with the expected subnet.
TRANSIT_NETWORK="cn-load-balancer_routed-transit"
EXPECTED_TRANSIT_SUBNET="10.20.2.0/24"

if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: Docker CLI is not installed or not in PATH."
    exit 1
fi

if ! docker network inspect "$TRANSIT_NETWORK" >/dev/null 2>&1; then
    echo "Creating missing Docker network: $TRANSIT_NETWORK"
    docker network create --driver bridge \
        --subnet "$EXPECTED_TRANSIT_SUBNET" "$TRANSIT_NETWORK" >/dev/null
fi

ACTUAL_TRANSIT_SUBNET=$(docker network inspect \
    --format '{{range .IPAM.Config}}{{.Subnet}}{{end}}' "$TRANSIT_NETWORK")

if [[ "$ACTUAL_TRANSIT_SUBNET" != "$EXPECTED_TRANSIT_SUBNET" ]]; then
    echo "ERROR: $TRANSIT_NETWORK has subnet $ACTUAL_TRANSIT_SUBNET."
    echo "Expected $EXPECTED_TRANSIT_SUBNET. No changes made to the topology."
    exit 1
fi

# Discover Docker bridges using their configured gateway addresses.
get_bridge() {
    local gateway="$1"
    local -a matches

    mapfile -t matches < <(
        ip -o -4 addr show |
        awk -v gateway="$gateway" '$4 == gateway {print $2}'
    )

    if [[ ${#matches[@]} -ne 1 ]]; then
        echo "ERROR: Expected one bridge with gateway $gateway; found ${#matches[@]}." >&2
        return 1
    fi

    printf '%s' "${matches[0]}"
}

CLIENT_BR=$(get_bridge "10.20.1.1/24")
TRANSIT_BR=$(get_bridge "10.20.2.1/24")
APP_BR=$(get_bridge "10.20.3.1/24")

# Verify Docker bridges exist.
for bridge in "$CLIENT_BR" "$TRANSIT_BR" "$APP_BR"; do
    if ! ip link show "$bridge" >/dev/null 2>&1; then
        echo "ERROR: Docker bridge $bridge not found."
        exit 1
    fi
done

# Refuse to overwrite namespaces that may belong to another setup.
for ns in "$R1" "$R2"; do
    if ip netns list | awk '{print $1}' | grep -Fxq "$ns"; then
        echo "ERROR: Namespace $ns already exists."
        echo "Run topology/cleanup.sh first if it belongs to this project."
        exit 1
    fi
done

# Create router namespaces.
ip netns add "$R1"
ip netns add "$R2"

# Create veth pairs.
ip link add r1-client type veth peer name r1-client-ns
ip link add r1-transit type veth peer name r1-transit-ns
ip link add r2-transit type veth peer name r2-transit-ns
ip link add r2-app type veth peer name r2-app-ns

# Attach host-side interfaces to Docker bridges.
ip link set r1-client master "$CLIENT_BR"
ip link set r1-transit master "$TRANSIT_BR"
ip link set r2-transit master "$TRANSIT_BR"
ip link set r2-app master "$APP_BR"

# Move router-side interfaces into namespaces.
ip link set r1-client-ns netns "$R1"
ip link set r1-transit-ns netns "$R1"
ip link set r2-transit-ns netns "$R2"
ip link set r2-app-ns netns "$R2"

# Configure Router 1.
ip -n "$R1" link set lo up
ip -n "$R1" link set r1-client-ns name eth0
ip -n "$R1" link set r1-transit-ns name eth1
ip -n "$R1" addr add 10.20.1.254/24 dev eth0
ip -n "$R1" addr add 10.20.2.2/24 dev eth1
ip -n "$R1" link set eth0 up
ip -n "$R1" link set eth1 up

# Configure Router 2.
ip -n "$R2" link set lo up
ip -n "$R2" link set r2-transit-ns name eth0
ip -n "$R2" link set r2-app-ns name eth1
ip -n "$R2" addr add 10.20.2.3/24 dev eth0
ip -n "$R2" addr add 10.20.3.254/24 dev eth1
ip -n "$R2" link set eth0 up
ip -n "$R2" link set eth1 up

# Enable IPv4 forwarding.
ip netns exec "$R1" sysctl -w net.ipv4.ip_forward=1
ip netns exec "$R2" sysctl -w net.ipv4.ip_forward=1

# Disable reverse-path filtering for routed interfaces.
for ns in "$R1" "$R2"; do
    ip netns exec "$ns" sysctl -w net.ipv4.conf.all.rp_filter=0
    ip netns exec "$ns" sysctl -w net.ipv4.conf.default.rp_filter=0
done

# Bring host-side veth interfaces up.
ip link set r1-client up
ip link set r1-transit up
ip link set r2-transit up
ip link set r2-app up

echo
echo "Router namespaces created successfully."
echo "Router 1: 10.20.1.254 / 10.20.2.2"
echo "Router 2: 10.20.2.3 / 10.20.3.254"
echo
echo "Static routes will be configured separately."