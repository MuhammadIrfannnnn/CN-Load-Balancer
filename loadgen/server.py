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

NETWORK_PROFILES = {
    "normal": {
        "delay": 0,
        "loss": 0,
        "bandwidth": 1000
    },
    "good": {
        "delay": 20,
        "loss": 0,
        "bandwidth": 50
    },
    "moderate": {
        "delay": 100,
        "loss": 2,
        "bandwidth": 10
    },
    "poor": {
        "delay": 200,
        "loss": 5,
        "bandwidth": 2
    }
}

network_state = {
    "profile": "normal",
    "delay": 0,
    "loss": 0,
    "bandwidth": 1000,
    "active": False
}

def reset_network_conditions():
    current = subprocess.run(
        ["tc", "qdisc", "show", "dev", "eth0"],
        check=True,
        capture_output=True,
        text=True
    )

    if "qdisc netem" in current.stdout:
        subprocess.run(
            ["tc", "qdisc", "del", "dev", "eth0", "root"],
            check=True,
            capture_output=True,
            text=True
        )


def apply_network_conditions(delay, loss, bandwidth):
    command = [
        "tc", "qdisc", "replace",
        "dev", "eth0",
        "root", "netem",
        "delay", f"{delay}ms",
        "loss", f"{loss}%",
        "rate", f"{bandwidth}mbit"
    ]

    subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True
    )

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

        if self.path == "/network/status":
            with lock:
                return self.send_json(200, network_state.copy())

        if self.path == "/network/profiles":
            return self.send_json(200, NETWORK_PROFILES)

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

        if self.path == "/network/apply":
            try:
                length = int(self.headers.get("Content-Length", 0))

                if length > 2048:
                    return self.send_json(413, {
                        "error": "Request too large"
                    })

                data = json.loads(self.rfile.read(length))

                if not isinstance(data, dict):
                    raise ValueError("Invalid settings")

                profile = data.get("profile", "custom")

                if profile in NETWORK_PROFILES:
                    settings = NETWORK_PROFILES[profile].copy()
                elif profile == "custom":
                    settings = {
                        "delay": data.get("delay", 0),
                        "loss": data.get("loss", 0),
                        "bandwidth": data.get("bandwidth", 100)
                    }
                else:
                    return self.send_json(400, {
                        "error": "Unknown network profile"
                    })

                delay = settings["delay"]
                loss = settings["loss"]
                bandwidth = settings["bandwidth"]

                if (
                    isinstance(delay, bool)
                    or not isinstance(delay, int)
                    or not 0 <= delay <= 300
                ):
                    return self.send_json(400, {
                        "error": "Delay must be 0-300 ms"
                    })

                if (
                    isinstance(loss, bool)
                    or not isinstance(loss, (int, float))
                    or not 0 <= loss <= 10
                ):
                    return self.send_json(400, {
                        "error": "Packet loss must be 0-10%"
                    })

                if (
                    isinstance(bandwidth, bool)
                    or not isinstance(bandwidth, int)
                    or not 1 <= bandwidth <= 1000
                ):
                    return self.send_json(400, {
                        "error": "Bandwidth must be 1-1000 Mbps"
                    })

            except (ValueError, json.JSONDecodeError):
                return self.send_json(400, {
                    "error": "Invalid JSON or settings"
                })

            with lock:
                if process and process.poll() is None:
                    return self.send_json(409, {
                        "error": "Stop traffic generation before changing network conditions"
                    })

                try:
                    if profile == "normal":
                        reset_network_conditions()
                    else:
                        apply_network_conditions(
                            delay, loss, bandwidth
                        )
                except subprocess.CalledProcessError as error:
                    return self.send_json(500, {
                        "error": error.stderr.strip()
                    })

                network_state.update({
                    "profile": profile,
                    "delay": delay,
                    "loss": loss,
                    "bandwidth": bandwidth,
                    "active": profile != "normal"
                })

            return self.send_json(200, {
                "message": "Network conditions applied",
                **network_state
            })

        if self.path == "/network/reset":
            with lock:
                if process and process.poll() is None:
                    return self.send_json(409, {
                        "error": "Stop traffic generation before resetting network conditions"
                    })

                try:
                    reset_network_conditions()
                except subprocess.CalledProcessError as error:
                    return self.send_json(500, {
                        "error": error.stderr.strip()
                    })

                network_state.update({
                    "profile": "normal",
                    "delay": 0,
                    "loss": 0,
                    "bandwidth": 1000,
                    "active": False
                })

            return self.send_json(200, {
                "message": "Network conditions reset",
                **network_state
            })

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


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Load Generator API listening on port {PORT}", flush=True)
    server.serve_forever()
