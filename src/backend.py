import os
from aiohttp import web


BACKEND_ID = os.getenv("BACKEND_ID", "Backend-Unknown")
PORT = int(os.getenv("PORT", "8080"))


async def home(request):
    return web.json_response({
        "backend": BACKEND_ID,
        "status": "healthy",
        "message": f"Response from {BACKEND_ID}"
    })


async def health(request):
    return web.json_response({
        "backend": BACKEND_ID,
        "status": "healthy"
    })


app = web.Application()

app.router.add_get("/", home)
app.router.add_get("/health", health)


if __name__ == "__main__":
    print(f"{BACKEND_ID} starting on port {PORT}")
    web.run_app(app, host="0.0.0.0", port=PORT)