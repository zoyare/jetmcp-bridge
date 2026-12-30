# JetMCP Bridge

One click to securely expose your JetBrains IDE's MCP server to a remote
AI client — control PyCharm / IntelliJ IDEA from your phone or another
machine.

JetBrains IDEs (2025.2+) ship a built-in MCP server, but it only accepts
local requests (remote calls get HTTP 403), every IDE uses a different
port, and there is no built-in way to reach it from another device.
JetMCP Bridge automates the whole chain:

1. **Auto-detect** installed JetBrains IDEs with MCP enabled
   (reads `mcpServer.xml`, no manual port entry)
2. **Proxy** each IDE channel on your Tailscale address, forwarding to
   loopback so the IDE sees a local client
3. **Token auth** — every request must carry `X-Bridge-Token`
4. **Connect card** — generates a `connect-card.md` with ready-to-paste
   MCP config; hand it to any MCP-capable AI and it can connect

## Quick start

1. Install [Tailscale](https://tailscale.com/download) on this computer
   and on the device running your AI client; log in with the same account.
2. In your IDE: Settings | AI | MCP Server → enable.
3. Run JetMCP Bridge. It detects IDEs, starts the proxy, and writes
   `connect-card.md` automatically.
4. Give the connect card (or the copied config) to your AI client.

## Security

- Binds only to your Tailscale (100.x) address — never the public internet
- Per-install random token required on every request
- Single-instance: double-clicking again does nothing harmful
- If Brave Mode is on in the IDE, terminal commands run without
  confirmation — the UI flags this; enable it only if you accept the risk

## Development

```sh
python -m pytest test_bridge.py -q   # tests
python bridge.py                     # CLI detection + config
python gui.py                        # desktop window
```

Windows / macOS / Linux config directories are all supported.
MIT licensed.

Full guide: [USAGE.md](USAGE.md) · [中文教程](USAGE.zh-CN.md)
