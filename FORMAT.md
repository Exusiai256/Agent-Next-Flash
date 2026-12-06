# 对话文件格式

Agent Next 的聊天记录有两种写法：

- `.ant`：专有格式，默认存储和导出用它；
- `.json`：高兼容格式，标准 JSON，方便别的工具读。

两种都是 UTF-8，不带 BOM。Flash 和 Pro 都能读写。

## 高兼容格式

就是普通的 JSON：

```json
{
  "format": "Agent Next High Compatibility",
  "version": 1,
  "title": "示例",
  "api": "deepseek-chat",
  "notes": "",
  "prompt": "",
  "exported_at": "2026-11-28T23:00:00+08:00",
  "messages": [
    {
      "role": "user",
      "content": "问题",
      "reasoning": "",
      "error": "",
      "attachments": []
    }
  ]
}
```

读取的时候也认裸 `messages` 数组、带 `title` 的普通聊天 JSON。轮次和分支编号在这个格式里没有，只剩线性顺序。

## 专有格式

扩展名 `.ant`。一行一个块，块头和内容分开，方便直接打开看，也方便 git diff。

最小的一份：

```text
title{[(示例对话)]}
API{[(deepseek-chat)]}
version{[(Universal)]}
Prompt{[(这个对话的系统提示词，可选)]}
ConversationNotes
{[(
这是可选的附注
)]}
Start
1
user{{(
第一个问题
)]}
AIthinking{[(模型的思考过程)]}
AImaintext{[(正常回答)]}
2
user{[(
第二个问题
)]}
AImaintext{[(
第二个回答
)]}
error{[(
503: 服务端原话
)]}
End
```

### 块写法

```text
KEY{[(
可以换行的内容
)]}
```

`KEY` 用字母、数字、下划线。`{[(` 可以紧跟在字段名后面，也可以换到下一行写。短内容可以挤成一行：

```text
title{[(一段标题)]}
API{[(deepseek-chat)]}
```

旧文件里还有这种写法，读取器也认：

```text
user{{(示例文本)]}
Turn{[(1)]}
```

### 字段

| 字段 | 作用 |
| --- | --- |
| `title` | 对话标题 |
| `API` | 接口或模型名，方便人看 |
| `version` | 版本号，现在写 `Universal` |
| `Prompt` | 这个对话的提示词，可选 |
| `ConversationNotes` | 来源、转换说明之类的备注 |
| `user` | 用户消息，一轮可以有多段 |
| `AIthinking` | 思考内容，可选 |
| `AImaintext` | 回答正文，可选 |
| `error` | 服务端错误原话，可选 |

单独一行的数字是轮次标记，`2-1` 这种也认。`Start` 和 `End` 是给人看的，读取器不管。不认识的字段直接跳过，以后加字段不会把旧版本弄坏。

字段名不分大小写，`AIthinking` 和 `aithinking` 是同一个。

### 转义

正文里如果真有一整行 `)]}`，写的时候在行首加反斜杠：

```text
user{[(
这一行没问题
\)]}
这一行也没问题
)]}
```

读的时候，块内某行以反斜杠开头，去掉反斜杠后只剩反斜杠、空白和 `)]}`，就把这一个反斜杠去掉。转义了几层就剥几层。

句子中间出现 `)]}` 不会结束块，只有整行才算。

## 读取器怎么处理

结束符只认单独一行的 `)]}`，两边允许有空白。代码块里孤零零的 `}` 不会被当成结束。

`ConversationNotes` 单独收着，不混进聊天消息。`Prompt` 会变成这个对话的提示词，不写成一条 system 消息。

没有轮次数字的老文件，按 `user`、`AI...` 出现的顺序硬拼轮次。

文件在块中间断掉会报错，提示里带行号。

标题没写的话，拿第一条用户消息前 24 个字当标题。

编码按 UTF-8、GB18030、UTF-16 的顺序试。

## 转换器

DeepSeek 导出的聊天记录可以先转成 `.ant`：

```bat
python tools/deepseek_to_beacon.py chat_sessions/ -o converted/
```

图形界面的版本双击 `convert.bat`。细节看 [tools/deepseek_to_beacon.py](tools/deepseek_to_beacon.py) 和主 README。

## 版本

`Universal` 是当前版本，支持 `API`、`version`、裸数字轮次、`error` 和 `Prompt`，同时兼容旧的 `Turn{[(1)]}`。

`High Compatibility v1` 对应高兼容 JSON。

以后只加字段，不改旧字段的意思。
