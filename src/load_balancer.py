from itertools import count
import asyncio
from aiohttp import web, ClientSession
from health_checker import BACKENDS, monitor_backends, healthy_backends

PORT = 8080
counter = count()

total_requests = 0

backend_request_counts = {
    backend: 0 for backend in BACKENDS
}


async def proxy(request):
    global total_requests
    total_requests += 1
    available_backends = sorted(healthy_backends)

    if not available_backends:
        return web.json_response(
            {"error": "No healthy backends available"},
            status=503
        )

    backend_index = next(counter) % len(available_backends)
    backend_url = available_backends[backend_index]
    backend_request_counts[backend_url] += 1
    target_url = backend_url + str(request.rel_url)

    async with request.app["session"].request(
        method=request.method,
        url=target_url,
        headers={
            key: value
            for key, value in request.headers.items()
            if key.lower() not in ("host", "connection")
        },
        data=await request.read(),
        allow_redirects=False
    ) as response:

        body = await response.read()

        return web.Response(
            body=body,
            status=response.status,
            headers={
                key: value
                for key, value in response.headers.items()
                if key.lower() not in ("transfer-encoding", "connection")
            }
        )

async def admin_status(request):
    return web.json_response({
        "service": "Load Balancer",
        "status": "running",
        "algorithm": "round_robin",
        "total_requests": total_requests,
        "healthy_backends": sorted(healthy_backends),
        "unhealthy_backends": sorted(
            set(BACKENDS) - healthy_backends
        )
    })

async def metrics(request):
    return web.json_response({
        "total_requests": total_requests,
        "healthy_backends": sorted(healthy_backends),
        "unhealthy_backends": sorted(
            set(BACKENDS) - healthy_backends
        ),
        "backend_request_counts": backend_request_counts
    })

async def start_session(app):
    app["session"] = ClientSession()
    app["health_task"] = asyncio.create_task(monitor_backends())


async def close_session(app):
    app["health_task"].cancel()

    try:
        await app["health_task"]
    except asyncio.CancelledError:
        pass

    await app["session"].close()


app = web.Application()

app.on_startup.append(start_session)
app.on_cleanup.append(close_session)

app.router.add_get("/metrics", metrics)
app.router.add_get("/admin", admin_status)
app.router.add_route("*", "/{tail:.*}", proxy)


if __name__ == "__main__":
    print(f"Load Balancer starting on port {PORT}")
    web.run_app(app, host="0.0.0.0", port=PORT)