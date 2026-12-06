#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agent Next 的底层日志

不搞花活，就是按行写文件，给 PowerShell 控制台 tail
线程安全，写失败也不影响主程序
"""

from __future__ import annotations

import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any


def mask_secret(value: Any, keep: int = 4) -> str:
    text = str(value or "")
    if not text:
        return ""
    if len(text) <= keep * 2:
        return "*" * len(text)
    return text[:keep] + "…" + text[-keep:]


class SessionLogger:
    """一次运行一个日志文件，写坏了就闭嘴"""

    def __init__(self, path: Path | str, echo: bool = False):
        self.path = Path(path)
        self.echo = echo
        self._lock = threading.Lock()
        self._file = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._file = self.path.open("a", encoding="utf-8", buffering=1)
        except OSError:
            self._file = None

    def _write(self, level: str, tag: str, message: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        text = str(message)
        lines = text.splitlines() or [""]
        rendered = [f"{stamp} [{level:<5}] [{tag}] {lines[0]}"]
        for line in lines[1:]:
            rendered.append(f"{'':>12} | {line}")
        block = "\n".join(rendered) + "\n"
        with self._lock:
            if self._file is not None:
                try:
                    self._file.write(block)
                    self._file.flush()
                except OSError:
                    pass
            if self.echo:
                try:
                    sys.stdout.write(block)
                    sys.stdout.flush()
                except Exception:
                    pass

    def log(self, tag: str, message: Any = "", level: str = "INFO") -> None:
        self._write(level.upper(), tag, str(message))

    def info(self, tag: str, message: Any = "") -> None:
        self.log(tag, message, "INFO")

    def warn(self, tag: str, message: Any = "") -> None:
        self.log(tag, message, "WARN")

    def error(self, tag: str, message: Any = "") -> None:
        self.log(tag, message, "ERROR")

    def close(self) -> None:
        with self._lock:
            if self._file is not None:
                try:
                    self._file.flush()
                    self._file.close()
                except OSError:
                    pass
                self._file = None


class NullLogger(SessionLogger):
    def __init__(self):
        super().__init__(Path(os.devnull))
        self._file = None
        self.echo = False
