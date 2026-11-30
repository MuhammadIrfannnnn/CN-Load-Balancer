from pathlib import Path
from itertools import count
import asyncio
from aiohttp import web, ClientSession, ClientError
import json
try:
    from .health_checker import (
        BACKENDS,
        monitor_backends,
        healthy_backends,
        record_passive_failure,
        record_passive_success,
        get_backend_uptime
    )
except ImportError:
    from health_checker import (
        BACKENDS,
        monitor_backends,
        healthy_backends,
        record_passive_failure,
        record_passive_success,
        get_backend_uptime
    )

PORT = 8080
ADMIN_PORT = 9000

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

WEIGHTS_FILE = Path(__file__).resolve().parent.parent / "configs" / "load-balancer" / "backend_weights.json"

counter = count()

total_requests = 0

backend_request_counts = {
    backend: 0 for backend in BACKENDS
}

current_algorithm = "round_robin"

backend_weights = {
    backend: 1 for backend in BACKENDS
}

def load_backend_weights():
    try:
        if WEIGHTS_FILE.exists():
            with WEIGHTS_FILE.open("r", encoding="utf-8") as file:
                saved_weights = json.load(file)

            if not isinstance(saved_weights, dict):
                return

            for backend, weight in saved_weights.items():
                if (
                    backend in BACKENDS
                    and isinstance(weight, int)
                    and not isinstance(weight, bool)
                    and weight >= 1
                ):
                    backend_weights[backend] = weight

            print("Loaded saved backend weights:", backend_weights)

    except (OSError, json.JSONDecodeError) as error:
        print("Could not load backend weights:", error)


def save_backend_weights():
    WEIGHTS_FILE.parent.mkdir(parents=True, exist_ok=True)

    temp_file = WEIGHTS_FILE.with_suffix(".tmp")

    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(backend_weights, file, indent=4)

    temp_file.replace(WEIGHTS_FILE)


load_backend_weights()

adaptive_weights = {
    backend: 1 for backend in BACKENDS
}

active_connections = {
    backend: 0 for backend in BACKENDS
}

backend_response_times = {
    backend: 0.0 for backend in BACKENDS
}

backend_response_samples = {
    backend: 0 for backend in BACKENDS
}

SESSION_COOKIE = "LB_BACKEND"

ADAPTIVE_ENABLED = False
ADAPTIVE_UPDATE_INTERVAL = 5
MIN_ADAPTIVE_WEIGHT = 1
MAX_ADAPTIVE_WEIGHT = 10


def update_adaptive_weights(available_backends):
    measured_times = [
        backend_response_times[backend]
        for backend in available_backends
        if backend_response_samples[backend] > 0
    ]

    if not measured_times:
        return

    fastest_time = min(measured_times)

    for backend in BACKENDS:
        if backend not in available_backends:
            adaptive_weights[backend] = 0
            continue

        if backend_response_samples[backend] == 0:
            adaptive_weights[backend] = MIN_ADAPTIVE_WEIGHT
            continue

        average_time = backend_response_times[backend]

        calculated_weight = round(
            MAX_ADAPTIVE_WEIGHT * fastest_time / average_time
        )

        adaptive_weights[backend] = max(
            MIN_ADAPTIVE_WEIGHT,
            min(MAX_ADAPTIVE_WEIGHT, calculated_weight)
        )

async def adaptive_weight_monitor():
    while True:
        if ADAPTIVE_ENABLED:
            available_backends = sorted(healthy_backends)
            update_adaptive_weights(available_backends)

        await asyncio.sleep(ADAPTIVE_UPDATE_INTERVAL)


def select_backend(available_backends):
    if current_algorithm == "round_robin":
        index = next(counter) % len(available_backends)
        return available_backends[index]

    elif current_algorithm == "weighted_round_robin":
        weighted_backends = []

        for backend in available_backends:
            if ADAPTIVE_ENABLED:
                weight = adaptive_weights.get(backend, 1)
            else:
                weight = backend_weights.get(backend, 1)

            weighted_backends.extend([backend] * max(0, weight))

        if not weighted_backends:
            raise ValueError("No backends have a positive weight")

        index = next(counter) % len(weighted_backends)
        return weighted_backends[index]

    elif current_algorithm == "least_connections":
        min_connections = min(
            active_connections[backend]
            for backend in available_backends
        )

        least_loaded = [
            backend
            for backend in available_backends
            if active_connections[backend] == min_connections
        ]

        index = next(counter) % len(least_loaded)
        return least_loaded[index]

