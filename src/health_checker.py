import time
import asyncio
from aiohttp import ClientSession, ClientTimeout


BACKENDS = [
    "http://10.10.2.11:8080",
    "http://10.10.2.12:8080",
    "http://10.10.2.13:8080"
]

CHECK_INTERVAL = 2
HEALTH_TIMEOUT = 2

healthy_backends = set(BACKENDS)

monitoring_start_time = time.monotonic()

backend_healthy_since = {
    backend: monitoring_start_time for backend in BACKENDS
}

backend_total_uptime = {
    backend: 0.0 for backend in BACKENDS
}

backend_status_since = {
    backend: monitoring_start_time for backend in BACKENDS
}

failure_counts = {backend: 0 for backend in BACKENDS}
success_counts = {backend: 0 for backend in BACKENDS}
FAILURE_THRESHOLD = 3
RECOVERY_THRESHOLD = 2

passive_failure_counts = {backend: 0 for backend in BACKENDS}

def get_backend_uptime():
    current_time = time.monotonic()
    monitoring_duration = current_time - monitoring_start_time

    uptime_data = {}

    for backend in BACKENDS:
        total_uptime = backend_total_uptime[backend]

        if backend in healthy_backends:
            total_uptime += current_time - backend_status_since[backend]

        uptime_percentage = (
            (total_uptime / monitoring_duration) * 100
            if monitoring_duration > 0 else 0
        )

        uptime_data[backend] = {
            "uptime_seconds": round(total_uptime, 2),
            "uptime_percentage": round(uptime_percentage, 2)
        }

    return uptime_data


def mark_backend_unhealthy(backend):
    if backend in healthy_backends:
        current_time = time.monotonic()

        backend_total_uptime[backend] += (
            current_time - backend_status_since[backend]
        )

        healthy_backends.remove(backend)


def mark_backend_healthy(backend):
    if backend not in healthy_backends:
        backend_status_since[backend] = time.monotonic()
        healthy_backends.add(backend)

def record_passive_failure(backend):
    passive_failure_counts[backend] += 1

    if passive_failure_counts[backend] >= FAILURE_THRESHOLD:
        if backend in healthy_backends:
            mark_backend_unhealthy(backend)
            print(f"[PASSIVE FAILURE] {backend} marked unhealthy")


def record_passive_success(backend):
    passive_failure_counts[backend] = 0


def register_backend(backend):
    if backend in BACKENDS:
        return False

    BACKENDS.append(backend)

    now = time.monotonic()
    backend_healthy_since[backend] = now
    backend_total_uptime[backend] = 0.0
    backend_status_since[backend] = now
    failure_counts[backend] = 0
    success_counts[backend] = 0
    passive_failure_counts[backend] = 0

    # New backends must pass the recovery threshold before receiving traffic.
    return True


def unregister_backend(backend):
    if backend not in BACKENDS:
        return False

    if backend in healthy_backends:
        mark_backend_unhealthy(backend)

    BACKENDS.remove(backend)
    healthy_backends.discard(backend)

    for state in (
        backend_healthy_since,
        backend_total_uptime,
        backend_status_since,
        failure_counts,
        success_counts,
        passive_failure_counts
    ):
        state.pop(backend, None)

    return True


async def check_backend(session, backend):
    try:
        async with session.get(
            f"{backend}/health",
            timeout=ClientTimeout(total=HEALTH_TIMEOUT)
        ) as response:

            if response.status == 200:
                data = await response.json()
                return data.get("status") == "healthy"

    except Exception:
        return False

    return False


async def monitor_backends():
    timeout = ClientTimeout(total=HEALTH_TIMEOUT)

    async with ClientSession(timeout=timeout) as session:
        while True:
            for backend in list(BACKENDS):
                is_healthy = await check_backend(session, backend)

                if backend not in BACKENDS:
                    continue

                if is_healthy:
                    failure_counts[backend] = 0
                    success_counts[backend] += 1

                    if (
                        backend not in healthy_backends
                        and success_counts[backend] >= RECOVERY_THRESHOLD
                    ):
                        mark_backend_healthy(backend)
                        passive_failure_counts[backend] = 0
                        print(f"[RECOVERY] {backend} is healthy again")

                else:
                    success_counts[backend] = 0
                    failure_counts[backend] += 1

                    if (
                        backend in healthy_backends
                        and failure_counts[backend] >= FAILURE_THRESHOLD
                    ):
                        mark_backend_unhealthy(backend)
                        print(f"[FAILURE] {backend} is unhealthy")

            await asyncio.sleep(CHECK_INTERVAL)