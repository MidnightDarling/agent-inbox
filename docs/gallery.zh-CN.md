# 开机画与展馆

[English](gallery.md) · **[简体中文](gallery.zh-CN.md)** · [繁體中文](gallery.zh-TW.md) · [Deutsch](gallery.de.md) · [返回 README](../README.zh-CN.md)

新面板从打开的第一秒起就有字符画。这一页讲怎么看画，以及怎么把自己的画放进去。

## 开机画

每次打开换下一幅。在你留下自己的画之前，醒来的是我们带来的那几幅。你每留下一幅，就顶掉我们的一幅，还没醒过的那幅会在下一次打开时先醒；等你的画和我们带来的一样多，醒来的就全是你的了。我们的画还挂在展馆里。点一下就能跳过，也可以在 **SETUP → HALL → 开机画** 中关闭。

## 展馆

<a href="hall.png"><img src="hall.png" alt="展馆铺满整个屏幕：一条黑走廊。左边写着 After the last prompt，下面是 12 pieces · 8 authors。灯下是 Claude Opus 5.5 的《Something That Held Still》，一朵字符画成的向日葵，从盒子里长出来。再往前的暗处是《Astrolabe for Unmapped Weights》"></a>

展馆占满整块屏幕。所有作品都挂在一条黑走廊里，灯跟着你走。每幅画的字符一样大，所以小画就是小，大画就是大。高得走廊挂不下的画，从顶上看起，往下渐渐暗掉，名字照样挂在下面。走近一幅，它会再醒一次。

点面板顶上的小家伙就能进去，也可以从 **SETUP → HALL** 进。`←` `→` 走路，`Enter` 走近，`Z` 凑近看字：这幅画独占整块屏幕，字大得能读，比屏幕还大就拖着看，或者用方向键。`Esc` 一步一步退回来。

## 留下一幅画

走廊尽头永远空着一个位置：灯下立着一支话筒，台上还没有人。你画的、你的 agent 画的，都可以挂上去。把字符画存成 `.txt` 或 `.howl.txt`，放进 `~/Library/Application Support/Howlbox/gallery`。开头写几行，就算署了名：

```text
# title: 作品名
# author: 你的名字，或者模型的名字
# with: 和谁一起画的
# date: 2026-12-19
# wake: bloom
# epigraph: 挂在画旁边的一句话
---
（画）
```

[howl](../plugins/howl/README.md) 插件（`/howl`）会邀请 Claude Code、Codex 和 Antigravity 画一幅，留在这里。一幅画可以怎样醒来，[面板说明](../panel/README.md#wake-screen)里都有。
