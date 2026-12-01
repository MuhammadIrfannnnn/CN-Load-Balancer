# CN Load Balancer

A Python-based software load balancer featuring backend health checks, dynamic traffic distribution, runtime backend management, and a routed network topology.

## 1. Project Overview

This project implements and evaluates a custom HTTP load balancer against HAProxy and Nginx.

The load balancer distributes incoming HTTP requests across three backend servers using multiple scheduling algorithms. It monitors backend health, detects failures, supports dynamic configuration, and provides a web-based administration dashboard.

### Main Features

- Round Robin load distribution.
- Weighted Round Robin distribution.
- Least Connections distribution.
- Active and passive backend health checks.
- Automatic backend failure detection and recovery.
- Adaptive backend weights.
- Runtime backend management.
- Backend draining and undraining.
- Session persistence using backend cookies.
- Administration API and web dashboard.
- Routed network topology using Linux network namespaces.
- Network impairment experiments using `tc netem`.
- Performance evaluation under multiple network conditions.

## 2. Project Components

| Component | Description |
|---|---|
| Custom Load Balancer | Python application using aiohttp |
| Backend 1–3 | HTTP application servers |
| Load Generator | Generates HTTP benchmark traffic |
| HAProxy | Performance comparison |
| Nginx | Performance comparison |
| Router 1 and Router 2 | Linux network namespace routers |
| Dashboard | Web-based monitoring and administration |

## 3. Repository Structure

```text
CN-Load-Balancer/
├── benchmarks/
│   ├── charts/
│   ├── raw/
│   ├── results/
│   └── scripts/
├── configs/
│   ├── haproxy/
│   ├── load-balancer/
│   └── nginx/
├── docs/
├── evidence/
│   ├── packet-captures/
│   ├── screenshots/
│   └── topology/
├── frontend/
├── loadgen/
├── src/
├── tests/
├── topology/
├── docker-compose.yml
├── Dockerfile
├── Dockerfile.lb
├── Dockerfile.loadgen
├── requirements.txt
└── ARCHITECTURE_AND_ADDRESSING.md
```

## 4. Requirements

### Software Requirements

- Ubuntu Linux 22.04 or newer recommended.
- Docker Engine.
- Docker Compose v2 or newer.
- Python 3.12.
- Git.
- Linux `iproute2` utilities.
- Root or sudo privileges for network namespace configuration.

### Hardware Requirements

Recommended environment:

- 4 or more CPU cores.
- 8 GB RAM or more.
- Sufficient disk space for Docker images, benchmark logs, and packet captures.

## 5. Installation

### Step 1 — Clone the Repository

```bash
git clone https://github.com/MuhammadIrfannnnn/CN-Load-Balancer.git
cd CN-Load-Balancer
```

### Step 2 — Build the Backend Image

The backend image must be built before starting Docker Compose because the Compose configuration references `cn-backend:1.0`.

```bash
docker build -t cn-backend:1.0 -f Dockerfile .
```

### Step 3 — Start the Docker Environment

```bash
docker compose up -d --build
```

This starts:

- Three backend containers.
- Custom load balancer.
- Load generator.
- HAProxy.
- Nginx.

### Step 4 — Check Running Containers

```bash
docker compose ps
```

View container logs:

```bash
docker compose logs
```

View load balancer logs:

```bash
docker logs Load-Balancer
```

## 6. Application Access

After the containers start, the following services are available:

| Service | Address |
|---|---|
| Custom Load Balancer | http://localhost:8080 |
| Administration Dashboard | http://localhost:9000 |
| HAProxy | http://localhost:8081 |
| Nginx | http://localhost:8082 |

The custom load balancer uses port 8080 for application traffic and port 9000 for administration and dashboard access.

### Test the Load Balancer

```bash
curl http://localhost:8080/
```

Repeated requests can be used to observe backend selection:

```bash
for i in {1..10}; do
    curl -s http://localhost:8080/
    echo
done
```

### Test the Dashboard

Open the following address in a browser:

```text
http://localhost:9000/
```

The dashboard provides monitoring and administration features.

## 7. Backend Health Checks

The load balancer monitors backend availability using health checks.

Backend health endpoint:

```text
http://BACKEND_IP:8080/health
```

Backend addresses:

| Backend | Address |
|---|---|
| Backend 1 | 10.10.2.11:8080 |
| Backend 2 | 10.10.2.12:8080 |
| Backend 3 | 10.10.2.13:8080 |

Health monitoring supports failure detection and recovery so that unavailable backends can be excluded from normal traffic distribution.

## 8. Load Balancing Algorithms

### Round Robin

Distributes incoming requests sequentially across available backends.

### Weighted Round Robin

Distributes requests according to configured backend weights. Backends with higher weights receive a larger share of traffic.

Configuration is maintained in:

```text
configs/load-balancer/backend_weights.json
```

### Least Connections

Selects the backend with the lowest number of active connections.

### Adaptive Weights

The adaptive mechanism adjusts backend weights according to observed response times.

The administration interface provides controls for supported algorithm and adaptive settings.

## 9. Routed Network Topology

The project includes an additional routed topology using Linux network namespaces and Docker bridge networks.

The routed environment contains:

| Network | Subnet |
|---|---|
| routed-client | 10.20.1.0/24 |
| routed-transit | 10.20.2.0/24 |
| routed-app | 10.20.3.0/24 |

### Router Addressing

