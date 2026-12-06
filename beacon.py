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
import sys
import uuid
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
            app.update_idletasks()
            app.update()
            if dialog is not None and dialog.winfo_exists():
                _capture_window(dialog, target)
            else:
                _capture_window(app, target)
            if dialog is not None and dialog.winfo_exists():
                dialog.destroy()
            app.destroy()

        app.after(1100, shoot)
        app.mainloop()
    finally:
        core.SESSIONS_DIR = old_sessions_dir
        shutil.rmtree(demo_dir, ignore_errors=True)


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

    from beacon_core import Config

    theme_config = Config()
    os.environ["AGENT_NEXT_THEME"] = str(theme_config.data.get("theme", "dark"))
    os.environ["AGENT_NEXT_FONT_SIZE"] = str(theme_config.data.get("font_size", 10))
    from beacon_ui import BeaconApp

    app = BeaconApp(console=args.console)
    app.mainloop()


if __name__ == "__main__":
    main()
