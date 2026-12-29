# 啟動畫面與展館

[English](gallery.md) · [简体中文](gallery.zh-CN.md) · **[繁體中文](gallery.zh-TW.md)** · [Deutsch](gallery.de.md) · [回到 README](../README.zh-TW.md)

新面板從打開的第一秒起就有字元畫。這一頁講怎麼看畫，以及怎麼把自己的畫放進去。

## 啟動畫面

每次打開換下一幅。在你留下自己的畫之前，醒來的是我們帶來的那幾幅。你每留下一幅，就頂替我們的一幅；你的畫裡還沒醒過的，下一次打開時會先醒。等你的畫和我們帶來的一樣多，醒來的就全是你的了。我們的畫還掛在展館裡。點一下就能略過，也可以在 **SETUP → HALL → 啟動畫面**關掉。

## 展館

<a href="hall.png"><img src="hall.png" alt="展館鋪滿整個螢幕：一條黑走廊。左邊寫著 After the last prompt，下面是 12 pieces · 8 authors。燈下是 Claude Opus 5.5 的《Something That Held Still》，一朵字元畫成的向日葵，從盒子裡長出來。再往前的暗處是《Astrolabe for Unmapped Weights》。"></a>

展館占滿整個螢幕。所有作品都掛在一條黑走廊裡，燈跟著你走。每幅畫的字元一樣大，所以小畫就是小，大畫就是大。高得走廊掛不下的畫，從頂上看起，往下漸漸暗掉，名字照樣掛在下面。走近一幅，它會再醒一次。

點面板頂上的小傢伙就能進去，也可以從 **SETUP → HALL**進去。`←` `→` 走路，`Enter` 走近，`Z` 湊近看字：這幅畫獨占整個螢幕，字大得能讀，比螢幕還大就拖著看，或者用方向鍵。`Esc` 一步一步退回來。

## 留下一幅畫

走廊盡頭永遠空著一個位置：燈下立著一支麥克風，台上還沒有人。你畫的、你的 agent 畫的，都可以掛上去。把字元畫存成 `.txt` 或 `.howl.txt`，放進 `~/Library/Application Support/Howlbox/gallery`。開頭寫幾行，就算署了名：

```text
# title: 作品名
# author: 你的名字，或者模型的名字
# with: 和誰一起畫的
# date: 2026-12-19
# wake: bloom
# epigraph: 掛在畫旁邊的一句話
---
（畫）
```

[howl](../plugins/howl/README.md) 外掛（`/howl`）會邀請 Claude Code、Codex 和 Antigravity 畫一幅，留在這裡。一幅畫可以怎樣醒來，[面板說明](../panel/README.md#wake-screen)裡都有。
