import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CSV_FILE = PROJECT_ROOT / "benchmarks/results/benchmark_results.csv"
CHART_DIR = PROJECT_ROOT / "benchmarks/charts"

CHART_DIR.mkdir(parents=True, exist_ok=True)

groups = defaultdict(list)

with CSV_FILE.open(newline="") as file:
    reader = csv.DictReader(file)

    for row in reader:
        # Exclude the abnormal HAProxy baseline Run 2.
        if (
            row["condition"] == "baseline"
            and row["proxy"] == "haproxy"
            and row["run"] == "2"
            and row["throughput_req_sec"] == "330.64"
        ):
            continue

        groups[(row["condition"], row["proxy"])].append(row)


conditions = ["baseline", "C1", "C2", "C3"]
proxies = ["python", "haproxy", "nginx"]

averages = {}

for condition in conditions:
    for proxy in proxies:
        rows = groups[(condition, proxy)]

        if not rows:
            raise ValueError(f"Missing benchmark data: {condition}, {proxy}")

        averages[(condition, proxy)] = {
            "throughput": sum(
                float(row["throughput_req_sec"]) for row in rows
            ) / len(rows),

            "latency": sum(
                float(row["average_latency_ms"]) for row in rows
            ) / len(rows),

            "timeouts": sum(
                int(row["timeouts"]) for row in rows
            ),
        }


# Chart 1: Throughput comparison
plt.figure(figsize=(10, 6))

x = range(len(conditions))
width = 0.25

for index, proxy in enumerate(proxies):
    values = [
        averages[(condition, proxy)]["throughput"]
        for condition in conditions
    ]

    positions = [
        value + (index - 1) * width
        for value in x
    ]

    plt.bar(positions, values, width, label=proxy.upper())

plt.xlabel("Network Condition")
plt.ylabel("Average Throughput (requests/second)")
plt.title("Load Balancer Throughput Comparison")
plt.xticks(list(x), conditions)
plt.legend()
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig(CHART_DIR / "throughput_comparison.png", dpi=300)
plt.close()


# Chart 2: Average latency comparison
plt.figure(figsize=(10, 6))

for index, proxy in enumerate(proxies):
    values = [
        averages[(condition, proxy)]["latency"]
        for condition in conditions
    ]

    positions = [
        value + (index - 1) * width
        for value in x
    ]

    plt.bar(positions, values, width, label=proxy.upper())

plt.xlabel("Network Condition")
plt.ylabel("Average Latency (ms)")
plt.title("Load Balancer Latency Comparison")
plt.xticks(list(x), conditions)
plt.legend()
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig(CHART_DIR / "latency_comparison.png", dpi=300)
plt.close()


# Chart 3: Timeout comparison
plt.figure(figsize=(10, 6))

for index, proxy in enumerate(proxies):
    values = [
        averages[(condition, proxy)]["timeouts"]
        for condition in conditions
    ]

    positions = [
        value + (index - 1) * width
        for value in x
    ]

    plt.bar(positions, values, width, label=proxy.upper())

plt.xlabel("Network Condition")
plt.ylabel("Total Timeouts (3 runs)")
plt.title("Load Balancer Timeout Comparison")
plt.xticks(list(x), conditions)
plt.legend()
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig(CHART_DIR / "timeout_comparison.png", dpi=300)
plt.close()


print("Charts generated successfully:")
for filename in [
    "throughput_comparison.png",
    "latency_comparison.png",
    "timeout_comparison.png",
]:
    print(CHART_DIR / filename)