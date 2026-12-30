# JetMCP Bridge Usage Guide

Let a remote AI client (Claude Code, Cursor, Codex, ...) drive PyCharm /
IntelliJ IDEA on your computer: read code, edit code, run commands and tests.

## How it works

JetBrains IDEs ship an MCP server that only accepts local requests.
JetMCP Bridge runs a token-protected proxy on your Tailscale address and
forwards to the IDE, which sees a local client.

## One-time setup

1. **Tailscale on both devices** — install from
   [tailscale.com/download](https://tailscale.com/download), log in with
   the same account on the computer and the AI client's device.
2. **Enable the IDE MCP server** — JetBrains IDE 2025.2+:
   Settings | AI | MCP Server → enable. Brave Mode (run commands without
   confirmation) is optional; only enable it for clients you trust.
   Keep the IDE and project open.
3. **Firewall (Windows)** — allow Python on private networks when prompted,
   or add an inbound rule for the proxy ports restricted to your
   Tailscale peer IP.

## Start the bridge

Double-click JetMCP Bridge (or run `python gui.py`). It automatically
detects IDEs, starts one proxy channel per IDE on your Tailscale address,
creates/reuses an access token, and writes `connect-card.md`.
Repeat launches are ignored (single instance).

## Connect your AI

- **Paste the config (recommended):** copy the JSON from
  `connect-card.md` into your client's MCP settings and restart it.
- **Send the connect card:** give the whole file to an MCP-capable AI;
  it contains the address, ports, token, and protocol notes.
- **Pin a project:** add header
  `IJ_MCP_SERVER_PROJECT_PATH: <absolute project path>`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Port already in use | Another Bridge/proxy is running; close duplicates |
| No IDE detected | MCP not enabled, or IDE older than 2025.2 |
| No Tailscale IP | Tailscale not logged in / not connected |
| HTTP 401 | Wrong token; re-copy config from the connect card |
| Timeout | Different tailnets, PC asleep, or firewall blocking |
| Locked screen | Works; sleep/shutdown does not |

## Security

- Binds only to the Tailscale private address, never the public internet
- Token required on every request; the connect card contains the token —
  do not share it publicly
- Never expose the proxy through a public tunnel
- Brave Mode lets the AI run commands unconfirmed; trusted clients only

## Use with any AI (not just Muse)

MCP is an open protocol. Any MCP-capable AI client — Claude Code, Cursor,
Codex, Windsurf, ... — can drive your IDE through the bridge.
Four steps, nothing to fill in by hand:

1. **Install Tailscale** on the computer and the AI client's device,
   log in with the same account
2. **Enable IDE MCP**: Settings | AI | MCP Server (JetBrains 2025.2+)
3. **Launch the bridge**: it auto-detects your Tailscale IP, IDEs and
   ports, and generates a token plus `connect-card.md`
4. **Paste the config**: put the JSON from the connect card into the AI
   client's MCP settings and restart it

Note: pure cloud web AIs are outside your Tailscale private network and
cannot connect — that is the security boundary, not a bug.
