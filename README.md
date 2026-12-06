# Agent Next Flash

> 论:家养的和野生的有什么区别

> 感谢FuCubeAPI基于本服务API支持 希望他们在这条路上走得更好! URL:https://api.350607.xyz/

一个用 Python + Tkinter 写的桌面聊天客户端。不用装 Node，不用起服务，不用开浏览器，双击就能用。机器配置一般的话用这个版本就够了；想要多标签、附件、SQLite 那些，去看 Pro。

仓库里的截图是拿演示配置截的，没有真实 Key，也没有私人会话。程序跑起来之后的配置和聊天记录都在 `data/`，那个目录在 `.gitignore` 里。

![主界面](screenshot.png)

## 先能跑起来

需要 Python 3.10 以上。Windows 装官方 Python 的时候记得勾 Add to PATH，不然 `run.bat` 会告诉你找不到 Python。

双击 `run.bat` 就行。它优先用 `pythonw` 启动，不会留个黑窗口。想要那个实时日志窗口，双击 `run-console.bat`。在 PowerShell 里手打的话写 `.\run.bat`，PowerShell 默认不在当前目录找命令。

也可以直接命令行：

```bat
cd agent-next
python beacon.py
```

第一次打开是一个空对话。点右上角「设置」，把接口地址、Key、模型填上。常见几种：

| 服务 | 地址 | 模型 |
| --- | --- | --- |
| DeepSeek | `https://api.deepseek.com` | `deepseek-chat` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| Ollama | `http://127.0.0.1:11434/v1` | `qwen2.5:7b` |
| LM Studio | `http://127.0.0.1:1234/v1` | 看它自己显示什么 |

Key 存在 `data/config.json`。Windows 下会用当前用户的 DPAPI 加密，换台机器或者换个账户都解不开。导出的配置文件还是明文，发人之前自己看一眼。

设置里还有个「测试连接」，会发一句很短的话过去，通了就通，不通会把服务端原话贴出来。拉模型列表也是，服务端实现了 `/models` 就能拉，没实现就手动填，不丢人。

![设置窗口](screenshot-settings.png)

## 一些用得到的功能

聊天记录里右键单条消息可以做不少事：复制、编辑并重发、重新生成、从这条分叉出去、删掉这条和它之后的。编辑重发是替换原来那条，不会多出一句一样的。

`Ctrl+F` 搜当前对话，`Ctrl+Shift+F` 搜全部会话，双击结果跳过去。

顶部那个模型卡片点开就是快捷切换，菜单最底下是「模型配置」，里面有当前接口、搜索、从服务端拉列表、手动填。它只换模型名，不动地址、Key 和上限。

请求失败后输入框下面会出现「重试」，只重发最后一条问题，不会把一句话变成两条。`Ctrl+R` 也行。

设置可以拉大，也能用滚轮滚。温度和 Top P 两个滑块都能用滚轮调，设置多了不至于被挤到屏幕外面去。

`max_tokens` 可以填数字，也认 `8k`、`1m` 这种写法，发请求时原样传过去。它只管单次回复多长，跟聊天历史没关系。

聊天历史默认是**全量发送**，不裁剪。界面上那行“上下文约 N tokens”只是估算，不是上限。要省钱就自己清空会话或者新开一个，客户端不会偷偷替你砍历史。

想要深色换浅色、字号大一点小一点，都在设置的外观区。改完要重启一次才生效。语言也可以切中文 / English，这个不用重启。

F11 或者右上角按钮进全屏，Esc 退。窗口本身随便拖边框缩放。

## 提示词

设置里可以导入提示词文件，支持 `.md`、`.markdown`、`.txt`、`.json`、`.yaml`、`.yml` 和 `.zip`。Markdown 是排在第一个的，因为这东西本来就是给人看的、给人改的。也能把当前提示词导出成 `.md`，拿去自己存档或者改完再导回来。

导入的提示词会写进系统提示词，作为 system 消息发出去，不会变成一条聊天记录。

另外每个对话可以单独设提示词。侧边栏右键那条对话，「对话提示词」，填了就盖掉全局的；留空就用全局的。导出的会话文件里 `prompt` 是单独一栏，专有格式里对应一个 `Prompt` 块。

如果导入的是 Kelivo、RikkaHub 的助手 JSON、技能 `SKILL.md` 或者角色卡，也能读，但那算顺带支持，主要用法还是你自己写的 Markdown。

## 思考强度

设置里可以选 `off / low / medium / high / max`。

非 off 的时候会发 `reasoning_effort`，模型给的思考内容用灰色小字显示在正文前面。

选 off 的时候默认**什么思考字段都不发**，服务端如果还是回了思考内容，客户端也会把它丢掉，不显示也不存。有些接口认 `enable_thinking` 这个参数，想主动声明关闭的话，设置里有个勾选项，但默认不勾。不是每个中转都吃这个字段，乱发容易 400。

## 控制台和日志

用 `run-console.bat` 启动会额外拉起一个 PowerShell 窗口，标题是 `Agent Next Console`，跟着看这一次运行的日志：发了什么、HTTP 地址、请求头里 Key 打了码的 payload、服务端返回的原始 SSE、回复、错误。