async def proxy(request):
    global total_requests
    total_requests += 1
    available_backends = sorted(healthy_backends)

    if not available_backends:
        return web.json_response(
            {"error": "No healthy backends available"},
            status=503
        )
    session_backend = request.cookies.get(SESSION_COOKIE)
    if session_backend in available_backends:
        backend_url = session_backend
    else:
        backend_url = select_backend(available_backends)
    backend_request_counts[backend_url] += 1
    active_connections[backend_url] += 1
    target_url = backend_url + str(request.rel_url)

    request_start_time = asyncio.get_running_loop().time()

    try:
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

            elapsed = asyncio.get_running_loop().time() - request_start_time

            samples = backend_response_samples[backend_url]

            backend_response_times[backend_url] = (
                (backend_response_times[backend_url] * samples + elapsed)
                / (samples + 1)
            )

            backend_response_samples[backend_url] = samples + 1

            record_passive_success(backend_url)

            proxy_response = web.Response(
                body=body,
                status=response.status,
                headers={
                    key: value
                    for key, value in response.headers.items()
                    if key.lower() not in ("transfer-encoding", "connection")
                }
            )

            proxy_response.set_cookie(
                SESSION_COOKIE,
                backend_url,
                httponly=True,
                samesite="Lax"
            )

            return proxy_response

    except (ClientError, asyncio.TimeoutError):
        record_passive_failure(backend_url)

        return web.json_response(
            {"error": "Backend unavailable"},
            status=502
        )

    finally:
        active_connections[backend_url] -= 1


async def admin_set_algorithm(request):
    global current_algorithm

    data = await request.json()
    algorithm = data.get("algorithm")

    allowed_algorithms = {
        "round_robin",
        "weighted_round_robin",
        "least_connections"
    }

    if algorithm not in allowed_algorithms:
        return web.json_response(
            {"error": "Invalid algorithm"},
            status=400
        )

    current_algorithm = algorithm

    return web.json_response({
        "message": "Algorithm updated successfully",
        "algorithm": current_algorithm
    })

async def admin_set_adaptive(request):
    global ADAPTIVE_ENABLED

    data = await request.json()
    enabled = data.get("enabled")

    if not isinstance(enabled, bool):
        return web.json_response(
            {"error": "enabled must be true or false"},
            status=400
        )

    ADAPTIVE_ENABLED = enabled

    return web.json_response({
        "message": "Adaptive balancing updated",
        "adaptive_enabled": ADAPTIVE_ENABLED
    })

async def admin_get_weights(request):
    return web.json_response({
        "weights": backend_weights
    })

async def admin_set_weights(request):
    data = await request.json()
    weights = data.get("weights", {})

    for backend, weight in weights.items():
        if backend not in BACKENDS:
            return web.json_response(
                {"error": f"Unknown backend: {backend}"},
                status=400
            )

        if not isinstance(weight, int) or isinstance(weight, bool) or weight < 1:
            return web.json_response(
                {"error": "Weights must be positive integers"},
                status=400
            )

    backend_weights.update(weights)
    try:
        save_backend_weights()
    except OSError as error:
        return web.json_response(
            {"error": f"Could not save weights: {error}"},
            status=500
        )

    return web.json_response({
        "message": "Backend weights updated successfully",
        "weights": backend_weights
    })

async def admin_status(request):
    return web.json_response({
        "service": "Load Balancer",
        "status": "running",
        "algorithm": current_algorithm,
        "adaptive_enabled": ADAPTIVE_ENABLED,
        "adaptive_weights": adaptive_weights,
        "total_requests": total_requests,
        "healthy_backends": sorted(healthy_backends),
        "unhealthy_backends": sorted(
            set(BACKENDS) - healthy_backends
        )
    })

