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

                if is_healthy and backend not in healthy_backends:
                    healthy_backends.add(backend)
                    print(f"[RECOVERY] {backend} is healthy again")

                elif not is_healthy and backend in healthy_backends:
                    healthy_backends.remove(backend)
                    print(f"[FAILURE] {backend} is unhealthy")

            await asyncio.sleep(CHECK_INTERVAL)