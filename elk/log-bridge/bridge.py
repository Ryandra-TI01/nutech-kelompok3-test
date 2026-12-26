"""Lightweight Docker Desktop WSL2 log bridge for Filebeat autodiscover.

On Docker Desktop for Windows/WSL2, /var/lib/docker/containers inside the WSL
distro is empty because actual json-file logs live inside the Docker Desktop VM.
This stdlib-only sidecar reads logs via /var/run/docker.sock for running
containers labeled `co.elastic.logs/enabled=true` and writes standard Docker
json-file format logs into a shared volume mounted at /var/lib/docker/containers
so Filebeat autodiscover works unchanged over Beats port 5044.
"""

import http.client
import json
import os
import socket
import struct
import threading
import time
import urllib.parse

DOCKER_SOCKET = "/var/run/docker.sock"
LOG_ROOT = "/var/lib/docker/containers"
POLL_INTERVAL_SECONDS = 5
LABEL_FILTER = urllib.parse.quote(
    json.dumps({"label": ["co.elastic.logs/enabled=true"]})
)


class UnixHTTPConnection(http.client.HTTPConnection):
    """HTTP/1.1 client over a Unix domain socket."""

    def __init__(self, socket_path: str, timeout: float | None = None) -> None:
        super().__init__("localhost", timeout=timeout)
        self.socket_path = socket_path

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        if self.timeout is not None:
            sock.settimeout(self.timeout)
        sock.connect(self.socket_path)
        self.sock = sock


def read_exact(response: http.client.HTTPResponse, num_bytes: int) -> bytes:
    """Read exactly num_bytes from a streaming HTTP response or return b'' on EOF."""
    chunks: list[bytes] = []
    remaining = num_bytes
    while remaining > 0:
        chunk = response.read(remaining)
        if not chunk:
            return b""
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def list_target_containers() -> list[tuple[str, str]]:
    """Return list of (container_id, container_name) matching the Filebeat label."""
    conn = UnixHTTPConnection(DOCKER_SOCKET, timeout=10)
    try:
        conn.request("GET", f"/containers/json?filters={LABEL_FILTER}")
        resp = conn.getresponse()
        if resp.status != 200:
            return []
        containers = json.loads(resp.read().decode("utf-8"))
        result: list[tuple[str, str]] = []
        for item in containers:
            cid = item["Id"]
            name = (item.get("Names") or [cid[:12]])[0].lstrip("/")
            result.append((cid, name))
        return result
    finally:
        conn.close()


def format_json_log_line(raw_line: str, stream_name: str) -> str:
    """Convert a Docker timestamped log line into Docker json-file log format."""
    parts = raw_line.split(" ", 1)
    if len(parts) == 2 and "T" in parts[0] and parts[0].endswith("Z"):
        timestamp, message = parts[0], parts[1]
    else:
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        message = raw_line
    payload = {
        "log": message + "\n",
        "stream": stream_name,
        "time": timestamp,
    }
    return json.dumps(payload, ensure_ascii=False) + "\n"


def tail_container(cid: str, name: str, active: set[str], lock: threading.Lock) -> None:
    """Stream logs for one container into standard Docker json-file path."""
    target_dir = os.path.join(LOG_ROOT, cid)
    target_file = os.path.join(target_dir, f"{cid}-json.log")
    conn: UnixHTTPConnection | None = None
    try:
        os.makedirs(target_dir, exist_ok=True)
        conn = UnixHTTPConnection(DOCKER_SOCKET, timeout=None)
        conn.request(
            "GET",
            f"/containers/{cid}/logs?follow=1&stdout=1&stderr=1&timestamps=1&tail=50",
        )
        resp = conn.getresponse()
        if resp.status != 200:
            print(f"[bridge] skip {name} ({cid[:12]}): HTTP {resp.status}", flush=True)
            return

        print(f"[bridge] attached {name} ({cid[:12]}) -> {target_file}", flush=True)
        with open(target_file, "a", encoding="utf-8") as fh:
            while True:
                header = read_exact(resp, 8)
                if not header:
                    break
                stream_byte = header[0]
                frame_size = struct.unpack(">I", header[4:8])[0]
                frame = read_exact(resp, frame_size)
                if not frame:
                    break
                stream_name = "stderr" if stream_byte == 2 else "stdout"
                text = frame.decode("utf-8", errors="replace").rstrip("\r\n")
                for line in text.splitlines():
                    fh.write(format_json_log_line(line, stream_name))
                fh.flush()
    except Exception as exc:
        print(f"[bridge] error on {name} ({cid[:12]}): {exc}", flush=True)
    finally:
        if conn is not None:
            conn.close()
        with lock:
            active.discard(cid)
        print(f"[bridge] detached {name} ({cid[:12]})", flush=True)


def main() -> None:
    os.makedirs(LOG_ROOT, exist_ok=True)
    active: set[str] = set()
    lock = threading.Lock()
    print("[bridge] starting Docker Desktop log bridge for Filebeat...", flush=True)
    while True:
        try:
            for cid, name in list_target_containers():
                with lock:
                    if cid in active:
                        continue
                    active.add(cid)
                thread = threading.Thread(
                    target=tail_container,
                    args=(cid, name, active, lock),
                    daemon=True,
                )
                thread.start()
        except Exception as exc:
            print(f"[bridge] discovery error: {exc}", flush=True)
        time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
