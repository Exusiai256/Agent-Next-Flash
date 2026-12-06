#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agent Next · 对话转换器

专门把 DeepSeek 导出的 chat_sessions/*.json 转成 Agent Next Text v1.0
可以直接双击 convert.bat，或：

    python deepseek_converter.py
    python deepseek_converter.py 某个文件.json 另一个目录/

转换逻辑在 tools/deepseek_to_beacon.py 里，这里只负责选文件、给选项、
显示进度和结果。命令行版仍然保留，适合批量脚本。
"""


from __future__ import annotations

import os
import queue
import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk


PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "tools"))

import deepseek_to_beacon as converter

try:
    import beacon_core

    _look = beacon_core.Config()
    os.environ.setdefault("AGENT_NEXT_THEME", str(_look.data.get("theme", "dark")))
    os.environ.setdefault(
        "AGENT_NEXT_FONT_SIZE", str(_look.data.get("font_size", 10))
    )
except Exception:
    pass

from beacon_ui import (
    ACCENT,
    ACCENT_HOVER,
    BG,
    BORDER,
    CODE_BG,
    CODE_FG,
    DANGER,
    FAINT,
    MUTED,
    PANEL,
    PANEL_2,
    PANEL_3,
    SCROLL_ACTIVE,
    TEXT,
    AI,
    apply_native_titlebar,
    detect_fonts,
)


class ConverterApp(tk.Tk):
    def __init__(self, initial_paths: list[str] | None = None):
        super().__init__()
        self.withdraw()
        self.title("Agent Next · 对话转换")
        self.configure(bg=BG)
        self.minsize(780, 580)
        self.fonts = detect_fonts()
        self.files: list[Path] = []
        self._seen: set[str] = set()
        self._worker: threading.Thread | None = None
        self._queue: queue.Queue = queue.Queue()
        self._cancel = threading.Event()
        self._converting = False
        self._last_out: Path | None = None
        self._failed_paths: list[Path] = []
        self._batch: list[Path] = []

        self.out_var = tk.StringVar(value=str(PROJECT / "converted"))
        self.count_var = tk.StringVar(value="0 个文件")
        self.status_var = tk.StringVar(value="选好文件后点「开始转换」。")
        self.thinking_var = tk.BooleanVar(value=True)
        self.tools_var = tk.BooleanVar(value=False)
        self.force_var = tk.BooleanVar(value=False)

        self._setup_style()
        self._build()
        self._center()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.deiconify()
        self.update_idletasks()
        apply_native_titlebar(self)
        self.after(200, lambda: apply_native_titlebar(self))
        if initial_paths:
            self._add_paths(initial_paths)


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
            "Convert.Horizontal.TProgressbar",
            troughcolor=PANEL_2,
            background=ACCENT,
            bordercolor=BG,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            thickness=6,
        )

    def _button(
        self,
        parent: tk.Misc,
        text: str,
        command,
        accent: bool = False,
        ghost: bool = False,
        small: bool = True,
    ) -> tk.Button:
        if accent:
            bg, fg, hover = ACCENT, "#ffffff", ACCENT_HOVER
        elif ghost:
            bg, fg, hover = BG, MUTED, PANEL_2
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
            highlightthickness=0,
            cursor="hand2",
            font=(self.fonts["body"], 8 if small else 9, "bold" if accent else "normal"),
            padx=10 if small else 13,
            pady=4 if small else 6,
            takefocus=0,
        )
        button.bind("<Enter>", lambda _e, b=button, c=hover: b.configure(bg=c))
        button.bind("<Leave>", lambda _e, b=button, c=bg: b.configure(bg=c))
        return button

    def _build(self) -> None:
        header = tk.Frame(self, bg=PANEL, height=52)
        header.pack(fill="x")
        header.pack_propagate(False)
        brand = tk.Frame(header, bg=PANEL)
        brand.pack(side="left", padx=20, pady=10)
        tk.Label(
            brand, text="Agent Next", bg=PANEL, fg=TEXT,
            font=(self.fonts["body"], 12, "bold"),
        ).pack(side="left")
        tk.Label(
            brand, text="  对话转换", bg=PANEL, fg=FAINT,
            font=(self.fonts["body"], 8),
        ).pack(side="left", pady=(1, 0))
        tk.Label(
            header, text="DeepSeek 导出  →  Agent Next Text v1.0",
            bg=PANEL, fg=FAINT, font=(self.fonts["mono"], 8),
        ).pack(side="right", padx=20)

        body = tk.Frame(self, bg=BG, padx=22, pady=14)
        body.pack(fill="both", expand=True)

        top = tk.Frame(body, bg=BG)
        top.pack(fill="x")
        for text, command in (
            ("添加文件", self._choose_files),
            ("添加文件夹", self._choose_folder),
            ("移除所选", self._remove_selected),
            ("清空", self._clear_files),
        ):
            self._button(top, text, command, ghost=True).pack(side="left", padx=(0, 4))
        tk.Label(
            top, textvariable=self.count_var, bg=BG, fg=FAINT,
            font=(self.fonts["body"], 8),
        ).pack(side="right")

        list_wrap = tk.Frame(
            body, bg=PANEL_2, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        list_wrap.pack(fill="both", expand=True, pady=(8, 8))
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
            font=(self.fonts["mono"], 9),
            cursor="hand2",
        )
        scroll = ttk.Scrollbar(list_wrap, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        scroll.pack(side="right", fill="y", pady=4)
        self.listbox.bind("<<ListboxSelect>>", self._show_selected)
        self.listbox.bind("<Delete>", lambda _e: self._remove_selected())
        self.listbox.bind("<MouseWheel>", lambda e: self._wheel(e, self.listbox))
        self.listbox.bind("<Button-4>", lambda e: self._wheel(e, self.listbox))
        self.listbox.bind("<Button-5>", lambda e: self._wheel(e, self.listbox))

        self.selected_var = tk.StringVar(value="还没有选择文件。")
        tk.Label(
            body, textvariable=self.selected_var, bg=BG, fg=FAINT,
            font=(self.fonts["body"], 8), anchor="w",
        ).pack(fill="x", pady=(0, 8))

        out_row = tk.Frame(body, bg=BG)
        out_row.pack(fill="x", pady=(0, 6))
        tk.Label(
            out_row, text="输出到", bg=BG, fg=MUTED,
            font=(self.fonts["body"], 9),
        ).pack(side="left")
        entry = tk.Entry(
            out_row,
            textvariable=self.out_var,
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=(self.fonts["mono"], 8),
        )
        entry.pack(side="left", fill="x", expand=True, padx=(8, 6), ipady=5)
        self._button(out_row, "选择", self._choose_output, ghost=True).pack(side="left")
        self.open_btn = self._button(
            out_row, "打开目录", self._open_output, ghost=True
        )
        self.open_btn.pack(side="left", padx=(4, 0))

        option_row = tk.Frame(body, bg=BG)
        option_row.pack(fill="x", pady=(0, 8))
        for text, var in (
            ("保留思考内容", self.thinking_var),
            ("附上工具与搜索记录", self.tools_var),
            ("覆盖同名文件", self.force_var),
        ):
            tk.Checkbutton(
                option_row,
                text=text,
                variable=var,
                bg=BG,
                fg=MUTED,
                activebackground=BG,
                activeforeground=TEXT,
                selectcolor=PANEL_2,
                bd=0,
                highlightthickness=0,
                font=(self.fonts["body"], 8),
            ).pack(side="left", padx=(0, 16))
        tk.Label(
            option_row,
            text="只导出 current_message_id 所在的当前分支",
            bg=BG,
            fg=FAINT,
            font=(self.fonts["body"], 7),
        ).pack(side="right")

        action = tk.Frame(body, bg=BG)
        action.pack(fill="x", pady=(2, 6))
        self.convert_btn = self._button(
            action, "开始转换", self._start, accent=True, small=False
        )
        self.convert_btn.pack(side="left")
        self.retry_btn = self._button(
            action, "重试失败项", self._retry_failed, ghost=False
        )
        self.progress = ttk.Progressbar(
            action,
            orient="horizontal",
            mode="determinate",
            style="Convert.Horizontal.TProgressbar",
        )
        self.progress.pack(side="left", fill="x", expand=True, padx=12)
        tk.Label(
            action, text="支持 .json；附件只记文件名和大小", bg=BG,
            fg=FAINT, font=(self.fonts["body"], 7),
        ).pack(side="right")

        log_wrap = tk.Frame(
            body, bg=CODE_BG, highlightthickness=1,
            highlightbackground=BORDER, bd=0,
        )
        log_wrap.pack(fill="both", expand=False)
        self.log = tk.Text(
            log_wrap,
            height=7,
            wrap="word",
            bg=CODE_BG,
            fg=CODE_FG,
            insertbackground=TEXT,
            bd=0,
            highlightthickness=0,
            padx=8,
            pady=6,
            font=(self.fonts["mono"], 8),
        )
        log_scroll = ttk.Scrollbar(log_wrap, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=log_scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")
        self.log.tag_configure("ok", foreground=AI)
        self.log.tag_configure("err", foreground=DANGER)
        self.log.tag_configure("info", foreground=ACCENT)
        self.log.bind("<MouseWheel>", lambda e: self._wheel(e, self.log))
        self.log.bind("<Button-4>", lambda e: self._wheel(e, self.log))
        self.log.bind("<Button-5>", lambda e: self._wheel(e, self.log))
        self._log("选好文件后点「开始转换」。输出文件是 .ant，可以直接导入客户端。", "info")

        status = tk.Label(
            body, textvariable=self.status_var, bg=BG, fg=FAINT,
            font=(self.fonts["body"], 8), anchor="w",
        )
        status.pack(fill="x", pady=(8, 0))

    def _center(self) -> None:
        width, height = 900, 680
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        width = min(width, max(780, screen_w - 80))
        height = min(height, max(580, screen_h - 120))
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")


    def _log(self, text: str, tag: str = "") -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n", tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _wheel(self, event, widget) -> str:
        if getattr(event, "num", None) == 4:
            steps = -3
        elif getattr(event, "num", None) == 5:
            steps = 3
        else:
            delta = int(getattr(event, "delta", 0))
            if delta == 0:
                return "break"
            steps = -3 if delta > 0 else 3
        widget.yview_scroll(steps, "units")
        return "break"

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)


    def _refresh_list(self) -> None:
        self.listbox.delete(0, "end")
        for path in self.files:
            try:
                name = path.name
            except Exception:
                name = str(path)
            self.listbox.insert("end", f"  {name}")
        self.count_var.set(f"{len(self.files)} 个文件")
        if not self.files:
            self.selected_var.set("还没有选择文件。")

    def _add_paths(self, paths: list[str]) -> None:
        added = 0
        skipped = 0
        for raw in paths:
            path = Path(raw)
            candidates = [path]
            if path.is_dir():
                candidates = sorted(path.glob("*.json"))
            for candidate in candidates:
                if not candidate.is_file():
                    skipped += 1
                    continue
                try:
                    key = str(candidate.resolve()).lower()
                except OSError:
                    key = str(candidate).lower()
                if key in self._seen:
                    skipped += 1
                    continue
                self._seen.add(key)
                self.files.append(candidate)
                added += 1
        self._refresh_list()
        if self.files:
            self._set_status(f"已添加 {len(self.files)} 个文件。")
            self.retry_btn.pack_forget()
        if added == 0:
            self._set_status("没找到新的 .json 文件。")
        if skipped and added == 0:
            messagebox.showinfo(
                "没有可转换的文件",
                "选中的位置里没有新的 .json 文件。",
                parent=self,
            )

    def _choose_files(self) -> None:
        paths = filedialog.askopenfilenames(
            parent=self,
            title="选择 DeepSeek 导出的聊天文件",
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")],
        )
        if paths:
            self._add_paths(list(paths))

    def _choose_folder(self) -> None:
        folder = filedialog.askdirectory(
            parent=self, title="选择 chat_sessions 文件夹"
        )
        if folder:
            self._add_paths([folder])

    def _remove_selected(self) -> None:
        selection = list(self.listbox.curselection())
        if not selection:
            return
        for index in reversed(selection):
            path = self.files.pop(index)
            try:
                key = str(path.resolve()).lower()
            except OSError:
                key = str(path).lower()
            self._seen.discard(key)
        self._refresh_list()
        self._set_status(f"还剩 {len(self.files)} 个文件。")

    def _clear_files(self) -> None:
        self.files.clear()
        self._seen.clear()
        self._failed_paths = []
        self.retry_btn.pack_forget()
        self._refresh_list()
        self.selected_var.set("还没有选择文件。")
        self._set_status("已清空。")

    def _show_selected(self, _event=None) -> None:
        selection = self.listbox.curselection()
        if selection:
            path = self.files[selection[0]]
            self.selected_var.set(str(path))

    def _choose_output(self) -> None:
        folder = filedialog.askdirectory(
            parent=self, title="选择输出目录", initialdir=self.out_var.get()
        )
        if folder:
            self.out_var.set(folder)

    def _open_output(self) -> None:
        folder = Path(self.out_var.get()).expanduser()
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("打不开目录", str(exc), parent=self)
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(folder))
            else:
                import webbrowser

                webbrowser.open(folder.as_uri())
        except Exception as exc:
            messagebox.showerror("打不开目录", str(exc), parent=self)


    def _start(self, paths: list[Path] | None = None) -> None:
        if self._converting:
            return
        batch = list(paths) if paths else list(self.files)
        if not batch:
            messagebox.showinfo("还没有文件", "先添加要转换的 .json 文件。", parent=self)
            return
        out_dir = Path(self.out_var.get().strip() or "converted").expanduser()
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("输出目录不可用", str(exc), parent=self)
            return

        self._converting = True
        self._cancel.clear()
        self._last_out = out_dir
        self._failed_paths = []
        self._batch = batch
        self.retry_btn.pack_forget()
        self.convert_btn.configure(state="disabled", text="转换中…")
        self.progress.configure(maximum=max(1, len(batch)), value=0)
        self._set_status(f"正在转换 {len(batch)} 个文件…")
        self._log(f"\n开始转换到：{out_dir}", "info")

        options = {
            "include_thinking": bool(self.thinking_var.get()),
            "include_tools": bool(self.tools_var.get()),
            "force": bool(self.force_var.get()),
        }
        self._worker = threading.Thread(
            target=self._run_conversion,
            args=(batch, out_dir, options),
            daemon=True,
        )
        self._worker.start()
        self.after(80, self._drain)

    def _run_conversion(
        self, files: list[Path], out_dir: Path, options: dict
    ) -> None:
        success = 0
        failed = 0
        failed_paths: list[Path] = []
        for index, path in enumerate(files, start=1):
            if self._cancel.is_set():
                break
            try:
                target, stats = converter.convert_file(
                    path,
                    out_dir,
                    include_thinking=options["include_thinking"],
                    include_tools=options["include_tools"],
                    force=options["force"],
                )
                success += 1
                self._queue.put(
                    (
                        "ok",
                        index,
                        f"{path.name}  →  {target.name}  "
                        f"（{stats['turns']} 轮 / {stats['messages']} 条）",
                    )
                )
            except Exception as exc:
                failed += 1
                failed_paths.append(path)
                self._queue.put(("error", index, f"{path.name}：{exc}"))
        self._queue.put(("done", success, failed, failed_paths))

    def _retry_failed(self) -> None:
        if self._converting or not self._failed_paths:
            return
        retry_paths = list(self._failed_paths)
        self._failed_paths = []
        self._set_status(f"重试 {len(retry_paths)} 个失败文件…")
        self._start(retry_paths)

    def _drain(self) -> None:
        if not self.winfo_exists():
            return
        try:
            while True:
                event = self._queue.get_nowait()
                kind = event[0]
                if kind == "ok":
                    index, message = event[1], event[2]
                    self._log(f"[{index}/{len(self._batch)}] {message}", "ok")
                    self.progress.configure(value=index)
                elif kind == "error":
                    index, message = event[1], event[2]
                    self._log(f"[失败] {message}", "err")
                    self.progress.configure(value=index)
                elif kind == "done":
                    self._finish(event[1], event[2], event[3])
                    return
        except queue.Empty:
            pass
        self.after(80, self._drain)

    def _finish(
        self, success: int, failed: int, failed_paths: list[Path] | None = None
    ) -> None:
        self._converting = False
        self.convert_btn.configure(state="normal", text="开始转换")
        self._failed_paths = list(failed_paths or [])
        total = max(1, len(self._batch))
        self.progress.configure(value=min(total, success + failed), maximum=total)
        if self._cancel.is_set():
            self._set_status(f"已取消：成功 {success}，失败 {failed}。")
            self._log("已取消。", "info")
        else:
            self._set_status(f"完成：成功 {success}，失败 {failed}。")
            if failed == 0:
                self._log("全部转换完成，可以点「打开目录」或直接导入客户端。", "ok")
                self.retry_btn.pack_forget()
            else:
                self._log("有文件转换失败，详情见上面的红字。", "err")
                self.retry_btn.configure(text=f"重试失败项（{failed}）")
                self.retry_btn.pack(
                    side="left", padx=(8, 0), before=self.progress
                )
        if success:
            self._set_status(
                f"完成：成功 {success}，失败 {failed}。输出：{self._last_out}"
            )

    def _on_close(self) -> None:
        if self._converting:
            if not messagebox.askyesno(
                "还在转换",
                "转换还没结束，现在退出会停在中途。确定退出？",
                parent=self,
            ):
                return
            self._cancel.set()
        self.destroy()


def main() -> None:
    initial = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
    app = ConverterApp(initial_paths=initial)
    app.mainloop()


if __name__ == "__main__":
    main()


