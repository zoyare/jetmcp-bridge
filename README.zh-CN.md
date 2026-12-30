# JetMCP Bridge

一键把 JetBrains IDE 的 MCP 服务器安全暴露给远程 AI 客户端——在手机或另一台电脑上操控 PyCharm / IntelliJ IDEA。

JetBrains IDE（2025.2+）自带 MCP 服务器，但只接受本机请求（远程调用返回 403）、每个 IDE 端口不同、也没有跨设备连接的官方方案。JetMCP Bridge 把整条链路自动化：

1. **自动检测**启用了 MCP 的 JetBrains IDE（读 mcpServer.xml，不用手填端口）
2. **代理转发**：在 Tailscale 地址上监听，转发到本机回环，IDE 看到的是本地客户端
3. **令牌验证**：每个请求必须带 X-Bridge-Token
4. **连接卡**：自动生成 connect-card.md，含可直接粘贴的 MCP 配置，发给任何支持 MCP 的 AI 即可连接

## 快速开始

1. 本机和 AI 客户端所在设备都装 Tailscale，登录同一账号
2. IDE 里：设置 | AI | MCP 服务器 → 启用
3. 启动 JetMCP Bridge，自动检测、启动代理、生成连接卡
4. 把连接卡发给你的 AI 客户端

## 安全

- 只绑定 Tailscale 私有地址，绝不暴露公网
- 每次安装生成随机令牌，请求必须携带
- 单实例保护，重复双击无副作用
- Brave 模式开启时终端命令免确认，界面会醒目标记

MIT 许可证。

完整教程：[USAGE.zh-CN.md](USAGE.zh-CN.md) · [English guide](USAGE.md)
