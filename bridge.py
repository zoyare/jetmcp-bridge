"""JetMCP Bridge MVP: auto-detect JetBrains MCP servers and generate
remote-client configs. No manual port/project entry needed.
"""
import json
import os
import platform
import secrets
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

# Default MCP ports when mcpServer.xml has no explicit mcpServerPort.
DEFAULT_PORTS = {
    "PyCharm": 64462, "IntelliJIdea": 64405, "WebStorm": 64542,
    "GoLand": 64422, "PhpStorm": 64442, "CLion": 64362,
    "DataGrip": 64402, "Rider": 64482, "RubyMine": 64502, "RustRover": 64522,
}
PROXY_PORT_OFFSET = 1  # proxy listens on ide_port + offset... see channel map


def jetbrains_config_base(system: str | None = None, home: Path | None = None) -> Path:
    """JetBrains config root per OS (Windows/macOS/Linux)."""
    system = system or platform.system()
    home = home or Path.home()
    if system == "Windows":
        return Path(os.environ.get("APPDATA", home / "AppData" / "Roaming")) / "JetBrains"
    if system == "Darwin":
        return home / "Library" / "Application Support" / "JetBrains"
    return Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "JetBrains"


def detect_ides(appdata: Path | None = None) -> list[dict]:
    """Scan JetBrains config dirs for enabled MCP servers."""
    base = appdata or jetbrains_config_base()
    found = []
    if not base.is_dir():
        return found
    for product_dir in sorted(base.iterdir()):
        xml_path = product_dir / "options" / "mcpServer.xml"
        if not xml_path.is_file():
            continue
        match = re.match(r"([A-Za-z]+)([\d.]+)$", product_dir.name)
        product = match.group(1) if match else product_dir.name
        settings = {}
        try:
            root = ET.parse(xml_path).getroot()
            for option in root.iter("option"):
                settings[option.get("name")] = option.get("value")
        except ET.ParseError:
            continue
        if settings.get("enableMcpServer") != "true":
            continue
        port = int(settings.get("mcpServerPort") or DEFAULT_PORTS.get(product, 0))
        if not port:
            continue
        found.append({
            "product": product,
            "version": match.group(2) if match else "",
            "ide_port": port,
            "brave_mode": settings.get("enableBraveMode") == "true",
        })
    return found


TAILSCALE_CANDIDATES = [
    "tailscale",
    r"C:\Program Files\Tailscale\tailscale.exe",
    "/usr/bin/tailscale", "/usr/local/bin/tailscale",
    "/Applications/Tailscale.app/Contents/MacOS/Tailscale",
]


def tailscale_ip(runner=subprocess.run) -> str:
    for exe in TAILSCALE_CANDIDATES:
        try:
            out = runner([exe, "ip", "-4"], capture_output=True,
                         text=True, timeout=10)
            ip = out.stdout.strip().splitlines()[0].strip()
            if re.match(r"^100\.\d+\.\d+\.\d+$", ip):
                return ip
        except (OSError, subprocess.SubprocessError, IndexError):
            continue
    return ""


def channel_map(ides: list[dict]) -> list[dict]:
    """Assign each IDE a proxy listen port (ide_port + 1, de-duplicated)."""
    used, channels = set(), []
    for ide in ides:
        listen = ide["ide_port"] + PROXY_PORT_OFFSET
        while listen in used or listen in {i["ide_port"] for i in ides}:
            listen += 1
        used.add(listen)
        channels.append({**ide, "proxy_port": listen})
    return channels


TOKEN_HEADER = "X-Bridge-Token"