async def metrics(request):
    return web.json_response({
        "total_requests": total_requests,
        "adaptive_enabled": ADAPTIVE_ENABLED,
        "adaptive_weights": adaptive_weights,
        "healthy_backends": sorted(healthy_backends),
        "unhealthy_backends": sorted(
            set(BACKENDS) - healthy_backends
        ),
        "backend_request_counts": backend_request_counts,
        "active_connections": active_connections,
        "backend_response_times": backend_response_times,
        "backend_response_samples": backend_response_samples,
        "backend_uptime": get_backend_uptime()
    })

async def loadgen_request(request, method, endpoint, payload=None):
    url = f"http://10.10.1.10:9100{endpoint}"

    try:
        async with request.app["session"].request(
            method, url, json=payload
        ) as response:
            data = await response.json()
            return web.json_response(data, status=response.status)

    except (ClientError, asyncio.TimeoutError):
        return web.json_response(
            {"error": "Load Generator is unavailable"},
            status=502
        )


async def admin_traffic_start(request):
    try:
        data = await request.json()
    except (ValueError, json.JSONDecodeError):
        return web.json_response({"error": "Invalid JSON"}, status=400)

    return await loadgen_request(request, "POST", "/start", data)


async def admin_traffic_stop(request):
    return await loadgen_request(request, "POST", "/stop")


async def admin_traffic_status(request):
    return await loadgen_request(request, "GET", "/status")


async def admin_network_status(request):
    return await loadgen_request(request, "GET", "/network/status")


async def admin_network_profiles(request):
    return await loadgen_request(request, "GET", "/network/profiles")


async def admin_network_apply(request):
    try:
        data = await request.json()
    except (ValueError, json.JSONDecodeError):
        return web.json_response({"error": "Invalid JSON"}, status=400)

    return await loadgen_request(request, "POST", "/network/apply", data)


async def admin_network_reset(request):
    return await loadgen_request(request, "POST", "/network/reset")


admin_app = web.Application()

async def dashboard(request):
    return web.FileResponse(FRONTEND_DIR / "index.html")

admin_app.router.add_get("/metrics", metrics)
admin_app.router.add_get("/admin", admin_status)
admin_app.router.add_post("/admin/algorithm", admin_set_algorithm)
admin_app.router.add_post("/admin/adaptive", admin_set_adaptive)
admin_app.router.add_post("/admin/weights", admin_set_weights)
admin_app.router.add_get("/admin/weights", admin_get_weights)
admin_app.router.add_post("/admin/traffic/start", admin_traffic_start)
admin_app.router.add_post("/admin/traffic/stop", admin_traffic_stop)
admin_app.router.add_get("/admin/traffic/status", admin_traffic_status)
admin_app.router.add_get("/admin/network/status", admin_network_status)
admin_app.router.add_get("/admin/network/profiles", admin_network_profiles)
admin_app.router.add_post("/admin/network/apply", admin_network_apply)
admin_app.router.add_post("/admin/network/reset", admin_network_reset)
admin_app.router.add_get("/", dashboard)
admin_app.router.add_static(
    "/static/",
    path=FRONTEND_DIR,
    show_index=False
)


async def start_session(app):
    app["session"] = ClientSession()
    admin_app["session"] = app["session"]

    app["health_task"] = asyncio.create_task(monitor_backends())

    app["adaptive_task"] = asyncio.create_task(
        adaptive_weight_monitor()
    )

    admin_runner = web.AppRunner(admin_app)
    await admin_runner.setup()

    admin_site = web.TCPSite(
        admin_runner,
        "0.0.0.0",
        ADMIN_PORT
    )
    await admin_site.start()

    app["admin_runner"] = admin_runner


async def close_session(app):
    await app["admin_runner"].cleanup()

    app["health_task"].cancel()
    app["adaptive_task"].cancel()

    for task in (app["health_task"], app["adaptive_task"]):
        try:
            await task
        except asyncio.CancelledError:
            pass

    await app["session"].close()


app = web.Application()

app.on_startup.append(start_session)
app.on_cleanup.append(close_session)

app.router.add_route("*", "/{tail:.*}", proxy)


if __name__ == "__main__":
    print(f"Load Balancer starting on port {PORT}")
    web.run_app(app, host="0.0.0.0", port=PORT)