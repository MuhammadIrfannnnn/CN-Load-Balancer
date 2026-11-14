from itertools import count
from aiohttp import web, ClientSession


BACKENDS = [
    "http://10.10.2.11:8080",
    "http://10.10.2.12:8080",
    "http://10.10.2.13:8080"
]

PORT = 8080
counter = count()


async def proxy(request):
    backend_index = next(counter) % len(BACKENDS)
    backend_url = BACKENDS[backend_index]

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


async def start_session(app):
    app["session"] = ClientSession()


async def close_session(app):
    await app["session"].close()


app = web.Application()

app.on_startup.append(start_session)
app.on_cleanup.append(close_session)

app.router.add_route("*", "/{tail:.*}", proxy)


if __name__ == "__main__":
    print(f"Load Balancer starting on port {PORT}")
    web.run_app(app, host="0.0.0.0", port=PORT)