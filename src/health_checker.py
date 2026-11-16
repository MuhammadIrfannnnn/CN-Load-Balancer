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

failure_counts = {backend: 0 for backend in BACKENDS}
success_counts = {backend: 0 for backend in BACKENDS}
FAILURE_THRESHOLD = 3
RECOVERY_THRESHOLD = 2

passive_failure_counts = {backend: 0 for backend in BACKENDS}


def record_passive_failure(backend):
    passive_failure_counts[backend] += 1

    if passive_failure_counts[backend] >= FAILURE_THRESHOLD:
        if backend in healthy_backends:
            healthy_backends.remove(backend)
            print(f"[PASSIVE FAILURE] {backend} marked unhealthy")


def record_passive_success(backend):
    passive_failure_counts[backend] = 0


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
            for backend in BACKENDS:
                is_healthy = await check_backend(session, backend)

                if is_healthy:
                    failure_counts[backend] = 0
                    success_counts[backend] += 1

                    if (
                        backend not in healthy_backends
                        and success_counts[backend] >= RECOVERY_THRESHOLD
                    ):
                        healthy_backends.add(backend)
                        passive_failure_counts[backend] = 0
                        print(f"[RECOVERY] {backend} is healthy again")

                else:
                    success_counts[backend] = 0
                    failure_counts[backend] += 1

                    if (
                        backend in healthy_backends
                        and failure_counts[backend] >= FAILURE_THRESHOLD
                    ):
                        healthy_backends.remove(backend)
                        print(f"[FAILURE] {backend} is unhealthy")

            await asyncio.sleep(CHECK_INTERVAL)