def app_dir() -> Path:
    """Persistent data dir (token/card/configs).

    Must NOT be the script dir: PyInstaller onefile runs from a temp
    folder, so a token stored there changes on every launch.
    """
    path = Path.home() / ".jetmcp-bridge"
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_or_create_token(path: Path | None = None) -> str:
    """Persistent per-install token; created once, reused afterwards."""
    path = path or app_dir() / ".bridge-token"
    if path.is_file():
        token = path.read_text(encoding="utf-8").strip()
        if token:
            return token
    token = secrets.token_urlsafe(24)
    path.write_text(token + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return token


def client_config(channel: dict, host: str, project_path: str = "",
                  token: str = "") -> dict:
    config = {"type": "streamable-http",
              "url": f"http://{host}:{channel['proxy_port']}/stream"}
    headers = {}
    if project_path:
        headers["IJ_MCP_SERVER_PROJECT_PATH"] = project_path
    if token:
        headers[TOKEN_HEADER] = token
    if headers:
        config["headers"] = headers
    return config


def main():
    ides = detect_ides()
    host = tailscale_ip() or "<your-tailscale-ip>"
    print(f"Tailscale IP: {host}")
    if not ides:
        print("No JetBrains IDE with MCP Server enabled was found.")
        print("Enable it in Settings | AI | MCP Server, then run again.")
        return
    for channel in channel_map(ides):
        print(f"\n{channel['product']} {channel['version']}: "
              f"IDE port {channel['ide_port']} -> proxy port {channel['proxy_port']}"
              + ("  [Brave Mode ON]" if channel["brave_mode"] else ""))
        print(json.dumps(client_config(channel, host), indent=2))


if __name__ == "__main__":
    main()


def write_connect_card(channels, host, path=None, token=""):
    """Write a connect-card.md other AIs can read to join automatically."""
    path = Path(path) if path else app_dir() / "connect-card.md"
    servers = {}
    for ch in channels:
        servers[ch["product"].lower()] = client_config(ch, host, ch.get("project_path", ""), token)
    lines = [
        "# JetMCP Bridge 连接卡（自动生成）",
        "",
        "把这份文件发给任何支持 MCP 的 AI 客户端，它就能连上这台电脑的 JetBrains IDE。",
        "前提：客户端设备与本机在同一个 Tailscale 网络；电脑不休眠、IDE 打开、代理运行中。",
        "",
        "## MCP 配置",
        "",
        "```json",
        json.dumps({"mcpServers": servers}, indent=2, ensure_ascii=False),
        "```",
        "",
        "## 端口对照",
        "",
        "| IDE | IDE 本机端口 | 代理端口（远程连这个） |",
        "|---|---|---|",
    ]
    for ch in channels:
        lines.append(f"| {ch['product']} {ch['version']} | {ch['ide_port']} | {ch['proxy_port']} |")
    lines += [
        "",
        "协议：Streamable HTTP，POST /stream；先 initialize 保存 mcp-session-id，",
        "再 notifications/initialized，然后 tools/list、tools/call。",
        "请求头带 IJ_MCP_SERVER_PROJECT_PATH 指定项目。",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def vscode_config(channel: dict, host: str, project_path: str = "",
                  token: str = "") -> dict:
    """VS Code .vscode/mcp.json format (servers + type http)."""
    entry = {"type": "http", "url": f"http://{host}:{channel['proxy_port']}/stream"}
    headers = {}
    if project_path:
        headers["IJ_MCP_SERVER_PROJECT_PATH"] = project_path
    if token:
        headers[TOKEN_HEADER] = token
    if headers:
        entry["headers"] = headers
    return {"servers": {channel.get("product", "ide").lower(): entry}}


def reset_token(path: Path | None = None) -> str:
    path = path or app_dir() / ".bridge-token"
    token = secrets.token_urlsafe(24)
    path.write_text(token + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return token


def manual_channels_path() -> Path:
    return app_dir() / "manual-channels.json"


def load_manual_channels(path: Path | None = None) -> list[dict]:
    path = path or manual_channels_path()
    if not path.is_file():
        return []
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    channels = []
    for item in items if isinstance(items, list) else []:
        try:
            channels.append({"product": str(item["name"]), "version": "手动",
                             "ide_port": int(item["port"]),
                             "brave_mode": False, "manual": True})
        except (KeyError, TypeError, ValueError):
            continue
    return channels


def add_manual_channel(name: str, port: int, path: Path | None = None) -> list[dict]:
    path = path or manual_channels_path()
    items = []
    if path.is_file():
        try:
            items = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            items = []
    items = [i for i in items if i.get("name") != name]
    items.append({"name": name, "port": int(port)})
    path.write_text(json.dumps(items, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    return load_manual_channels(path)


def load_whitelist(path: Path | None = None) -> list[str]:
    path = path or app_dir() / "whitelist.txt"
    if not path.is_file():
        return []
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")]


def save_whitelist(ips: list[str], path: Path | None = None) -> None:
    path = path or app_dir() / "whitelist.txt"
    path.write_text("\n".join(ips) + ("\n" if ips else ""), encoding="utf-8")
