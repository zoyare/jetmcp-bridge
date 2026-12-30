# JetMCP Bridge 使用教程

让远程 AI 客户端（Claude Code、Cursor、Codex 等）直接操控你电脑上的
PyCharm / IntelliJ IDEA：读代码、改代码、跑命令、跑测试。

## 原理一句话

JetBrains IDE 自带 MCP 服务器但只接受本机请求。JetMCP Bridge 在你的
Tailscale 私有网络地址上开一个带令牌验证的代理，转发到 IDE，
远程 AI 连代理即可，IDE 以为是本机客户端。

## 准备工作（一次性）

### 1. 两台设备装 Tailscale

- 电脑和 AI 客户端所在设备都安装 [Tailscale](https://tailscale.com/download)
- 登录**同一个账号**，确认两台设备在管理后台互相可见
- 电脑的 Tailscale IP 形如 `100.x.x.x`（Bridge 会自动检测，不用手填）

### 2. IDE 开启 MCP 服务器

JetBrains IDE 2025.2 及以上：

1. 打开 设置（Settings）| AI | MCP 服务器（MCP Server）
2. 勾选「启用 MCP 服务器」
3. Brave 模式（免确认执行命令）按需开启——开启后 AI 跑命令不再弹窗，
   方便但风险更高，只在你信任的客户端上开启
4. 点「应用」，保持 IDE 和项目打开

### 3. 防火墙放行（Windows）

首次启动 Bridge 时如果 Windows 防火墙弹窗，允许 Python 通过专用网络。
也可以手动添加入站规则：允许代理端口（默认 IDE 端口+1，如 64463），
来源限制为你的 Tailscale 设备 IP 更安全。

## 启动 Bridge

双击 JetMCP Bridge（或运行 `python gui.py`），它会自动：

1. 检测所有启用了 MCP 的 JetBrains IDE 及端口
2. 在 Tailscale 地址上启动代理（每个 IDE 一个通道）
3. 生成/复用访问令牌，写入 `connect-card.md` 连接卡

状态栏显示「运行中（代理端口 …）；连接卡已生成」即成功。
重复双击不会开第二个窗口（单实例保护）。

## 让 AI 连接

### 方式一：粘贴 MCP 配置（推荐）

打开 `connect-card.md`（或点 Bridge 里的「复制客户端配置」），把 JSON
粘贴到 AI 客户端的 MCP 设置中，例如 Claude Code 的 `.mcp.json`、
Cursor 的 MCP 配置。重启客户端后即可调用 IDE 工具。

### 方式二：把连接卡发给 AI

把 `connect-card.md` 全文发给支持 MCP 的 AI，它能从中读到地址、端口、
令牌和协议说明，自行连接。

### 指定项目

在配置 headers 里加 `IJ_MCP_SERVER_PROJECT_PATH: <项目绝对路径>`，
AI 的文件操作就锚定到该项目。

## 常见问题

| 现象 | 原因与解决 |
|---|---|
| 代理启动失败：端口被占用 | 已有 Bridge 或旧代理在运行，关掉重复窗口后重试 |
| 未检测到 IDE | IDE 没开 MCP，或版本低于 2025.2；按上面第 2 步检查 |
| 未检测到 Tailscale IP | Tailscale 没登录/没连接，先打开 Tailscale 确认在线 |
| AI 连上但 401 | 令牌不对，重新复制连接卡里的配置（令牌在 `.bridge-token`） |
| AI 连不上（超时） | 两台设备不在同一 tailnet、电脑休眠、或防火墙拦截 |
| 电脑锁屏还能用吗 | 能；休眠/关机不行，长时间离开请设置不休眠 |

## 安全须知

- 代理只绑定 Tailscale 私有地址，公网访问不到
- 每个请求必须带令牌；连接卡含令牌，不要公开分享
- 不要把代理端口通过公网隧道（ngrok 等）暴露出去
- Brave 模式开启时 AI 可免确认执行任意命令，只给可信客户端用

## 给其他 AI 使用（不限于 Muse）

MCP 是开放协议，任何支持 MCP 的 AI 客户端都能通过 Bridge 操控 IDE，
例如 Claude Code、Cursor、Codex、Windsurf。完整流程四步，
没有一步需要手填数据：

1. **装 Tailscale**：电脑和 AI 客户端所在设备都安装并登录同一账号
2. **IDE 开 MCP**：设置 | AI | MCP 服务器 → 启用（JetBrains 2025.2+）
3. **双击 Bridge**：自动获取 Tailscale IP、自动检测 IDE 与端口、
   自动生成令牌和连接卡 `connect-card.md`
4. **粘贴配置**：把连接卡里的 JSON 粘贴到 AI 客户端的 MCP 设置，
   重启客户端即可调用 IDE 工具（读代码、改代码、跑命令、跑测试）

注意：纯云端网页 AI（如网页版聊天）不在你的 Tailscale 私有网络内，
无法连接——这是安全边界，不是缺陷。
