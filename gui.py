"""JetMCP Bridge desktop window (Tkinter, stdlib only).

Shows detected JetBrains IDEs, starts/stops the MCP proxy channels,
and copies a ready-to-paste client config for the selected IDE.
"""
import json
import os
import socket
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from bridge import (channel_map, client_config, detect_ides,
                    load_or_create_token, tailscale_ip, write_connect_card)
from proxy import ProxyChannels


def acquire_instance_lock(port=64499):
    """Single GUI instance: second launch exits quietly (returns None)."""
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", port))
        sock.listen(1)
        return sock
    except OSError:
        return None


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("JetMCP Bridge")
        self.geometry("560x420")
        self.minsize(480, 360)
        self.proxy = None
        self.channels = []

        ttk.Label(self, text="JetMCP Bridge", font=("Segoe UI", 16, "bold")).pack(
            anchor="w", padx=16, pady=(14, 2))
        ttk.Label(self, text="一键把 JetBrains IDE 的 MCP 安全暴露给远程 AI 客户端",
                  foreground="#666").pack(anchor="w", padx=16)

        self.host_label = ttk.Label(self, text="Tailscale IP: 检测中…")
        self.host_label.pack(anchor="w", padx=16, pady=(12, 4))

        columns = ("ide", "ide_port", "proxy_port", "brave")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=6)
        for col, title, width in [("ide", "IDE", 180), ("ide_port", "IDE 端口", 90),
                                  ("proxy_port", "代理端口", 90), ("brave", "Brave 模式", 90)]:
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=16, pady=6)

        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=16, pady=6)
        ttk.Button(bar, text="重新检测", command=self.refresh).pack(side="left")
        self.toggle_btn = ttk.Button(bar, text="启动代理", command=self.toggle_proxy)
        self.toggle_btn.pack(side="left", padx=8)
        ttk.Button(bar, text="复制客户端配置", command=self.copy_config).pack(side="left")
        ttk.Button(bar, text="打开连接卡", command=self.open_card).pack(side="left", padx=8)

        self.status = ttk.Label(self, text="状态：未启动", foreground="#666")
        self.status.pack(anchor="w", padx=16, pady=(4, 12))

        self.refresh()
        # Fully automatic: start proxy + write connect card on launch.
        self.after(300, self.auto_start)

    def auto_start(self):
        if self.host and self.channels and not (self.proxy and self.proxy.running):
            self.toggle_proxy()
            if self.proxy and self.proxy.running:
                write_connect_card(self.channels, self.host, token=self.token)
                self.status.config(text=self.status.cget('text') + '；连接卡已生成')

    def refresh(self):
        self.host = tailscale_ip()
        self.host_label.config(
            text=f"Tailscale IP: {self.host or '未检测到（请先连接 Tailscale）'}")
        self.channels = channel_map(detect_ides())
        for row in self.tree.get_children():
            self.tree.delete(row)
        for ch in self.channels:
            self.tree.insert("", "end", values=(
                f"{ch['product']} {ch['version']}", ch["ide_port"],
                ch["proxy_port"], "开" if ch["brave_mode"] else "关"))
        if not self.channels:
            self.status.config(text="状态：未检测到启用 MCP 的 IDE（设置 | AI | MCP 服务器）")

    def toggle_proxy(self):
        if self.proxy and self.proxy.running:
            self.proxy.stop()
            self.proxy = None
            self.toggle_btn.config(text="启动代理")
            self.status.config(text="状态：已停止")
            return
        if not self.host:
            messagebox.showwarning("JetMCP Bridge", "未检测到 Tailscale IP，请先连接 Tailscale。")
            return
        if not self.channels:
            messagebox.showwarning("JetMCP Bridge", "未检测到启用 MCP 的 IDE。")
            return
        self.token = load_or_create_token()
        self.proxy = ProxyChannels(self.host, self.channels, token=self.token)
        try:
            self.proxy.start()
        except OSError as e:
            messagebox.showerror("JetMCP Bridge", f"代理启动失败：{e}")
            self.proxy = None
            return
        self.toggle_btn.config(text="停止代理")
        ports = ", ".join(str(c["proxy_port"]) for c in self.channels)
        self.status.config(text=f"状态：运行中（代理端口 {ports}）")

    def open_card(self):
        from pathlib import Path
        card = Path(__file__).resolve().parent / "connect-card.md"
        if not card.is_file() and self.host and self.channels:
            write_connect_card(self.channels, self.host,
                               token=load_or_create_token())
        if sys.platform == "win32":
            os.startfile(card)  # noqa: S606 - user-clicked local file
        elif sys.platform == "darwin":
            subprocess.run(["open", str(card)], check=False)
        else:
            subprocess.run(["xdg-open", str(card)], check=False)

    def copy_config(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("JetMCP Bridge", "先在列表里选中一个 IDE。")
            return
        index = self.tree.index(selection[0])
        config = client_config(self.channels[index], self.host or "<tailscale-ip>", token=load_or_create_token())
        self.clipboard_clear()
        self.clipboard_append(json.dumps(config, indent=2))
        self.status.config(text="状态：客户端配置已复制到剪贴板")


if __name__ == "__main__":
    _lock = acquire_instance_lock()
    if _lock is None:
        print("JetMCP Bridge 已在运行，重复启动已忽略。")
        sys.exit(0)
    App().mainloop()
