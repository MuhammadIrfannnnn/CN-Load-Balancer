# CN Load Balancer — Architecture and Addressing Plan

## 1. Project Overview

This project implements a Python-based HTTP load balancer with backend health monitoring, dynamic traffic distribution, and a routed network topology.

The system contains:
- One custom Python load balancer.
- Three backend application servers.
- One load generator.
- Two Linux routers implemented using network namespaces.
- HAProxy and Nginx for benchmark comparisons.
- A web-based administration dashboard.

## 2. Network Architecture

The routed topology connects three subnets through two routers.

### Network Diagram

```mermaid
flowchart LR
    LG["Load Generator<br/>10.20.1.10"] --> R1["Router 1<br/>10.20.1.254 / 10.20.2.2"]
    R1 --> R2["Router 2<br/>10.20.2.3 / 10.20.3.254"]
    R2 --> LB["Load Balancer<br/>10.20.3.10"]
    LB --> B1["Backend 1<br/>10.10.2.11"]
    LB --> B2["Backend 2<br/>10.10.2.12"]
    LB --> B3["Backend 3<br/>10.10.2.13"]

## 3. Network Subnets

| Network | Subnet | Purpose |
|---|---|---|
| client-net | 10.10.1.0/24 | Original client-side Docker network |
| backend-net | 10.10.2.0/24 | Load balancer and backend communication |
| routed-client | 10.20.1.0/24 | Routed client network |
| routed-transit | 10.20.2.0/24 | Inter-router transit network |
| routed-app | 10.20.3.0/24 | Routed application network |

## 4. IP Addressing Plan

### 4.1 Routed Network Devices

| Device | Interface | IP Address | Connected Network |
|---|---|---|---|
| Load Generator | eth1 | 10.20.1.10/24 | routed-client |
| Router 1 | eth0 | 10.20.1.254/24 | routed-client |
| Router 1 | eth1 | 10.20.2.2/24 | routed-transit |
| Router 2 | eth0 | 10.20.2.3/24 | routed-transit |
| Router 2 | eth1 | 10.20.3.254/24 | routed-app |
| Load Balancer | eth0 | 10.20.3.10/24 | routed-app |

### 4.2 Original Application Network

| Device | Network | IP Address | Purpose |
|---|---|---|---|
| Load Generator | client-net | 10.10.1.10 | Load generation |
| Load Balancer | client-net | 10.10.1.2 | Application entry |
| Load Balancer | backend-net | 10.10.2.2 | Backend communication |
| Backend 1 | backend-net | 10.10.2.11 | HTTP backend |
| Backend 2 | backend-net | 10.10.2.12 | HTTP backend |
| Backend 3 | backend-net | 10.10.2.13 | HTTP backend |
| HAProxy | backend-net | 10.10.2.3 | Benchmark comparison |
| Nginx | backend-net | 10.10.2.4 | Benchmark comparison |

## 5. Routing Plan

Static routes allow communication between the three routed subnets.

### 5.1 Router 1

| Destination | Next Hop | Interface |
|---|---|---|
| 10.20.1.0/24 | Directly connected | eth0 |
| 10.20.2.0/24 | Directly connected | eth1 |
| 10.20.3.0/24 | 10.20.2.3 | eth1 |

### 5.2 Router 2

| Destination | Next Hop | Interface |
|---|---|---|
| 10.20.1.0/24 | 10.20.2.2 | eth0 |
| 10.20.2.0/24 | Directly connected | eth0 |
| 10.20.3.0/24 | Directly connected | eth1 |

### 5.3 Endpoint Routes

| Device | Destination | Next Hop |
|---|---|---|
| Load Generator | 10.20.3.0/24 | 10.20.1.254 |
| Load Balancer | 10.20.1.0/24 | 10.20.3.254 |

Existing default routes are retained.

## 6. Application Ports and Services

| Device / Service | Port | Protocol | Purpose |
|---|---:|---|---|
| Custom Load Balancer | 8080 | HTTP | Application traffic |
| Custom Load Balancer | 9000 | HTTP | Administration API and dashboard |
| HAProxy | 8081 | HTTP | Benchmark comparison |
| Nginx | 8082 | HTTP | Benchmark comparison |
| Backend servers | 8080 | HTTP | Backend application and health endpoint |

The administration interface and dashboard are separated from the application traffic port.


## 7. Communication Flows

### Flow 1 — Client to Load Balancer

1. Load Generator (10.20.1.10) creates an HTTP request.
2. The request is sent to Router 1 (10.20.1.254).
3. Router 1 forwards it through the transit network to Router 2 (10.20.2.3).
4. Router 2 forwards it to the Load Balancer (10.20.3.10).
5. The Load Balancer receives the request on port 8080.

### Flow 2 — Load Balancer to Backend

1. The Load Balancer selects a healthy backend.
2. It forwards the HTTP request to the selected backend on port 8080.
3. The backend processes the request and returns an HTTP response.
4. The Load Balancer returns the response to the client.

### Flow 3 — Return Routing

The return path from the Load Balancer to the Load Generator uses:

- Load Balancer to Router 2: 10.20.3.254.
- Router 2 to Router 1: 10.20.2.2.
- Router 1 to Load Generator: 10.20.1.10.

### Flow 4 — Administration

The administration API and dashboard communicate with the load balancer through port 9000. Application requests use port 8080.

## 8. Network Impairment

For the routed-topology experiment, network impairment is applied to the inter-router transit link.

| Parameter | Configured Value |
|---|---|
| Router 1 interface | eth1 |
| Router 2 interface | eth0 |
| Delay | 50 ms |
| Packet loss | 1% |
| Tool | Linux traffic control (tc netem) |

The impairment is applied on both router interfaces to affect traffic crossing the transit link in both directions.

This routed-topology experiment is separate from the benchmark conditions, where impairment was applied to the Load Generator's eth0 interface.

## 9. Verification Evidence

The following evidence is maintained in the repository:

- `evidence/topology/routing_tables.txt`
- `evidence/topology/traceroute.txt`
- `evidence/topology/endpoint_routes_before.txt`
- `evidence/topology/router_impairment_test.txt`
- `evidence/topology/routed_http_verification.txt`
- `evidence/packet-captures/routed_http_transit.pcapng`
- `evidence/screenshots/routed_http_get.png`
- `evidence/screenshots/routed_http_200_ok.png`
- `evidence/screenshots/routed_tcp_handshake.png`

The packet capture records HTTP traffic crossing the router transit interface, including TCP connection establishment and the HTTP exchange.

## 10. Implementation Notes

- Routers are implemented using Linux network namespaces.
- Docker networks provide connectivity to application containers.
- Static routes provide communication between routed subnets.
- IPv4 forwarding is enabled on the router namespaces.
- The load balancer distributes requests among three backend servers.
- Health checks monitor backend availability.
- The dashboard and administration API use a separate port.