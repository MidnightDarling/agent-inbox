# 订阅用量

[English](usage.md) · **[简体中文](usage.zh-CN.md)** · [繁體中文](usage.zh-TW.md) · [Deutsch](usage.de.md) · [返回 README](../README.zh-CN.md)

Howlbox 还能读取订阅用量。这些数字显示在[面板](../README.zh-CN.md#macos)的 **USAGE** 页中。

| 应用 | 统计周期 | 数字来源 | 是否联网 |
| --- | --- | --- | --- |
| Claude | 5 小时、每周、单个模型的每周限额、花费上限 | Claude 桌面版保存的用量历史，可能滞后一天以上，也没有重置时间。命令行版 Claude Code 可以通过状态栏提供更新的数字和重置时间（含网关花费上限）。经你允许后，还可以直接问命令行程序 `claude`，用的是它自己 `/usage` 页面背后的请求（`get_usage`）。这样得到的是实时数字，也包括单个模型（例如 Fable）的每周限额。 | 默认否；开启实时询问后，在下面列出的时机查询 |
| GPT | 每周；账号有 5 小时限制的，还有 5 小时 | Codex 写入本地会话日志的额度信息（以最近一次本地回复为准）；还可开启通过 `codex app-server`（`account/rateLimits/read`）获取实时额度。在 Mac 上，ChatGPT 应用自带所需的 `codex`；其他情况需要已安装 `codex`。 | 默认否；开启实时询问后，在下面列出的时机查询 |
| Antigravity | 5 小时、每周，Google 自家的模型和 Claude 的模型各算各的 | 通过 Google 官方命令 `agy usage --json` 查询，需要已安装该工具，版本是 1.5.28 或更新。 | 是，仅在你允许后，在下面列出的时机查询 |
| Grok | 每周，或每月 | 桌面应用 Grok Bot 自己记在本机的每周用量，带重置时间。经你允许后，还可以直接问命令行程序 `grok`：1.x 用的是它自己 `/usage` 页面背后的请求（`x.ai/billing`），2.x 用 `grok usage --json`。 | 默认否；开启实时询问后，在下面列出的时机查询 |
| Hermes | 5 小时、每周、每月 | Hermes 所用的 Kimi coding plan 的额度，通过 Hermes 自己的命令 `hermes usage --json` 查询。Hermes 需要先装一个小插件，我们已经写好。 | 是，仅在你允许后，在下面列出的时机查询 |
| Muse | 每周 | 直接问 muse.ai，和 Muse 自己的设置页一样。打开开关会弹出一个窗口，由你在里面登录一次。需要 macOS 14 或更新。 | 是，仅在你允许后，在下面列出的时机查询 |

**什么时候询问。** 面板启动时、那个应用有新回复时、你来看用量页而其中的数字已超过一分钟时，以及你点刷新时；平时最多每五分钟一次。两次询问至少间隔十五秒。询问失败后，半分钟再试一次，之后间隔逐次拉长。

**Claude 的实时用量**需要这台电脑上的命令行程序 `claude` 已登录你的 Claude 账号。Claude 桌面版用的是它自己的登录，不算在内：请在终端运行一次 `claude auth login`。还没登录时，卡片会直接说明。Howlbox 不给 `claude` 任何提示词，所以询问不消耗你的额度。Anthropic 把这个请求标为实验性质。如果新版 `claude` 改动了它，卡片会退回到用量历史，并标明那是多久以前的数字；只有 `claude` 才知道的限额会留到它重置为止，也标明是多久以前的。

**Grok 的每周用量**就是 Grok Bot 账号菜单里显示的那个数。Grok Bot 会在这些时候重新查询：启动时、你打开那个菜单时，以及你发消息而上次查询已超过五分钟时。机器人干活期间用掉的，要到下一次查询才算进来。数字不新了，卡片会写明是多久以前的。在 The X Subscription 方案里，Grok Bot、Grok Build 和 Grok 应用共用一个每周额度，在哪里用掉的都算在内；在旧方案里，Grok Bot 有自己单独的额度，卡片会写上它的名字。如果你在好几个团队里，显示的是 Grok Bot 最近查过的那一个。试用期没有每周限额，所以不显示。

**Grok 的实时用量**需要这台电脑上的命令行程序 `grok`（Grok Build），版本是 1.0.116 或更新（2.x 则是 2.0.25 或更新），并且已登录你的 Grok 账号。Grok Bot 用的是它自己的登录，不算在内：请在终端运行一次 `grok login`。`grok` 会在你打开它时自己更新，除非你关掉了自动更新。如果你的版本太旧，卡片会直接说明，运行一次 `grok update` 就好。比这更早的版本 Howlbox 不去问，因为其中有些一运行就会删掉旧对话。Howlbox 不给 `grok` 任何提示词，所以询问不消耗你的额度。之后卡片显示较新的那个数：`grok` 刚说的，或者 Grok Bot 刚查的。在旧方案里这是两份额度，卡片会把两份都列出来，各写各的名字。两边登录的不是同一个账号时，也会列出两份，没写名字的那一行是 Grok Bot 的。只在终端里用 Grok 的人不需要 Grok Bot：第一次打开 Howlbox 时，同样可以连接 Grok。你在终端里和 Grok 说的话不会被读取，Howlbox 只显示 Grok Bot 的回复。

**Hermes 背后的 Kimi 套餐。** Hermes 自己没有限额，用的是你给它的套餐和密钥。如果它的主分身里有 Kimi coding plan 的密钥，Howlbox 可以问 Hermes 这个套餐用了多少，再由 Hermes 去问 Kimi。Hermes 目前自带的功能还做不到这一点，需要装上[我们写的一个小插件](../integrations/hermes/kimi-coding-usage/README.md)（英文说明）。在终端运行一次：

```bash
hermes -p default plugins install MidnightDarling/howlbox/integrations/hermes/kimi-coding-usage
```

Hermes 可能会提示插件没有启用，不用管，它一装上就能用。装好之后，用量页会出现开关；没装插件，就没有这个开关。同一个套餐的所有密钥共用额度，所以卡片上是你们加起来的用量。老套餐有每周限额，新套餐没有。Kimi 没有公开说明这种查询方式，哪天它改了，这张卡片就可能消失。

**近 7 天。** 展开 Claude、GPT、Antigravity 和 Hermes 的卡片，还能看到最近七天每天用掉的 token（最右边是今天）和总数。它们由 Claude Code、Codex、Antigravity 和 Hermes 写在本机会话记录里的数字加总得来，不联网，也不算从缓存里重复读的部分。Hermes 只记每段对话的总数，跨了几天的对话按每天回复的次数分到各天，所以它的每日数字是大致的；把指针停在「近 7 天」上会显示「估算值」。在别的电脑或网页上的用量不在这些记录里，所以这个总数不等于订阅额度的计算口径。

**本机统计。** Antigravity 的记录还写明了这些 token 是谁用掉的。它的卡片把你自己的对话和子代理分开（「子代理等」也包括 Swarm 和已经不在 Antigravity 会话列表里的，例如归档的对话），并按模型列出占比、读入多少、写出多少，以及读入里有多少来自缓存。对话太长，或者你输入 `/compact` 时，Antigravity 会把前面的内容压缩成摘要，这也要用 token。记录里没写是哪个模型做的，所以单独列成一行「压缩」。占比和「近 7 天」一样，不算从缓存里重复读的部分；「读入」包括这部分，所以会比「近 7 天」的总数大得多。这些都不需要 `agy`，也不联网：没装或没允许 `agy` 时，卡片就单独显示本机的近 7 天。

Hermes 的卡片也有同样的模型明细，把它所有分身加在一起，不管模型是从哪家接来的。这里算的是 Hermes 在这台电脑上用掉的，包括所有模型；上面的额度则是 Kimi 套餐的，算上了和你共用套餐的人。没有 Kimi 套餐可问时，卡片就单独显示近 7 天。

Claude 和 GPT 的卡片也有同样的模型明细，由 Claude Code 和 Codex 在本机的记录加总得来：Claude Code 在每条回答旁写明模型，Codex 在每一轮开始时写明。每条回答算一步。这两张表不区分你自己的对话和子代理，也没有单独的「压缩」一行。在 Claude 桌面版或网页上的聊天不在这些记录里。

读取 Claude、Grok 和本地 GPT 的用量时，不会打开任何登录信息或令牌。`agy`、`claude`、`codex` 与 `grok` 使用的登录信息，以及 `hermes` 使用的密钥，Howlbox 也接触不到。数字过了重置时间就不再显示。Claude 针对单个模型的每周限额，只有询问 `claude` 时才知道。

如需读取 Claude Code 较新的数字，请让 Claude Code（2.1.80 或更高版本）把状态栏数据交给 `usage.py`。在 `~/.claude/settings.json` 中加入以下内容，并换成你自己的路径（Windows 上的 Python 位于 `panel\.venv\Scripts\python.exe`）：

```json
{
  "statusLine": {
    "type": "command",
    "command": "'/path/to/howlbox/panel/.venv/bin/python' -B '/path/to/howlbox/src/howlbox/usage.py'"
  }
}
```

这条命令只保存限额百分比、重置时间和读取时间。不带额外参数时它不输出任何内容，状态栏会是空的。如果你已有状态栏程序，只需在上面那条命令末尾加上 `-- /path/to/your-status-script`（及其原有参数），`usage.py` 就会把收到的 JSON 原样转交给你的程序继续输出状态栏。
