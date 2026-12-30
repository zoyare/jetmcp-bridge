"""JetMCP Bridge desktop window (CustomTkinter).

Auto-detects JetBrains IDEs, auto-starts token-protected proxy channels,
writes connect-card.md, and copies ready-to-paste client configs.
Falls back to a clear install hint if customtkinter is missing.
"""
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

try:
    import customtkinter as ctk
except ImportError:  # pragma: no cover
    print("缺少 customtkinter，请先运行: pip install customtkinter")
    raise SystemExit(1)

from bridge import (channel_map, client_config, detect_ides,
                    load_or_create_token, tailscale_ip, write_connect_card)
from proxy import ProxyChannels

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

BG = "#0b1220"
CARD = "#151f32"
CARD_HOVER = "#1b2942"
BORDER = "#24344f"
TEXT = "#e6edf7"
MUTED = "#8fa3bf"
ACCENT = "#14b8a6"
ACCENT_HOVER = "#2dd4bf"
GREEN = "#4ade80"
AMBER = "#fbbf24"
RED = "#f87171"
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


class IdeCard(ctk.CTkFrame):
    """One IDE channel as a selectable rounded card."""

    def __init__(self, master, channel, on_select):
        super().__init__(master, fg_color=CARD, corner_radius=14,
                         border_width=1, border_color=BORDER)
        self.channel = channel
        self.on_select = on_select
        self.selected = False

        badge = ctk.CTkLabel(self, text=channel["product"][:2].upper(), width=46,
                             height=46, corner_radius=12, fg_color="#134e4a",
                             text_color=ACCENT_HOVER,
                             font=ctk.CTkFont(FONT, 15, "bold"))
        badge.pack(side="left", padx=(16, 12), pady=14)

        middle = ctk.CTkFrame(self, fg_color="transparent")
        middle.pack(side="left", fill="x", expand=True, pady=10)
        ctk.CTkLabel(middle, text=f"{channel['product']} {channel['version']}",
                     text_color=TEXT, font=ctk.CTkFont(FONT, 15, "bold"),
                     anchor="w").pack(fill="x")
        ctk.CTkLabel(
            middle,
            text=f"IDE 端口 {channel['ide_port']}  →  代理端口 {channel['proxy_port']}",
            text_color=MUTED, font=ctk.CTkFont(FONT, 12), anchor="w").pack(fill="x")

        brave = channel["brave_mode"]
        pill = ctk.CTkLabel(
            self, text="Brave 开" if brave else "Brave 关", corner_radius=10,
            fg_color="#451a03" if brave else "#1e293b",
            text_color=AMBER if brave else MUTED,
            font=ctk.CTkFont(FONT, 11, "bold"), padx=10, pady=4)
        pill.pack(side="right", padx=16)

        for widget in (self, badge, middle, pill):
            widget.bind("<Button-1>", lambda _e: self.on_select(self))
        for child in middle.winfo_children():
            child.bind("<Button-1>", lambda _e: self.on_select(self))

    def set_selected(self, selected):
        self.selected = selected
        self.configure(border_color=ACCENT if selected else BORDER,
                       fg_color=CARD_HOVER if selected else CARD)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("JetMCP Bridge")
        self.geometry("680x600")
        self.minsize(600, 500)
        self.configure(fg_color=BG)
        self.proxy = None
        self.channels = []
        self.cards = []
        self.selected_card = None
        self.host = ""
        self.token = load_or_create_token()
        self._build()
        self.refresh()
        self.after(300, self.auto_start)

    def _build(self):
        # Gradient banner
        banner = ctk.CTkCanvas(self, height=118, bg=BG, highlightthickness=0)
        banner.pack(fill="x")
        def draw_gradient(event=None):
            banner.delete("grad")
            width = banner.winfo_width() or 680
            steps = 60
            for i in range(steps):
                ratio = i / steps
                r = int(0x0b + (0x13 - 0x0b) * ratio)
                g = int(0x3b + (0x4e - 0x3b) * ratio)
                b = int(0x39 + (0x4a - 0x39) * ratio)
                banner.create_rectangle(
                    width * i / steps, 0, width * (i + 1) / steps + 1, 118,
                    fill=f"#{r:02x}{g:02x}{b:02x}", outline="", tags="grad")
            banner.create_text(30, 40, anchor="w", text="◆  JetMCP Bridge",
                               fill=TEXT, font=(FONT, 24, "bold"), tags="grad")
            banner.create_text(
                30, 76, anchor="w",
                text="一键把 JetBrains IDE 的 MCP 安全暴露给远程 AI 客户端",
                fill="#a7f3d0", font=(FONT, 12), tags="grad")
            banner.create_text(width - 28, 40, anchor="e", text="v0.2",
                               fill="#5eead4", font=(FONT, 12, "bold"),
                               tags="grad")
        banner.bind("<Configure>", draw_gradient)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(2, 2))

        status = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14,
                              border_width=1, border_color=BORDER)
        status.pack(fill="x", padx=28, pady=(18, 12))
        self.dot = ctk.CTkLabel(status, text="●", text_color=AMBER,
                                font=ctk.CTkFont(FONT, 16))
        self.dot.pack(side="left", padx=(18, 8), pady=14)
        self.host_label = ctk.CTkLabel(status, text="Tailscale IP: 检测中…",
                                       text_color=TEXT, font=ctk.CTkFont(FONT, 13))
        self.host_label.pack(side="left", pady=14)
        self.state_label = ctk.CTkLabel(status, text="未启动", text_color=MUTED,
                                        font=ctk.CTkFont(FONT, 13, "bold"))
        self.state_label.pack(side="right", padx=18, pady=14)

        ctk.CTkLabel(self, text="检测到的 IDE（点击选中）", text_color=MUTED,
                     font=ctk.CTkFont(FONT, 12, "bold"), anchor="w",
                     ).pack(fill="x", padx=28, pady=(4, 6))
        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="transparent",
                                                 height=190)
        self.list_frame.pack(fill="both", expand=True, padx=28)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=28, pady=(14, 6))
        self.toggle_btn = ctk.CTkButton(
            bar, text="▶  启动代理", width=130, height=42, corner_radius=12,
            fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#04211c",
            font=ctk.CTkFont(FONT, 14, "bold"), command=self.toggle_proxy)
        self.toggle_btn.pack(side="left")
        for text, cmd in [("⧉  复制客户端配置", self.copy_config),
                          ("↗  打开连接卡", self.open_card)]:
            ctk.CTkButton(bar, text=text, width=130, height=42, corner_radius=12,
                          fg_color=CARD, hover_color=CARD_HOVER, text_color=TEXT,
                          border_width=1, border_color=BORDER,
                          font=ctk.CTkFont(FONT, 13), command=cmd,
                          ).pack(side="left", padx=(10, 0))
        ctk.CTkButton(bar, text="↻  重新检测", width=100, height=42, corner_radius=12,
                      fg_color="transparent", hover_color=CARD, text_color=MUTED,
                      font=ctk.CTkFont(FONT, 13), command=self.refresh,
                      ).pack(side="right")

        self.status = ctk.CTkLabel(self, text="状态：准备就绪", text_color=MUTED,
                                   font=ctk.CTkFont(FONT, 12), anchor="w")
        self.status.pack(fill="x", padx=28, pady=(2, 6))
        ctk.CTkLabel(self, text="JetMCP Bridge · MIT 开源 · github.com/zoyare/jetmcp-bridge",
                     text_color="#475569", font=ctk.CTkFont(FONT, 10),
                     anchor="center").pack(fill="x", pady=(0, 14))

    def _set_state(self, text, color):
        self.state_label.configure(text=text, text_color=color)
        self.dot.configure(text_color=color)

    def _select(self, card):
        for c in self.cards:
            c.set_selected(c is card)
        self.selected_card = card

    def refresh(self):
        self.host = tailscale_ip()
        self.host_label.configure(
            text=f"Tailscale IP: {self.host or '未检测到（请先连接 Tailscale）'}")
        self.channels = channel_map(detect_ides())
        for card in self.cards:
            card.destroy()
        self.cards = []
        self.selected_card = None
        for ch in self.channels:
            card = IdeCard(self.list_frame, ch, self._select)
            card.pack(fill="x", pady=5)
            self.cards.append(card)
        if self.cards:
            self._select(self.cards[0])
        else:
            ctk.CTkLabel(self.list_frame,
                         text="未检测到启用 MCP 的 IDE\n请在 IDE 设置 | AI | MCP 服务器 中启用",
                         text_color=MUTED, font=ctk.CTkFont(FONT, 13),
                         ).pack(pady=30)
            self._set_state("无 IDE", AMBER)

    def auto_start(self):
        if self.host and self.channels and not (self.proxy and self.proxy.running):
            self.toggle_proxy()
            if self.proxy and self.proxy.running:
                write_connect_card(self.channels, self.host, token=self.token)
                self.status.configure(
                    text=self.status.cget("text") + "；连接卡已生成")

    def toggle_proxy(self):
        if self.proxy and self.proxy.running:
            self.proxy.stop()
            self.proxy = None
            self.toggle_btn.configure(text="▶  启动代理")
            self.status.configure(text="状态：已停止")
            self._set_state("已停止", AMBER)
            return
        if not self.host:
            self._warn("未检测到 Tailscale IP，请先连接 Tailscale。")
            return
        if not self.channels:
            self._warn("未检测到启用 MCP 的 IDE。")
            return
        self.proxy = ProxyChannels(self.host, self.channels, token=self.token)
        try:
            self.proxy.start()
        except OSError as e:
            self._warn(f"代理启动失败：{e}")
            self.proxy = None
            self._set_state("启动失败", RED)
            return
        self.toggle_btn.configure(text="■  停止代理")
        ports = ", ".join(str(c["proxy_port"]) for c in self.channels)
        self.status.configure(text=f"状态：运行中（代理端口 {ports}）")
        self._set_state("运行中", GREEN)

    def _warn(self, message):
        dialog = ctk.CTkToplevel(self)
        dialog.title("JetMCP Bridge")
        dialog.geometry("420x170")
        dialog.configure(fg_color=BG)
        dialog.transient(self)
        dialog.grab_set()
        ctk.CTkLabel(dialog, text=message, text_color=TEXT, wraplength=360,
                     font=ctk.CTkFont(FONT, 13)).pack(padx=24, pady=(26, 16))
        ctk.CTkButton(dialog, text="知道了", width=110, height=38,
                      corner_radius=10, fg_color=ACCENT,
                      hover_color=ACCENT_HOVER, text_color="#04211c",
                      font=ctk.CTkFont(FONT, 13, "bold"),
                      command=dialog.destroy).pack()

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
        if not self.selected_card:
            self._warn("先选中一个 IDE 卡片。")
            return
        config = client_config(self.selected_card.channel,
                               self.host or "<tailscale-ip>", token=self.token)
        self.clipboard_clear()
        self.clipboard_append(json.dumps(config, indent=2))
        self.status.configure(text="状态：客户端配置已复制到剪贴板")


if __name__ == "__main__":
    _lock = acquire_instance_lock()
    if _lock is None:
        print("JetMCP Bridge 已在运行，重复启动已忽略。")
        sys.exit(0)
    App().mainloop()
