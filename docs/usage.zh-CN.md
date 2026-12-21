# 订阅用量

[English](usage.md) · **[简体中文](usage.zh-CN.md)** · [Deutsch](usage.de.md) · [返回 README](../README.zh-CN.md)

本项目还能读取订阅用量。这些数字显示在[新面板](../README.zh-CN.md#macos)的 **USAGE** 页中。原版面板不显示用量。

| 应用 | 统计周期 | 数字来源 | 是否联网 |
| --- | --- | --- | --- |
| Claude | 5 小时、每周、花费上限 | Claude 桌面版保存的用量历史，可能滞后一天以上，也没有重置时间。命令行版 Claude Code 可以通过状态栏提供更新的数字和重置时间（含网关花费上限）。 | 否 |
| GPT | 5 小时、每周 | Codex 写入本地会话日志的额度信息（以最近一次本地回复为准）；若已安装 `codex` 命令行工具，还可开启通过 `codex app-server`（`account/rateLimits/read`）获取实时额度。 | 默认否；开启实时询问后，在面板启动、收到新回复或手动刷新时查询，平时最多每五分钟一次 |
| Antigravity | 5 小时、每周 | 通过 Google 官方命令 `agy usage --json` 查询，需要已安装该工具。 | 是，仅在你允许后查询：在面板启动、收到新回复或手动刷新时查询，平时最多每五分钟一次 |

**近 7 天。** 展开 Claude 和 GPT 的卡片，还能看到最近七天每天用掉的 token（最右边是今天）和总数。它们由 Claude Code 和 Codex 写在本机会话记录里的数字加总得来，不联网，也不算从缓存里重复读的部分。在别的电脑或网页上的用量不在这些记录里，所以这个总数不等于订阅额度的计算口径。Antigravity 不提供每天的用量。

读取 Claude 和本地 GPT 的用量时，不会打开任何登录信息或令牌。`agy` 与 `codex` 使用的登录信息，Agent Inbox 也接触不到。数字过了重置时间就不再显示。Claude 针对单个模型的每周额度不包含在内。Kimi、ZCode、Hermes 和 Grok 暂不支持。

如需读取 Claude Code 较新的数字，请从源代码运行本程序，并让 Claude Code（2.1.80 或更高版本）把状态栏数据交给 `usage.py`。在 `~/.claude/settings.json` 中加入以下内容，并换成你自己的路径。Windows 上的 Python 位于 `.venv\Scripts\python.exe`。如果你只装了新面板，请改用 `panel/.venv` 里的 Python。

```json
{
  "statusLine": {
    "type": "command",
    "command": "'/path/to/agent-inbox/.venv/bin/python' -B '/path/to/agent-inbox/src/howlbox/usage.py'"
  }
}
```

这条命令只保存限额百分比、重置时间和读取时间。不带额外参数时它不输出任何内容，状态栏会是空的。如果你已有状态栏程序，只需在上面那条命令末尾加上 `-- /path/to/your-status-script`（及其原有参数），`usage.py` 就会把收到的 JSON 原样转交给你的程序继续输出状态栏。
