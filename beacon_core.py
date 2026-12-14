#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agent Next 的里子。

界面在 beacon_ui.py，这里管三件事：记住设置、跟模型服务打电话、
把各种奇形怪状的对话文件翻译成人话，外加一点关于 token 的心算。

这个文件不依赖 tkinter，所以测试可以直接 import，不用开窗口。
"""


from __future__ import annotations

import base64
import copy
import ctypes
import json
import os
import re
import socket
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from agent_log import mask_secret


APP_NAME = "Agent Next Flash"
APP_VERSION = "1.0.0"
TRANSCRIPT_FORMAT = "Agent Next Text Universal"

FROZEN = bool(getattr(sys, "frozen", False))
if FROZEN:
    ROOT = Path(sys.executable).resolve().parent
    RES_DIR = Path(getattr(sys, "_MEIPASS", ROOT))
else:
    ROOT = Path(__file__).resolve().parent
    RES_DIR = ROOT
DATA_DIR = ROOT / "data"
SESSIONS_DIR = DATA_DIR / "sessions"
CONFIG_PATH = DATA_DIR / "config.json"
SAMPLES_DIR = RES_DIR / "samples"



DEFAULT_CONFIG: dict[str, Any] = {
    "base_url": "https://api.deepseek.com",
    "api_key": "",
    "model": "deepseek-chat",
    "max_tokens": 4096,
    "temperature": 0.7,
    "top_p": 1.0,
    "reasoning_effort": "off",
    "send_thinking_off": False,
    "language": "zh",
    "show_thinking": True,
    "open_console": False,
    "theme": "dark",
    "font_size": 10,
    "profiles": [],
    "system_prompt": "你是一个靠谱、直接、不绕弯子的助手。默认用中文回答。",
    "stream": True,
    "timeout": 120,
}


PROVIDER_PRESETS: dict[str, dict[str, str]] = {
    "DeepSeek 官方": {
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
    },
    "OpenAI": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "本地 Ollama": {
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5:7b",
    },
    "本地 LM Studio": {
        "base_url": "http://127.0.0.1:1234/v1",
        "model": "local-model",
    },
}

MODEL_SUGGESTIONS = [
    "deepseek-chat",
    "deepseek-reasoner",
    "gpt-4o-mini",
    "gpt-4.1-mini",
    "qwen2.5:7b",
    "llama3.1:8b",
]


def parse_token_count(raw: Any) -> int:
    """把 '4096'、'8k'、'1m' 都认成整数。

    写设置的时候人懒得数零，这点体贴还是要有的。
    """
    if isinstance(raw, bool):
        raise ValueError("token 数量不能是布尔值，虽然 True 看起来像 1。")
    if isinstance(raw, int):
        return raw
    text = str(raw).strip().replace("_", "").replace(",", "")
    if not text:
        raise ValueError("token 数量是空的。")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([kKmM]?)", text)
    if not m:
        raise ValueError(f"看不懂这个 token 数量：{raw!r}")
    number = float(m.group(1))
    unit = m.group(2).lower()
    if unit == "k":
        number *= 1024
    elif unit == "m":
        number *= 1024 * 1024
    value = int(round(number))
    if value < 1:
        raise ValueError("token 数量至少得是 1。")
    return value


def human_tokens(n: int) -> str:
    def trim(value: float, unit: str) -> str:
        text = f"{value:.1f}".rstrip("0").rstrip(".")
        return f"{text}{unit}"

    if n >= 1024 * 1024:
        return trim(n / (1024 * 1024), "m")
    if n >= 1024:
        return trim(n / 1024, "k")
    return str(n)


def python_environment_report() -> str:
    """给设置里的 PY 检测用，不依赖第三方包"""
    import importlib
    import platform
    import shutil
    import sys

    lines = [
        "Agent Next Python 环境检测",
        f"Python: {sys.version.split()[0]}",
        f"解释器: {sys.executable}",
        f"平台: {platform.platform()}",
        f"架构: {platform.architecture()[0]}",
    ]
    for module in ("tkinter", "PIL", "powershell"):
        if module == "powershell":
            found = shutil.which("powershell") or shutil.which("pwsh")
            lines.append(f"PowerShell: {found or '未找到'}")
            continue
        try:
            importlib.import_module(module)
            lines.append(f"{module}: 可用")
        except Exception as exc:
            lines.append(f"{module}: 不可用（{exc}）")
    try:
        import tkinter as _tk

        lines.append(f"Tk: {_tk.TkVersion}")
    except Exception:
        pass
    return "\n".join(lines)


def sanitize_config(raw: dict[str, Any]) -> dict[str, Any]:
    """补默认值、压类型，顺便把明显离谱的数字按回去。"""
    data = dict(DEFAULT_CONFIG)
    if isinstance(raw, dict):
        data.update({k: v for k, v in raw.items() if k in DEFAULT_CONFIG})

    data["base_url"] = str(data["base_url"] or "").strip()
    data["api_key"] = str(data["api_key"] or "").strip()
    data["model"] = str(data["model"] or "").strip()
    data["system_prompt"] = str(data["system_prompt"] or "")

    try:
        data["max_tokens"] = max(1, min(1_048_576, parse_token_count(data["max_tokens"])))
    except (ValueError, TypeError):
        data["max_tokens"] = DEFAULT_CONFIG["max_tokens"]

    try:
        data["temperature"] = max(0.0, min(2.0, float(data["temperature"])))
    except (ValueError, TypeError):
        data["temperature"] = DEFAULT_CONFIG["temperature"]

    try:
        data["top_p"] = max(0.0, min(1.0, float(data["top_p"])))
    except (ValueError, TypeError):
        data["top_p"] = DEFAULT_CONFIG["top_p"]

    effort = str(data.get("reasoning_effort", "off")).lower()
    data["reasoning_effort"] = (
        effort if effort in ("off", "low", "medium", "high", "max") else "off"
    )
    data["send_thinking_off"] = bool(data.get("send_thinking_off", False))
    data["language"] = "en" if str(data.get("language", "zh")).lower().startswith("en") else "zh"

    try:
        data["timeout"] = max(5, min(3600, int(float(data["timeout"]))))
    except (ValueError, TypeError):
        data["timeout"] = DEFAULT_CONFIG["timeout"]

    data["stream"] = bool(data["stream"])
    data["show_thinking"] = bool(data["show_thinking"])
    data["open_console"] = bool(data["open_console"])
    data["theme"] = "light" if str(data.get("theme", "")).lower() == "light" else "dark"
    try:
        data["font_size"] = max(9, min(14, int(float(data.get("font_size", 10)))))
    except (TypeError, ValueError):
        data["font_size"] = 10

    clean_profiles = []
    raw_profiles = data.get("profiles") if isinstance(data.get("profiles"), list) else []
    for item in raw_profiles[:50]:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip() or "未命名配置"
        payload = {key: value for key, value in item.items() if key != "profiles"}
        profile = sanitize_config(payload)
        profile["name"] = name
        clean_profiles.append(profile)
    data["profiles"] = clean_profiles
    return data



DPAPI_PREFIX = "dpapi:"


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.c_uint32),
        ("pbData", ctypes.c_void_p),
    ]


def _make_blob(payload: bytes):
    buffer = ctypes.create_string_buffer(payload, len(payload))
    blob = _DataBlob(len(payload), ctypes.cast(buffer, ctypes.c_void_p))
    return blob, buffer


def protect_secret(text: str) -> str:
    """用当前 Windows 用户的 DPAPI 加密，拿不到就原样退回"""
    value = str(text or "")
    if not value or value.startswith(DPAPI_PREFIX) or sys.platform != "win32":
        return value
    try:
        in_blob, _buffer = _make_blob(value.encode("utf-8"))
        out_blob = _DataBlob()
        ok = ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(in_blob),
            None,
            None,
            None,
            None,
            1,
            ctypes.byref(out_blob),
        )
        if not ok:
            return value
        try:
            encrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(out_blob.pbData))
        return DPAPI_PREFIX + base64.b64encode(encrypted).decode("ascii")
    except Exception:
        return value


def unprotect_secret(text: str) -> str:
    value = str(text or "")
    if not value.startswith(DPAPI_PREFIX):
        return value
    if sys.platform != "win32":
        return ""
    try:
        encrypted = base64.b64decode(value[len(DPAPI_PREFIX) :])
        in_blob, _buffer = _make_blob(encrypted)
        out_blob = _DataBlob()
        ok = ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(in_blob),
            None,
            None,
            None,
            None,
            1,
            ctypes.byref(out_blob),
        )
        if not ok:
            return ""
        try:
            raw = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(out_blob.pbData))
        return raw.decode("utf-8", "replace")
    except Exception:
        return ""


class Config:
    """config.json 的读写

    Windows 下 API Key 会用当前用户的 DPAPI 加密，其他平台退回明文
    """

    def __init__(self, path: Path | str = CONFIG_PATH):
        self.path = Path(path)
        self.data = self.load()

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return dict(DEFAULT_CONFIG)
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return dict(DEFAULT_CONFIG)
        if not isinstance(raw, dict):
            return dict(DEFAULT_CONFIG)
        raw = copy.deepcopy(raw)
        raw["api_key"] = unprotect_secret(raw.get("api_key", ""))
        for profile in raw.get("profiles") or []:
            if isinstance(profile, dict):
                profile["api_key"] = unprotect_secret(profile.get("api_key", ""))
        return sanitize_config(raw)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        storage = copy.deepcopy(self.data)
        storage["api_key"] = protect_secret(storage.get("api_key", ""))
        for profile in storage.get("profiles") or []:
            if isinstance(profile, dict):
                profile["api_key"] = protect_secret(profile.get("api_key", ""))
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(
            json.dumps(storage, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, self.path)


def is_local_url(url: str) -> bool:
    lowered = (url or "").lower()
    return any(
        host in lowered
        for host in ("127.0.0.1", "localhost", "0.0.0.0", "192.168.", "10.", "::1")
    )



def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def make_session(title: str = "新会话", prompt: str = "") -> dict[str, Any]:
    stamp = now_iso()
    return {
        "id": uuid.uuid4().hex[:12],
        "title": title,
        "created": stamp,
        "updated": stamp,
        "messages": [],
        "notes": "",
        "prompt": prompt,
    }


def session_path(session_id: str) -> Path:
    return SESSIONS_DIR / f"{session_id}.json"


def save_session(session: dict[str, Any]) -> None:
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    session["updated"] = now_iso()
    path = session_path(session["id"])
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(session, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(tmp, path)


def load_session(session_id: str) -> dict[str, Any] | None:
    path = session_path(session_id)
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(raw, dict):
        return None
    raw.setdefault("id", session_id)
    raw.setdefault("title", "新会话")
    raw.setdefault("messages", [])
    raw.setdefault("created", now_iso())
    raw.setdefault("updated", raw["created"])
    raw.setdefault("notes", "")
    raw.setdefault("prompt", "")
    return raw


def list_sessions() -> list[dict[str, Any]]:
    if not SESSIONS_DIR.exists():
        return []
    sessions = []
    for path in SESSIONS_DIR.glob("*.json"):
        session = load_session(path.stem)
        if session:
            sessions.append(session)
    sessions.sort(key=lambda s: str(s.get("updated", "")), reverse=True)
    return sessions


def delete_session(session_id: str) -> None:
    try:
        session_path(session_id).unlink()
    except FileNotFoundError:
        pass


def title_from_messages(messages: list[dict[str, Any]], fallback: str = "新会话") -> str:
    for msg in messages:
        if msg.get("role") != "user":
            continue
        line = " ".join(str(msg.get("content", "")).split())
        if line:
            return line[:24] + ("…" if len(line) > 24 else "")
    return fallback



_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_WORD_RE = re.compile(r"[A-Za-z0-9_]+")


def estimate_tokens(text: str) -> int:
    """估鱼重式估算：中文按字，英文按词，符号按零头。

    真按 tokenizer 来算得拖半吨依赖进来，不值当。误差通常在两成以内，
    对“还有没有超出上限”这个问题来说够用了。
    """
    if not text:
        return 0
    cjk = len(_CJK_RE.findall(text))
    words = len(_WORD_RE.findall(text))
    rest = max(0, len(text) - cjk)
    return max(1, int(round(cjk * 0.9 + words * 1.3 + rest * 0.25)))


def messages_token_estimate(messages: list[dict[str, Any]]) -> int:
    total = 0
    for msg in messages:
        content = str(msg.get("content", ""))
        total += estimate_tokens(content) + 4
    return total



class ConversationFileError(Exception):
    """文件看不懂的时候抛这个，界面上会原样把话转述给用户。"""


class ImportedConversation:
    def __init__(
        self,
        title: str,
        messages: list[dict[str, Any]],
        notes: str = "",
        source_format: str = "",
        prompt: str = "",
    ):
        self.title = title
        self.messages = messages
        self.notes = notes
        self.source_format = source_format
        self.prompt = prompt

    def __repr__(self) -> str:
        return (
            f"<ImportedConversation {self.title!r} "
            f"{len(self.messages)} msgs from {self.source_format}>"
        )


_BLOCK_OPEN = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\{\s*[\[{]?\s*\(\s*$"
)
_BLOCK_CLOSE = re.compile(r"^\s*\)\]\}\s*$")
_BLOCK_TAIL = re.compile(r"^\s*\{\s*[\[{]?\s*\(\s*$")
_TURN_MARKER = re.compile(r"^\s*\d+(?:-\d+)*\s*$")
_BARE_KEY = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*$")
_ESCAPED_CLOSE = re.compile(r"^\\(?=\\*\s*\)\]\}\s*$)")
_INLINE_FIELD = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\{\s*[\[{]?\s*\((.*)\)\]\}\s*$"
)

_TERMINATOR_LINE = re.compile(r"\\*\s*\)\]\}\s*")


def escape_transcript_text(text: str) -> str:
    """把可能被当成结束符的行转义掉，读写器各认一层"""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    escaped = []
    for line in lines:
        if _TERMINATOR_LINE.fullmatch(line):
            line = "\\" + line
        escaped.append(line)
    return "\n".join(escaped)


def _transcript_block(key: str, text: str) -> str:
    return f"{key}{{[(\n{escape_transcript_text(text.strip(chr(10)))}\n)]}}"


def _transcript_title(title: str) -> str:
    single = " ".join(title.split())
    if not single:
        single = "未命名对话"
    if ")]}" in single:
        return _transcript_block("title", single)
    return f"title{{[({single})]}}"


def render_transcript(
    messages: list[dict[str, Any]],
    title: str,
    notes: str = "",
    api: str = "",
    prompt: str = "",
) -> str:
    """把会话写成通用的 Agent Next Universal

    Flash 和 Pro 都吃这一种；老 Turn{[(n)]} 文件仍然能读
    """
    turns: list[dict[str, list]] = []
    for message in messages:
        role = str(message.get("role") or "")
        if role == "user":
            turns.append({"system": [], "user": [message], "assistant": []})
        elif role == "assistant":
            if not turns:
                turns.append({"system": [], "user": [], "assistant": []})
            turns[-1]["assistant"].append(message)
        elif role == "system":
            if not turns:
                turns.append({"system": [], "user": [], "assistant": []})
            turns[-1]["system"].append(message)

    parts = [_transcript_title(title)]
    parts.append(f"API{{[({api.strip() or '默认配置'})]}}")
    parts.append("version{[(Universal)]}")
    if prompt and prompt.strip():
        parts.append(_transcript_block("Prompt", prompt.strip()))
    note_lines = [notes.strip()] if notes and notes.strip() else []
    note_lines.append(f"格式：{TRANSCRIPT_FORMAT}")
    note_lines.append(f"导出：{datetime.now().astimezone().isoformat(timespec='seconds')}")
    parts.append(_transcript_block("ConversationNotes", "\n".join(note_lines)))
    parts.append("Start")

    turn_number = 0
    for turn in turns:
        turn_number += 1
        parts.append(str(turn_number))
        for message in turn["system"]:
            content = str(message.get("content") or "").strip()
            if content:
                parts.append(_transcript_block("system", content))
        for message in turn["user"]:
            content = str(message.get("content") or "").strip()
            if content:
                parts.append(_transcript_block("user", content))
        thinking = "\n\n".join(
            str(m.get("reasoning") or "").strip()
            for m in turn["assistant"]
            if str(m.get("reasoning") or "").strip()
        )
        main = "\n\n".join(
            str(m.get("content") or "").strip()
            for m in turn["assistant"]
            if str(m.get("content") or "").strip()
        )
        error = "\n\n".join(
            str(m.get("error") or "").strip()
            for m in turn["assistant"]
            if str(m.get("error") or "").strip()
        )
        if thinking:
            parts.append(_transcript_block("AIthinking", thinking))
        if main:
            parts.append(_transcript_block("AImaintext", main))
        if error:
            parts.append(_transcript_block("error", error))
    parts.append("End")
    return "\n".join(parts) + "\n"


def render_high_compat(
    messages: list[dict[str, Any]],
    title: str,
    notes: str = "",
    api: str = "",
    prompt: str = "",
) -> str:
    """高兼容格式：标准 JSON，给别的工具留一条直路"""
    payload = {
        "format": "Agent Next High Compatibility",
        "version": 1,
        "title": title or "未命名对话",
        "api": api,
        "notes": notes,
        "prompt": prompt,
        "exported_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "messages": [
            {
                "role": str(message.get("role") or "user"),
                "content": str(message.get("content") or ""),
                "reasoning": str(message.get("reasoning") or ""),
                "error": str(message.get("error") or ""),
                "attachments": message.get("attachments") or [],
            }
            for message in messages
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _read_text_any(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "utf-16"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _split_custom_fields(text: str) -> list[tuple[str, str]]:
    """把通用格式拆成 (KEY, 内容) 序列

    兼容：
      user{[(文字)]}
      user{{(文字)]}
      user 换行 {[( ... )]}
      裸数字轮次 1 / 2-1
    """
    records: list[tuple[str, str]] = []
    open_key: str | None = None
    pending_key: str | None = None
    buffer: list[str] = []

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.rstrip("\r")
        if open_key is not None:
            if _BLOCK_CLOSE.match(line):
                records.append((open_key, "\n".join(buffer).strip("\n")))
                open_key = None
                buffer = []
            elif _ESCAPED_CLOSE.match(line):
                buffer.append(line[1:])
            else:
                buffer.append(line)
            continue

        if not line.strip():
            continue

        if pending_key is not None:
            if _BLOCK_TAIL.match(line):
                open_key = pending_key
                pending_key = None
                buffer = []
                continue
            pending_key = None

        if _TURN_MARKER.match(line):
            records.append(("__turn__", line.strip()))
            continue

        inline = _INLINE_FIELD.match(line)
        if inline:
            records.append((inline.group(1), inline.group(2).strip()))
            continue

        opener = _BLOCK_OPEN.match(line)
        if opener:
            open_key = opener.group(1)
            buffer = []
            continue

        bare = _BARE_KEY.match(line)
        if bare:
            pending_key = bare.group(1)
            continue


    if open_key is not None:
        raise ConversationFileError(
            f"文件读到第 {len(text.splitlines())} 行时还没等到 )]}}，"
            f"「{open_key}」这一段像是半截被掐断了。"
        )
    return records


def _looks_like_custom_format(text: str) -> bool:
    return bool(
        re.search(r"(?m)^\s*[A-Za-z_][A-Za-z0-9_]*\s*\{\s*[\[{]", text)
        or re.search(r"(?m)^\s*Turn\s*$", text)
        or re.search(r"(?m)^\s*(Start|End)\s*$", text)
    )


def parse_custom_transcript(
    text: str, fallback_title: str = "导入的对话"
) -> ImportedConversation:
    records = _split_custom_fields(text)
    if not records:
        raise ConversationFileError(
            "文件里没有找到任何 {[( ... )]} 字段，可能不是这种格式。"
        )

    title = ""
    notes = ""
    prompt = ""
    turns: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for key, value in records:
        key_lower = key.lower()
        if key == "__turn__":
            current = {"users": [], "systems": [], "main": None, "thinking": "", "extra": [], "error": ""}
            turns.append(current)
            continue
        if key_lower == "title" and not title:
            title = value.strip()
            continue
        if key_lower in ("prompt", "systemprompt", "perconversationprompt"):
            prompt = value.strip()
            continue
        if key_lower in ("conversationnotes", "notes", "note"):
            notes = value
            continue
        if key_lower in ("api", "version"):
            continue
        if key_lower == "turn":
            current = {"users": [], "systems": [], "main": None, "thinking": "", "extra": [], "error": ""}
            turns.append(current)
            continue

        if current is None:
            if key_lower in ("user", "aimaintext", "aitext", "assistant", "aithinking", "system", "error"):
                current = {"users": [], "systems": [], "main": None, "thinking": "", "extra": [], "error": ""}
                turns.append(current)
            else:
                continue

        if key_lower == "user":
            current["users"].append(value)
        elif key_lower in ("aimaintext", "aitext", "assistant"):
            if current["main"] is None:
                current["main"] = value
            else:
                current["main"] += "\n\n" + value
        elif key_lower == "aithinking":
            current["thinking"] = value
        elif key_lower == "system":
            current["systems"].append(value)
        elif key_lower == "error":
            current["error"] = value
        else:
            current["extra"].append(value)

    messages: list[dict[str, Any]] = []
    system_texts: list[str] = []
    for turn in turns:
        for system_text in turn["systems"]:
            if system_text.strip():
                system_texts.append(system_text.strip())
        for user_text in turn["users"]:
            if user_text.strip():
                messages.append(
                    {"role": "user", "content": user_text.strip(), "ts": ""}
                )
        thinking = (turn["thinking"] or "").strip()
        main = (turn["main"] or "").strip()
        if thinking or main:
            msg: dict[str, Any] = {
                "role": "assistant",
                "content": main,
                "ts": "",
            }
            if thinking:
                msg["reasoning"] = thinking
            messages.append(msg)

    if not prompt and system_texts:
        prompt = "\n\n".join(system_texts)

    if not messages:
        raise ConversationFileError("字段都读到了，但里面一条对话也没有。")

    if not title:
        title = title_from_messages(messages, fallback_title)
    return ImportedConversation(
        title=title,
        messages=messages,
        notes=notes,
        source_format=TRANSCRIPT_FORMAT,
        prompt=prompt,
    )


def _coerce_content(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("text") is not None:
                    parts.append(str(item.get("text")))
                elif item.get("content") is not None:
                    parts.append(_coerce_content(item.get("content")))
        return "\n".join(p for p in parts if p)
    if isinstance(value, dict):
        return _coerce_content(value.get("text") or value.get("content"))
    return str(value)


def _messages_from_json_list(raw_messages: list[Any]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    for item in raw_messages:
        if not isinstance(item, dict):
            continue
        role = str(
            item.get("role") or item.get("from") or item.get("speaker") or ""
        ).strip().lower()
        role = {
            "human": "user",
            "用户": "user",
            "ai": "assistant",
            "bot": "assistant",
            "model": "assistant",
            "模型": "assistant",
        }.get(role, role)
        if role not in ("user", "assistant", "system"):
            continue

        content = _coerce_content(
            item.get("content")
            if "content" in item
            else item.get("text") or item.get("message")
        ).strip()
        if not content:
            continue

        reasoning = _coerce_content(
            item.get("reasoning_content")
            or item.get("reasoning")
            or item.get("thinking")
            or ""
        ).strip()

        msg: dict[str, Any] = {
            "role": role,
            "content": content,
            "ts": str(item.get("ts") or item.get("timestamp") or item.get("time") or ""),
        }
        if reasoning:
            msg["reasoning"] = reasoning
        if item.get("model"):
            msg["model"] = str(item["model"])
        messages.append(msg)
    return messages


def parse_json_conversation(
    text: str, fallback_title: str = "导入的对话"
) -> ImportedConversation:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConversationFileError(f"JSON 解析失败：第 {exc.lineno} 行附近。") from exc

    title = ""
    prompt = ""
    raw_messages: list[Any] | None = None

    if isinstance(data, dict):
        title = str(data.get("title") or data.get("name") or "").strip()
        prompt = str(
            data.get("prompt")
            or data.get("system_prompt")
            or data.get("systemPrompt")
            or ""
        ).strip()
        for key in ("messages", "conversation", "chat", "history", "turns"):
            value = data.get(key)
            if isinstance(value, list):
                raw_messages = value
                break
        if raw_messages is None and isinstance(data.get("data"), dict):
            value = data["data"].get("messages")
            if isinstance(value, list):
                raw_messages = value
    elif isinstance(data, list):
        raw_messages = data

    if raw_messages is None:
        raise ConversationFileError(
            "JSON 里没有找到 messages / conversation 数组，不知道该从哪读起。"
        )

    messages = _messages_from_json_list(raw_messages)
    system_texts = [
        str(m.get("content") or "").strip()
        for m in messages
        if m.get("role") == "system" and str(m.get("content") or "").strip()
    ]
    messages = [m for m in messages if m.get("role") != "system"]
    if not prompt and system_texts:
        prompt = "\n\n".join(system_texts)
    if not messages:
        raise ConversationFileError("JSON 读出来了，但里面没有可用的 user/assistant 消息。")

    if not title:
        title = title_from_messages(messages, fallback_title)
    return ImportedConversation(
        title=title, messages=messages, source_format="JSON", prompt=prompt
    )


def load_conversation_file(path: Path | str) -> ImportedConversation:
    file_path = Path(path)
    if not file_path.exists():
        raise ConversationFileError(f"文件不存在：{file_path}")
    if not file_path.is_file():
        raise ConversationFileError(f"这不是个文件：{file_path}")

    text = _read_text_any(file_path)
    if not text.strip():
        raise ConversationFileError("文件是空的，连个标点都没有。")

    suffix = file_path.suffix.lower()
    looks_custom = _looks_like_custom_format(text)

    if suffix == ".json" and not looks_custom:
        return parse_json_conversation(text, fallback_title=file_path.stem)

    if looks_custom:
        return parse_custom_transcript(text, fallback_title=file_path.stem)

    try:
        return parse_json_conversation(text, fallback_title=file_path.stem)
    except ConversationFileError as json_error:
        raise ConversationFileError(
            "认不出这个文件。支持 Agent Next Text Universal 的 {[( )]} 对话格式，"
            "也支持带 messages 数组的 JSON。\n\n"
            f"JSON 解析器最后说的话：{json_error}"
        ) from json_error



class ApiError(Exception):
    def __init__(self, message: str, status: int | None = None, detail: str = ""):
        super().__init__(message)
        self.status = status
        self.detail = detail


def _http_error_message(status: int, body: str) -> str:
    hints = {
        400: "请求被拒了（400）。多半是参数不对，比如模型名或者消息格式。",
        401: "API Key 不对或已过期（401）。检查设置里那一串，注意别把前后空格一起粘进去。",
        402: "账户余额见底了（402）。这个客户端变不出钱，只能提醒你。",
        403: "这个 Key 没有调用该模型的权限（403）。",
        404: "接口地址或模型名找不到（404）。先确认 Base URL 有没有少写 /v1，再检查模型名。",
        422: "参数没通过校验（422）。把最大 tokens 或温度看一眼。",
        429: "被限流了（429）。服务端的意思是“你慢点”，等一会儿再试，别跟它硬碰硬。",
        500: "服务端自己出了点状况（500）。这不是你敲错了什么，过会儿再试。",
        502: "网关那头没接住（502）。通常是对方在维护。",
        503: "服务暂时不可用（503）。",
        504: "服务端超时了（504）。",
    }
    message = hints.get(status, f"接口返回了 HTTP {status}。")
    snippet = " ".join(body.split())[:400]
    if snippet:
        message += f"\n\n服务端原话：{snippet}"
    return message


def _network_error_message(exc: BaseException, timeout: int) -> str:
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return (
            f"等了 {timeout} 秒，服务端一个字节都没吐。\n"
            "检查网络，或者把设置里的超时调大一点。"
        )
    reason = getattr(exc, "reason", exc)
    return (
        f"连不上接口：{reason}\n"
        "本地模型的话，先看看 Ollama / LM Studio 有没有真的在跑。"
    )


class ChatClient:
    """一个只认 OpenAI 兼容接口的小客户端。

    不做自动重试。断线就断线，重试这种事让它自己决定，
    否则月底账单会替你决定。
    """

    def __init__(self, config: dict[str, Any], logger=None):
        self.config = sanitize_config(config)
        self._active_response = None
        self.logger = logger
        self._log(
            "CONFIG",
            f"model={self.config['model']} max_tokens={self.config['max_tokens']} "
            f"temperature={self.config['temperature']} top_p={self.config.get('top_p')} "
            f"reasoning_effort={self.config.get('reasoning_effort')} "
            f"stream={self.config['stream']} timeout={self.config['timeout']}",
        )

    def _log(self, tag: str, message: Any = "", level: str = "INFO") -> None:
        if self.logger is not None:
            self.logger.log(tag, message, level)


    @property
    def endpoint(self) -> str:
        base = self.config["base_url"].strip().rstrip("/")
        if not base:
            raise ApiError("接口地址是空的。打开设置，至少给它一个域名。")
        if base.endswith("/chat/completions"):
            return base
        return base + "/chat/completions"

    @property
    def models_endpoint(self) -> str:
        base = self.config["base_url"].strip().rstrip("/")
        if not base:
            raise ApiError("接口地址是空的。打开设置，至少给它一个域名。")
        if base.endswith("/chat/completions"):
            base = base[: -len("/chat/completions")]
        return base + "/models"

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "text/event-stream, application/json",
            "User-Agent": f"AgentNext/{APP_VERSION}",
        }
        key = self.config["api_key"]
        if key:
            headers["Authorization"] = f"Bearer {key}"
        return headers

    def _payload(
        self,
        messages: list[dict[str, Any]],
        stream: bool,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        payload = {
            "model": self.config["model"],
            "messages": messages,
            "max_tokens": int(max_tokens or self.config["max_tokens"]),
            "temperature": float(self.config["temperature"]),
            "top_p": float(self.config.get("top_p", 1.0)),
            "stream": bool(stream),
        }
        effort = str(self.config.get("reasoning_effort", "off")).lower()
        self._thinking_sent = False
        if effort in ("low", "medium", "high", "max"):
            payload["reasoning_effort"] = effort
            self._thinking_sent = True
        elif bool(self.config.get("send_thinking_off", False)):
            payload["enable_thinking"] = False
            self._thinking_sent = True
        return payload

    def _request(
        self,
        messages: list[dict[str, Any]],
        stream: bool,
        max_tokens: int | None = None,
    ) -> urllib.request.Request:
        payload = self._payload(messages, stream, max_tokens)
        headers = self._headers()
        masked_headers = {
            key: (
                f"Bearer {mask_secret(value.removeprefix('Bearer '))}"
                if key.lower() == "authorization"
                else value
            )
            for key, value in headers.items()
        }
        self._log("HTTP", f"POST {self.endpoint}")
        self._log("HTTP", "headers=" + json.dumps(masked_headers, ensure_ascii=False))
        self._log("REQUEST", json.dumps(payload, ensure_ascii=False, indent=2))
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return urllib.request.Request(
            self.endpoint, data=body, headers=headers, method="POST"
        )

    def _open(self, messages, stream, max_tokens):
        req = self._request(messages, stream, max_tokens)
        try:
            response = urllib.request.urlopen(req, timeout=self.config["timeout"])
            try:
                content_type = response.headers.get("Content-Type", "")
            except Exception:
                content_type = ""
            self._log(
                "HTTP",
                f"{getattr(response, 'status', '?')} {getattr(response, 'reason', '')} "
                f"content-type={content_type}",
            )
            return response
        except urllib.error.HTTPError as exc:
            try:
                body = exc.read().decode("utf-8", "replace")
            except Exception:
                body = ""
            self._log("HTTP", f"{exc.code} {exc.reason}", "ERROR")
            self._log("HTTP", body, "ERROR")
            context_error = any(
                marker in body.lower()
                for marker in (
                    "context_length",
                    "context length",
                    "maximum context",
                    "too many tokens",
                    "token limit",
                    "context window",
                )
            )
            if (
                exc.code in (400, 404, 422)
                and getattr(self, "_thinking_sent", False)
                and not context_error
            ):
                self._log("HTTP", "retry without thinking fields", "WARN")
                old_config = self.config
                fallback = dict(old_config)
                fallback["reasoning_effort"] = "off"
                fallback["send_thinking_off"] = False
                self.config = fallback
                try:
                    return self._open(messages, stream, max_tokens)
                finally:
                    self.config = old_config
            raise ApiError(
                _http_error_message(exc.code, body), status=exc.code
            ) from exc
        except urllib.error.URLError as exc:
            self._log("HTTP", f"URLError: {exc}", "ERROR")
            raise ApiError(_network_error_message(exc, self.config["timeout"])) from exc
        except (socket.timeout, TimeoutError) as exc:
            self._log("HTTP", f"Timeout: {exc}", "ERROR")
            raise ApiError(
                _network_error_message(exc, self.config["timeout"])
            ) from exc


    def chat(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        response = self._open(messages, stream=False, max_tokens=max_tokens)
        try:
            raw = response.read()
        except (socket.timeout, TimeoutError) as exc:
            self._log("RESPONSE", f"read timeout: {exc}", "ERROR")
            raise ApiError(_network_error_message(exc, self.config["timeout"])) from exc
        finally:
            response.close()

        raw_text = raw.decode("utf-8", "replace")
        self._log("RESPONSE", raw_text)
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ApiError("服务端返回的不是 JSON，可能地址指到了别的服务上。") from exc

        if isinstance(data, dict) and data.get("error"):
            error = data["error"]
            detail = error.get("message") if isinstance(error, dict) else str(error)
            self._log("RESPONSE", f"error: {detail}", "ERROR")
            raise ApiError(f"服务端报错：{detail}")

        try:
            choice = (data.get("choices") or [])[0]
            message = choice.get("message") or {}
        except (IndexError, AttributeError):
            raise ApiError("响应里没有 choices，格式不太对劲。")

        result = {
            "content": _coerce_content(message.get("content")),
            "reasoning": _coerce_content(
                message.get("reasoning_content") or message.get("reasoning") or ""
            ),
            "usage": data.get("usage") or {},
        }
        self._log(
            "RESULT",
            f"content={len(result['content'])} chars reasoning={len(result['reasoning'])} chars "
            f"usage={json.dumps(result['usage'], ensure_ascii=False)}",
        )
        return result


    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        stop_event=None,
    ) -> Iterator[dict[str, Any]]:
        """逐段吐出事件：reasoning / content / usage / done。

        SSE 的脾气是一行一行往外挤，挤完一句 [DONE] 就下班。
        这协议傻得可爱，傻到不会骗你。
        """
        allow_reasoning = str(
            self.config.get("reasoning_effort", "off")
        ).lower() in ("low", "medium", "high", "max")
        if not allow_reasoning:
            self._log("STREAM", "reasoning disabled by config")
        response = self._open(messages, stream=True, max_tokens=None)
        self._active_response = response
        try:
            content_type = ""
            try:
                content_type = (response.headers.get("Content-Type") or "").lower()
            except Exception:
                pass

            if content_type.startswith("application/json"):
                raw = response.read()
                raw_text = raw.decode("utf-8", "replace")
                self._log("RESPONSE", raw_text)
                data = json.loads(raw_text)
                if data.get("error"):
                    error = data["error"]
                    detail = error.get("message") if isinstance(error, dict) else str(error)
                    self._log("RESPONSE", f"error: {detail}", "ERROR")
                    raise ApiError(f"服务端报错：{detail}")
                choice = (data.get("choices") or [{}])[0]
                message = choice.get("message") or {}
                reasoning = _coerce_content(
                    message.get("reasoning_content") or message.get("reasoning") or ""
                )
                content = _coerce_content(message.get("content"))
                if reasoning and allow_reasoning:
                    yield {"type": "reasoning", "text": reasoning}
                if content:
                    yield {"type": "content", "text": content}
                if data.get("usage"):
                    yield {"type": "usage", "usage": data["usage"]}
                yield {"type": "done"}
                return

            for raw_line in response:
                if stop_event is not None and stop_event.is_set():
                    self._log("STREAM", "stopped by user")
                    break
                line = raw_line.decode("utf-8", "replace").strip()
                if line:
                    self._log("SSE", line)
                if not line or line.startswith(":"):
                    continue
                if not line.startswith("data:"):
                    continue
                data_text = line[5:].strip()
                if data_text == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_text)
                except json.JSONDecodeError:
                    self._log("SSE", "could not parse data line", "WARN")
                    continue

                if isinstance(chunk, dict) and chunk.get("error"):
                    error = chunk["error"]
                    detail = error.get("message") if isinstance(error, dict) else str(error)
                    self._log("SSE", f"error: {detail}", "ERROR")
                    raise ApiError(f"服务端报错：{detail}")

                if isinstance(chunk, dict) and chunk.get("usage"):
                    yield {"type": "usage", "usage": chunk["usage"]}

                choices = chunk.get("choices") if isinstance(chunk, dict) else None
                for choice in choices or []:
                    delta = choice.get("delta") or {}
                    reasoning = _coerce_content(
                        delta.get("reasoning_content") or delta.get("reasoning") or ""
                    )
                    content = _coerce_content(delta.get("content"))
                    if reasoning and allow_reasoning:
                        yield {"type": "reasoning", "text": reasoning}
                    if content:
                        yield {"type": "content", "text": content}

            self._log("STREAM", "done")
            yield {"type": "done"}
        except (socket.timeout, TimeoutError) as exc:
            self._log("STREAM", f"timeout: {exc}", "ERROR")
            raise ApiError(_network_error_message(exc, self.config["timeout"])) from exc
        except urllib.error.HTTPError as exc:
            self._log("STREAM", f"HTTP {exc.code}", "ERROR")
            raise ApiError(
                _http_error_message(exc.code, ""), status=exc.code
            ) from exc
        finally:
            self._active_response = None
            try:
                response.close()
            except Exception:
                pass

    def abort(self) -> None:
        """从别的线程把连接掐掉。有点粗暴，但停止按钮就该这么干。"""
        response = self._active_response
        if response is None:
            return
        try:
            response.close()
        except Exception:
            pass


    def list_models(self) -> list[str]:
        """问服务端：你这儿到底有哪些模型？

        走的是 OpenAI 那套 GET /models。有些中转服务没实现这个接口，
        那就老老实实手动填，不丢人。
        """
        endpoint = self.models_endpoint
        headers = self._headers()
        headers["Accept"] = "application/json"
        self._log("HTTP", f"GET {endpoint}")
        request = urllib.request.Request(endpoint, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(
                request, timeout=self.config["timeout"]
            ) as response:
                raw = response.read()
                self._log("HTTP", f"{getattr(response, 'status', '?')} models")
        except urllib.error.HTTPError as exc:
            try:
                body = exc.read().decode("utf-8", "replace")
            except Exception:
                body = ""
            self._log("HTTP", f"{exc.code} {exc.reason} {body}", "ERROR")
            message = _http_error_message(exc.code, body)
            if exc.code in (404, 405):
                message += "\n这个服务看起来没实现 /models，模型名只能手填了。"
            raise ApiError(message, status=exc.code) from exc
        except urllib.error.URLError as exc:
            raise ApiError(_network_error_message(exc, self.config["timeout"])) from exc
        except (socket.timeout, TimeoutError) as exc:
            raise ApiError(_network_error_message(exc, self.config["timeout"])) from exc

        try:
            data = json.loads(raw.decode("utf-8", "replace"))
        except json.JSONDecodeError as exc:
            raise ApiError("模型列表不是 JSON，这个地址可能写歪了。") from exc

        if isinstance(data, dict) and data.get("error"):
            error = data["error"]
            detail = error.get("message") if isinstance(error, dict) else str(error)
            raise ApiError(f"服务端报错：{detail}")

        items: Any = None
        if isinstance(data, dict):
            items = data.get("data")
            if items is None:
                items = data.get("models")
        elif isinstance(data, list):
            items = data

        ids: list[str] = []
        for item in items or []:
            if isinstance(item, str):
                name = item.strip()
            elif isinstance(item, dict):
                name = str(item.get("id") or item.get("name") or "").strip()
            else:
                continue
            if name and name not in ids:
                ids.append(name)

        if not ids:
            raise ApiError(
                "服务端回话了，但里面没有模型清单。\n"
                "有的中转会把这个接口关掉，模型名还是手动填吧。"
            )
        return ids


    def ping(self) -> str:
        result = self.chat(
            [{"role": "user", "content": "回复「通了」两个字，别多说。"}],
            max_tokens=24,
        )
        text = (result.get("content") or "").strip()
        if not text and result.get("reasoning"):
            text = "（模型只思考没说话）"
        return text or "（空回复）"


