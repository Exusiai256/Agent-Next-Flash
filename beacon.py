#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agent Next 启动器。

平时双击 run.bat，或者：

    python beacon.py

想拍张界面截图自娱自乐：

    python beacon.py --shot screenshot.png
"""


from __future__ import annotations

import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path


def _enable_windows_dpi() -> None:
    """高分屏上不声明 DPI，字会糊成一团雾。

    先戴眼镜再擦镜片，顺序不能反。
    """
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AgentNext.Client.1")
    except Exception:
        pass


def _capture_window(window, target: Path) -> None:
    from PIL import ImageGrab

    window.update_idletasks()
    window.update()
    x = window.winfo_rootx()
    y = window.winfo_rooty()
    width = window.winfo_width()
    height = window.winfo_height()
    bbox = (x, y, x + width, y + height)
    ImageGrab.grab(bbox=bbox).save(target)


def run_demo(target: Path, show_settings: bool = False) -> None:
    import beacon_core as core
    from beacon_ui import BeaconApp, SettingsDialog

    project = Path(__file__).resolve().parent
    demo_dir = project / "tests" / f"_shot_{uuid.uuid4().hex[:6]}"
    demo_dir.mkdir(parents=True, exist_ok=True)
    old_sessions_dir = core.SESSIONS_DIR
    core.SESSIONS_DIR = demo_dir / "sessions"
    demo_config = demo_dir / "config.json"
    demo_config.write_text(
        json.dumps({**core.DEFAULT_CONFIG, "api_key": ""}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    try:
        app = BeaconApp(config_path=demo_config, console=False)
        app.geometry("1180x780+170+40")
        app.update_idletasks()
        app.load_demo()
        app.lift()
        app.attributes("-topmost", True)
        app.update()
        from beacon_ui import apply_native_titlebar

        apply_native_titlebar(app)

        dialog = None
        if show_settings:
            dialog = SettingsDialog(app)
            dialog.update_idletasks()
            dialog.lift()

        def shoot() -> None:
            # 截图失败（比如 exe 里没打包 Pillow）也必须退出，不能挂着主循环
            try:
                app.update_idletasks()
                app.update()
                if dialog is not None and dialog.winfo_exists():
                    _capture_window(dialog, target)
                else:
                    _capture_window(app, target)
            except Exception as exc:
                try:
                    target.write_text(f"shot failed: {exc}", encoding="utf-8")
                except OSError:
                    pass
            finally:
                try:
                    if dialog is not None and dialog.winfo_exists():
                        dialog.destroy()
                except Exception:
                    pass
                app.destroy()

        app.after(1100, shoot)
        app.mainloop()
    finally:
        core.SESSIONS_DIR = old_sessions_dir
        shutil.rmtree(demo_dir, ignore_errors=True)


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _read_json(path: Path, default: dict) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default
    return value if isinstance(value, dict) else default


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _launch_oobe(base: Path, data_dir: Path) -> bool:
    candidates = [
        base / "AgentNextOOBE" / "AgentNextOOBE.exe",
        base.parent / "AgentNextOOBE" / "AgentNextOOBE.exe",
    ]
    for exe in candidates:
        if exe.exists():
            subprocess.Popen(
                [str(exe), "--data-dir", str(data_dir), "--project", str(base)],
                cwd=str(exe.parent),
            )
            return True
    script = base / "oobe" / "oobe.py"
    python = shutil.which("python") or shutil.which("py")
    if script.exists() and python:
        subprocess.Popen(
            [python, str(script), "--data-dir", str(data_dir), "--project", str(base)],
            cwd=str(base),
        )
        return True
    return False


def _first_run(base: Path, data_dir: Path) -> bool:
    usage_path = data_dir / "usage.json"
    usage = _read_json(usage_path, {"launches": 0})
    try:
        launches = int(usage.get("launches") or 0)
    except (TypeError, ValueError):
        launches = 0
    if launches >= 1:
        usage["launches"] = launches + 1
        _write_json(usage_path, usage)
        return False
    # 已经有配置或会话的老用户，不弹 OOBE，也不动他们的设置
    sessions = data_dir / "sessions"
    existing = (data_dir / "config.json").exists() or (
        sessions.exists() and any(sessions.glob("*.json"))
    )
    if existing:
        usage["launches"] = 1
        _write_json(usage_path, usage)
        return False
    if _launch_oobe(base, data_dir):
        return True
    usage["launches"] = 1
    _write_json(usage_path, usage)
    return False


def _apply_oobe(config_path: Path, data_dir: Path) -> None:
    oobe = _read_json(data_dir / "oobe.json", {})
    if not oobe.get("pending"):
        return
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        config = {}
    if not isinstance(config, dict):
        config = {}
    if oobe.get("language") in ("zh", "en"):
        config["language"] = oobe["language"]
    try:
        config["font_size"] = max(9, min(14, int(oobe.get("font_size") or 10)))
    except (TypeError, ValueError):
        pass
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    oobe["pending"] = False
    _write_json(data_dir / "oobe.json", oobe)


def _single_instance() -> bool:
    if sys.platform != "win32":
        return True
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_wchar_p,
    ]
    handle = kernel32.CreateMutexW(None, 0, "Local\\AgentNextFlash")
    if not handle:
        return True
    if kernel32.GetLastError() == 183:
        ctypes.windll.user32.MessageBoxW(
            0,
            "请勿执行超过两个软件，可能导致程序冲突",
            "Agent Next Flash",
            0x00000030,
        )
        return False
    globals()["_single_handle"] = handle
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Agent Next Flash")
    parser.add_argument(
        "--shot",
        metavar="PNG",
        help="导入示例对话后截一张图，然后退出（自检/演示用）",
    )
    parser.add_argument(
        "--shot-settings",
        action="store_true",
        help="配合 --shot，截设置窗口而不是主窗口",
    )
    console_group = parser.add_mutually_exclusive_group()
    console_group.add_argument(
        "--console",
        dest="console",
        action="store_true",
        help="启动时强制拉起 Agent Next PowerShell 控制台",
    )
    console_group.add_argument(
        "--no-console",
        dest="console",
        action="store_false",
        help="启动时不拉控制台",
    )
    parser.set_defaults(console=None)
    args = parser.parse_args()

    _enable_windows_dpi()

    if args.shot:
        os.environ["AGENT_NEXT_THEME"] = "dark"
        os.environ["AGENT_NEXT_FONT_SIZE"] = "10"
        from beacon_ui import BeaconApp, SettingsDialog

        run_demo(Path(args.shot), show_settings=args.shot_settings)
        return

    if not _single_instance():
        return

    base = _base_dir()
    data_dir = base / "data"
    if _first_run(base, data_dir):
        return
    _apply_oobe(data_dir / "config.json", data_dir)

    from beacon_core import Config

    theme_config = Config()
    os.environ["AGENT_NEXT_THEME"] = str(theme_config.data.get("theme", "dark"))
    os.environ["AGENT_NEXT_FONT_SIZE"] = str(theme_config.data.get("font_size", 10))
    from beacon_ui import BeaconApp

    app = BeaconApp(console=args.console)
    app.mainloop()


if __name__ == "__main__":
    main()