| Device | Interface | IP Address |
|---|---|---|
| Router 1 | eth0 | 10.20.1.254 |
| Router 1 | eth1 | 10.20.2.2 |
| Router 2 | eth0 | 10.20.2.3 |
| Router 2 | eth1 | 10.20.3.254 |

The load generator uses `10.20.1.10`, while the routed load balancer address is `10.20.3.10`.

Detailed topology, addressing, routes, and communication flows are documented in:

```text
ARCHITECTURE_AND_ADDRESSING.md
```

### Step 1 — Start Docker Services

Complete the installation steps and ensure the Docker containers are running.

### Step 2 — Create Router Namespaces

```bash
sudo bash topology/setup.sh
```

### Step 3 — Configure Static Routes

```bash
sudo bash topology/configure_routes.sh
```

### Step 4 — Verify Routed HTTP Communication

```bash
docker exec Load-Generator wget -qO- -T 10 http://10.20.3.10:8080/
```

A successful response should contain backend information and a healthy status.

### Step 5 — Apply Optional Network Impairment

The default routed-topology impairment is 50 ms delay and 1% packet loss.

```bash
sudo bash topology/impairment.sh
```

Custom values can also be supplied:

```bash
sudo bash topology/impairment.sh 100ms 2%
```

### Step 6 — Reset Network Impairment

```bash
sudo bash topology/reset_impairment.sh
```

### Step 7 — Remove the Routed Topology

```bash
sudo bash topology/cleanup.sh
```

This removes the router namespaces and associated host-side virtual Ethernet interfaces. It does not remove the Docker containers.

## 10. Benchmarking and Experimental Evaluation

The project compares three load-balancing implementations:

1. Custom Python Load Balancer.
2. HAProxy.
3. Nginx.

Benchmark results are stored in:

```text
benchmarks/results/benchmark_results.csv
```

The experiment includes four network conditions:

- Baseline.
- C1.
- C2.
- C3.

Each proxy and condition has three recorded runs, producing 36 result records.

The benchmark configuration uses two threads, four connections, and a 60-second test duration.

### Benchmark Script

The benchmark script is:

```text
benchmarks/scripts/run_benchmark.sh
```

To inspect its available configuration and execution procedure:

```bash
less benchmarks/scripts/run_benchmark.sh
```

Benchmark execution requires the Docker environment and the required load-generation tools to be available.

The existing experimental results are already included in the repository. Re-running the benchmark is not necessary to inspect the submitted results.

### Generated Performance Charts

The following charts are available:

| Chart | File |
|---|---|
| Throughput Comparison | `benchmarks/charts/throughput_comparison.png` |
| Latency Comparison | `benchmarks/charts/latency_comparison.png` |
| Timeout Comparison | `benchmarks/charts/timeout_comparison.png` |

The chart-generation script is:

```text
benchmarks/scripts/generate_charts.py
```

## 11. Packet Capture and Network Evidence

Packet captures and screenshots are maintained under:

```text
evidence/
```

Important evidence includes:

```text
evidence/packet-captures/routed_http_transit.pcapng
evidence/screenshots/routed_http_get.png
evidence/screenshots/routed_http_200_ok.png
evidence/screenshots/routed_tcp_handshake.png
```

The routed HTTP packet capture demonstrates traffic crossing the router transit interface.

It includes TCP connection establishment and HTTP communication between the load generator and routed load balancer.

The capture can be inspected using Wireshark.

Suggested display filter:

```text
ip.addr == 10.20.1.10 && ip.addr == 10.20.3.10 && tcp.port == 8080
```

## 12. Running Automated Tests

Create and activate a Python virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the test suite:

```bash
pytest -v
```

## 13. Troubleshooting

### Docker containers are not starting

Check container status:

```bash
docker compose ps -a
```

Inspect service logs:

```bash
docker compose logs
```

### Backend image is missing

Build it manually:

```bash
docker build -t cn-backend:1.0 -f Dockerfile .
```

### Router namespace already exists

Inspect namespaces:

```bash
ip netns list
```

If the existing namespaces belong to this project, clean up the routed topology before creating it again:

```bash
sudo bash topology/cleanup.sh
```

### Routed communication is failing

Check:

```bash
ip netns list
```

Inspect router addresses:

```bash
sudo ip netns exec router1 ip -br addr
sudo ip netns exec router2 ip -br addr
```

Inspect routes:

```bash
sudo ip netns exec router1 ip route
sudo ip netns exec router2 ip route
```

Ensure Docker containers are running and static routes have been configured.

## 14. Stopping the Environment

Stop containers without removing them:

```bash
docker compose stop
```

Stop and remove the Compose containers and networks:

```bash
docker compose down
```

Remove the routed namespaces separately when they have been created:

```bash
sudo bash topology/cleanup.sh
```

## 15. Reproducibility

For a fresh installation, follow this order:

1. Install Docker Engine and Docker Compose.
2. Install Git, Python 3.12, and Linux networking utilities.
3. Clone the repository.
4. Build the backend Docker image.
5. Start the Docker Compose environment.
6. Verify the application and backend services.
7. Create the routed topology.
8. Configure static routes.
9. Verify routed HTTP communication.
10. Run automated tests.
11. Inspect the existing benchmark results, charts, and packet captures.

The repository contains the application source code, Docker configuration, network topology scripts, benchmark data, generated charts, automated tests, and network evidence required to inspect and reproduce the project.