#!/bin/bash

set -euo pipefail

PROXY="${1:-}"
CONDITION="${2:-}"
RUN="${3:-}"
THREADS="${4:-2}"
CONNECTIONS="${5:-4}"
DURATION="${6:-60}"

if [[ -z "$PROXY" || -z "$CONDITION" || -z "$RUN" ]]; then
    echo "Usage: $0 <python|haproxy|nginx> <baseline|C1|C2|C3> <run_number> [threads] [connections] [duration]"
    exit 1
fi

case "$PROXY" in
    python)
        IP="10.10.1.2"
        ;;
    haproxy)
        IP="10.10.1.3"
        ;;
    nginx)
        IP="10.10.1.4"
        ;;
    *)
        echo "Invalid proxy name."
        exit 1
        ;;
esac

case "$CONDITION" in
    baseline|C1|C2|C3) ;;
    *)
        echo "Invalid condition."
        exit 1
        ;;
esac

if ! [[ "$RUN" =~ ^[1-9][0-9]*$ && "$THREADS" =~ ^[1-9][0-9]*$ && "$CONNECTIONS" =~ ^[1-9][0-9]*$ && "$DURATION" =~ ^[1-9][0-9]*$ ]]; then
    echo "Run, threads, connections and duration must be positive integers."
    exit 1
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RAW_DIR="$PROJECT_DIR/benchmarks/raw/$CONDITION"
CSV_FILE="$PROJECT_DIR/benchmarks/results/benchmark_results.csv"

mkdir -p "$RAW_DIR"

TIMESTAMP="$(date '+%Y-%m-%d_%H-%M-%S')"
RAW_FILE="$RAW_DIR/${PROXY}_run${RUN}_${TIMESTAMP}.txt"

URL="http://${IP}:8080/"

echo "Starting benchmark..."
echo "Proxy: $PROXY"
echo "Condition: $CONDITION"
echo "Run: $RUN"
echo "Configuration: ${THREADS} threads, ${CONNECTIONS} connections, ${DURATION} seconds"

if ! docker exec Load-Generator wrk \
    -t"$THREADS" \
    -c"$CONNECTIONS" \
    -d"${DURATION}s" \
    "$URL" > "$RAW_FILE" 2>&1; then
    echo "Benchmark failed. Check raw output: $RAW_FILE"
    exit 1
fi

THROUGHPUT="$(awk '/Requests\/sec:/ {print $2}' "$RAW_FILE")"
AVG_LATENCY="$(awk '/Latency/ {value=$2; if (value ~ /us$/) {sub(/us$/, "", value); printf "%.4f", value/1000} else if (value ~ /ms$/) {sub(/ms$/, "", value); print value} else if (value ~ /s$/) {sub(/s$/, "", value); printf "%.2f", value*1000} else {print value} exit}' "$RAW_FILE")"
MAX_LATENCY="$(awk '/Latency/ {value=$4; if (value ~ /ms$/) {sub(/ms$/, "", value); print value} else if (value ~ /s$/) {sub(/s$/, "", value); printf "%.2f", value*1000} else {print value} exit}' "$RAW_FILE")"
TOTAL_REQUESTS="$(awk '/requests in/ {print $1; exit}' "$RAW_FILE")"
TIMEOUTS="$(awk '/Socket errors:/ {print $10; exit}' "$RAW_FILE")"
TIMEOUTS="${TIMEOUTS:-0}"

if [[ -z "$THROUGHPUT" || -z "$AVG_LATENCY" || -z "$MAX_LATENCY" || -z "$TOTAL_REQUESTS" ]]; then
    echo "Could not extract all benchmark measurements."
    echo "Raw output preserved at: $RAW_FILE"
    exit 1
fi

DATE="$(date '+%Y-%m-%d %H:%M:%S')"

printf '%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s\n' \
    "$DATE" "$PROXY" "$CONDITION" "$RUN" "$THREADS" "$CONNECTIONS" \
    "$DURATION" "$THROUGHPUT" "$AVG_LATENCY" "$MAX_LATENCY" \
    "$TOTAL_REQUESTS" "$TIMEOUTS" "Automated WRK benchmark" >> "$CSV_FILE"

echo ""
echo "Benchmark completed."
echo "Raw output: $RAW_FILE"
echo "CSV updated: $CSV_FILE"