#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agent Next 的脸。

Tkinter 写的，不装依赖，双击就能用。界面朴素是故意的，
省下来的时间拿去调接口和读报错，比调阴影划算。
"""


from __future__ import annotations

import ctypes
import copy
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, simpledialog, ttk
import tkinter as tk

from beacon_core import (
    APP_NAME,
    APP_VERSION,
    CONFIG_PATH,
    MODEL_SUGGESTIONS,
    PROVIDER_PRESETS,
    FROZEN,
    RES_DIR,
    ROOT,
    SAMPLES_DIR,
    ApiError,
    ChatClient,
    Config,
    ConversationFileError,
    delete_session,
    estimate_tokens,
    human_tokens,
    is_local_url,
    list_sessions,
    load_conversation_file,
    make_session,
    messages_token_estimate,
    now_iso,
    parse_token_count,
    python_environment_report,
    render_high_compat,
    render_transcript,
    sanitize_config,
    save_session,
    title_from_messages,
)
from agent_log import SessionLogger, mask_secret
from i18n import (
    get_language,
    set_language,
    t,
    translate_notebook,
    translate_tk_tree,
)
from prompt_import import extract_prompt



THEME_NAME = os.environ.get("AGENT_NEXT_THEME", "dark").strip().lower()
if THEME_NAME not in ("dark", "light"):
    THEME_NAME = "dark"

PALETTES = {
    "dark": {
        "bg": "#171513",
        "panel": "#1d1a17",
        "panel_2": "#24201c",
        "panel_3": "#2e2924",
        "border": "#37312b",
        "text": "#e8e1d5",
        "muted": "#9b9183",
        "faint": "#6d655a",
        "accent": "#d08a4a",
        "accent_hover": "#e2a15f",
        "user": "#e0b77c",
        "ai": "#a9c3a7",
        "danger": "#e28579",
        "danger_bg": "#3a2522",
        "danger_hover": "#4a2e29",
        "warn": "#d9b36c",
        "code_bg": "#12100e",
        "code_fg": "#d5c9b8",
        "reason": "#a69b8c",
        "reason_label": "#c0a878",
        "selection": "#3b352c",
        "strong": "#f4ede1",
        "inline_code_bg": "#2d2822",
        "inline_code_fg": "#e6c9a2",
        "h1": "#f3ecdf",
        "h2": "#ece3d5",
        "h3": "#e8dfd1",
        "quote": "#b0a696",
        "quote_bar": "#5c5347",
        "hr": "#3a342c",
        "error_fg": "#f0b0a4",
        "error_bg": "#332321",
        "empty_title": "#ded5c6",
        "chat_title": "#f0e9dd",
        "scroll_active": "#443d34",
        "search_hit": "#8a5a26",
    },
    "light": {
        "bg": "#f4f0e7",
        "panel": "#ebe5d8",
        "panel_2": "#e2dbcc",
        "panel_3": "#d5cab7",
        "border": "#c7bba7",
        "text": "#28251f",
        "muted": "#6d6557",
        "faint": "#958b7b",
        "accent": "#b4562d",
        "accent_hover": "#c96a3f",
        "user": "#8a4c2a",
        "ai": "#3f6b52",
        "danger": "#b3261e",
        "danger_bg": "#f3d8d3",
        "danger_hover": "#c04a3d",
        "warn": "#97681c",
        "code_bg": "#e9e1d2",
        "code_fg": "#3b352c",
        "reason": "#6f6658",
        "reason_label": "#7a5a2c",
        "selection": "#d8cbb7",
        "strong": "#1f1c17",
        "inline_code_bg": "#dcd1be",
        "inline_code_fg": "#6b3b1f",
        "h1": "#1f1c17",
        "h2": "#2c2822",
        "h3": "#3a342c",
        "quote": "#665d50",
        "quote_bar": "#b0a28d",
        "hr": "#c3b6a2",
        "error_fg": "#8f2b22",
        "error_bg": "#f1d8d3",
        "empty_title": "#4b453b",
        "chat_title": "#28251f",
        "scroll_active": "#c4b6a0",
        "search_hit": "#e0b26a",
    },
}

_p = PALETTES[THEME_NAME]
BG = _p["bg"]
PANEL = _p["panel"]
PANEL_2 = _p["panel_2"]
PANEL_3 = _p["panel_3"]
BORDER = _p["border"]
TEXT = _p["text"]
MUTED = _p["muted"]
FAINT = _p["faint"]
ACCENT = _p["accent"]
ACCENT_HOVER = _p["accent_hover"]
USER = _p["user"]
AI = _p["ai"]
DANGER = _p["danger"]
DANGER_BG = _p["danger_bg"]
DANGER_HOVER = _p["danger_hover"]
WARN = _p["warn"]
CODE_BG = _p["code_bg"]
CODE_FG = _p["code_fg"]
REASON = _p["reason"]
REASON_LABEL = _p["reason_label"]
SELECT_BG = _p["selection"]
STRONG_FG = _p["strong"]
INLINE_CODE_BG = _p["inline_code_bg"]
INLINE_CODE_FG = _p["inline_code_fg"]
H1_FG = _p["h1"]
H2_FG = _p["h2"]
H3_FG = _p["h3"]
QUOTE_FG = _p["quote"]
QUOTE_BAR = _p["quote_bar"]
HR_FG = _p["hr"]
ERROR_FG = _p["error_fg"]
ERROR_BG = _p["error_bg"]
EMPTY_TITLE = _p["empty_title"]
CHAT_TITLE = _p["chat_title"]
SCROLL_ACTIVE = _p["scroll_active"]
SEARCH_HIT = _p["search_hit"]

BODY_SIZE = 10
MONO_SIZE = 9
ROLE_SIZE = 8

MAX_TITLE = 46


def detect_fonts() -> dict[str, str]:
    families = set(tkfont.families())
    body_candidates = (
        "Microsoft YaHei UI",
        "Microsoft YaHei",
        "微软雅黑",
        "PingFang SC",
        "Segoe UI",
        "Arial",
    )
    mono_candidates = (
        "Cascadia Mono",
        "Cascadia Code",
        "Consolas",
        "Sarasa Mono SC",
        "Courier New",
    )
    body = next((name for name in body_candidates if name in families), "TkDefaultFont")
    mono = next((name for name in mono_candidates if name in families), "Courier")
    return {"body": body, "mono": mono}


def truncate_text(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def display_width(text: str) -> int:
    width = 0
    for ch in text:
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def format_clock(ts: str) -> str:
    if not ts:
        return ""
    try:
        return datetime.fromisoformat(ts).strftime("%H:%M")
    except ValueError:
        return ""


def _colorref(hex_color: str) -> int:
    value = hex_color.lstrip("#")
    red = int(value[0:2], 16)
    green = int(value[2:4], 16)
    blue = int(value[4:6], 16)
    return (blue << 16) | (green << 8) | red


def apply_native_titlebar(window: tk.Misc) -> None:
    """把 Windows 自带的标题栏染成当前主题的颜色

    Tk 管不到原生标题栏，只能去敲 DWM 的门。敲不开就算了，
    一条白边不至于让程序崩掉。
    """
    if sys.platform != "win32":
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = window.winfo_id()
        dwm = ctypes.windll.dwmapi
        enabled = ctypes.c_int(1 if THEME_NAME == "dark" else 0)
        for attribute in (20, 19):
            result = dwm.DwmSetWindowAttribute(
                hwnd, attribute, ctypes.byref(enabled), ctypes.sizeof(enabled)
            )
            if result == 0:
                break
        for attribute, hex_color in (
            (35, BG),
            (36, TEXT),
            (34, BORDER),
        ):
            color = ctypes.c_int(_colorref(hex_color))
            dwm.DwmSetWindowAttribute(
                hwnd, attribute, ctypes.byref(color), ctypes.sizeof(color)
            )
    except Exception:
        pass


_INLINE_TOKEN = re.compile(
    r"(\*\*[^*\n]+\*\*|__[^_\n]+__|`[^`\n]+`"
    r"|\[[^\]\n]*\]\([^)\n]+\)|\*[^*\n]+\*|_[^_\n]+_"
    r"|https?://[^\s<>()]+)"
)



class TranscriptView(tk.Frame):
    """把消息列表画进一个只读的 Text 里。

    没做圆角气泡。圆角要 Canvas，Canvas 里排版 Markdown 又要自己量字宽，
    为了几个像素搭半座桥，不划算。
    """

    def __init__(self, master: tk.Misc, fonts: dict[str, str], on_message_menu=None):
        super().__init__(master, bg=BG)
        self.fonts = fonts
        self.on_message_menu = on_message_menu
        self._link_seq = 0
        self._stream_reasoning_started = False
        self._stream_text_started = False
        self._stream_open = False

        self.text = tk.Text(
            self,
            wrap="word",
            state="disabled",
            bg=BG,
            fg=TEXT,
            bd=0,
            highlightthickness=0,
            padx=28,
            pady=20,
            cursor="arrow",
            insertwidth=0,
            selectbackground=SELECT_BG,
            selectforeground=TEXT,
            font=(fonts["body"], BODY_SIZE),
            takefocus=True,
        )
        self.scroll = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=self.scroll.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        self.scroll.grid(row=0, column=1, sticky="ns")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._configure_tags()

        self.text.bind("<Button-1>", lambda _e: self.text.focus_set())
        for widget in (self.text, self, self.scroll):
            widget.bind("<MouseWheel>", self._on_mousewheel)
            widget.bind("<Button-4>", self._on_mousewheel)
            widget.bind("<Button-5>", self._on_mousewheel)


    def _configure_tags(self) -> None:
        body_family = self.fonts["body"]
        mono_family = self.fonts["mono"]
        t = self.text

        base = dict(
            font=(body_family, BODY_SIZE),
            foreground=TEXT,
            lmargin1=0,
            lmargin2=0,
            rmargin=8,
            spacing1=2,
            spacing2=3,
            spacing3=5,
        )
        t.tag_configure("body", **base)
        t.tag_configure(
            "strong", font=(body_family, BODY_SIZE, "bold"), foreground=STRONG_FG
        )
        t.tag_configure("em", font=(body_family, BODY_SIZE, "italic"))
        t.tag_configure(
            "icode",
            font=(mono_family, MONO_SIZE),
            background=INLINE_CODE_BG,
            foreground=INLINE_CODE_FG,
        )

        t.tag_configure(
            "role_user", font=(body_family, ROLE_SIZE, "bold"), foreground=USER
        )
        t.tag_configure(
            "role_ai", font=(body_family, ROLE_SIZE, "bold"), foreground=AI
        )
        t.tag_configure(
            "role_system", font=(body_family, ROLE_SIZE, "bold"), foreground=WARN
        )
        for tag in ("role_user", "role_ai", "role_system"):
            t.tag_configure(tag, spacing1=18, spacing3=4)
        t.tag_configure("meta", font=(mono_family, 8), foreground=FAINT)

        t.tag_configure(
            "reason_label",
            font=(body_family, 8, "bold"),
            foreground=REASON_LABEL,
            spacing1=4,
            spacing3=2,
        )
        t.tag_configure(
            "reason_body",
            font=(body_family, 9),
            foreground=REASON,
            lmargin1=10,
            lmargin2=10,
            rmargin=12,
            spacing1=0,
            spacing2=2,
            spacing3=0,
        )

        t.tag_configure(
            "code",
            font=(mono_family, MONO_SIZE),
            foreground=CODE_FG,
            background=CODE_BG,
            lmargin1=10,
            lmargin2=10,
            rmargin=14,
            spacing1=0,
            spacing2=0,
            spacing3=0,
        )
        t.tag_configure(
            "code_lang",
            font=(mono_family, 8),
            foreground=FAINT,
            background=CODE_BG,
            lmargin1=10,
            lmargin2=10,
            rmargin=14,
            spacing1=8,
            spacing3=2,
        )

        t.tag_configure(
            "h1",
            font=(body_family, 15, "bold"),
            foreground=H1_FG,
            spacing1=16,
            spacing3=8,
        )
        t.tag_configure(
            "h2",
            font=(body_family, 12, "bold"),
            foreground=H2_FG,
            spacing1=12,
            spacing3=6,
        )
        t.tag_configure(
            "h3",
            font=(body_family, BODY_SIZE + 1, "bold"),
            foreground=H3_FG,
            spacing1=9,
            spacing3=4,
        )
        t.tag_configure("list_marker", foreground=MUTED)
        t.tag_configure(
            "li_body",
            **{**base, "lmargin1": 4, "lmargin2": 26, "spacing3": 2},
        )
        t.tag_configure(
            "li_body2",
            **{**base, "lmargin1": 20, "lmargin2": 44, "spacing3": 2},
        )
        t.tag_configure(
            "quote",
            font=(body_family, BODY_SIZE, "italic"),
            foreground=QUOTE_FG,
            lmargin1=10,
            lmargin2=10,
            rmargin=12,
            spacing3=2,
        )
        t.tag_configure("quote_bar", foreground=QUOTE_BAR)
        t.tag_configure(
            "table",
            font=(mono_family, MONO_SIZE),
            foreground=CODE_FG,
            background=CODE_BG,
            lmargin1=10,
            lmargin2=10,
            rmargin=14,
            spacing1=0,
            spacing2=0,
            spacing3=0,
        )
        t.tag_configure("hr", foreground=HR_FG, spacing1=8, spacing3=8)
        t.tag_configure(
            "error_body",
            font=(body_family, 9),
            foreground=ERROR_FG,
            background=ERROR_BG,
            lmargin1=10,
            lmargin2=10,
            rmargin=12,
            spacing1=6,
            spacing2=2,
            spacing3=2,
        )
        t.tag_configure(
            "empty_title",
            font=(body_family, 13, "bold"),
            foreground=EMPTY_TITLE,
            justify="left",
            spacing1=36,
            spacing3=8,
        )
        t.tag_configure(
            "empty_hint",
            font=(body_family, 9),
            foreground=FAINT,
            justify="left",
            spacing1=3,
        )
        t.tag_configure(
            "newchat_title",
            font=(body_family, 13, "bold"),
            foreground=H3_FG,
            spacing1=26,
            spacing3=6,
        )
        t.tag_configure(
            "newchat_hint",
            font=(body_family, 9),
            foreground=FAINT,
            spacing1=3,
        )


    def _editable(self):
        self.text.configure(state="normal")

    def _readonly(self):
        self.text.configure(state="disabled")

    def _at_bottom(self) -> bool:
        try:
            return self.text.yview()[1] >= 0.999
        except tk.TclError:
            return True

    def _maybe_scroll(self, was_at_bottom: bool) -> None:
        if was_at_bottom:
            self.text.see("end")

    def _on_mousewheel(self, event) -> str:
        if getattr(event, "num", None) == 4:
            steps = -3
        elif getattr(event, "num", None) == 5:
            steps = 3
        else:
            delta = int(getattr(event, "delta", 0))
            if delta == 0:
                return "break"
            raw = -delta / 120 * 3
            steps = int(raw)
            if steps == 0:
                steps = -1 if delta > 0 else 1
        self.text.yview_scroll(steps, "units")
        return "break"

    def scroll_to_top(self) -> None:
        self.text.see("1.0")

    def highlight(self, term: str) -> int:
        """把正文里所有命中标出来，返回命中数"""
        self.text.tag_remove("search_hit", "1.0", "end")
        term = (term or "").strip()
        if not term:
            return 0
        self.text.tag_configure(
            "search_hit",
            background=SEARCH_HIT,
            foreground="#ffffff",
        )
        count = 0
        start = "1.0"
        first = None
        while True:
            pos = self.text.search(term, start, stopindex="end", nocase=True)
            if not pos:
                break
            end = f"{pos}+{len(term)}c"
            self.text.tag_add("search_hit", pos, end)
            if first is None:
                first = pos
            count += 1
            start = end
        if first is not None:
            self.text.see(first)
        return count


    def render(
        self,
        messages: list[dict],
        error: str = "",
        welcome: bool = True,
        show_thinking: bool = True,
    ) -> None:
        self._editable()
        self.text.delete("1.0", "end")
        self._stream_open = False

        if not messages:
            if welcome:
                self.text.insert("end", t("还没有对话。") + "\n", "empty_title")
                self.text.insert(
                    "end",
                    t("在下面打一句话开始；也可以从右上角导入一份旧记录。") + "\n",
                    "empty_hint",
                )
                self.text.insert(
                    "end",
                    t("接口、模型和单次回复上限都在「设置」里；聊天历史默认全部发送。") + "\n",
                    "empty_hint",
                )
            else:
                self.text.insert("end", t("开始新的对话") + "\n", "newchat_title")
                self.text.insert(
                    "end",
                    t("在下面输入第一句话。Enter 发送，Shift + Enter 换行。") + "\n",
                    "newchat_hint",
                )
                self.text.insert(
                    "end",
                    t("想翻旧记录的话，右上角有「导入」。") + "\n",
                    "newchat_hint",
                )
        else:
            visible = [
                (index, message)
                for index, message in enumerate(messages)
                if message.get("role") != "system"
            ]
            for index, message in visible:
                start = self.text.index("end-1c")
                self._render_message(message, show_thinking)
                tag = f"msg_{index}"
                end = self.text.index("end-1c")
                self.text.tag_add(tag, start, end)
                self.text.tag_bind(
                    tag,
                    "<Button-3>",
                    lambda event, i=index: self._message_menu(i, event),
                )

        if error:
            self._render_error(error)

        self._readonly()
        self.text.see("end")

    def _render_message(self, message: dict, show_thinking: bool = True) -> None:
        role = str(message.get("role", "assistant"))
        if role == "user":
            label, tag = "你", "role_user"
        elif role == "system":
            label, tag = "系统", "role_system"
        else:
            label = truncate_text(str(message.get("model") or "回复"), 32)
            tag = "role_ai"

        self.text.insert("end", "▎ ", tag)
        self.text.insert("end", label, tag)

        meta_parts = []
        clock = format_clock(str(message.get("ts") or ""))
        if clock:
            meta_parts.append(clock)
        if meta_parts:
            self.text.insert("end", "   " + " · ".join(meta_parts), "meta")
        self.text.insert("end", "\n")

        reasoning = str(message.get("reasoning") or "").strip()
        if reasoning and show_thinking:
            self.text.insert("end", "思考过程\n", "reason_label")
            for line in reasoning.splitlines():
                self.text.insert("end", "│ " + line + "\n", "reason_body")
            self.text.insert("end", "\n", "body")

        content = str(message.get("content") or "")
        if content.strip():
            if role == "system":
                self.text.insert("end", "▏ ", "quote_bar")
                self._insert_inline(content.strip(), "quote")
                self.text.insert("end", "\n", "quote")
            else:
                self._insert_markdown(content)
        elif reasoning:
            self.text.insert(
                "end",
                "（这条回复只有思考内容，已在设置里隐藏）\n"
                if not show_thinking
                else "（只有思考，没有正文）\n",
                "meta",
            )
        self.text.insert("end", "\n")

    def _message_menu(self, index: int, event) -> None:
        if self.on_message_menu is not None:
            self.on_message_menu(index, event)

    def _render_error(self, message: str) -> None:
        self.text.insert("end", "\n⚠ 请求没有走通\n", "error_body")
        for line in message.splitlines() or [""]:
            self.text.insert("end", line + "\n", "error_body")
        self.text.insert(
            "end", "（可以点输入框下方的「重试」再来一次）\n", "meta"
        )
        self.text.insert("end", "\n", "body")


    def begin_stream(self, model_name: str) -> None:
        self._editable()
        self.text.insert("end", "▎ ", "role_ai")
        self.text.insert("end", truncate_text(model_name, 32), "role_ai")
        clock = format_clock(now_iso())
        if clock:
            self.text.insert("end", "   " + clock, "meta")
        self.text.insert("end", "\n")
        self._stream_reasoning_started = False
        self._stream_text_started = False
        self._stream_open = True
        self._readonly()
        self.text.see("end")

    def append_stream_reasoning(self, chunk: str) -> None:
        if not chunk:
            return
        was_bottom = self._at_bottom()
        self._editable()
        if not self._stream_reasoning_started:
            self.text.insert("end", "思考过程\n", "reason_label")
            self._stream_reasoning_started = True
        self.text.insert("end", chunk, "reason_body")
        self._readonly()
        self._maybe_scroll(was_bottom)

    def append_stream_text(self, chunk: str) -> None:
        if not chunk:
            return
        was_bottom = self._at_bottom()
        self._editable()
        if not self._stream_text_started:
            if self._stream_reasoning_started:
                self.text.insert("end", "\n\n", "body")
            self._stream_text_started = True
        self.text.insert("end", chunk, "body")
        self._readonly()
        self._maybe_scroll(was_bottom)

    def end_stream(self) -> None:
        self._stream_open = False
        self._readonly()


    def _insert_markdown(self, text: str) -> None:
        """支持常见的几种 Markdown，够用就行。

        不追求规范完备：脚注、公式、嵌套引用这些，等哪天真的需要再说。
        """
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        lines = text.split("\n")
        i = 0
        total = len(lines)
        while i < total:
            line = lines[i]
            stripped = line.strip()

            if stripped.startswith("```"):
                lang = stripped[3:].strip()
                code_lines = []
                i += 1
                while i < total and not lines[i].strip().startswith("```"):
                    code_lines.append(lines[i].rstrip("\n"))
                    i += 1
                i += 1
                self._insert_code(code_lines, lang)
                continue

            if not stripped:
                self.text.insert("end", "\n", "body")
                i += 1
                continue

            heading = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", stripped)
            if heading:
                level = min(len(heading.group(1)), 3)
                self.text.insert("end", heading.group(2) + "\n", f"h{level}")
                i += 1
                continue

            if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
                self.text.insert("end", "─" * 56 + "\n", "hr")
                i += 1
                continue

            if stripped.startswith("|") and i + 1 < total and self._is_table_separator(
                lines[i + 1]
            ):
                table_lines = [line]
                i += 1
                while i < total and lines[i].strip().startswith("|"):
                    table_lines.append(lines[i])
                    i += 1
                self._insert_table(table_lines)
                continue

            if stripped.startswith(">"):
                quote = re.sub(r"^>\s?", "", stripped)
                self.text.insert("end", "▏ ", "quote_bar")
                self._insert_inline(quote, "quote")
                self.text.insert("end", "\n", "quote")
                i += 1
                continue

            bullet = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
            if bullet:
                self._insert_list_item(bullet.group(1), "•", bullet.group(2))
                i += 1
                continue

            numbered = re.match(r"^(\s*)(\d+[.)])\s+(.*)$", line)
            if numbered:
                self._insert_list_item(
                    numbered.group(1), numbered.group(2), numbered.group(3)
                )
                i += 1
                continue

            self._insert_inline(line.rstrip(), "body")
            self.text.insert("end", "\n", "body")
            i += 1

    def _insert_list_item(self, indent: str, marker: str, content: str) -> None:
        depth = len(indent.expandtabs(4)) // 2
        if content.startswith("[ ] "):
            marker = "☐"
            content = content[4:]
        elif content[:4].lower() == "[x] ":
            marker = "☑"
            content = content[4:]

        if depth >= 1:
            self.text.insert("end", "  " * (depth + 1), "li_body2")
            body_tag = "li_body2"
        else:
            body_tag = "li_body"

        self.text.insert("end", marker + "  ", "list_marker")
        self._insert_inline(content, body_tag)
        self.text.insert("end", "\n", "li_body" if depth == 0 else "li_body2")

    @staticmethod
    def _is_table_separator(line: str) -> bool:
        stripped = line.strip()
        if not stripped.startswith("|") or "-" not in stripped:
            return False
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        return bool(cells) and all(
            re.fullmatch(r":?-{1,}:?", cell) for cell in cells
        )

    def _insert_table(self, lines: list[str]) -> None:
        rows: list[list[str]] = []
        for line in lines:
            stripped = line.strip()
            if self._is_table_separator(stripped):
                continue
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            rows.append(cells)
        if not rows:
            return
        columns = max(len(row) for row in rows)
        widths = [0] * columns
        for row in rows:
            for index, cell in enumerate(row):
                widths[index] = max(widths[index], display_width(cell))

        self.text.insert("end", "\n", "body")
        for row_index, row in enumerate(rows):
            padded = []
            for index in range(columns):
                cell = row[index] if index < len(row) else ""
                pad = widths[index] - display_width(cell)
                padded.append(cell + " " * pad)
            self.text.insert("end", "  " + " │ ".join(padded) + "\n", "table")
            if row_index == 0:
                rule = "──┼──".join("─" * width for width in widths)
                self.text.insert("end", "  " + rule + "\n", "table")
        self.text.insert("end", "\n", "body")

    def _insert_code(self, code_lines: list[str], lang: str) -> None:
        while code_lines and not code_lines[-1].strip():
            code_lines.pop()
        self.text.insert("end", "\n", "body")
        if lang:
            self.text.insert("end", f" {lang}\n", "code_lang")
        for code_line in code_lines:
            if code_line:
                self.text.insert("end", "  " + code_line + "\n", "code")
            else:
                self.text.insert("end", "  \n", "code")
        self.text.insert("end", "\n", "body")

    def _insert_inline(self, text: str, base_tag: str) -> None:
        position = 0
        for match in _INLINE_TOKEN.finditer(text):
            if match.start() > position:
                self.text.insert("end", text[position : match.start()], base_tag)
            token = match.group(0)
            try:
                if token.startswith("**") or token.startswith("__"):
                    self.text.insert(
                        "end", token[2:-2], (base_tag, "strong")
                    )
                elif token.startswith("`"):
                    self.text.insert("end", token[1:-1], (base_tag, "icode"))
                elif token.startswith("["):
                    link = re.match(r"\[([^\]]*)\]\(([^)]+)\)", token)
                    label = (link.group(1) or link.group(2)).strip()
                    url = link.group(2).strip()
                    self._insert_link(label, url, base_tag)
                elif token.startswith("http"):
                    self._insert_link(token, token, base_tag)
                else:
                    self.text.insert("end", token[1:-1], (base_tag, "em"))
            except (IndexError, AttributeError, re.error):
                self.text.insert("end", token, base_tag)
            position = match.end()
        if position < len(text):
            self.text.insert("end", text[position:], base_tag)

    def _insert_link(self, label: str, url: str, base_tag: str) -> None:
        self._link_seq += 1
        tag = f"link_{self._link_seq}"
        self.text.tag_configure(tag, foreground=ACCENT, underline=True)
        self.text.tag_bind(tag, "<Button-1>", lambda _e, u=url: webbrowser.open(u))
        self.text.tag_bind(
            tag, "<Enter>", lambda _e: self.text.configure(cursor="hand2")
        )
        self.text.tag_bind(
            tag, "<Leave>", lambda _e: self.text.configure(cursor="arrow")
        )
        self.text.insert("end", label, (base_tag, tag))



class PromptDialog(tk.Toplevel):
    def __init__(self, app: "BeaconApp", session: dict):
        super().__init__(app)
        self.app = app
        self.session = session
        self.title("对话提示词")
        self.configure(bg=BG)
        self.transient(app)
        self.resizable(True, True)
        self.minsize(560, 420)

        body = tk.Frame(self, bg=BG, padx=20, pady=16)
        body.pack(fill="both", expand=True)
        tk.Label(
            body, text="本对话的系统提示词", bg=BG, fg=TEXT,
            font=(app.fonts["body"], 12, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            body,
            text="留空就用设置里的全局提示词；填了就以这份为准，作为 system 注入，不进对话历史。",
            bg=BG, fg=FAINT, font=(app.fonts["body"], 8), anchor="w",
            justify="left", wraplength=520,
        ).pack(fill="x", pady=(3, 10))

        wrap = tk.Frame(body, bg=PANEL_2, highlightthickness=1, highlightbackground=BORDER)
        wrap.pack(fill="both", expand=True)
        self.text = tk.Text(
            wrap, wrap="word", bg=PANEL_2, fg=TEXT, insertbackground=TEXT,
            bd=0, highlightthickness=0, padx=8, pady=6,
            font=(app.fonts["body"], 9),
        )
        self.text.pack(fill="both", expand=True)
        self.text.insert("1.0", str(session.get("prompt") or ""))

        row = tk.Frame(body, bg=BG)
        row.pack(fill="x", pady=(10, 0))
        app._make_button(row, "从文件导入", self._import, small=True, ghost=True).pack(side="left")
        app._make_button(row, "导出 (.md)", self._export, small=True, ghost=True).pack(side="left", padx=(6, 0))
        app._make_button(row, "清空", self._clear, small=True, ghost=True).pack(side="left", padx=(6, 0))
        app._make_button(row, "保存", self._save, accent=True, small=True).pack(side="right")
        app._make_button(row, "取消", self.destroy, small=True).pack(side="right", padx=(0, 6))

        self.status = tk.Label(row, text="", bg=BG, fg=FAINT, font=(app.fonts["body"], 8))
        self.status.pack(side="left", padx=(10, 0))

        self.bind("<Escape>", lambda _e: self.destroy())
        apply_native_titlebar(self)
        translate_tk_tree(self)

    def _import(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="导入提示词文件",
            filetypes=[
                ("Markdown 提示词", "*.md *.markdown"),
                ("提示词", "*.json *.txt *.yaml *.yml *.zip"),
                ("所有文件", "*.*"),
            ],
        )
        if not path:
            return
        try:
            prompt, name = extract_prompt(Path(path))
        except Exception as exc:
            messagebox.showerror("提示词导入失败", str(exc), parent=self)
            return
        self.text.delete("1.0", "end")
        self.text.insert("1.0", prompt)
        self.status.configure(text=f"已载入 {name}")

    def _export(self) -> None:
        text = self.text.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showinfo("没有提示词", "当前文本框是空的", parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="导出提示词",
            defaultextension=".md",
            initialfile="prompt.md",
            filetypes=[("Markdown", "*.md"), ("纯文本", "*.txt")],
        )
        if not path:
            return
        try:
            Path(path).write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("导出失败", str(exc), parent=self)
            return
        self.status.configure(text=f"已导出 {Path(path).name}")

    def _clear(self) -> None:
        self.text.delete("1.0", "end")
        self.status.configure(text="已清空，保存后使用全局提示词")

    def _save(self) -> None:
        prompt = self.text.get("1.0", "end-1c").strip()
        self.session["prompt"] = prompt
        if self.app.current and self.app.current.get("id") == self.session.get("id"):
            self.app.current["prompt"] = prompt
        if self.app._session_has_content(self.session):
            try:
                save_session(self.session)
            except OSError as exc:
                messagebox.showerror("保存失败", str(exc), parent=self)
                return
        self.app._log("PROMPT", f"session {self.session.get('id')} prompt={len(prompt)} chars")
        self.app._set_state("对话提示词已保存", AI)
        self.destroy()


class SettingsDialog(tk.Toplevel):
    def __init__(self, app: "BeaconApp"):
        super().__init__(app)
        self.app = app
        self.title("设置")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(640, 520)
        self.transient(app)
        self.grab_set()
        self._test_queue: queue.Queue | None = None
        self._fetch_queue: queue.Queue | None = None

        self.base_var = tk.StringVar(value=app.cfg["base_url"])
        self.key_var = tk.StringVar(value=app.cfg["api_key"])
        self.model_var = tk.StringVar(value=app.cfg["model"])
        self.tokens_var = tk.StringVar(value=str(app.cfg["max_tokens"]))
        self.temp_var = tk.DoubleVar(value=float(app.cfg["temperature"]))
        self.top_p_var = tk.DoubleVar(value=float(app.cfg.get("top_p", 1.0)))
        self.reasoning_var = tk.StringVar(
            value=str(app.cfg.get("reasoning_effort", "off"))
        )
        self.send_thinking_off_var = tk.BooleanVar(
            value=bool(app.cfg.get("send_thinking_off", False))
        )
        self.timeout_var = tk.StringVar(value=str(app.cfg["timeout"]))
        self.stream_var = tk.BooleanVar(value=bool(app.cfg["stream"]))
        self.show_thinking_var = tk.BooleanVar(
            value=bool(app.cfg.get("show_thinking", True))
        )
        self.console_var = tk.BooleanVar(
            value=bool(app.cfg.get("open_console", True))
        )
        self.show_key_var = tk.BooleanVar(value=False)
        self.preset_var = tk.StringVar()
        self.profile_var = tk.StringVar()
        self.profiles = copy.deepcopy(app.cfg.get("profiles", []))
        self.theme_var = tk.StringVar(
            value="浅色" if app.cfg.get("theme") == "light" else "深色"
        )
        self.language_var = tk.StringVar(
            value="English" if get_language() == "en" else "中文"
        )
        self.font_size_var = tk.StringVar(value=str(app.cfg.get("font_size", 10)))
        self.test_status_var = tk.StringVar(value="")
        self.model_status_var = tk.StringVar(
            value="可以手动填，也可以点「拉取列表」让服务端报个菜名。"
        )

        self._build()
        self._detect_preset()
        self._refresh_profiles()
        translate_tk_tree(self)
        translate_notebook(self.notebook)
        self.update_idletasks()
        width, height = 700, 780
        x = app.winfo_rootx() + max(0, (app.winfo_width() - width) // 2)
        y = app.winfo_rooty() + max(0, (app.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.update_idletasks()
        apply_native_titlebar(self)
        translate_tk_tree(self)
        self.after(200, lambda: apply_native_titlebar(self))
        self.after(80, lambda: self.base_entry.focus_set())
        self.after(120, lambda: self.settings_canvas.yview_moveto(0))


    def _build(self) -> None:
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)
        settings_page = tk.Frame(self.notebook, bg=BG)
        about_page = tk.Frame(self.notebook, bg=BG)
        self.notebook.add(settings_page, text="设置")
        self.notebook.add(about_page, text="关于")

        tk.Label(
            about_page, text=APP_NAME, bg=BG, fg=TEXT,
            font=(self.app.fonts["body"], 16, "bold"),
        ).pack(anchor="w", padx=28, pady=(28, 4))
        for line in (
            "制作人：Exusiai",
            "使用 DeepSeek Harness",
            "花费 75.8CNY 制作",
            "严禁商用",
            "",
            "感谢 FuCube 提供 API 支持",
            "fucu.be",
        ):
            tk.Label(
                about_page, text=line, bg=BG, fg=MUTED,
                font=(self.app.fonts["body"], 10),
            ).pack(anchor="w", padx=28, pady=3)

        footer = tk.Frame(settings_page, bg=BG, padx=26, pady=10)
        footer.pack(fill="x", side="bottom")

        shell = tk.Frame(settings_page, bg=BG)
        shell.pack(fill="both", expand=True)
        self.settings_canvas = tk.Canvas(
            shell, bg=BG, bd=0, highlightthickness=0
        )
        self.settings_scroll = ttk.Scrollbar(
            shell, orient="vertical", command=self.settings_canvas.yview
        )
        self.settings_canvas.configure(yscrollcommand=self.settings_scroll.set)
        self.settings_canvas.pack(side="left", fill="both", expand=True)
        self.settings_scroll.pack(side="right", fill="y")

        outer = tk.Frame(self.settings_canvas, bg=BG, padx=26, pady=20)
        self._settings_window = self.settings_canvas.create_window(
            (0, 0), window=outer, anchor="nw"
        )
        outer.bind("<Configure>", self._on_settings_content)
        self.settings_canvas.bind("<Configure>", self._on_settings_canvas)
        for widget in (self, self.settings_canvas, outer):
            widget.bind("<MouseWheel>", self._on_settings_wheel)
            widget.bind("<Button-4>", self._on_settings_wheel)
            widget.bind("<Button-5>", self._on_settings_wheel)

        tk.Label(
            outer,
            text="接口与生成参数",
            bg=BG,
            fg=CHAT_TITLE,
            font=(self.app.fonts["body"], 14, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            outer,
            text="OpenAI 兼容接口。max_tokens 只管单次回复，聊天历史默认全部发送，不设上下文上限。",
            bg=BG,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
            anchor="w",
            justify="left",
            wraplength=560,
        ).pack(fill="x", pady=(3, 14))

        self._section(outer, "配置档案")
        profile_row = tk.Frame(outer, bg=BG)
        profile_row.pack(fill="x", pady=(6, 4))
        tk.Label(
            profile_row, text="档案", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=8, anchor="w",
        ).pack(side="left")
        self.profile_box = ttk.Combobox(
            profile_row,
            textvariable=self.profile_var,
            values=[],
            state="readonly",
            style="Dark.TCombobox",
            font=(self.app.fonts["body"], 9),
        )
        self.profile_box.pack(side="left", fill="x", expand=True)
        for text, command in (
            ("载入", self._load_profile),
            ("另存为", self._save_profile),
            ("删除", self._delete_profile),
        ):
            self.app._make_button(
                profile_row, text, command, small=True, ghost=True
            ).pack(side="left", padx=(4, 0))
        tk.Label(
            outer,
            text="每套档案含接口、Key、模型和生成参数；载入后点下面的保存生效",
            bg=BG,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self._section(outer, "服务")
        preset_row = tk.Frame(outer, bg=BG)
        preset_row.pack(fill="x", pady=(6, 8))
        tk.Label(
            preset_row,
            text="预设",
            bg=BG,
            fg=MUTED,
            font=(self.app.fonts["body"], 9),
            width=8,
            anchor="w",
        ).pack(side="left")
        preset_box = ttk.Combobox(
            preset_row,
            textvariable=self.preset_var,
            values=list(PROVIDER_PRESETS.keys()) + ["自定义"],
            state="readonly",
            style="Dark.TCombobox",
            font=(self.app.fonts["body"], 9),
        )
        preset_box.pack(side="left", fill="x", expand=True)
        preset_box.bind("<<ComboboxSelected>>", self._apply_preset)

        self.base_entry = self._entry_row(outer, "接口地址", self.base_var)
        self.base_entry.configure(justify="left")

        key_row = tk.Frame(outer, bg=BG)
        key_row.pack(fill="x", pady=4)
        tk.Label(
            key_row, text="API Key", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=8, anchor="w",
        ).pack(side="left")
        self.key_entry = tk.Entry(
            key_row,
            textvariable=self.key_var,
            show="•",
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=(self.app.fonts["mono"], 9),
        )
        self.key_entry.pack(side="left", fill="x", expand=True, ipady=6)
        tk.Checkbutton(
            key_row,
            text="显示",
            variable=self.show_key_var,
            command=self._toggle_key,
            bg=BG,
            fg=MUTED,
            activebackground=BG,
            activeforeground=TEXT,
            selectcolor=PANEL_2,
            bd=0,
            highlightthickness=0,
            font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(8, 0))

        model_row = tk.Frame(outer, bg=BG)
        model_row.pack(fill="x", pady=4)
        tk.Label(
            model_row, text="模型", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=8, anchor="w",
        ).pack(side="left")
        values = list(dict.fromkeys([*self.app.known_models, self.model_var.get()]))
        self.model_box = ttk.Combobox(
            model_row,
            textvariable=self.model_var,
            values=values,
            state="normal",
            style="Dark.TCombobox",
            font=(self.app.fonts["mono"], 9),
        )
        self.model_box.pack(side="left", fill="x", expand=True)
        self.fetch_btn = self.app._make_button(
            model_row, "拉取列表", self._fetch_models, small=True
        )
        self.fetch_btn.pack(side="left", padx=(6, 0))
        self.model_status = tk.Label(
            outer,
            textvariable=self.model_status_var,
            bg=BG,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
            anchor="w",
            justify="left",
        )
        self.model_status.pack(fill="x", pady=(1, 0))

        self._section(outer, "生成")
        numbers = tk.Frame(outer, bg=BG)
        numbers.pack(fill="x", pady=(6, 4))

        tokens_box = tk.Frame(numbers, bg=BG)
        tokens_box.pack(side="left", fill="x", expand=True)
        tk.Label(
            tokens_box, text="最大 tokens", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), anchor="w",
        ).pack(fill="x")
        tokens_entry = tk.Entry(
            tokens_box,
            textvariable=self.tokens_var,
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=(self.app.fonts["mono"], 9),
        )
        tokens_entry.pack(fill="x", ipady=6, pady=(3, 0), padx=(0, 12))
        tk.Label(
            tokens_box,
            text="只限制单次回复，不裁剪聊天上下文",
            bg=BG,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
            anchor="w",
        ).pack(fill="x", pady=(3, 0))

        timeout_box = tk.Frame(numbers, bg=BG)
        timeout_box.pack(side="left")
        tk.Label(
            timeout_box, text="超时（秒）", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), anchor="w", width=10,
        ).pack(fill="x")
        timeout_entry = tk.Entry(
            timeout_box,
            textvariable=self.timeout_var,
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=(self.app.fonts["mono"], 9),
            width=10,
        )
        timeout_entry.pack(fill="x", ipady=6, pady=(3, 0))

        temp_row = tk.Frame(outer, bg=BG)
        temp_row.pack(fill="x", pady=(8, 2))
        tk.Label(
            temp_row, text="温度", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=8, anchor="w",
        ).pack(side="left")
        self.temp_scale = tk.Scale(
            temp_row,
            variable=self.temp_var,
            from_=0,
            to=2,
            resolution=0.1,
            orient="horizontal",
            showvalue=0,
            length=380,
            bg=BG,
            fg=MUTED,
            troughcolor=PANEL_2,
            activebackground=ACCENT,
            highlightthickness=0,
            bd=0,
            sliderrelief="flat",
            sliderlength=18,
            width=8,
            command=self._update_temp_label,
        )
        self.temp_scale.pack(side="left", fill="x", expand=True)
        self.temp_scale.bind("<MouseWheel>", self._on_temp_wheel)
        self.temp_scale.bind("<Button-4>", self._on_temp_wheel)
        self.temp_scale.bind("<Button-5>", self._on_temp_wheel)
        self.temp_label = tk.Label(
            temp_row, text=f"{self.temp_var.get():.1f}", bg=BG, fg=TEXT,
            font=(self.app.fonts["mono"], 9), width=4, anchor="e",
        )
        self.temp_label.pack(side="left")
        tk.Label(
            outer,
            text="低一点像个会计，高一点像个喝多了的诗人。滚轮也能调。",
            bg=BG,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        top_p_row = tk.Frame(outer, bg=BG)
        top_p_row.pack(fill="x", pady=(2, 2))
        tk.Label(
            top_p_row, text="Top P", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=8, anchor="w",
        ).pack(side="left")
        self.top_p_scale = tk.Scale(
            top_p_row,
            variable=self.top_p_var,
            from_=0,
            to=1,
            resolution=0.05,
            orient="horizontal",
            showvalue=0,
            length=380,
            bg=BG,
            fg=MUTED,
            troughcolor=PANEL_2,
            activebackground=ACCENT,
            highlightthickness=0,
            bd=0,
            sliderrelief="flat",
            sliderlength=18,
            width=8,
            command=self._update_top_p_label,
        )
        self.top_p_scale.pack(side="left", fill="x", expand=True)
        self.top_p_scale.bind("<MouseWheel>", self._on_top_p_wheel)
        self.top_p_scale.bind("<Button-4>", self._on_top_p_wheel)
        self.top_p_scale.bind("<Button-5>", self._on_top_p_wheel)
        self.top_p_label = tk.Label(
            top_p_row, text=f"{self.top_p_var.get():.2f}", bg=BG, fg=TEXT,
            font=(self.app.fonts["mono"], 9), width=4, anchor="e",
        )
        self.top_p_label.pack(side="left")
        tk.Label(
            outer,
            text="Top P 越小，回答越保守；一般留在 1.0 就行。",
            bg=BG,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        reasoning_row = tk.Frame(outer, bg=BG)
        reasoning_row.pack(fill="x", pady=(0, 8))
        tk.Label(
            reasoning_row, text="思考强度", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=8, anchor="w",
        ).pack(side="left")
        ttk.Combobox(
            reasoning_row,
            textvariable=self.reasoning_var,
            values=["off", "low", "medium", "high", "max"],
            state="readonly",
            width=10,
            style="Dark.TCombobox",
            font=(self.app.fonts["body"], 9),
        ).pack(side="left")
        tk.Label(
            reasoning_row,
            text="off 关闭；越靠右越费 token，具体支持看接口",
            bg=BG, fg=FAINT, font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(10, 0))

        thinking_row = tk.Frame(outer, bg=BG)
        thinking_row.pack(fill="x", pady=(0, 8))
        tk.Checkbutton(
            thinking_row,
            text="Off 时向接口声明 enable_thinking=false",
            variable=self.send_thinking_off_var,
            bg=BG, fg=TEXT, activebackground=BG, activeforeground=TEXT,
            selectcolor=PANEL_2, bd=0, highlightthickness=0,
            font=(self.app.fonts["body"], 9),
        ).pack(side="left")
        tk.Label(
            thinking_row,
            text="只有部分接口认这个字段；默认不发送，避免中转报 400",
            bg=BG, fg=FAINT, font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(10, 0))

        prompt_head = tk.Frame(outer, bg=BG)
        prompt_head.pack(fill="x", pady=(2, 3))
        tk.Label(
            prompt_head, text="系统提示词", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), anchor="w",
        ).pack(side="left")
        self.app._make_button(
            prompt_head, "导入提示词（.md/.json/…）", self._import_prompt,
            small=True, ghost=True,
        ).pack(side="right")
        self.app._make_button(
            prompt_head, "导出提示词 (.md)", self._export_prompt,
            small=True, ghost=True,
        ).pack(side="right", padx=(0, 4))
        prompt_wrap = tk.Frame(
            outer, bg=PANEL_2, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        prompt_wrap.pack(fill="both", expand=True)
        self.prompt_text = tk.Text(
            prompt_wrap,
            height=5,
            wrap="word",
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            bd=0,
            highlightthickness=0,
            padx=8,
            pady=6,
            font=(self.app.fonts["body"], 9),
        )
        self.prompt_text.pack(fill="both", expand=True)
        self.prompt_text.insert("1.0", self.app.cfg["system_prompt"])

        option_row = tk.Frame(outer, bg=BG)
        option_row.pack(fill="x", pady=(10, 4))
        tk.Checkbutton(
            option_row,
            text="流式输出（边生成边显示）",
            variable=self.stream_var,
            bg=BG,
            fg=TEXT,
            activebackground=BG,
            activeforeground=TEXT,
            selectcolor=PANEL_2,
            bd=0,
            highlightthickness=0,
            font=(self.app.fonts["body"], 9),
        ).pack(side="left")
        tk.Label(
            option_row, text="关掉之后要等整段生成完才一次性出现", bg=BG,
            fg=FAINT, font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(10, 0))

        self._section(outer, "显示")
        display_row = tk.Frame(outer, bg=BG)
        display_row.pack(fill="x", pady=(2, 2))
        tk.Checkbutton(
            display_row,
            text="在对话里显示思考内容",
            variable=self.show_thinking_var,
            bg=BG,
            fg=TEXT,
            activebackground=BG,
            activeforeground=TEXT,
            selectcolor=PANEL_2,
            bd=0,
            highlightthickness=0,
            font=(self.app.fonts["body"], 9),
        ).pack(side="left")
        tk.Label(
            display_row,
            text="关掉只是不显示，思考内容仍会存进会话文件",
            bg=BG,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(10, 0))

        look_row = tk.Frame(outer, bg=BG)
        look_row.pack(fill="x", pady=(6, 2))
        tk.Label(
            look_row, text="主题", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=8, anchor="w",
        ).pack(side="left")
        ttk.Combobox(
            look_row,
            textvariable=self.theme_var,
            values=["深色", "浅色"],
            state="readonly",
            width=8,
            style="Dark.TCombobox",
            font=(self.app.fonts["body"], 9),
        ).pack(side="left")
        tk.Label(
            look_row, text="重启后生效", bg=BG, fg=FAINT,
            font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(8, 0))
        tk.Label(
            look_row, text="字号", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=6, anchor="e",
        ).pack(side="left", padx=(20, 4))
        tk.Spinbox(
            look_row,
            from_=9,
            to=14,
            width=4,
            textvariable=self.font_size_var,
            bg=PANEL_2,
            fg=TEXT,
            buttonbackground=PANEL_2,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=(self.app.fonts["mono"], 9),
        ).pack(side="left")
        tk.Label(
            look_row, text="重启后生效", bg=BG, fg=FAINT,
            font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(8, 0))

        language_row = tk.Frame(outer, bg=BG)
        language_row.pack(fill="x", pady=(4, 2))
        tk.Label(
            language_row, text="语言", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=8, anchor="w",
        ).pack(side="left")
        ttk.Combobox(
            language_row,
            textvariable=self.language_var,
            values=["中文", "English"],
            state="readonly",
            width=10,
            style="Dark.TCombobox",
            font=(self.app.fonts["body"], 9),
        ).pack(side="left")
        tk.Label(
            language_row, text="切换后立即应用到界面", bg=BG, fg=FAINT,
            font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(10, 0))

        console_row = tk.Frame(outer, bg=BG)
        console_row.pack(fill="x", pady=(4, 2))
        tk.Checkbutton(
            console_row,
            text="启动时打开 Agent Next 控制台",
            variable=self.console_var,
            bg=BG,
            fg=TEXT,
            activebackground=BG,
            activeforeground=TEXT,
            selectcolor=PANEL_2,
            bd=0,
            highlightthickness=0,
            font=(self.app.fonts["body"], 9),
        ).pack(side="left")
        tk.Label(
            console_row,
            text="PowerShell 实时跟读本次运行的请求、回复和错误",
            bg=BG,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(10, 0))
        self.app._make_button(
            console_row, "现在打开", self.app.launch_console, small=True, ghost=True
        ).pack(side="right")

        self._section(outer, "数据")
        data_row = tk.Frame(outer, bg=BG)
        data_row.pack(fill="x", pady=(4, 2))
        for text, command in (
            ("打开数据目录", self._open_data_dir),
            ("导出配置", self._export_config),
            ("导入配置", self._import_config),
            ("PY 检测", self._python_check),
        ):
            self.app._make_button(
                data_row, text, command, small=True, ghost=True
            ).pack(side="left", padx=(0, 4))
        tk.Label(
            outer,
            text="配置在 data/config.json。Windows 下 API Key 用 DPAPI 加密，导出的配置仍是明文。",
            bg=BG,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
            anchor="w",
            justify="left",
            wraplength=600,
        ).pack(fill="x", pady=(4, 0))

        self.test_btn = self.app._make_button(
            footer, "测试连接", self._test_connection, small=True
        )
        self.test_btn.pack(side="left")
        self.test_status = tk.Label(
            footer,
            textvariable=self.test_status_var,
            bg=BG,
            fg=MUTED,
            font=(self.app.fonts["body"], 8),
            anchor="w",
            wraplength=260,
            justify="left",
        )
        self.test_status.pack(side="left", padx=(10, 0), fill="x", expand=True)
        self.app._make_button(
            footer, "保存", self._save, accent=True, small=True
        ).pack(side="right", padx=(8, 0))
        self.app._make_button(
            footer, "取消", self.destroy, small=True
        ).pack(side="right")

    def _on_settings_content(self, _event=None) -> None:
        self.settings_canvas.configure(
            scrollregion=self.settings_canvas.bbox("all")
        )

    def _on_settings_canvas(self, event) -> None:
        self.settings_canvas.itemconfigure(self._settings_window, width=event.width)

    def _on_settings_wheel(self, event) -> str:
        if getattr(event, "num", None) == 4:
            steps = -3
        elif getattr(event, "num", None) == 5:
            steps = 3
        else:
            delta = int(getattr(event, "delta", 0))
            if delta == 0:
                return "break"
            steps = -3 if delta > 0 else 3
        self.settings_canvas.yview_scroll(steps, "units")
        return "break"

    def _section(self, parent: tk.Misc, title: str) -> None:
        row = tk.Frame(parent, bg=BG)
        row.pack(fill="x", pady=(8, 2))
        tk.Label(
            row, text=title, bg=BG, fg=ACCENT,
            font=(self.app.fonts["body"], 8, "bold"), anchor="w",
        ).pack(side="left")
        tk.Frame(row, bg=BORDER, height=1).pack(
            side="left", fill="x", expand=True, padx=(8, 0)
        )

    def _entry_row(self, parent: tk.Misc, label: str, variable: tk.StringVar) -> tk.Entry:
        row = tk.Frame(parent, bg=BG)
        row.pack(fill="x", pady=4)
        tk.Label(
            row, text=label, bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9), width=8, anchor="w",
        ).pack(side="left")
        entry = tk.Entry(
            row,
            textvariable=variable,
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=(self.app.fonts["mono"], 9),
        )
        entry.pack(side="left", fill="x", expand=True, ipady=6)
        return entry


    def _toggle_key(self) -> None:
        self.key_entry.configure(show="" if self.show_key_var.get() else "•")

    def _update_temp_label(self, _value=None) -> None:
        self.temp_label.configure(text=f"{self.temp_var.get():.1f}")

    def _update_top_p_label(self, _value=None) -> None:
        self.top_p_label.configure(text=f"{self.top_p_var.get():.2f}")

    def _on_top_p_wheel(self, event) -> str:
        if getattr(event, "num", None) == 4:
            step = 0.05
        elif getattr(event, "num", None) == 5:
            step = -0.05
        else:
            delta = int(getattr(event, "delta", 0))
            if delta == 0:
                return "break"
            step = 0.05 if delta > 0 else -0.05
        value = round(max(0.0, min(1.0, self.top_p_var.get() + step)), 2)
        self.top_p_var.set(value)
        self._update_top_p_label()
        return "break"

    def _on_temp_wheel(self, event) -> str:
        """温度滑块也吃滚轮。

        往上是热，往下是冷，跟拧收音机音量一个直觉。
        """
        if getattr(event, "num", None) == 4:
            step = 0.1
        elif getattr(event, "num", None) == 5:
            step = -0.1
        else:
            delta = int(getattr(event, "delta", 0))
            if delta == 0:
                return "break"
            step = 0.1 if delta > 0 else -0.1
        value = round(max(0.0, min(2.0, self.temp_var.get() + step)), 1)
        self.temp_var.set(value)
        self._update_temp_label()
        return "break"

    def _detect_preset(self) -> None:
        base = self.base_var.get().rstrip("/")
        model = self.model_var.get()
        for name, preset in PROVIDER_PRESETS.items():
            if preset["base_url"].rstrip("/") == base and preset["model"] == model:
                self.preset_var.set(name)
                return
        self.preset_var.set("自定义")

    def _apply_preset(self, _event=None) -> None:
        preset = PROVIDER_PRESETS.get(self.preset_var.get())
        if not preset:
            return
        self.base_var.set(preset["base_url"])
        self.model_var.set(preset["model"])


    def _refresh_profiles(self, select: str | None = None) -> None:
        names = [str(p.get("name") or "未命名配置") for p in self.profiles]
        self.profile_box.configure(values=names)
        if select and select in names:
            self.profile_var.set(select)
        elif names and self.profile_var.get() not in names:
            self.profile_var.set(names[0])
        elif not names:
            self.profile_var.set("")

    def _fill_form(self, cfg: dict) -> None:
        self.base_var.set(cfg.get("base_url", ""))
        self.key_var.set(cfg.get("api_key", ""))
        self.model_var.set(cfg.get("model", ""))
        self.tokens_var.set(str(cfg.get("max_tokens", 4096)))
        self.temp_var.set(float(cfg.get("temperature", 0.7)))
        self.top_p_var.set(float(cfg.get("top_p", 1.0)))
        self.reasoning_var.set(str(cfg.get("reasoning_effort", "off")))
        self.send_thinking_off_var.set(bool(cfg.get("send_thinking_off", False)))
        self.timeout_var.set(str(cfg.get("timeout", 120)))
        self.stream_var.set(bool(cfg.get("stream", True)))
        self.show_thinking_var.set(bool(cfg.get("show_thinking", True)))
        self.console_var.set(bool(cfg.get("open_console", True)))
        self.theme_var.set("浅色" if cfg.get("theme") == "light" else "深色")
        self.language_var.set("English" if cfg.get("language", "zh") == "en" else "中文")
        self.font_size_var.set(str(cfg.get("font_size", 10)))
        self.prompt_text.delete("1.0", "end")
        self.prompt_text.insert("1.0", str(cfg.get("system_prompt", "")))
        self._update_temp_label()
        self._update_top_p_label()
        self._detect_preset()

    def _load_profile(self) -> None:
        name = self.profile_var.get()
        profile = next(
            (p for p in self.profiles if str(p.get("name")) == name), None
        )
        if not profile:
            return
        self._fill_form(profile)
        self.test_status.configure(fg=AI)
        self.test_status_var.set(f"已载入「{name}」，点保存生效")

    def _save_profile(self) -> None:
        name = simpledialog.askstring(
            "保存配置档案",
            "给这套配置起个名字：",
            initialvalue=self.profile_var.get() or "新配置",
            parent=self,
        )
        if not name or not name.strip():
            return
        name = name.strip()[:40]
        data = self._collect()
        data.pop("profiles", None)
        data["name"] = name
        self.profiles = [
            p for p in self.profiles if str(p.get("name")) != name
        ]
        self.profiles.append(data)
        self._refresh_profiles(select=name)
        self.test_status.configure(fg=AI)
        self.test_status_var.set(f"档案「{name}」已加入，点保存才会写盘")

    def _delete_profile(self) -> None:
        name = self.profile_var.get()
        if not name:
            return
        if not messagebox.askyesno(
            "删除档案", f"从列表里删掉「{name}」？", parent=self
        ):
            return
        self.profiles = [
            p for p in self.profiles if str(p.get("name")) != name
        ]
        self._refresh_profiles()
        self.test_status.configure(fg=MUTED)
        self.test_status_var.set("档案已从列表移除，点保存生效")


    def _collect(self) -> dict:
        return {
            "base_url": self.base_var.get().strip(),
            "api_key": self.key_var.get().strip(),
            "model": self.model_var.get().strip(),
            "max_tokens": self.tokens_var.get().strip(),
            "temperature": self.temp_var.get(),
            "top_p": self.top_p_var.get(),
            "reasoning_effort": self.reasoning_var.get(),
            "send_thinking_off": bool(self.send_thinking_off_var.get()),
            "show_thinking": bool(self.show_thinking_var.get()),
            "open_console": bool(self.console_var.get()),
            "theme": "light" if self.theme_var.get() == "浅色" else "dark",
            "language": "en" if self.language_var.get() == "English" else "zh",
            "font_size": self.font_size_var.get().strip(),
            "profiles": copy.deepcopy(self.profiles),
            "system_prompt": self.prompt_text.get("1.0", "end-1c").strip(),
            "stream": bool(self.stream_var.get()),
            "timeout": self.timeout_var.get().strip(),
        }

    def _validated(self) -> dict:
        data = self._collect()
        if not re.match(r"^https?://", data["base_url"]):
            raise ValueError("接口地址要以 http:// 或 https:// 开头。")
        if not data["model"]:
            raise ValueError("模型名不能空着，服务端不知道你想找谁。")
        try:
            tokens = parse_token_count(data["max_tokens"])
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        if not 1 <= tokens <= 1_048_576:
            raise ValueError("最大 tokens 得在 1 到 1048576 之间。")
        try:
            temperature = float(data["temperature"])
        except (TypeError, ValueError):
            raise ValueError("温度得是个数字。")
        if not 0.0 <= temperature <= 2.0:
            raise ValueError("温度得在 0 到 2 之间，再高就真成醉汉了。")
        try:
            top_p = float(data["top_p"])
        except (TypeError, ValueError):
            raise ValueError("Top P 得是个数字。")
        if not 0.0 <= top_p <= 1.0:
            raise ValueError("Top P 得在 0 到 1 之间。")
        try:
            timeout = int(float(data["timeout"]))
        except (TypeError, ValueError):
            raise ValueError("超时得是个整数，单位是秒。")
        if not 5 <= timeout <= 3600:
            raise ValueError("超时得在 5 到 3600 秒之间。")

        cfg = sanitize_config(
            {
                **data,
                "max_tokens": tokens,
                "temperature": temperature,
                "top_p": top_p,
                "timeout": timeout,
            }
        )
        return cfg

    def _save(self) -> None:
        try:
            cfg = self._validated()
        except ValueError as exc:
            messagebox.showerror("设置有问题", str(exc), parent=self)
            return
        self.app.apply_config(cfg)
        self.destroy()

    def _open_data_dir(self) -> None:
        folder = CONFIG_PATH.parent
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if sys.platform == "win32":
                os.startfile(str(folder))
            else:
                webbrowser.open(folder.as_uri())
        except OSError as exc:
            messagebox.showerror("打不开目录", str(exc), parent=self)

    def _python_check(self) -> None:
        report = python_environment_report()
        self.app._log("ENV", report)
        messagebox.showinfo("Python 环境检测", report, parent=self)

    def _import_prompt(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="导入提示词文件",
            filetypes=[
                ("Markdown 提示词", "*.md *.markdown"),
                ("提示词", "*.json *.txt *.yaml *.yml *.zip"),
                ("所有文件", "*.*"),
            ],
        )
        if not path:
            return
        try:
            prompt, name = extract_prompt(Path(path))
        except Exception as exc:
            messagebox.showerror("提示词导入失败", str(exc), parent=self)
            return
        self.prompt_text.delete("1.0", "end")
        self.prompt_text.insert("1.0", prompt)
        self.test_status.configure(fg=AI)
        self.test_status_var.set(f"已注入提示词：{name}")
        self.app._log("PROMPT", f"imported {name} from {path}")

    def _export_prompt(self) -> None:
        text = self.prompt_text.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showinfo("没有提示词", "系统提示词是空的", parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="导出提示词",
            defaultextension=".md",
            initialfile="prompt.md",
            filetypes=[("Markdown", "*.md"), ("纯文本", "*.txt")],
        )
        if not path:
            return
        try:
            Path(path).write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("导出失败", str(exc), parent=self)
            return
        self.test_status.configure(fg=AI)
        self.test_status_var.set(f"提示词已导出到 {Path(path).name}")

    def _export_config(self) -> None:
        try:
            cfg = self._validated()
        except ValueError as exc:
            messagebox.showerror("设置有问题", str(exc), parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="导出配置",
            defaultextension=".json",
            initialfile="agent-next-config.json",
            filetypes=[("JSON", "*.json")],
        )
        if not path:
            return
        try:
            Path(path).write_text(
                json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            messagebox.showerror("导出失败", str(exc), parent=self)
            return
        self.test_status.configure(fg=AI)
        self.test_status_var.set("配置已导出（含明文 Key，注意保管）")

    def _import_config(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="导入配置",
            filetypes=[("JSON", "*.json"), ("所有文件", "*.*")],
        )
        if not path:
            return
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
            cfg = sanitize_config(raw)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            messagebox.showerror("导入失败", str(exc), parent=self)
            return
        self.base_var.set(cfg["base_url"])
        self.key_var.set(cfg["api_key"])
        self.model_var.set(cfg["model"])
        self.tokens_var.set(str(cfg["max_tokens"]))
        self.temp_var.set(float(cfg["temperature"]))
        self.top_p_var.set(float(cfg.get("top_p", 1.0)))
        self.reasoning_var.set(str(cfg.get("reasoning_effort", "off")))
        self.send_thinking_off_var.set(bool(cfg.get("send_thinking_off", False)))
        self._update_top_p_label()
        self.timeout_var.set(str(cfg["timeout"]))
        self.stream_var.set(bool(cfg["stream"]))
        self.show_thinking_var.set(bool(cfg.get("show_thinking", True)))
        self.console_var.set(bool(cfg.get("open_console", True)))
        self.theme_var.set("浅色" if cfg.get("theme") == "light" else "深色")
        self.language_var.set("English" if cfg.get("language", "zh") == "en" else "中文")
        self.font_size_var.set(str(cfg.get("font_size", 10)))
        self.prompt_text.delete("1.0", "end")
        self.prompt_text.insert("1.0", cfg.get("system_prompt", ""))
        self.profiles = copy.deepcopy(cfg.get("profiles", []))
        self._refresh_profiles()
        self._detect_preset()
        self.test_status.configure(fg=AI)
        self.test_status_var.set("配置已载入，点「保存」生效")

    def _connection_config(self) -> dict:
        """只校验跟连接有关的字段。

        拉模型列表时还没选定模型呢，不能拿保存那套校验卡自己。
        """
        base = self.base_var.get().strip()
        if not re.match(r"^https?://", base):
            raise ValueError("接口地址要以 http:// 或 https:// 开头。")
        try:
            timeout = int(float(self.timeout_var.get().strip() or 120))
        except (TypeError, ValueError):
            timeout = 120
        return sanitize_config(
            {
                "base_url": base,
                "api_key": self.key_var.get().strip(),
                "model": self.model_var.get().strip() or "unknown",
                "max_tokens": 1,
                "temperature": self.temp_var.get(),
                "top_p": self.top_p_var.get(),
                "reasoning_effort": self.reasoning_var.get(),
                "send_thinking_off": bool(self.send_thinking_off_var.get()),
                "show_thinking": bool(self.show_thinking_var.get()),
                "system_prompt": "",
                "stream": True,
                "timeout": max(5, min(3600, timeout)),
            }
        )

    def _fetch_models(self) -> None:
        try:
            cfg = self._connection_config()
        except ValueError as exc:
            messagebox.showerror("设置有问题", str(exc), parent=self)
            return
        self.fetch_btn.configure(state="disabled", text="拉取中…")
        self.model_status.configure(fg=MUTED)
        self.model_status_var.set("正在问服务端都有哪些模型…")
        result_queue: queue.Queue = queue.Queue()
        self._fetch_queue = result_queue

        def worker() -> None:
            try:
                result_queue.put(("ok", ChatClient(cfg, logger=self.app.logger).list_models()))
            except ApiError as exc:
                result_queue.put(("error", str(exc)))
            except Exception as exc:
                result_queue.put(("error", f"没料到的问题：{exc}"))

        threading.Thread(target=worker, daemon=True).start()
        self._poll_fetch(result_queue)

    def _poll_fetch(self, result_queue: queue.Queue) -> None:
        if not self.winfo_exists():
            return
        try:
            kind, payload = result_queue.get_nowait()
        except queue.Empty:
            self.after(120, lambda: self._poll_fetch(result_queue))
            return

        self.fetch_btn.configure(state="normal", text="拉取列表")
        if kind != "ok":
            self.model_status.configure(fg=DANGER)
            self.model_status_var.set("拉取失败，详情见弹窗")
            messagebox.showerror("拉取模型列表失败", str(payload), parent=self)
            return

        models = list(payload)
        current = self.model_var.get().strip()
        values = list(dict.fromkeys(models + ([current] if current else [])))
        self.model_box.configure(values=values)
        self.app.remember_models(models)
        if not current and models:
            self.model_var.set(models[0])
        self.model_status.configure(fg=AI)
        self.model_status_var.set(
            f"找到 {len(models)} 个模型，点下拉框挑一个；挑完别忘了保存。"
        )

    def _test_connection(self) -> None:
        try:
            cfg = self._validated()
        except ValueError as exc:
            messagebox.showerror("设置有问题", str(exc), parent=self)
            return
        self.test_btn.configure(state="disabled", text="测试中…")
        self.test_status_var.set("正在敲门…")
        self.test_status.configure(fg=MUTED)
        result_queue: queue.Queue = queue.Queue()
        self._test_queue = result_queue

        def worker() -> None:
            try:
                result_queue.put(("ok", ChatClient(cfg, logger=self.app.logger).ping()))
            except ApiError as exc:
                result_queue.put(("error", str(exc)))
            except Exception as exc:
                result_queue.put(("error", f"没料到的问题：{exc}"))

        threading.Thread(target=worker, daemon=True).start()
        self._poll_test(result_queue)

    def _poll_test(self, result_queue: queue.Queue) -> None:
        if not self.winfo_exists():
            return
        try:
            kind, message = result_queue.get_nowait()
        except queue.Empty:
            self.after(120, lambda: self._poll_test(result_queue))
            return

        self.test_btn.configure(state="normal", text="测试连接")
        if kind == "ok":
            self.test_status.configure(fg=AI)
            self.test_status_var.set(f"通了，它说：{truncate_text(message, 40)}")
        else:
            self.test_status.configure(fg=DANGER)
            self.test_status_var.set("没通，详情见弹窗")
            messagebox.showerror("连接失败", message, parent=self)



class ModelPickerDialog(tk.Toplevel):
    """比下拉框多一点存在感的模型配置。

    只换模型名；Base URL、Key、单次上限这些还归完整设置管。
    """

    def __init__(self, app: "BeaconApp"):
        super().__init__(app)
        self.app = app
        self.title("模型配置")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(520, 540)
        self.transient(app)
        self.grab_set()
        self._fetch_queue: queue.Queue | None = None
        self.models: list[str] = []
        self.filtered: list[str] = []
        self.search_var = tk.StringVar()
        self.manual_var = tk.StringVar()
        self.status_var = tk.StringVar(value="双击列表项，或者手动输入模型名。")
        self._build()
        self.update_idletasks()
        width, height = 580, 620
        x = app.winfo_rootx() + max(0, (app.winfo_width() - width) // 2)
        y = app.winfo_rooty() + max(0, (app.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.search_var.trace_add("write", lambda *_a: self._refresh_list())
        self._load_models()
        apply_native_titlebar(self)
        translate_tk_tree(self)
        self.after(200, lambda: apply_native_titlebar(self))
        self.after(80, lambda: self.search_entry.focus_set())

    def _build(self) -> None:
        header = tk.Frame(self, bg=PANEL)
        header.pack(fill="x")
        tk.Label(
            header, text="模型配置", bg=PANEL, fg=TEXT,
            font=(self.app.fonts["body"], 13, "bold"), anchor="w",
        ).pack(fill="x", padx=22, pady=(14, 0))
        tk.Label(
            header,
            text="换的是模型名，接口和 Key 留在原地。",
            bg=PANEL,
            fg=FAINT,
            font=(self.app.fonts["body"], 8),
            anchor="w",
        ).pack(fill="x", padx=22, pady=(2, 12))

        body = tk.Frame(self, bg=BG, padx=22, pady=16)
        body.pack(fill="both", expand=True)

        card = tk.Frame(
            body, bg=PANEL_2, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        card.pack(fill="x", pady=(0, 14))
        inner = tk.Frame(card, bg=PANEL_2)
        inner.pack(fill="x", padx=14, pady=10)
        tk.Label(
            inner, text="当前使用", bg=PANEL_2, fg=FAINT,
            font=(self.app.fonts["body"], 7), anchor="w",
        ).pack(fill="x")
        self.current_label = tk.Label(
            inner, text=self.app.cfg["model"], bg=PANEL_2, fg=ACCENT,
            font=(self.app.fonts["mono"], 12, "bold"), anchor="w",
        )
        self.current_label.pack(fill="x", pady=(1, 2))
        self.endpoint_label = tk.Label(
            inner,
            text=f"接口  {truncate_text(self.app.cfg['base_url'], 62)}",
            bg=PANEL_2,
            fg=FAINT,
            font=(self.app.fonts["mono"], 7),
            anchor="w",
        )
        self.endpoint_label.pack(fill="x")

        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", pady=(0, 4))
        tk.Label(
            head, text="可用模型", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9, "bold"),
        ).pack(side="left")
        self.count_label = tk.Label(
            head, text="", bg=BG, fg=FAINT,
            font=(self.app.fonts["body"], 8),
        )
        self.count_label.pack(side="left", padx=(8, 0))
        self.fetch_btn = self.app._make_button(
            head, "从接口拉取", self._fetch, small=True, ghost=True
        )
        self.fetch_btn.pack(side="right")

        search_wrap = tk.Frame(
            body, bg=PANEL_2, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        search_wrap.pack(fill="x", pady=(4, 6))
        tk.Label(
            search_wrap, text="搜索", bg=PANEL_2, fg=FAINT,
            font=(self.app.fonts["body"], 8),
        ).pack(side="left", padx=(8, 4), pady=6)
        self.search_entry = tk.Entry(
            search_wrap,
            textvariable=self.search_var,
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=0,
            font=(self.app.fonts["mono"], 8),
        )
        self.search_entry.pack(side="left", fill="x", expand=True, ipady=6)
        clear_btn = tk.Label(
            search_wrap, text="×", bg=PANEL_2, fg=FAINT,
            font=(self.app.fonts["body"], 10), cursor="hand2", padx=8,
        )
        clear_btn.pack(side="right")
        clear_btn.bind("<Button-1>", lambda _e: self.search_var.set(""))

        list_wrap = tk.Frame(
            body, bg=PANEL_2, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        list_wrap.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(
            list_wrap,
            bg=PANEL_2,
            fg=TEXT,
            selectbackground=PANEL_3,
            selectforeground=TEXT,
            bd=0,
            relief="flat",
            highlightthickness=0,
            selectborderwidth=0,
            activestyle="none",
            exportselection=False,
            font=(self.app.fonts["mono"], 9),
            cursor="hand2",
        )
        scroll = ttk.Scrollbar(list_wrap, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        scroll.pack(side="right", fill="y", pady=4)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        self.listbox.bind("<Double-Button-1>", lambda _e: self._use_selected())
        self.listbox.bind("<Return>", lambda _e: self._use_selected())
        for widget in (self.listbox, self):
            widget.bind("<MouseWheel>", self._on_list_wheel)
            widget.bind("<Button-4>", self._on_list_wheel)
            widget.bind("<Button-5>", self._on_list_wheel)

        use_row = tk.Frame(body, bg=BG)
        use_row.pack(fill="x", pady=(8, 6))
        self.use_btn = self.app._make_button(
            use_row, "使用选中的模型", self._use_selected, small=True
        )
        self.use_btn.configure(state="disabled")
        self.use_btn.pack(side="left")

        manual = tk.Frame(body, bg=BG)
        manual.pack(fill="x", pady=(2, 6))
        tk.Label(
            manual, text="或手动输入", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 8),
        ).pack(side="left")
        manual_entry = tk.Entry(
            manual,
            textvariable=self.manual_var,
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=(self.app.fonts["mono"], 8),
        )
        manual_entry.pack(side="left", fill="x", expand=True, padx=(8, 6), ipady=5)
        manual_entry.bind("<Return>", lambda _e: self._use_manual())
        self.app._make_button(
            manual, "使用", self._use_manual, small=True
        ).pack(side="left")

        self.status = tk.Label(
            body, textvariable=self.status_var, bg=BG, fg=FAINT,
            font=(self.app.fonts["body"], 8), anchor="w",
        )
        self.status.pack(fill="x", pady=(0, 4))

        footer = tk.Frame(body, bg=BG)
        footer.pack(fill="x", side="bottom", pady=(4, 0))
        self.app._make_button(
            footer, "完整设置…", self._open_settings, small=True, ghost=True
        ).pack(side="left")
        self.app._make_button(
            footer, "关闭", self.destroy, small=True
        ).pack(side="right")


    def _load_models(self) -> None:
        self.models = list(dict.fromkeys([self.app.cfg["model"], *self.app.known_models]))
        self._refresh_list()

    def _refresh_list(self) -> None:
        needle = self.search_var.get().strip().lower()
        self.filtered = [
            name for name in self.models if not needle or needle in name.lower()
        ]
        self.listbox.delete(0, "end")
        current = self.app.cfg["model"]
        for name in self.filtered:
            prefix = "✓  " if name == current else "    "
            self.listbox.insert("end", prefix + name)
        self.count_label.configure(text=f"{len(self.filtered)} 个")
        self.use_btn.configure(state="disabled")
        self.use_btn.configure(text="使用选中的模型")

    def _on_select(self, _event=None) -> None:
        selection = self.listbox.curselection()
        if not selection:
            return
        name = self.filtered[selection[0]]
        self.use_btn.configure(state="normal", text=f"使用  {truncate_text(name, 24)}")

    def _on_list_wheel(self, event) -> str:
        if getattr(event, "num", None) == 4:
            steps = -3
        elif getattr(event, "num", None) == 5:
            steps = 3
        else:
            delta = int(getattr(event, "delta", 0))
            if delta == 0:
                return "break"
            steps = -3 if delta > 0 else 3
        self.listbox.yview_scroll(steps, "units")
        return "break"

    def _use_selected(self) -> None:
        selection = self.listbox.curselection()
        if not selection:
            return
        self._apply(self.filtered[selection[0]])

    def _use_manual(self) -> None:
        name = self.manual_var.get().strip()
        if not name:
            messagebox.showinfo("模型名是空的", "至少写一个模型名。", parent=self)
            return
        self._apply(name)

    def _apply(self, name: str) -> None:
        name = name.strip()
        if not name:
            return
        self.app._switch_model(name)
        self.current_label.configure(text=name)
        self.status.configure(fg=AI)
        self.status_var.set(f"已切换到 {truncate_text(name, 40)}")
        self.manual_var.set("")
        self._load_models()

    def _open_settings(self) -> None:
        self.destroy()
        self.app.open_settings()


    def _fetch(self) -> None:
        cfg = dict(self.app.cfg)
        self.fetch_btn.configure(state="disabled", text="拉取中…")
        self.status.configure(fg=MUTED)
        self.status_var.set("正在问服务端有哪些模型…")
        result_queue: queue.Queue = queue.Queue()
        self._fetch_queue = result_queue

        def worker() -> None:
            try:
                result_queue.put(("ok", ChatClient(cfg, logger=self.app.logger).list_models()))
            except ApiError as exc:
                result_queue.put(("error", str(exc)))
            except Exception as exc:
                result_queue.put(("error", f"没料到的问题：{exc}"))

        threading.Thread(target=worker, daemon=True).start()
        self._poll_fetch(result_queue)

    def _poll_fetch(self, result_queue: queue.Queue) -> None:
        if not self.winfo_exists():
            return
        try:
            kind, payload = result_queue.get_nowait()
        except queue.Empty:
            self.after(120, lambda: self._poll_fetch(result_queue))
            return
        self.fetch_btn.configure(state="normal", text="从接口拉取")
        if kind != "ok":
            self.status.configure(fg=DANGER)
            self.status_var.set("拉取失败，详情见弹窗")
            messagebox.showerror("拉取模型列表失败", str(payload), parent=self)
            return
        models = list(payload)
        self.app.remember_models(models)
        self.models = list(dict.fromkeys([self.app.cfg["model"], *models, *self.app.known_models]))
        self._refresh_list()
        self.status.configure(fg=AI)
        self.status_var.set(f"服务端返回 {len(models)} 个模型，双击就能用。")



class SearchDialog(tk.Toplevel):
    def __init__(self, app: "BeaconApp", all_sessions: bool = False):
        super().__init__(app)
        self.app = app
        self.title("搜索")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(560, 420)
        self.transient(app)
        self.query_var = tk.StringVar()
        self.scope_var = tk.StringVar(value="所有对话" if all_sessions else "当前对话")
        self.status_var = tk.StringVar(value="输入关键词，回车搜索")
        self.results: list[tuple[str, str, str]] = []
        self._build()
        self.update_idletasks()
        width, height = 680, 540
        x = app.winfo_rootx() + max(0, (app.winfo_width() - width) // 2)
        y = app.winfo_rooty() + max(0, (app.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.bind("<Escape>", lambda _e: self.destroy())
        apply_native_titlebar(self)
        translate_tk_tree(self)

    def _build(self) -> None:
        header = tk.Frame(self, bg=PANEL)
        header.pack(fill="x")
        tk.Label(
            header, text="搜索", bg=PANEL, fg=TEXT,
            font=(self.app.fonts["body"], 13, "bold"), anchor="w",
        ).pack(fill="x", padx=20, pady=(14, 0))
        tk.Label(
            header, text="当前对话高亮，所有对话按会话列出", bg=PANEL,
            fg=FAINT, font=(self.app.fonts["body"], 8), anchor="w",
        ).pack(fill="x", padx=20, pady=(2, 12))

        body = tk.Frame(self, bg=BG, padx=20, pady=14)
        body.pack(fill="both", expand=True)

        top = tk.Frame(body, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        entry_wrap = tk.Frame(
            top, bg=PANEL_2, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        entry_wrap.pack(side="left", fill="x", expand=True)
        self.entry = tk.Entry(
            entry_wrap,
            textvariable=self.query_var,
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=0,
            font=(self.app.fonts["mono"], 10),
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=8, ipady=8)
        self.entry.bind("<Return>", lambda _e: self._search())
        self.app._make_button(
            top, "搜索", self._search, accent=True, small=True
        ).pack(side="right", padx=(6, 0))
        ttk.Combobox(
            top,
            textvariable=self.scope_var,
            values=["当前对话", "所有对话"],
            state="readonly",
            width=10,
            style="Dark.TCombobox",
            font=(self.app.fonts["body"], 9),
        ).pack(side="right", padx=(6, 6))

        list_wrap = tk.Frame(
            body, bg=PANEL_2, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        list_wrap.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(
            list_wrap,
            bg=PANEL_2,
            fg=TEXT,
            selectbackground=PANEL_3,
            selectforeground=TEXT,
            bd=0,
            relief="flat",
            highlightthickness=0,
            selectborderwidth=0,
            activestyle="none",
            exportselection=False,
            font=(self.app.fonts["body"], 9),
            cursor="hand2",
        )
        scroll = ttk.Scrollbar(list_wrap, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        scroll.pack(side="right", fill="y", pady=4)
        self.listbox.bind("<Double-Button-1>", lambda _e: self._activate())
        self.listbox.bind("<Return>", lambda _e: self._activate())
        self.listbox.bind("<MouseWheel>", lambda e: self._wheel(e))
        self.listbox.bind("<Button-4>", lambda e: self._wheel(e))
        self.listbox.bind("<Button-5>", lambda e: self._wheel(e))

        self.status = tk.Label(
            body, textvariable=self.status_var, bg=BG, fg=FAINT,
            font=(self.app.fonts["body"], 8), anchor="w",
        )
        self.status.pack(fill="x", pady=(8, 0))

    def _wheel(self, event) -> str:
        if getattr(event, "num", None) == 4:
            steps = -3
        elif getattr(event, "num", None) == 5:
            steps = 3
        else:
            delta = int(getattr(event, "delta", 0))
            steps = -3 if delta > 0 else 3
        self.listbox.yview_scroll(steps, "units")
        return "break"

    def _search(self) -> None:
        query = self.query_var.get().strip()
        if not query:
            self.status_var.set("关键词是空的")
            return
        self.results = []
        self.listbox.delete(0, "end")
        if self.scope_var.get() == "当前对话":
            sessions = [self.app.current] if self.app.current else []
        else:
            sessions = list_sessions()
        total = 0
        for session in sessions:
            hits = 0
            snippet = ""
            for message in session.get("messages", []):
                blob = str(message.get("content") or "") + "\n" + str(
                    message.get("reasoning") or ""
                )
                if query.lower() not in blob.lower():
                    continue
                hits += 1
                if not snippet:
                    pos = blob.lower().find(query.lower())
                    left = max(0, pos - 30)
                    right = min(len(blob), pos + len(query) + 40)
                    snippet = " ".join(blob[left:right].split())
            if hits:
                total += hits
                title = str(session.get("title") or "新会话")
                self.results.append((str(session.get("id")), title, snippet))
                self.listbox.insert("end", f"  {title}    {hits} 处    {snippet}")
        if not self.results:
            self.status.configure(fg=MUTED)
            self.status_var.set("没有找到")
            return
        self.status.configure(fg=AI)
        self.status_var.set(f"找到 {total} 处，涉及 {len(self.results)} 个对话")
        if self.scope_var.get() == "当前对话" and self.app.current:
            count = self.app.view.highlight(query)
            self.status_var.set(f"当前对话命中 {count} 处")
        elif self.results:
            self.listbox.selection_set(0)

    def _activate(self) -> None:
        selection = self.listbox.curselection()
        if not selection or not self.results:
            return
        session_id, _title, _snippet = self.results[selection[0]]
        query = self.query_var.get().strip()
        if not self.app.current or self.app.current.get("id") != session_id:
            self.app._switch_session(session_id)
        self.app.view.highlight(query)
        self.status.configure(fg=AI)
        self.status_var.set("已定位；对话里高亮显示命中位置")



class UsageDialog(tk.Toplevel):
    def __init__(self, app: "BeaconApp"):
        super().__init__(app)
        self.app = app
        self.title("用量统计")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(540, 420)
        self.transient(app)
        self.rows: list[tuple[str, str, int]] = []
        self._build()
        self.update_idletasks()
        width, height = 620, 540
        x = app.winfo_rootx() + max(0, (app.winfo_width() - width) // 2)
        y = app.winfo_rooty() + max(0, (app.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.bind("<Escape>", lambda _e: self.destroy())
        apply_native_titlebar(self)
        translate_tk_tree(self)

    def _build(self) -> None:
        header = tk.Frame(self, bg=PANEL)
        header.pack(fill="x")
        tk.Label(
            header, text="用量统计", bg=PANEL, fg=TEXT,
            font=(self.app.fonts["body"], 13, "bold"), anchor="w",
        ).pack(fill="x", padx=20, pady=(14, 0))
        tk.Label(
            header,
            text="只统计服务端返回 usage 的回复；旧会话或中转可能没有这个字段",
            bg=PANEL, fg=FAINT, font=(self.app.fonts["body"], 8), anchor="w",
        ).pack(fill="x", padx=20, pady=(2, 12))

        body = tk.Frame(self, bg=BG, padx=20, pady=16)
        body.pack(fill="both", expand=True)

        total_tokens = 0
        prompt_tokens = 0
        completion_tokens = 0
        requests = 0
        by_model: dict[str, int] = {}
        session_rows: list[tuple[str, str, int]] = []
        for session in list_sessions():
            session_total = 0
            for message in session.get("messages", []):
                usage = message.get("usage")
                if not isinstance(usage, dict) or not usage:
                    continue
                total = int(usage.get("total_tokens") or 0)
                if not total:
                    continue
                requests += 1
                total_tokens += total
                prompt_tokens += int(usage.get("prompt_tokens") or 0)
                completion_tokens += int(usage.get("completion_tokens") or 0)
                session_total += total
                model = str(message.get("model") or "未知模型")
                by_model[model] = by_model.get(model, 0) + total
            if session_total:
                session_rows.append(
                    (
                        str(session.get("id")),
                        str(session.get("title") or "新会话"),
                        session_total,
                    )
                )
        self.rows = session_rows

        summary = tk.Frame(body, bg=BG)
        summary.pack(fill="x", pady=(0, 10))
        self._stat(summary, "总 tokens", f"{total_tokens:,}")
        self._stat(summary, "请求数", f"{requests:,}")
        self._stat(summary, "输入 / 输出", f"{prompt_tokens:,} / {completion_tokens:,}")

        if by_model:
            model_line = " · ".join(
                f"{name} {value:,}" for name, value in sorted(
                    by_model.items(), key=lambda item: item[1], reverse=True
                )
            )
            tk.Label(
                body, text="按模型：" + model_line, bg=BG, fg=FAINT,
                font=(self.app.fonts["body"], 8), anchor="w",
                justify="left", wraplength=560,
            ).pack(fill="x", pady=(0, 10))

        tk.Label(
            body, text="按会话", bg=BG, fg=MUTED,
            font=(self.app.fonts["body"], 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 4))
        list_wrap = tk.Frame(
            body, bg=PANEL_2, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        list_wrap.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(
            list_wrap,
            bg=PANEL_2,
            fg=TEXT,
            selectbackground=PANEL_3,
            selectforeground=TEXT,
            bd=0,
            relief="flat",
            highlightthickness=0,
            activestyle="none",
            font=(self.app.fonts["body"], 9),
        )
        scroll = ttk.Scrollbar(list_wrap, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        scroll.pack(side="right", fill="y", pady=4)
        for _sid, title, value in session_rows:
            self.listbox.insert("end", f"  {title}    {value:,} tokens")
        self.listbox.bind("<Double-Button-1>", lambda _e: self._open_selected())

        if not session_rows:
            self.listbox.insert("end", "  还没有带 usage 的回复")

    def _stat(self, parent: tk.Misc, label: str, value: str) -> None:
        box = tk.Frame(parent, bg=PANEL_2, padx=12, pady=8)
        box.pack(side="left", fill="x", expand=True, padx=(0, 6))
        tk.Label(
            box, text=label, bg=PANEL_2, fg=FAINT,
            font=(self.app.fonts["body"], 7), anchor="w",
        ).pack(fill="x")
        tk.Label(
            box, text=value, bg=PANEL_2, fg=TEXT,
            font=(self.app.fonts["mono"], 11, "bold"), anchor="w",
        ).pack(fill="x")

    def _open_selected(self) -> None:
        selection = self.listbox.curselection()
        if not selection or not self.rows:
            return
        session_id = self.rows[selection[0]][0]
        self.destroy()
        self.app._switch_session(session_id)



class CommandPalette(tk.Toplevel):
    def __init__(self, app: "BeaconApp"):
        super().__init__(app)
        self.app = app
        self.title("Agent Next 命令")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(app)
        self.grab_set()
        self.query_var = tk.StringVar()
        self.items: list[tuple[str, object]] = []
        self._build()
        self._collect_items()
        self._refresh()
        self.update_idletasks()
        width, height = 620, 430
        x = app.winfo_rootx() + max(0, (app.winfo_width() - width) // 2)
        y = app.winfo_rooty() + 80
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(30, self.entry.focus_set)
        apply_native_titlebar(self)
        translate_tk_tree(self)

    def _build(self) -> None:
        wrap = tk.Frame(
            self, bg=PANEL_2, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        wrap.pack(fill="x", padx=16, pady=(16, 6))
        tk.Label(
            wrap, text="⌘", bg=PANEL_2, fg=ACCENT,
            font=(self.app.fonts["body"], 12),
        ).pack(side="left", padx=(10, 4))
        self.entry = tk.Entry(
            wrap,
            textvariable=self.query_var,
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=0,
            font=(self.app.fonts["mono"], 10),
        )
        self.entry.pack(side="left", fill="x", expand=True, ipady=9)
        self.entry.bind("<KeyRelease>", lambda _e: self._refresh())
        self.entry.bind("<Down>", lambda _e: self._move(1))
        self.entry.bind("<Up>", lambda _e: self._move(-1))
        self.entry.bind("<Return>", lambda _e: self._run_selected())

        list_wrap = tk.Frame(self, bg=BG)
        list_wrap.pack(fill="both", expand=True, padx=16)
        self.listbox = tk.Listbox(
            list_wrap,
            bg=BG,
            fg=TEXT,
            selectbackground=PANEL_3,
            selectforeground=TEXT,
            bd=0,
            relief="flat",
            highlightthickness=0,
            activestyle="none",
            exportselection=False,
            font=(self.app.fonts["body"], 10),
            cursor="hand2",
        )
        scroll = ttk.Scrollbar(list_wrap, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.listbox.bind("<Double-Button-1>", lambda _e: self._run_selected())
        self.listbox.bind("<Return>", lambda _e: self._run_selected())

        tk.Label(
            self, text="↑↓ 选择 · Enter 执行 · Esc 关闭", bg=BG,
            fg=FAINT, font=(self.app.fonts["body"], 8),
        ).pack(anchor="w", padx=18, pady=(6, 12))

    def _collect_items(self) -> None:
        app = self.app
        actions = [
            ("新建对话", app.new_session),
            ("导入对话文件", app.import_conversation),
            ("导入文件夹", app.import_folder),
            ("导出当前对话", app.export_conversation),
            ("搜索当前对话", lambda: app.open_search(False)),
            ("搜索所有对话", lambda: app.open_search(True)),
            ("查看用量统计", app.open_usage),
            ("模型配置", app.open_model_picker),
            ("打开设置", app.open_settings),
            ("打开对话转换器", app.launch_converter),
            ("打开 PowerShell 控制台", app.launch_console),
            ("切换全屏", app.toggle_fullscreen),
        ]
        self.items = [(label, callback) for label, callback in actions]
        for profile in app.cfg.get("profiles", []):
            name = str(profile.get("name") or "未命名配置")
            self.items.append(
                (f"切换配置 · {name}", lambda n=name: app.apply_profile(n))
            )
        for name in list(dict.fromkeys([app.cfg["model"], *app.known_models]))[:14]:
            if name != app.cfg["model"]:
                self.items.append(
                    (f"切换模型 · {name}", lambda n=name: app._switch_model(n))
                )
        current_id = app.current.get("id") if app.current else None
        for session in list_sessions()[:20]:
            if session.get("id") == current_id:
                continue
            title = truncate_text(session.get("title") or "新会话", 30)
            self.items.append(
                (f"打开会话 · {title}", lambda sid=session["id"]: app._switch_session(sid))
            )

    def _refresh(self) -> None:
        needle = self.query_var.get().strip().lower()
        self.filtered = [
            (label, callback)
            for label, callback in self.items
            if not needle or needle in label.lower()
        ]
        self.listbox.delete(0, "end")
        for label, _callback in self.filtered:
            self.listbox.insert("end", "  " + label)
        if self.filtered:
            self.listbox.selection_set(0)

    def _move(self, step: int) -> str:
        selection = self.listbox.curselection()
        if not selection:
            return "break"
        index = max(0, min(len(self.filtered) - 1, selection[0] + step))
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(index)
        self.listbox.see(index)
        return "break"

    def _run_selected(self) -> None:
        selection = self.listbox.curselection()
        if not selection or not self.filtered:
            return
        callback = self.filtered[selection[0]][1]
        self.destroy()
        self.app.after(20, callback)



class BeaconApp(tk.Tk):
    def __init__(
        self,
        config_path: Path | str = CONFIG_PATH,
        console: bool | None = None,
    ):
        super().__init__()
        self.withdraw()
        self.title(APP_NAME)
        self.configure(bg=BG)
        self.minsize(920, 620)

        self.cfg_obj = Config(config_path)
        self.cfg = self.cfg_obj.data
        set_language(str(self.cfg.get("language", "zh")))
        self.fonts = detect_fonts()
        try:
            size = max(9, min(14, int(self.cfg.get("font_size", 10))))
            base_scaling = self.winfo_fpixels("1i") / 72
            self.tk.call("tk", "scaling", base_scaling * size / 10)
        except (tk.TclError, ValueError):
            pass

        config_file = Path(config_path)
        log_dir = config_file.parent / "logs"
        log_name = (
            f"agent-next-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.log"
        )
        self.logger = SessionLogger(log_dir / log_name)
        self._log("BOOT", f"{APP_NAME} {APP_VERSION} starting")
        self._log("BOOT", f"python={sys.version.split()[0]} platform={sys.platform}")
        self._log("BOOT", f"config={config_file} log={self.logger.path}")
        self._log("ENV", python_environment_report())
        self._log(
            "CONFIG",
            f"base_url={self.cfg.get('base_url')} model={self.cfg.get('model')} "
            f"max_tokens={self.cfg.get('max_tokens')} api_key={mask_secret(self.cfg.get('api_key'))}",
        )
        self._console_enabled = (
            bool(self.cfg.get("open_console", True))
            if console is None
            else bool(console)
        )
        self._console_forced_off = console is False
        self._console_process: subprocess.Popen | None = None

        self.sessions: list[dict] = []
        self.current: dict | None = None
        self.streaming = False
        self.stop_event: threading.Event | None = None
        self._active_client: ChatClient | None = None
        self._active_assistant: dict | None = None
        self._active_gen = 0
        self._last_error = ""
        self._stopped = False
        self._suppress_select = False
        self._last_usage: dict = {}
        self.queue: queue.Queue = queue.Queue()
        self._fullscreen = False
        self._normal_geometry = ""
        self._blank_chat = False
        self.known_models = list(MODEL_SUGGESTIONS)
        self._edit_index: int | None = None

        self._setup_style()
        self._build()
        self._set_icon()
        self._load_initial_session()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._bind_shortcuts()
        self._center_window()
        self.deiconify()
        self.update_idletasks()
        apply_native_titlebar(self)
        translate_tk_tree(self)
        self.after(200, lambda: apply_native_titlebar(self))
        if self._console_enabled:
            self.after(120, self.launch_console)
        self._log("BOOT", "ui ready")
        self.input.focus_set()

    def _log(self, tag: str, message: object = "", level: str = "INFO") -> None:
        logger = getattr(self, "logger", None)
        if logger is not None:
            logger.log(tag, message, level)

    def launch_console(self) -> None:
        """拉起 PowerShell 跟读本次运行的日志

        窗口标题是 Agent Next Console；控制台关掉也不影响程序继续记日志
        """
        if self._console_process is not None and self._console_process.poll() is None:
            return
        script = RES_DIR / "agent_next_console.ps1"
        if not script.exists():
            self._log("CONSOLE", f"missing launcher: {script}", "ERROR")
            return
        shell = shutil.which("powershell.exe") or shutil.which("pwsh")
        if not shell:
            self._log("CONSOLE", "PowerShell not found", "ERROR")
            return
        flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        try:
            self._console_process = subprocess.Popen(
                [
                    shell,
                    "-NoLogo",
                    "-NoExit",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(script),
                    "-LogPath",
                    str(self.logger.path),
                ],
                cwd=str(ROOT),
                creationflags=flags,
            )
            self._log("CONSOLE", f"started {shell} pid={self._console_process.pid}")
        except OSError as exc:
            self._console_process = None
            self._log("CONSOLE", f"launch failed: {exc}", "ERROR")


    def _setup_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Vertical.TScrollbar",
            gripcount=0,
            background=PANEL_3,
            darkcolor=PANEL_3,
            lightcolor=PANEL_3,
            troughcolor=BG,
            bordercolor=BG,
            arrowcolor=FAINT,
            relief="flat",
        )
        style.map(
            "Vertical.TScrollbar",
            background=[("active", SCROLL_ACTIVE)],
            arrowcolor=[("active", MUTED)],
        )
        style.configure(
            "Dark.TCombobox",
            fieldbackground=PANEL_2,
            background=PANEL_2,
            foreground=TEXT,
            arrowcolor=MUTED,
            bordercolor=BORDER,
            lightcolor=PANEL_2,
            darkcolor=PANEL_2,
            padding=5,
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", PANEL_2)],
            foreground=[("readonly", TEXT)],
            selectbackground=[("readonly", PANEL_2)],
            selectforeground=[("readonly", TEXT)],
            bordercolor=[("focus", ACCENT)],
        )
        self.option_add("*TCombobox*Listbox.background", PANEL_2)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        self.option_add("*TCombobox*Listbox.font", (self.fonts["body"], 9))

    def _build(self) -> None:
        self._build_header()
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        self._build_sidebar(body)
        self._build_chat(body)

    def _build_header(self) -> None:
        header = tk.Frame(self, bg=PANEL, height=52)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        brand = tk.Frame(header, bg=PANEL)
        brand.pack(side="left", padx=(20, 0), pady=10)
        tk.Label(
            brand, text=APP_NAME, bg=PANEL, fg=TEXT,
            font=(self.fonts["body"], 12, "bold"),
        ).pack(side="left")

        actions = tk.Frame(header, bg=PANEL)
        actions.pack(side="right", padx=16)
        model_wrap = tk.Frame(
            actions,
            bg=PANEL_2,
            highlightthickness=1,
            highlightbackground=BORDER,
            cursor="hand2",
        )
        model_wrap.pack(side="left", padx=(0, 8))
        tk.Label(
            model_wrap,
            text="模型",
            bg=PANEL_2,
            fg=FAINT,
            font=(self.fonts["body"], 7),
            cursor="hand2",
        ).pack(anchor="w", padx=8, pady=(3, 0))
        self.model_chip = tk.Label(
            model_wrap,
            text=f"{truncate_text(self.cfg['model'], 26)}  ▾",
            bg=PANEL_2,
            fg=MUTED,
            font=(self.fonts["mono"], 8),
            cursor="hand2",
        )
        self.model_chip.pack(anchor="w", padx=8, pady=(0, 3))
        for widget in model_wrap.winfo_children() + [model_wrap]:
            widget.bind("<Button-1>", lambda _e: self._show_model_menu())
        self.fullscreen_btn = self._make_button(
            actions, "全屏", self.toggle_fullscreen, small=True, ghost=True
        )
        self.fullscreen_btn.pack(side="left", padx=(0, 2))
        self._make_button(
            actions, "导入", self.import_conversation, small=True, ghost=True
        ).pack(side="left", padx=(0, 2))
        self._make_button(
            actions, "转换", self.launch_converter, small=True, ghost=True
        ).pack(side="left", padx=(0, 2))
        self._make_button(
            actions, "导出", self.export_conversation, small=True, ghost=True
        ).pack(side="left", padx=(0, 2))
        self._make_button(
            actions, "设置", self.open_settings, small=True, ghost=True
        ).pack(side="left")

    def _build_sidebar(self, parent: tk.Misc) -> None:
        side = tk.Frame(
            parent,
            bg=PANEL,
            width=220,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        side.pack(side="left", fill="y")
        side.pack_propagate(False)

        head = tk.Frame(side, bg=PANEL)
        head.pack(fill="x", padx=16, pady=(16, 6))
        tk.Label(
            head, text="记录", bg=PANEL, fg=MUTED,
            font=(self.fonts["body"], 9, "bold"),
        ).pack(side="left")

        new_btn = self._make_button(
            side, "＋  新建对话", self.new_session, small=True, ghost=True
        )
        new_btn.configure(anchor="w")
        new_btn.pack(fill="x", padx=10, pady=(2, 8))

        list_frame = tk.Frame(side, bg=PANEL)
        list_frame.pack(fill="both", expand=True, padx=(8, 4))
        self.listbox = tk.Listbox(
            list_frame,
            bg=PANEL,
            fg=MUTED,
            selectbackground=PANEL_3,
            selectforeground=TEXT,
            bd=0,
            relief="flat",
            highlightthickness=0,
            selectborderwidth=0,
            activestyle="none",
            exportselection=False,
            font=(self.fonts["body"], 9),
            cursor="hand2",
        )
        list_scroll = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.listbox.yview
        )
        self.listbox.configure(yscrollcommand=list_scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        list_scroll.pack(side="right", fill="y")
        self.listbox.bind("<<ListboxSelect>>", self._on_list_select)
        self.listbox.bind("<Button-3>", self._on_list_right_click)
        self.listbox.bind("<MouseWheel>", self._on_listbox_wheel)
        self.listbox.bind("<Button-4>", self._on_listbox_wheel)
        self.listbox.bind("<Button-5>", self._on_listbox_wheel)

        self.context_menu = tk.Menu(
            self,
            tearoff=0,
            bg=PANEL_2,
            fg=TEXT,
            activebackground=ACCENT,
            activeforeground="#ffffff",
            bd=0,
        )
        self.context_menu.add_command(label="重命名", command=self.rename_session)
        self.context_menu.add_command(
            label="对话提示词", command=self.edit_session_prompt
        )
        self.context_menu.add_command(label="删除", command=self.delete_current_session)

        footer = tk.Frame(side, bg=PANEL)
        footer.pack(fill="x", padx=16, pady=(8, 14))
        tk.Label(
            footer,
            text="自动存到 data/sessions\n右键重命名 / 删除",
            bg=PANEL,
            fg=FAINT,
            justify="left",
            font=(self.fonts["body"], 7),
        ).pack(anchor="w")

    def _build_chat(self, parent: tk.Misc) -> None:
        chat = tk.Frame(parent, bg=BG)
        chat.pack(side="left", fill="both", expand=True)

        head = tk.Frame(chat, bg=BG)
        head.pack(fill="x", padx=28, pady=(14, 8))
        title_box = tk.Frame(head, bg=BG)
        title_box.pack(side="left", fill="x", expand=True)
        self.chat_title = tk.Label(
            title_box,
            text="新会话",
            bg=BG,
            fg=CHAT_TITLE,
            font=(self.fonts["body"], 12, "bold"),
            anchor="w",
        )
        self.chat_title.pack(fill="x")
        self.chat_meta = tk.Label(
            title_box, text="", bg=BG, fg=FAINT,
            font=(self.fonts["body"], 8), anchor="w",
        )
        self.chat_meta.pack(fill="x", pady=(2, 0))

        tk.Frame(chat, bg=BORDER, height=1).pack(fill="x", padx=28)

        self.view = TranscriptView(
            chat, self.fonts, on_message_menu=self._show_message_menu
        )
        self.view.pack(fill="both", expand=True)

        composer = tk.Frame(chat, bg=BG)
        composer.pack(fill="x", padx=24, pady=(4, 4))
        box = tk.Frame(
            composer,
            bg=PANEL_2,
            highlightthickness=1,
            highlightbackground=BORDER,
            bd=0,
        )
        box.pack(fill="x")
        self.input = tk.Text(
            box,
            height=3,
            wrap="word",
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=ACCENT,
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=10,
            font=(self.fonts["body"], BODY_SIZE),
            selectbackground=SELECT_BG,
            undo=True,
        )
        self.input.pack(fill="x", padx=2, pady=(4, 0))
        self.input.bind("<Return>", self._on_input_return)
        self.input.bind("<KeyRelease>", self._autosize_input)
        self.input.bind("<Control-a>", self._select_all_input)
        self.input.bind(
            "<FocusIn>",
            lambda _e: box.configure(highlightbackground=ACCENT),
            add="+",
        )
        self.input.bind(
            "<FocusOut>",
            lambda _e: box.configure(highlightbackground=BORDER),
            add="+",
        )

        controls = tk.Frame(box, bg=PANEL_2)
        controls.pack(fill="x", padx=10, pady=(2, 8))
        tk.Label(
            controls,
            text="Enter 发送 · Shift+Enter 换行",
            bg=PANEL_2,
            fg=FAINT,
            font=(self.fonts["body"], 7),
        ).pack(side="left")
        self.retry_btn = self._make_button(
            controls, "重试", self._retry, small=True
        )
        self.retry_btn.configure(fg=WARN, activeforeground=WARN)
        self.cancel_edit_btn = self._make_button(
            controls, "取消编辑", self._cancel_edit, small=True
        )
        self.cancel_edit_btn.configure(fg=WARN, activeforeground=WARN)
        self.send_btn = self._make_button(
            controls, "发送", self._on_send_click, accent=True, small=True
        )
        self.send_btn.pack(side="right")

        status = tk.Frame(chat, bg=BG)
        status.pack(fill="x", padx=28, pady=(0, 10))
        self.state_label = tk.Label(
            status, text="就绪", bg=BG, fg=FAINT,
            font=(self.fonts["body"], 7), anchor="w",
        )
        self.state_label.pack(side="left")
        self.token_label = tk.Label(
            status, text="", bg=BG, fg=FAINT,
            font=(self.fonts["body"], 7), anchor="e",
        )
        self.token_label.pack(side="right")

    def _make_button(
        self,
        parent: tk.Misc,
        text: str,
        command,
        accent: bool = False,
        small: bool = False,
        compact: bool = False,
        ghost: bool = False,
    ) -> tk.Button:
        if accent:
            bg, fg, hover = ACCENT, "#ffffff", ACCENT_HOVER
        elif ghost:
            bg, fg, hover = PANEL, MUTED, PANEL_2
        else:
            bg, fg, hover = PANEL_2, TEXT, PANEL_3
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover,
            activeforeground=fg,
            bd=0,
            relief="flat",
            cursor="hand2",
            highlightthickness=0,
            font=(self.fonts["body"], 8 if small else 9, "bold" if accent else "normal"),
            padx=6 if compact else (12 if small else 14),
            pady=4 if small else 6,
            takefocus=0,
        )
        button.bind("<Enter>", lambda _e, b=button, c=hover: b.configure(bg=c))
        button.bind("<Leave>", lambda _e, b=button, c=bg: b.configure(bg=c))
        return button

    def _set_icon(self) -> None:
        """任务栏图标：优先用项目里的 icon.png / icon.ico"""
        try:
            icon_png = RES_DIR / "icon.png"
            if icon_png.exists():
                image = tk.PhotoImage(file=str(icon_png))
                self.iconphoto(True, image)
                self._icon_image = image
            icon_ico = RES_DIR / "icon.ico"
            if icon_ico.exists():
                self.iconbitmap(default=str(icon_ico))
        except tk.TclError:
            pass

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-n>", lambda _e: self.new_session())
        self.bind("<Control-o>", lambda _e: self.import_conversation())
        self.bind("<Control-Shift-O>", lambda _e: self.import_folder())
        self.bind("<Control-comma>", lambda _e: self.open_settings())
        self.bind("<Control-f>", lambda _e: self.open_search(False))
        self.bind("<Control-Shift-F>", lambda _e: self.open_search(True))
        self.bind("<Control-r>", lambda _e: self._retry() if not self.streaming else None)
        self.bind("<Escape>", self._on_escape)
        self.bind_all("<F11>", self._on_f11)

    def _on_f11(self, _event=None):
        self.toggle_fullscreen()
        return "break"

    def _on_escape(self, _event=None):
        if self._fullscreen:
            self.toggle_fullscreen()
        elif self.streaming:
            self._stop_stream()
        return "break"

    def toggle_fullscreen(self) -> None:
        """全屏就是不要标题栏，把整个屏幕都让给聊天记录。"""
        if not self._fullscreen:
            self._normal_geometry = self.geometry()
            self._fullscreen = True
            self.attributes("-fullscreen", True)
            self.fullscreen_btn.configure(text="退出全屏")
            self._set_state("全屏模式 · F11 或 Esc 退出")
        else:
            self._fullscreen = False
            self.attributes("-fullscreen", False)
            if self._normal_geometry:
                self.geometry(self._normal_geometry)
            self.fullscreen_btn.configure(text="全屏")
            self._set_state("就绪")

    def _on_listbox_wheel(self, event) -> str:
        if getattr(event, "num", None) == 4:
            steps = -2
        elif getattr(event, "num", None) == 5:
            steps = 2
        else:
            delta = int(getattr(event, "delta", 0))
            if delta == 0:
                return "break"
            steps = -2 if delta > 0 else 2
        self.listbox.yview_scroll(steps, "units")
        return "break"

    def _center_window(self) -> None:
        width, height = 1180, 780
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        if screen_w < width + 40:
            width = max(920, screen_w - 80)
        if screen_h < height + 80:
            height = max(620, screen_h - 120)
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")


    def _load_initial_session(self) -> None:
        self.sessions = list_sessions()
        if self.sessions:
            self.current = self.sessions[0]
        else:
            self.current = make_session()
            self.sessions = [self.current]
        self._blank_chat = False
        self._display_sessions(self.current["id"])
        self._render()

    def _session_has_content(self, session: dict | None) -> bool:
        return bool(session and session.get("messages"))

    def _save_current(self) -> None:
        session = self.current
        if not session:
            return
        if not session.get("messages") and session.get("title") == "新会话":
            return
        if not session.get("title") or session.get("title") == "新会话":
            session["title"] = title_from_messages(session.get("messages") or [])
        save_session(session)
        for index, item in enumerate(self.sessions):
            if item.get("id") == session.get("id"):
                self.sessions[index] = session
                break

    def _display_sessions(self, select_id: str | None = None) -> None:
        self._suppress_select = True
        try:
            self.listbox.delete(0, "end")
            for session in self.sessions:
                title = truncate_text(session.get("title") or "新会话", 18)
                self.listbox.insert("end", "  " + title)
            target = select_id or (self.current or {}).get("id")
            for index, session in enumerate(self.sessions):
                if session.get("id") == target:
                    self.listbox.selection_clear(0, "end")
                    self.listbox.selection_set(index)
                    self.listbox.see(index)
                    break
        finally:
            self._suppress_select = False

    def _on_list_select(self, _event=None) -> None:
        if self._suppress_select:
            return
        selection = self.listbox.curselection()
        if not selection:
            return
        index = selection[0]
        if not 0 <= index < len(self.sessions):
            return
        session = self.sessions[index]
        if self.current and session.get("id") == self.current.get("id"):
            return
        self._switch_session(session["id"])

    def _switch_session(self, session_id: str) -> None:
        if self.streaming:
            self._abort_stream_for_switch()
        self._save_current()
        fresh = list_sessions()
        target = next((s for s in fresh if s.get("id") == session_id), None)
        if target is None:
            target = next(
                (s for s in self.sessions if s.get("id") == session_id), None
            )
        if target is None:
            return
        self.sessions = fresh or self.sessions
        if not any(s.get("id") == target["id"] for s in self.sessions):
            self.sessions.insert(0, target)
        self.current = target
        self._last_error = ""
        self._last_usage = {}
        self._blank_chat = False
        self._reset_edit_state()
        self._log("SESSION", f"switch to {target.get('id')} {target.get('title')}")
        self._display_sessions(target["id"])
        self._render()
        self._set_state("就绪")
        self.input.focus_set()

    def new_session(self) -> None:
        if self.streaming:
            self._abort_stream_for_switch()
        self._save_current()
        session = make_session()
        self.current = session
        self.sessions = [session] + [
            s for s in self.sessions if s.get("id") != session["id"]
        ]
        self._last_error = ""
        self._last_usage = {}
        self._blank_chat = True
        self._reset_edit_state()
        self._log("SESSION", f"new session {session['id']}")
        self._display_sessions(session["id"])
        self._render()
        self._set_state("新对话已就绪，输入第一句话吧", AI)
        self.input.focus_set()

    def _on_list_right_click(self, event) -> None:
        index = self.listbox.nearest(event.y)
        if index < 0 or index >= len(self.sessions):
            return
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(index)
        self.context_menu.tk_popup(event.x_root, event.y_root)

    def rename_session(self) -> None:
        selection = self.listbox.curselection()
        if not selection:
            return
        session = self.sessions[selection[0]]
        new_title = simpledialog.askstring(
            "重命名",
            "给这段对话换个名字：",
            initialvalue=session.get("title", ""),
            parent=self,
        )
        if not new_title or not new_title.strip():
            return
        session["title"] = truncate_text(new_title, 60)
        if self.current and self.current.get("id") == session.get("id"):
            self.current["title"] = session["title"]
        if self._session_has_content(session):
            save_session(session)
        self.sessions = list_sessions()
        if not any(s.get("id") == session["id"] for s in self.sessions):
            self.sessions.insert(0, session)
        self._display_sessions(session["id"])
        self._render()

    def edit_session_prompt(self) -> None:
        selection = self.listbox.curselection()
        if not selection:
            return
        session = self.sessions[selection[0]]
        PromptDialog(self, session)

    def delete_current_session(self) -> None:
        selection = self.listbox.curselection()
        if not selection:
            return
        session = self.sessions[selection[0]]
        if not messagebox.askyesno(
            "删除对话",
            f"确定删掉「{session.get('title') or '新会话'}」？\n删了就真找不回来了。",
            parent=self,
        ):
            return
        if self.streaming:
            self._abort_stream_for_switch()
        delete_session(session["id"])
        remaining = list_sessions()
        self.sessions = remaining
        if not remaining:
            self.current = make_session()
            self.sessions = [self.current]
        elif not self.current or not any(
            item.get("id") == self.current.get("id") for item in remaining
        ):
            self.current = remaining[0]
        self._last_error = ""
        self._display_sessions(self.current["id"])
        self._render()
        self._set_state("已删除")


    def _render(self) -> None:
        messages = self.current.get("messages", []) if self.current else []
        self.view.render(
            messages,
            self._last_error,
            welcome=not self._blank_chat,
            show_thinking=bool(self.cfg.get("show_thinking", True)),
        )
        self._update_header()
        self._update_token_status()
        self._sync_retry_button()

    def _sync_retry_button(self) -> None:
        if self._last_error and not self.streaming:
            self._show_retry()
        else:
            self._hide_retry()

    def _update_header(self) -> None:
        if not self.current:
            return
        title = truncate_text(self.current.get("title") or "新会话", MAX_TITLE)
        self.chat_title.configure(text=title)
        count = len(self.current.get("messages", []))
        self.chat_meta.configure(
            text=(
                f"{count} 条记录 · {self.cfg['model']} · "
                f"单次上限 {human_tokens(self.cfg['max_tokens'])} tokens"
            )
        )

    def _update_token_status(self) -> None:
        messages = self.current.get("messages", []) if self.current else []
        estimate = messages_token_estimate(messages)
        if self.cfg.get("system_prompt"):
            estimate += estimate_tokens(self.cfg["system_prompt"])
        suffix = ""
        if self._last_usage:
            total = self._last_usage.get("total_tokens")
            if total:
                suffix = f" · 上次用量 {total}"
        self.token_label.configure(
            text=f"上下文约 {estimate:,} tokens · 全量发送{suffix}"
        )

    def _set_state(self, text: str, color: str = FAINT) -> None:
        self.state_label.configure(text=t(text), fg=color)

    def apply_language(self) -> None:
        translate_tk_tree(self)
        if hasattr(self, "view"):
            try:
                self.view.render(
                    self.current.get("messages", []) if self.current else [],
                    error=self._last_error,
                    welcome=not self._blank_chat,
                    show_thinking=bool(self.cfg.get("show_thinking", True)),
                )
            except Exception:
                pass
        self._set_state("就绪")

    def apply_profile(self, name: str) -> None:
        profiles = copy.deepcopy(self.cfg.get("profiles", []))
        profile = next(
            (p for p in profiles if str(p.get("name")) == name), None
        )
        if not profile:
            self._set_state(f"找不到配置档案：{name}", DANGER)
            return
        payload = {k: v for k, v in profile.items() if k != "name"}
        payload["profiles"] = profiles
        self.apply_config(sanitize_config(payload))
        self._set_state(f"已切换配置：{name}", AI)
        self._log("CONFIG", f"profile applied: {name}")

    def apply_config(self, cfg: dict) -> None:
        old_look = (self.cfg.get("theme"), self.cfg.get("font_size"))
        old_language = get_language()
        self.cfg = sanitize_config(cfg)
        self.cfg_obj.data = self.cfg
        try:
            self.cfg_obj.save()
        except OSError as exc:
            messagebox.showerror("保存失败", f"设置没能写进磁盘：{exc}", parent=self)
        self._log(
            "CONFIG",
            f"settings saved base_url={self.cfg['base_url']} model={self.cfg['model']} "
            f"max_tokens={self.cfg['max_tokens']} top_p={self.cfg.get('top_p')} "
            f"api_key={mask_secret(self.cfg['api_key'])} console={self.cfg.get('open_console')} "
            f"theme={self.cfg.get('theme')} font_size={self.cfg.get('font_size')}",
        )
        if not self._console_forced_off and self.cfg.get("open_console"):
            process = self._console_process
            if process is None or process.poll() is not None:
                self.after(50, self.launch_console)
        self.remember_models([self.cfg["model"]])
        self._update_model_chip()
        self._last_error = ""
        self._render()
        set_language(str(self.cfg.get("language", "zh")))
        if get_language() != old_language:
            self.apply_language()
        new_look = (self.cfg.get("theme"), self.cfg.get("font_size"))
        if new_look != old_look:
            self._set_state("设置已保存 · 主题/字号重启后生效", WARN)
        else:
            self._set_state("设置已保存")

    def _update_model_chip(self) -> None:
        self.model_chip.configure(
            text=f"{truncate_text(self.cfg['model'], 26)}  ▾"
        )

    def remember_models(self, models: list[str]) -> None:
        merged = list(dict.fromkeys([*models, *self.known_models]))
        self.known_models = [name for name in merged if name][:40]

    def _show_model_menu(self) -> None:
        """点顶部模型标签，直接开菜单换模型。

        只换模型，不换接口；想换服务商还是得进设置。
        """
        menu = tk.Menu(
            self,
            tearoff=0,
            bg=PANEL_2,
            fg=TEXT,
            activebackground=ACCENT,
            activeforeground="#ffffff",
            bd=0,
            font=(self.fonts["mono"], 9),
        )
        current = self.cfg["model"]
        names = list(dict.fromkeys([current, *self.known_models]))
        for name in names[:14]:
            marker = "✓  " if name == current else "    "
            menu.add_command(
                label=marker + truncate_text(name, 34),
                command=lambda n=name: self._switch_model(n),
            )
        menu.add_separator()
        menu.add_command(label="模型配置…", command=self.open_model_picker)
        self._model_menu = menu
        try:
            menu.tk_popup(
                self.model_chip.winfo_rootx(),
                self.model_chip.winfo_rooty() + self.model_chip.winfo_height(),
            )
        finally:
            menu.grab_release()

    def _switch_model(self, name: str) -> None:
        name = name.strip()
        if not name or name == self.cfg["model"]:
            return
        self.cfg["model"] = name
        self.cfg_obj.data = self.cfg
        try:
            self.cfg_obj.save()
        except OSError as exc:
            messagebox.showerror("保存失败", f"模型名没能写进磁盘：{exc}", parent=self)
        self.remember_models([name])
        self._update_model_chip()
        self._last_error = ""
        self._render()
        self._set_state(f"模型已切换为 {truncate_text(name, 30)}", AI)
        self._log("CONFIG", f"model switched to {name}")

    def open_settings(self) -> None:
        SettingsDialog(self)

    def open_search(self, all_sessions: bool = False) -> None:
        self._log("UI", f"search open all={all_sessions}")
        SearchDialog(self, all_sessions=all_sessions)

    def open_usage(self) -> None:
        UsageDialog(self)

    def open_command_palette(self) -> None:
        existing = getattr(self, "_palette", None)
        try:
            if existing is not None and existing.winfo_exists():
                existing.lift()
                existing.entry.focus_set()
                return
        except tk.TclError:
            pass
        self._palette = CommandPalette(self)


    def _show_message_menu(self, index: int, event) -> None:
        if self.streaming or not self.current:
            return
        messages = self.current.get("messages", [])
        if not (0 <= index < len(messages)):
            return
        role = messages[index].get("role")
        menu = tk.Menu(
            self,
            tearoff=0,
            bg=PANEL_2,
            fg=TEXT,
            activebackground=ACCENT,
            activeforeground="#ffffff",
            bd=0,
            font=(self.fonts["body"], 9),
        )
        menu.add_command(
            label="复制内容", command=lambda: self._copy_message(index)
        )
        if role == "user":
            menu.add_command(
                label="编辑并重发", command=lambda: self._begin_edit(index)
            )
        elif role == "assistant":
            menu.add_command(
                label="重新生成这条回答", command=lambda: self._regenerate(index)
            )
        menu.add_separator()
        menu.add_command(
            label="从这里分叉", command=lambda: self._fork_message(index)
        )
        menu.add_command(
            label="删除这条及之后", command=lambda: self._delete_from(index)
        )
        self._message_menu_ref = menu
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _copy_message(self, index: int) -> None:
        messages = self.current.get("messages", []) if self.current else []
        if not (0 <= index < len(messages)):
            return
        content = str(messages[index].get("content") or "")
        self.clipboard_clear()
        self.clipboard_append(content)
        self._set_state("已复制这条消息", AI)
        self._log("UI", f"copied message {index}")

    def _begin_edit(self, index: int) -> None:
        messages = self.current.get("messages", []) if self.current else []
        if not (0 <= index < len(messages)):
            return
        if messages[index].get("role") != "user":
            return
        self._edit_index = index
        self.input.delete("1.0", "end")
        self.input.insert("1.0", str(messages[index].get("content") or ""))
        self._autosize_input()
        self._show_cancel_edit()
        self._set_state("编辑中 · 发送后会替换这条消息", WARN)
        self._log("UI", f"editing message {index}")
        self.input.focus_set()

    def _cancel_edit(self) -> None:
        if self._edit_index is None:
            return
        self._edit_index = None
        self._hide_cancel_edit()
        self.input.delete("1.0", "end")
        self.input.configure(height=3)
        self._set_state("已取消编辑")
        self._log("UI", "edit cancelled")

    def _show_cancel_edit(self) -> None:
        if not self.cancel_edit_btn.winfo_ismapped():
            self.cancel_edit_btn.pack(side="left", padx=(14, 0))

    def _hide_cancel_edit(self) -> None:
        self.cancel_edit_btn.pack_forget()

    def _reset_edit_state(self) -> None:
        self._edit_index = None
        self._hide_cancel_edit()

    def _regenerate(self, index: int) -> None:
        if self.streaming or not self.current:
            return
        messages = self.current.get("messages", [])
        if not (0 <= index < len(messages)) or messages[index].get("role") != "assistant":
            return
        user_index = None
        for cursor in range(index - 1, -1, -1):
            if messages[cursor].get("role") == "user":
                user_index = cursor
                break
        if user_index is None:
            messagebox.showinfo("没有对应的问题", "这条回答前面找不到用户消息", parent=self)
            return
        self.current["messages"] = messages[: user_index + 1]
        self._last_error = ""
        self._last_usage = {}
        self._reset_edit_state()
        self._log("UI", f"regenerate from message {index}")
        self._render()
        self._start_generation()

    def _fork_message(self, index: int) -> None:
        if self.streaming or not self.current:
            return
        messages = self.current.get("messages", [])
        if not (0 <= index < len(messages)):
            return
        prefix = copy.deepcopy(messages[: index + 1])
        title = "分叉 · " + str(self.current.get("title") or "新会话")
        session = make_session(title[:60])
        session["prompt"] = str(self.current.get("prompt") or "")
        session["messages"] = prefix
        try:
            save_session(session)
        except OSError as exc:
            messagebox.showerror("分叉失败", str(exc), parent=self)
            return
        self._save_current()
        self._reset_edit_state()
        self.current = session
        self.sessions = list_sessions()
        if not any(item.get("id") == session["id"] for item in self.sessions):
            self.sessions.insert(0, session)
        self._last_error = ""
        self._log("SESSION", f"forked at message {index} -> {session['id']}")
        self._display_sessions(session["id"])
        self._render()
        self._set_state("已从这条消息分叉", AI)

    def _delete_from(self, index: int) -> None:
        if self.streaming or not self.current:
            return
        messages = self.current.get("messages", [])
        if not (0 <= index < len(messages)):
            return
        if not messagebox.askyesno(
            "删除消息",
            "删除这条消息和它之后的所有内容？",
            parent=self,
        ):
            return
        self.current["messages"] = messages[:index]
        if not self.current["messages"]:
            self.current["title"] = "新会话"
            self._blank_chat = True
        self._reset_edit_state()
        self._log("UI", f"deleted from message {index}")
        self._save_current()
        self._display_sessions(self.current["id"])
        self._render()
        self._set_state("已删除", FAINT)

    def open_model_picker(self) -> None:
        ModelPickerDialog(self)

    def launch_converter(self) -> None:
        """把 DeepSeek 导出的 JSON 拽进聊天之前，先过一个转换器。"""
        if FROZEN:
            messagebox.showinfo(
                "转换器",
                "exe 版不带转换器，源码版里双击 convert.bat 使用。",
                parent=self,
            )
            return
        script = ROOT / "deepseek_converter.py"
        if not script.exists():
            messagebox.showerror(
                "转换器不见了",
                f"没有找到 {script}。\n是不是只复制了半个项目？",
                parent=self,
            )
            return
        try:
            subprocess.Popen([sys.executable, str(script)], cwd=str(ROOT))
            self._log("UI", "converter launched")
        except OSError as exc:
            self._log("ERROR", f"converter launch failed: {exc}", "ERROR")
            messagebox.showerror("转换器启动失败", str(exc), parent=self)


    def _select_all_input(self, _event=None):
        self.input.tag_add("sel", "1.0", "end-1c")
        return "break"

    def _autosize_input(self, _event=None) -> None:
        content = self.input.get("1.0", "end-1c")
        lines = content.count("\n") + 1
        if content:
            lines = max(lines, min(8, len(content) // 52 + 1))
        height = max(3, min(8, lines))
        if int(self.input.cget("height")) != height:
            self.input.configure(height=height)

    def _on_input_return(self, event) -> str | None:
        if event.state & 0x0001:
            return None
        self._send()
        return "break"

    def _clear_input(self) -> None:
        self.input.delete("1.0", "end")
        self.input.configure(height=3)

    def _on_send_click(self) -> None:
        if self.streaming:
            self._stop_stream()
        else:
            self._send()


    def _send(self) -> None:
        if self.streaming:
            return
        text = self.input.get("1.0", "end-1c").strip()
        if not text:
            self.input.focus_set()
            return
        if not self.cfg.get("base_url", "").strip():
            messagebox.showerror(
                "还没填接口地址",
                "打开设置，填一个 Base URL。DeepSeek 是 https://api.deepseek.com。",
                parent=self,
            )
            self.open_settings()
            return
        if not self.cfg.get("api_key", "").strip() and not is_local_url(
            self.cfg.get("base_url", "")
        ):
            if not messagebox.askyesno(
                "API Key 是空的",
                "大多数线上服务需要 Key 才能用。\n现在去设置里填一个？",
                parent=self,
            ):
                return
            self.open_settings()
            return
        if not self.current:
            return

        if self._edit_index is not None:
            edit_index = self._edit_index
            messages = self.current.get("messages", [])
            if (
                0 <= edit_index < len(messages)
                and messages[edit_index].get("role") == "user"
            ):
                self.current["messages"] = messages[:edit_index]
                self._log("UI", f"replacing edited message {edit_index}")
            self._reset_edit_state()

        self._last_error = ""
        self._last_usage = {}
        self._stopped = False
        self._blank_chat = False
        self._log("USER", text)
        user_message = {"role": "user", "content": text, "ts": now_iso()}
        self.current.setdefault("messages", []).append(user_message)
        if not self.current.get("title") or self.current.get("title") == "新会话":
            self.current["title"] = title_from_messages(self.current["messages"])
        self._display_sessions(self.current["id"])
        self._render()
        self._clear_input()
        self._start_generation()

    def _start_generation(self) -> None:
        """给当前最后一条用户消息接一个助手回复。

        首次发送和「重试」都走这里，免得两套逻辑慢慢长歪。
        """
        if not self.current:
            return
        self._hide_retry()
        assistant = {
            "role": "assistant",
            "content": "",
            "reasoning": "",
            "ts": now_iso(),
            "model": self.cfg["model"],
        }
        self.current["messages"].append(assistant)
        self._active_assistant = assistant
        self._active_gen += 1
        generation = self._active_gen
        self.stop_event = threading.Event()
        self.streaming = True
        self._set_state("正在连接…")
        self._set_send_style(streaming=True)
        self.view.begin_stream(self.cfg["model"])

        api_messages = self._build_api_messages(self.current["messages"][:-1])
        cfg_snapshot = dict(self.cfg)
        threading.Thread(
            target=self._stream_worker,
            args=(generation, api_messages, cfg_snapshot),
            daemon=True,
        ).start()
        self.after(30, self._drain_queue, generation)

    def _retry(self) -> None:
        """把最后一个失败的助理回复剪掉，再问一次。

        不从输入框重新发，避免同一句话在会话里出现两遍。
        """
        if self.streaming or not self.current:
            return
        if not self._last_error:
            return
        self._log("UI", "retry last request")
        messages = self.current.get("messages", [])
        last_user = None
        for index in range(len(messages) - 1, -1, -1):
            if messages[index].get("role") == "user":
                last_user = index
                break
        if last_user is None:
            self._hide_retry()
            self._set_state("没有可以重试的消息", FAINT)
            return

        self.current["messages"] = messages[: last_user + 1]
        self._last_error = ""
        self._last_usage = {}
        self._stopped = False
        self._blank_chat = False
        self._reset_edit_state()
        self._render()
        self._set_state("正在重试…")
        self._start_generation()

    def _show_retry(self) -> None:
        if self._last_error and not self.retry_btn.winfo_ismapped():
            self.retry_btn.pack(side="left", padx=(14, 0))

    def _hide_retry(self) -> None:
        self.retry_btn.pack_forget()

    def _build_api_messages(self, messages: list[dict]) -> list[dict]:
        api: list[dict] = []
        session_prompt = ""
        if self.current:
            session_prompt = str(self.current.get("prompt") or "").strip()
        prompt = session_prompt or (self.cfg.get("system_prompt") or "").strip()
        if prompt:
            api.append({"role": "system", "content": prompt})
        for message in messages:
            role = message.get("role")
            if role not in ("user", "assistant"):
                continue
            content = str(message.get("content") or "").strip()
            if not content:
                continue
            if api and api[-1]["role"] == role:
                api[-1]["content"] += "\n\n" + content
            else:
                api.append({"role": role, "content": content})
        return api

    def _stream_worker(
        self, generation: int, messages: list[dict], cfg: dict
    ) -> None:
        client = ChatClient(cfg, logger=self.logger)
        self._active_client = client
        try:
            stream = client.stream_chat(messages, self.stop_event)
            for event in stream:
                if self.stop_event is not None and self.stop_event.is_set():
                    break
                self.queue.put((generation, event))
        except ApiError as exc:
            self.queue.put(
                (generation, {"type": "error", "message": str(exc)})
            )
        except Exception as exc:
            if self.stop_event is None or not self.stop_event.is_set():
                self.queue.put(
                    (
                        generation,
                        {"type": "error", "message": f"没预料到的错误：{exc}"},
                    )
                )
        finally:
            self.queue.put((generation, {"type": "done"}))

    def _drain_queue(self, generation: int) -> None:
        if generation != self._active_gen:
            return
        text_parts: list[str] = []
        reason_parts: list[str] = []
        usage: dict = {}
        error = ""
        done = False

        try:
            while True:
                gen, event = self.queue.get_nowait()
                if gen != generation:
                    continue
                kind = event.get("type")
                if kind == "content":
                    text_parts.append(event.get("text", ""))
                elif kind == "reasoning":
                    reason_parts.append(event.get("text", ""))
                elif kind == "usage":
                    usage = event.get("usage") or {}
                elif kind == "error":
                    error = event.get("message", "未知错误")
                elif kind == "done":
                    done = True
        except queue.Empty:
            pass

        assistant = self._active_assistant
        if reason_parts and assistant is not None:
            chunk = "".join(reason_parts)
            assistant["reasoning"] = str(assistant.get("reasoning", "")) + chunk
            if self.cfg.get("show_thinking", True):
                self.view.append_stream_reasoning(chunk)
        if text_parts and assistant is not None:
            chunk = "".join(text_parts)
            assistant["content"] = str(assistant.get("content", "")) + chunk
            self.view.append_stream_text(chunk)
        if usage:
            self._last_usage = usage

        if error:
            self._last_error = error
        if done:
            self._finish_stream(generation)
            return

        if assistant is not None:
            chars = len(str(assistant.get("content", "")))
            if reason_parts:
                self._set_state(f"正在思考… {chars} 字" if chars else "正在思考…")
            else:
                self._set_state(f"正在生成… {chars} 字")
        self.after(30, self._drain_queue, generation)

    def _finish_stream(self, generation: int) -> None:
        if generation != self._active_gen:
            return
        self.streaming = False
        self.stop_event = None
        self._active_client = None
        assistant = self._active_assistant
        self._active_assistant = None
        error = self._last_error
        stopped = self._stopped

        content = str(assistant.get("content", "")) if assistant else ""
        reasoning = str(assistant.get("reasoning", "")) if assistant else ""

        if assistant is not None and not content.strip() and not reasoning.strip():
            if error:
                self.current["messages"] = [
                    m for m in self.current["messages"] if m is not assistant
                ]
            elif not stopped:
                self.current["messages"] = [
                    m for m in self.current["messages"] if m is not assistant
                ]
                self._last_error = (
                    "模型这次一个字都没说。可能是 max_tokens 太小，"
                    "也可能它今天心情不好，换个说法再试一次。"
                )
        if assistant is not None and stopped and not error:
            error = ""
            if (
                not content.strip()
                and not reasoning.strip()
                and assistant in self.current["messages"]
            ):
                self.current["messages"] = [
                    m for m in self.current["messages"] if m is not assistant
                ]

        self.view.end_stream()
        if assistant is not None and self._last_usage:
            assistant["usage"] = dict(self._last_usage)
        self._save_current()
        self._render()
        self._reset_send_button()
        if self.current:
            self._display_sessions(self.current["id"])

        if stopped:
            self._set_state(
                "已停止 · 保留了半截回答" if content.strip() else "已停止", WARN
            )
            self._hide_retry()
        elif self._last_error:
            self._set_state("请求失败，点「重试」可以再试一次", DANGER)
            self._show_retry()
            self._log("ERROR", self._last_error, "ERROR")
        else:
            chars = len(content.strip())
            self._set_state(f"完成 · {chars} 字", FAINT)
            self._hide_retry()
        if content.strip() or reasoning.strip():
            if reasoning.strip():
                self._log("THINK", reasoning)
            if content.strip():
                self._log("ASSISTANT", content)
        self.input.focus_set()

    def _reset_send_button(self) -> None:
        self._set_send_style(streaming=False)

    def _set_send_style(self, streaming: bool) -> None:
        """发送/停止按钮的两种脸色，连悬停效果一起换掉。

        之前只改底色不重绑悬停，鼠标一移开按钮就会从红色变回蓝色，
        像临时借来的衣服，脱不下来。
        """
        if streaming:
            text, bg, fg, hover = "停止", DANGER_BG, DANGER, DANGER_HOVER
        else:
            text, bg, fg, hover = "发送", ACCENT, "#ffffff", ACCENT_HOVER
        self.send_btn.configure(
            text=text,
            bg=bg,
            fg=fg,
            activebackground=hover,
            activeforeground=fg,
        )
        self.send_btn.bind("<Enter>", lambda _e, b=hover: self.send_btn.configure(bg=b))
        self.send_btn.bind("<Leave>", lambda _e, b=bg: self.send_btn.configure(bg=b))

    def _stop_stream(self) -> None:
        if not self.streaming:
            return
        self._stopped = True
        self._last_error = ""
        self._log("UI", "stop requested")
        self._set_state("正在停止…", WARN)
        if self.stop_event is not None:
            self.stop_event.set()
        client = self._active_client
        if client is not None:
            client.abort()

    def _abort_stream_for_switch(self) -> None:
        """换会话时把旧请求静音，别让它把字打到新页面上。"""
        self._active_gen += 1
        if self.stop_event is not None:
            self.stop_event.set()
        client = self._active_client
        if client is not None:
            client.abort()
        self.streaming = False
        self.stop_event = None
        self._active_client = None
        self._active_assistant = None
        self._reset_send_button()


    def import_conversation(self) -> None:
        if self.streaming:
            self._abort_stream_for_switch()
        initial = SAMPLES_DIR if SAMPLES_DIR.exists() else ROOT
        paths = filedialog.askopenfilenames(
            parent=self,
            title="导入对话记录",
            initialdir=str(initial),
            filetypes=[
                ("对话文件", "*.ant *.json *.txt *.md"),
                ("专有兼容格式", "*.ant"),
                ("高兼容格式", "*.json"),
                ("所有文件", "*.*"),
            ],
        )
        if paths:
            self._import_paths([Path(p) for p in paths])

    def import_folder(self) -> None:
        if self.streaming:
            self._abort_stream_for_switch()
        folder = filedialog.askdirectory(
            parent=self, title="选择对话文件夹", initialdir=str(ROOT)
        )
        if not folder:
            return
        paths = sorted(
            p
            for p in Path(folder).iterdir()
            if p.is_file() and p.suffix.lower() in {".ant", ".json", ".txt", ".md"}
        )
        if not paths:
            messagebox.showinfo("没有文件", "这个文件夹里没有可导入的对话文件", parent=self)
            return
        self._import_paths(paths)

    def _import_paths(self, paths: list[Path]) -> None:
        success = 0
        failed = 0
        for path in paths:
            if self._do_import(path, announce=False, quiet=True):
                success += 1
            else:
                failed += 1
        if self.current:
            self._display_sessions(self.current["id"])
            self._render()
        if failed:
            self._set_state(f"导入完成：成功 {success}，失败 {failed}", DANGER)
            messagebox.showwarning(
                "部分文件没导入",
                f"成功 {success} 个，失败 {failed} 个。详情看控制台日志",
                parent=self,
            )
        else:
            self._set_state(f"已导入 {success} 个对话", AI)

    def _do_import(
        self, path: Path, announce: bool = True, quiet: bool = False
    ) -> bool:
        try:
            conversation = load_conversation_file(path)
        except ConversationFileError as exc:
            self._log("IMPORT", f"{path}: {exc}", "ERROR")
            if not quiet:
                messagebox.showerror("导入失败", str(exc), parent=self)
                self._set_state("导入失败", DANGER)
            return False

        self._save_current()
        session = make_session(conversation.title or path.stem)
        session["messages"] = [
            {**message, "ts": str(message.get("ts") or "")}
            for message in conversation.messages
        ]
        session["notes"] = conversation.notes
        session["prompt"] = conversation.prompt
        session["source_file"] = str(path)
        try:
            save_session(session)
        except OSError as exc:
            messagebox.showerror("保存失败", f"导入的对话没能存盘：{exc}", parent=self)
            return False

        self.current = session
        self.sessions = list_sessions()
        if not any(item.get("id") == session["id"] for item in self.sessions):
            self.sessions.insert(0, session)
        self._last_error = ""
        self._last_usage = {}
        self._blank_chat = False
        self._reset_edit_state()
        self._log(
            "IMPORT",
            f"{path} -> {session['id']} {len(session['messages'])} messages",
        )
        self._display_sessions(session["id"])
        self._render()
        self.view.scroll_to_top()
        turns = sum(
            1 for message in session["messages"] if message.get("role") == "user"
        )
        if announce:
            self._set_state(
                f"已导入 {len(session['messages'])} 条消息 · {turns} 轮对话", AI
            )
        self.input.focus_set()
        return True

    def export_conversation(self) -> None:
        if not self.current or not self.current.get("messages"):
            self._set_state("还没有可导出的内容", WARN)
            return
        title = self.current.get("title") or "conversation"
        safe = re.sub(r'[<>:"/\\|?*]+', "_", title).strip(" ._") or "conversation"
        path = filedialog.asksaveasfilename(
            parent=self,
            title="导出对话文件",
            defaultextension=".ant",
            initialfile=safe[:40] + ".ant",
            filetypes=[
                ("专有兼容格式", "*.ant"),
                ("高兼容格式", "*.json"),
            ],
        )
        if not path:
            return
        target = Path(path)
        try:
            if target.suffix.lower() == ".json":
                content = render_high_compat(
                    self.current.get("messages", []),
                    title,
                    notes=f"模型：{self.cfg['model']}",
                    api=str(self.cfg.get("model") or ""),
                    prompt=str(self.current.get("prompt") or ""),
                )
            else:
                content = render_transcript(
                    self.current.get("messages", []),
                    title,
                    notes=f"模型：{self.cfg['model']}",
                    api=str(self.cfg.get("model") or ""),
                    prompt=str(self.current.get("prompt") or ""),
                )
            target.write_text(content, encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("导出失败", str(exc), parent=self)
            return
        self._set_state(f"已导出到 {target.name}", AI)
        self._log("EXPORT", f"exported to {path}")

    def load_demo(self) -> None:
        """演示/截图模式用：塞一份示例对话进来。"""
        sample = SAMPLES_DIR / "sample_conversation.json"
        if sample.exists():
            self._do_import(sample, announce=False)
            self.view.scroll_to_top()


    def destroy(self) -> None:
        process = getattr(self, "_console_process", None)
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass
        logger = getattr(self, "logger", None)
        if logger is not None:
            logger.close()
        super().destroy()

    def _on_close(self) -> None:
        self._log("BOOT", "shutting down")
        if self.streaming:
            self._abort_stream_for_switch()
        try:
            self._save_current()
        except OSError:
            pass
        process = getattr(self, "_console_process", None)
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass
        logger = getattr(self, "logger", None)
        if logger is not None:
            logger.close()
        self.destroy()


