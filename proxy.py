"""MCP proxy channels: listen on the Tailscale address, forward to the
IDE's loopback MCP port so the IDE sees a local client."""
import http.client
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOP_HEADERS = {"host", "connection", "keep-alive", "proxy-connection",
               "transfer-encoding", "te", "trailer", "upgrade",
               "content-length", "x-bridge-token", "x-forwarded-for", "x-forwarded-host",
               "x-forwarded-proto", "forwarded"}


def _make_handler(target_port, token="", whitelist=None, on_request=None):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _forward(self):
            client_ip = self.client_address[0]
            if whitelist and client_ip not in whitelist:
                if on_request:
                    on_request(client_ip, self.command, self.path, 403)
                payload = b"forbidden: source IP not in whitelist"
                self.send_response(403)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            if token and self.headers.get("X-Bridge-Token") != token:
                payload = b"unauthorized: missing or wrong X-Bridge-Token"
                self.send_response(401)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else None
            headers = {k: v for k, v in self.headers.items()
                       if k.lower() not in HOP_HEADERS}
            headers["Host"] = f"127.0.0.1:{target_port}"
            conn = http.client.HTTPConnection("127.0.0.1", target_port, timeout=300)
            try:
                conn.request(self.command, self.path, body=body, headers=headers)
                resp = conn.getresponse()
                data = resp.read()
            except OSError as e:
                payload = f"proxy: cannot reach IDE MCP at 127.0.0.1:{target_port}: {e}".encode()
                self.send_response(502)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            finally:
                conn.close()
            self.send_response(resp.status, resp.reason)
            for key, value in resp.getheaders():
                if key.lower() not in HOP_HEADERS:
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if on_request:
                on_request(client_ip, self.command, self.path, resp.status)
            if self.command != "HEAD":
                self.wfile.write(data)

        do_GET = _forward
        do_POST = _forward
        do_DELETE = _forward
        do_HEAD = _forward

        def log_message(self, fmt, *args):
            pass

    return Handler


class _ExclusiveServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class PortInUseError(OSError):
    """Raised with the conflicting port so the UI can explain it."""


class ProxyChannels:
    """One listen socket per IDE channel; start/stop as a group."""

    def __init__(self, host, channels, token="", whitelist=None, on_request=None):
        self.host = host
        self.channels = channels
        self.token = token
        self.whitelist = whitelist or []
        self.on_request = on_request
        self.servers = []
        self.running = False

    def start(self):
        try:
            for ch in self.channels:
                try:
                    server = _ExclusiveServer((self.host, ch["proxy_port"]),
                                              _make_handler(ch["ide_port"], self.token, self.whitelist, self.on_request))
                except OSError as e:
                    raise PortInUseError(
                        f"端口 {ch['proxy_port']} 已被占用，可能已有 JetMCP Bridge "
                        f"或旧代理在运行。关掉重复的窗口后重试。") from e
                threading.Thread(target=server.serve_forever, daemon=True).start()
                self.servers.append(server)
        except BaseException:
            self.stop()
            raise
        self.running = True

    def stop(self):
        for server in self.servers:
            server.shutdown()
            server.server_close()
        self.servers = []
        self.running = False
