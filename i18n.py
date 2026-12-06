from __future__ import annotations

LANGUAGES = {"zh": "中文", "en": "English"}

_language = "zh"

TRANSLATIONS: dict[str, str] = {
    # 通用
    "确定": "OK",
    "取消": "Cancel",
    "保存": "Save",
    "关闭": "Close",
    "删除": "Delete",
    "清空": "Clear",
    "是": "Yes",
    "否": "No",
    "关于": "About",
    "设置": "Settings",
    "语言": "Language",
    "主题": "Theme",
    "字号": "Font size",
    "深色": "Dark",
    "浅色": "Light",
    "模型": "Model",
    "会话": "Sessions",
    "搜索": "Search",
    "导入": "Import",
    "导出": "Export",
    "发送": "Send",
    "停止": "Stop",
    "重试": "Retry",
    "全屏": "Fullscreen",
    # Flash 主界面
    "新建对话": "New chat",
    "新建会话": "New session",
    "导入对话": "Import chat",
    "导出对话": "Export chat",
    "打开数据目录": "Open data folder",
    "导出配置": "Export config",
    "导入配置": "Import config",
    "PY 检测": "Python check",
    "模型配置": "Model settings",
    "对话提示词": "Chat prompt",
    "导入提示词（.md/.json/…）": "Import prompt (.md/.json/…)",
    "导出提示词 (.md)": "Export prompt (.md)",
    "从文件导入": "Import from file",
    "导出 (.md)": "Export (.md)",
    "取消编辑": "Cancel edit",
    "还没有对话。": "No conversations yet.",
    "开始新的对话": "Start a new chat",
    "设置": "Settings",
    "服务": "Service",
    "生成参数": "Generation",
    "显示": "Display",
    "数据": "Data",
    "配置档案": "Profiles",
    "接口地址": "Base URL",
    "API Key": "API Key",
    "最大 tokens": "Max tokens",
    "温度": "Temperature",
    "思考强度": "Thinking effort",
    "超时（秒）": "Timeout (s)",
    "系统提示词": "System prompt",
    "保存设置": "Save settings",
    "测试连接": "Test connection",
    "拉取列表": "Fetch models",
    "服务预设": "Provider preset",
    "新建": "New",
    "载入": "Load",
    "另存为": "Save as",
    "在对话里显示思考内容": "Show thinking in chat",
    "启动时打开 Agent Next 控制台": "Open Agent Next console on start",
    "现在打开": "Open now",
    "重启后生效": "Takes effect after restart",
    "制作人：Exusiai": "Made by Exusiai",
    "使用 DeepSeek Harness": "Built with DeepSeek Harness",
    "花费 75.8CNY 制作": "Cost 75.8 CNY to build",
    "严禁商用": "Commercial use prohibited",
    # 标点 / 状态
    "就绪": "Ready",
    "正在停止…": "Stopping…",
    "设置已保存": "Settings saved",
    "对话提示词已保存": "Chat prompt saved",
    "已复制": "Copied",
    "已删除": "Deleted",
    "已停止": "Stopped",
    # Pro 主界面
    "＋ 新建对话": "+ New chat",
    "搜索消息…": "Search messages…",
    "工具箱": "Toolbox",
    "用量统计": "Usage",
    "聊天记录编辑器": "Chat file editor",
    "重新生成": "Regenerate",
    "复制回复": "Copy reply",
    "编辑上一条": "Edit last message",
    "删除最后一轮": "Delete last turn",
    "分叉": "Fork",
    "附件": "Attach",
    "输入消息，Enter 发送，Shift+Enter 换行": "Type a message. Enter to send, Shift+Enter for newline",
    "依赖未安装": "Dependencies missing",
    "连接": "Connection",
    "外观": "Appearance",
    "上下文上限 tokens": "Context limit (tokens)",
    "Off 时向接口声明 enable_thinking=false（仅部分接口支持）": "Send enable_thinking=false on Off (only some endpoints)",
    "流式输出": "Stream output",
    "从 Flash 导入": "Import from Flash",
    "运行 PY 检测": "Run Python check",
    "从 Kelivo / Rikka 导入提示词": "Import prompt from file",
    "导入提示词（.md/.json/…）": "Import prompt (.md/.json/…)",
    "导出提示词 (.md)": "Export prompt (.md)",
    "Agent Next 命令": "Agent Next commands",
    # 编辑器 / 工具
    "聊天记录编辑器": "Chat file editor",
    "打开文件": "Open file",
    "保存": "Save",
    "另存为": "Save as",
    "读取当前对话": "Load current chat",
    "保存到数据库": "Save to database",
    "新增块": "Add block",
    "添加": "Add",
    "固定": "Fixed",
    "系统级": "System",
    "不可编辑": "Read-only",
    "删除块": "Delete block",
    "工具": "Tool",
    "执行": "Run",
    "输入内容": "Input",
    "结果": "Result",
    "选一个工具，输入后点执行": "Pick a tool, enter text, then Run",
    # 更多界面
    "模型": "Model",
    "全屏": "Fullscreen",
    "导入": "Import",
    "转换": "Convert",
    "导出": "Export",
    "记录": "Log",
    "＋  新建对话": "+  New chat",
    "自动存到 data/sessions\n右键重命名 / 删除": "Saved to data/sessions\nRight-click to rename / delete",
    "新会话": "New session",
    "Enter 发送 · Shift+Enter 换行": "Enter to send · Shift+Enter for newline",
    "还没有对话。": "No conversations yet.",
    "在下面打一句话开始；也可以从右上角导入一份旧记录。": "Type below to start, or import an old record from the top right.",
    "接口、模型和单次回复上限都在「设置」里；聊天历史默认全部发送。": "Endpoint, model and limits live in Settings; full history is sent by default.",
    "开始新的对话": "Start a new chat",
    "在下面输入第一句话。Enter 发送，Shift + Enter 换行。": "Type your first message. Enter to send, Shift+Enter for newline.",
    "想翻旧记录的话，右上角有「导入」。": "To browse old records, use Import at the top right.",
    # Pro
    "多标签 · SQLite · 附件": "Tabs · SQLite · Attachments",
    "搜索消息…": "Search messages…",
    "用量统计": "Usage stats",
    "导入对话": "Import chat",
    "工具箱": "Toolbox",
    "SQLite 数据库": "SQLite database",
    "Pro 版独立存储，不会动 Flash 的 data/。": "Pro stores separately and never touches Flash's data/.",
    "运行 PY 检测": "Run Python check",
    "保存后立即生效": "Applies immediately",
    "服务预设": "Provider preset",
    "名称": "Name",
    "显示": "Show",
    "拉取列表": "Fetch list",
    "上下文上限 tokens": "Context limit (tokens)",
    "流式输出": "Stream output",
    "Max tokens": "Max tokens",
    "Temperature": "Temperature",
    "Top P": "Top P",
    "删除": "Delete",
    "新建": "New",
}


def set_language(code: str) -> None:
    global _language
    _language = "en" if str(code).lower().startswith("en") else "zh"


def get_language() -> str:
    return _language


def t(text: str) -> str:
    if _language != "en":
        return text
    return TRANSLATIONS.get(text, text)


def _translate_text_widget(widget) -> None:
    try:
        current = widget.cget("text")
    except Exception:
        return
    if not isinstance(current, str):
        return
    source = getattr(widget, "_i18n_src", None)
    if source is None:
        widget._i18n_src = current
        source = current
    try:
        widget.configure(text=t(source))
    except Exception:
        pass


def translate_tk_tree(widget) -> None:
    for child in widget.winfo_children():
        _translate_text_widget(child)
        translate_tk_tree(child)


def translate_notebook(notebook) -> None:
    sources = getattr(notebook, "_i18n_tabs", None)
    if sources is None:
        sources = [notebook.tab(i, "text") for i in range(notebook.index("end"))]
        notebook._i18n_tabs = sources
    for index, source in enumerate(sources):
        notebook.tab(index, text=t(source))
