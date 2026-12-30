"""JetMCP Bridge desktop window (Tkinter, stdlib only).

Auto-detects JetBrains IDEs, auto-starts token-protected proxy channels,
writes connect-card.md, and copies ready-to-paste client configs.
"""
import json
import os
import socket
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from bridge import (channel_map, client_config, detect_ides,
                    load_or_create_token, tailscale_ip, write_connect_card)
from proxy import ProxyChannels

# Palette (dark slate + teal accent)
BG = "#0f172a"
CARD = "#1e293b"
CARD_BORDER = "#334155"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
ACCENT = "#2dd4bf"
ACCENT_DARK = "#0d9488"
GREEN = "#4ade80"
AMBER = "#fbbf24"
FONT = "Microsoft YaHei UI"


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
        self.geometry("640x520")
        self.minsize(560, 440)
        self.configure(bg=BG)
        self.proxy = None
        self.channels = []
        self.host = ""
        self.token = load_or_create_token()
        self._style()
        self._build()
        self.refresh()
        self.after(300, self.auto_start)

    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=TEXT, font=(FONT, 10))
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Muted.TLabel", foreground=MUTED, font=(FONT, 9))
        style.configure("Title.TLabel", font=(FONT, 20, "bold"), foreground=TEXT)
        style.configure("Sub.TLabel", foreground=MUTED, font=(FONT, 10))
        style.configure("Card.TFrame", background=CARD, relief="flat")
        style.configure("Treeview", background=CARD, fieldbackground=CARD,
                        foreground=TEXT, rowheight=34, borderwidth=0,
                        font=(FONT, 10))
        style.configure("Treeview.Heading", background=CARD, foreground=MUTED,
                        font=(FONT, 9, "bold"), relief="flat", padding=8)
        style.map("Treeview", background=[("selected", "#134e4a")],
                  foreground=[("selected", TEXT)])
        style.configure("Accent.TButton", background=ACCENT_DARK,
                        foreground="white", font=(FONT, 10, "bold"),
                        padding=(16, 8), borderwidth=0)
        style.map("Accent.TButton", background=[("active", ACCENT)])
        style.configure("Ghost.TButton", background=CARD, foreground=TEXT,
                        font=(FONT, 10), padding=(14, 8), borderwidth=0)
        style.map("Ghost.TButton", background=[("active", CARD_BORDER)])

    def _build(self):
        header = ttk.Frame(self)
        header.pack(fill="x", padx=24, pady=(22, 4))
        tk.Label(header, text="◆", fg=ACCENT, bg=BG,
                 font=(FONT, 20)).pack(side="left")
        ttk.Label(header, text=" JetMCP Bridge", style="Title.TLabel").pack(side="left")
        ttk.Label(self, text="一键把 JetBrains IDE 的 MCP 安全暴露给远程 AI 客户端",
                  style="Sub.TLabel").pack(anchor="w", padx=24)

        info = tk.Frame(self, bg=CARD, highlightbackground=CARD_BORDER,
                        highlightthickness=1)
        info.pack(fill="x", padx=24, pady=(16, 10))
        self.dot = tk.Label(info, text="●", fg=AMBER, bg=CARD, font=(FONT, 12))
        self.dot.pack(side="left", padx=(14, 6), pady=10)
        self.host_label = tk.Label(info, text="Tailscale IP: 检测中…", fg=TEXT,
                                   bg=CARD, font=(FONT, 10))
        self.host_label.pack(side="left", pady=10)
        self.state_label = tk.Label(info, text="未启动", fg=MUTED, bg=CARD,
                                    font=(FONT, 10))
        self.state_label.pack(side="right", padx=14, pady=10)

        card = tk.Frame(self, bg=CARD, highlightbackground=CARD_BORDER,
                        highlightthickness=1)
        card.pack(fill="both", expand=True, padx=24, pady=4)
        columns = ("ide", "ide_port", "proxy_port", "brave")
        self.tree = ttk.Treeview(card, columns=columns, show="headings", height=6)
        for col, title, width in [("ide", "IDE", 210), ("ide_port", "IDE 端口", 100),
                                  ("proxy_port", "代理端口", 100),
                                  ("brave", "Brave 模式", 100)]:
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=8, pady=8)

        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=24, pady=(14, 6))
        self.toggle_btn = ttk.Button(bar, text="启动代理", style="Accent.TButton",
                                     command=self.toggle_proxy)
        self.toggle_btn.pack(side="left")
        ttk.Button(bar, text="复制客户端配置", style="Ghost.TButton",
                   command=self.copy_config).pack(side="left", padx=10)
        ttk.Button(bar, text="打开连接卡", style="Ghost.TButton",
                   command=self.open_card).pack(side="left")
        ttk.Button(bar, text="重新检测", style="Ghost.TButton",
                   command=self.refresh).pack(side="right")

        self.status = ttk.Label(self, text="状态：准备就绪", style="Muted.TLabel")
        self.status.pack(anchor="w", padx=24, pady=(2, 16))

    def _set_state(self, text, color):
        self.state_label.config(text=text, fg=color)
        self.dot.config(fg=color)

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
            self.status.config(
                text="状态：未检测到启用 MCP 的 IDE（设置 | AI | MCP 服务器）")
            self._set_state("无 IDE", AMBER)

    def auto_start(self):
        if self.host and self.channels and not (self.proxy and self.proxy.running):
            self.toggle_proxy()
            if self.proxy and self.proxy.running:
                write_connect_card(self.channels, self.host, token=self.token)
                self.status.config(
                    text=self.status.cget("text") + "；连接卡已生成")

    def toggle_proxy(self):
        if self.proxy and self.proxy.running:
            self.proxy.stop()
            self.proxy = None
            self.toggle_btn.config(text="启动代理")
            self.status.config(text="状态：已停止")
            self._set_state("已停止", AMBER)
            return
        if not self.host:
            messagebox.showwarning("JetMCP Bridge",
                                   "未检测到 Tailscale IP，请先连接 Tailscale。")
            return
        if not self.channels:
            messagebox.showwarning("JetMCP Bridge", "未检测到启用 MCP 的 IDE。")
            return
        self.proxy = ProxyChannels(self.host, self.channels, token=self.token)
        try:
            self.proxy.start()
        except OSError as e:
            messagebox.showerror("JetMCP Bridge", f"代理启动失败：{e}")
            self.proxy = None
            self._set_state("启动失败", "#f87171")
            return
        self.toggle_btn.config(text="停止代理")
        ports = ", ".join(str(c["proxy_port"]) for c in self.channels)
        self.status.config(text=f"状态：运行中（代理端口 {ports}）")
        self._set_state("运行中", GREEN)

    def open_card(self):
        card = Path(__file__).resolve().parent / "connect-card.md"
        if not card.is_file() and self.host and self.channels:
            write_connect_card(self.channels, self.host, token=self.token)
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
        config = client_config(self.channels[index],
                               self.host or "<tailscale-ip>", token=self.token)
        self.clipboard_clear()
        self.clipboard_append(json.dumps(config, indent=2))
        self.status.config(text="状态：客户端配置已复制到剪贴板")


if __name__ == "__main__":
    _lock = acquire_instance_lock()
    if _lock is None:
        print("JetMCP Bridge 已在运行，重复启动已忽略。")
        sys.exit(0)
    App().mainloop()