日志文件在 `data/logs/agent-next-<时间>-<pid>.log`，一次运行一个。关掉控制台不影响程序继续写日志。用普通 `run.bat` 启动就不会拉这个窗口，需要的时候设置里也能点开。

## 对话文件

聊天记录存 `data/sessions/*.json`，导出的时候默认写专有格式 `.ant`，也可以选高兼容格式 `.json`。

专有格式长这样，块和内容分开写：

```text
title{[(示例对话)]}
API{[(deepseek-chat)]}
version{[(Universal)]}
Prompt{[(这个对话专用的提示词，可选)]}
Start
1
user{[(
问题
)]}
AIthinking{[(
思考
)]}
AImaintext{[(
回答
)]}
End
```

只有单独一行的 `)]}` 才算一段结束，所以代码块里孤零零的括号不会把文件搞崩。内容里真出现整行结束符，写的时候在行首加一个反斜杠，读的时候再剥掉。

也认普通 JSON：`{"title": "...", "messages": [{"role": "user", "content": "你好"}]}` 这种。

导入会新建一个会话，不覆盖当前的。UTF-8、GB18030 的老文件都能读。

格式的完整说明在 [FORMAT.md](FORMAT.md)。

## 从 DeepSeek 导出记录转过来

DeepSeek 导出的 `chat_sessions/*.json` 结构不一样，消息里包着 `REQUEST`、`RESPONSE`、`THINK`、`TOOL_SEARCH`。这个客户端不直接读它，得先转一遍。

双击 `convert.bat` 开转换器，或者：

```bat
python deepseek_converter.py
```

命令行也能用：

```bat
python tools/deepseek_to_beacon.py chat_sessions\ -o converted\
```

默认只取 `current_message_id` 那条当前分支，不把重新生成留下的旁支拼进来。`REQUEST` 进 user，`RESPONSE` 进正文，`THINK` 进思考。附件只记文件名和大小，不打包文件本身。工具记录默认只写进备注，加 `--tools` 才会附到回答后面。不要思考内容加 `--no-thinking`。

转换器现在主要是留作参考，因为文件格式已经统一了，新导出的东西客户端自己就能读。

## 快捷键

| 键 | 作用 |
| --- | --- |
| `Enter` | 发送 |
| `Shift + Enter` | 换行 |
| `Ctrl + N` | 新建对话 |
| `Ctrl + O` | 导入对话 |
| `Ctrl + Shift + O` | 导入整个文件夹 |
| `Ctrl + F` | 搜索当前对话 |
| `Ctrl + Shift + F` | 搜索所有会话 |
| `Ctrl + ,` | 设置 |
| `Ctrl + R` | 重试失败的那条 |
| `F11` | 全屏 / 退出全屏 |
| `Esc` | 退全屏；不在全屏时停止生成 |

## 目录里都是什么

```text
agent-next/
├─ beacon.py              启动器，也能截图自检
├─ beacon_ui.py           界面和 Markdown 渲染
├─ beacon_core.py         配置、API 调用、解析、会话存储
├─ i18n.py                中英文
├─ prompt_import.py       提示词文件解析
├─ agent_log.py           运行日志
├─ agent_next_console.ps1 PowerShell 控制台
├─ deepseek_converter.py  转换器（图形界面）
├─ tools/deepseek_to_beacon.py  转换器（命令行）
├─ FORMAT.md              两种格式的说明
├─ run.bat / run-console.bat
├─ convert.bat
├─ samples/               示例对话
├─ frustrations/          踩坑记录
├─ tests/
└─ data/                  运行后生成，不进仓库
```

## 测试

```bat
python -m unittest discover -s tests -v
python tests/gui_smoke.py
```

`test_core.py` 会起一个假的接口服务，测流式、参数透传、导入解析、格式往返、DPAPI 和日志脱敏。`test_converter.py` 拿一份小的 DeepSeek 导出文件测分支、附件、思考、工具记录和结束符。`gui_smoke.py` 真开一个窗口，把发送、停止、导入、滚轮、全屏、滑块、重试、编辑、重新生成、分叉、搜索都点一遍，跑完自己关。

## 做不到的事

图片输入、工具调用、函数调用都没做，只管文本。

断线了不会自动重试。自动重试容易把账单翻倍，所以让你自己决定要不要点重试。

请求里固定用 `max_tokens`。个别新模型只认 `max_completion_tokens`，遇到就改 `ChatClient._payload` 那一行。

`run.bat` 和 PowerShell 控制台只在 Windows 上调过。核心和 Tk 界面在 macOS、Linux 上大概能跑，但字体没专门调过。

思考内容很长的时候界面会慢一点，这是 Tk Text 控件的老毛病，暂时没治。

单开第二个实例会提示一句然后退出，免得两个进程同时写同一份配置。

## 制作信息

- 制作人：Exusiai
- 使用 DeepSeek Harness
- 花费 75.8CNY 制作
- 严禁商用

这个客户端是跟 DeepSeek Harness 一起磨出来的，Tkinter 的滚动、cmd 的编码、各种玄学 bug 都踩过。踩过的坑顺手记在 [frustrations/](frustrations/README.md) 里了，想加一条也行。
