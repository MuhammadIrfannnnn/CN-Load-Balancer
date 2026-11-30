import json
import subprocess
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "0.0.0.0"
PORT = 9100
TARGET = "http://10.10.1.2:8080/"

MAX_THREADS = 8
MAX_CONNECTIONS = 50
MAX_DURATION = 120

process = None
result = None
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):

    def send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global process, result

        if self.path != "/status":
            return self.send_json(404, {"error": "Not found"})

        with lock:
            if process and process.poll() is not None:
                result = process.stdout.read()
                process = None

            running = process is not None

        self.send_json(200, {
            "running": running,
            "result": result
        })

    def do_POST(self):
        global process, result

        if self.path == "/stop":
            global result

            with lock:
                if process and process.poll() is None:
                    process.send_signal(signal.SIGINT)

                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.terminate()
                        process.wait(timeout=2)

                    result = process.stdout.read()
                    process = None

                    return self.send_json(200, {
                        "message": "Traffic generation stopped",
                        "result": result
                    })

            return self.send_json(400, {
                "error": "No traffic test is running"
            })

        if self.path != "/start":
            return self.send_json(404, {"error": "Not found"})

        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > 2048:
                return self.send_json(413, {"error": "Request too large"})

            data = json.loads(self.rfile.read(length))

            threads = data.get("threads", 2)
            connections = data.get("connections", 10)
            duration = data.get("duration", 30)

            for value in (threads, connections, duration):
                if isinstance(value, bool) or not isinstance(value, int):
                    return self.send_json(400, {
                        "error": "Settings must be integers"
                    })

            if not 1 <= threads <= MAX_THREADS:
                return self.send_json(400, {"error": "Threads must be 1-8"})

            if not 1 <= connections <= MAX_CONNECTIONS:
                return self.send_json(400, {
                    "error": "Connections must be 1-50"
                })

            if not 1 <= duration <= MAX_DURATION:
                return self.send_json(400, {
                    "error": "Duration must be 1-120 seconds"
                })

        except (ValueError, json.JSONDecodeError):
            return self.send_json(400, {"error": "Invalid JSON"})

        with lock:
            if process and process.poll() is None:
                return self.send_json(409, {
                    "error": "A traffic test is already running"
                })

            try:
                process = subprocess.Popen(
                    [
                        "wrk",
                        f"-t{threads}",
                        f"-c{connections}",
                        f"-d{duration}s",
                        "--latency",
                        TARGET
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True
                )
                result = None

            except OSError as error:
                return self.send_json(500, {"error": str(error)})

        self.send_json(202, {
            "message": "Traffic generation started",
            "threads": threads,
            "connections": connections,
            "duration": duration
        })


server = ThreadingHTTPServer((HOST, PORT), Handler)
print(f"Load Generator API listening on port {PORT}", flush=True)
server.serve_forever()
