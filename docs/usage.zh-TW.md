# 訂閱用量

[English](usage.md) · [简体中文](usage.zh-CN.md) · **[繁體中文](usage.zh-TW.md)** · [Deutsch](usage.de.md) · [回到 README](../README.zh-TW.md)

Howlbox 還能讀取訂閱用量。這些數字顯示在[面板](../README.zh-TW.md#macos)的 **USAGE** 頁中。

| App | 統計週期 | 數字來源 | 是否連網 |
| --- | --- | --- | --- |
| Claude | 5 小時、每週、單一模型的每週限額、花費上限 | Claude 桌面版儲存的用量歷史，可能落後一天以上，也沒有重置時間。命令列版 Claude Code 可以透過狀態列提供較新的數字和重置時間（含閘道的花費上限）。經你允許後，還可以直接問命令列程式 `claude`，用的是它自己 `/usage` 頁面背後的請求（`get_usage`）。這樣得到的是即時數字，也包括單一模型（例如 Fable）的每週限額。 | 預設否；開啟即時查詢後，在下面列出的時機查詢 |
| GPT | 每週；帳號有 5 小時限制的，還有 5 小時 | Codex 寫進本機對話紀錄的額度資訊（以最近一次在本機的回覆為準）；也可以開啟即時查詢，透過 `codex app-server`（`account/rateLimits/read`）取得即時額度。在 Mac 上，ChatGPT App 已內建所需的 `codex`；其他情況要先裝好 `codex`。 | 預設否；開啟即時查詢後，在下面列出的時機查詢 |
| Antigravity | 5 小時、每週，Google 自家的模型和 Claude 的模型分開計算 | 透過 Google 官方的指令 `agy usage --json` 查詢，要先裝好這個工具，版本為 1.5.28 或更新。 | 是，只在你允許後，在下面列出的時機查詢 |
| Grok | 每週，或每月 | 桌面 App Grok Bot 自己記在這台電腦上的每週用量，附重置時間。經你允許後，還可以直接問命令列程式 `grok`：1.x 用的是它自己 `/usage` 頁面背後的請求（`x.ai/billing`），2.x 用 `grok usage --json`。 | 預設否；開啟即時查詢後，在下面列出的時機查詢 |
| Hermes | 5 小時、每週、每月 | Hermes 所用的 Kimi coding plan 的額度，透過 Hermes 自己的指令 `hermes usage --json` 查詢。Hermes 需要先裝一個小外掛，我們已經寫好。 | 是，只在你允許後，在下面列出的時機查詢 |
| Muse | 每週 | 直接問 muse.ai，和 Muse 自己的設定頁一樣。按下開關會跳出一個視窗，由你在裡面登入一次。需要 macOS 14 或更新版本。 | 是，只在你允許後，在下面列出的時機查詢 |

**什麼時候查詢。** 面板啟動時、那個 App 有新回覆時、你來看用量頁而其中的數字已超過一分鐘時，以及你按重新整理時；平時最多每五分鐘一次。兩次查詢至少間隔十五秒。查詢失敗後，過半分鐘再試一次，之後間隔逐次拉長。

**Claude 的即時用量**需要這台電腦上的命令列程式 `claude` 已登入你的 Claude 帳號。Claude 桌面版的登入是分開的，不算在內：請在終端機執行一次 `claude auth login`。還沒登入時，卡片會直接說明。Howlbox 不給 `claude` 任何提示詞，所以查詢不消耗你的額度。Anthropic 把這個請求標為實驗性質。如果新版 `claude` 改動了它，卡片會退回到用量歷史，並標明那是多久以前的數字；只有 `claude` 才知道的限額會留到它重置為止，也標明是多久以前的。

**Grok 的每週用量**就是 Grok Bot 帳號選單裡顯示的那個數字。Grok Bot 會在這些時候重新查詢：啟動時、你打開那個選單時，以及你傳送訊息而上次查詢已超過五分鐘時。Bot 做事期間用掉的，要到下一次查詢才算進來。數字不新了，卡片會寫明是多久以前的。在 The X Subscription 方案裡，Grok Bot、Grok Build 和 Grok App 共用一份每週額度，在哪裡用掉的都算在內；在舊方案裡，Grok Bot 有自己單獨的額度，卡片會寫上它的名字。如果你在好幾個團隊裡，顯示的是 Grok Bot 最近查過的那一個。試用期沒有每週限額，所以不顯示。

**Grok 的即時用量**需要這台電腦上的命令列程式 `grok`（Grok Build），版本為 1.0.116 或更新（2.x 則是 2.0.25 或更新），並且已登入你的 Grok 帳號。Grok Bot 的登入是分開的，不算在內：請在終端機執行一次 `grok login`。`grok` 會在你打開它時自己更新，除非你關掉了自動更新。如果你的版本太舊，卡片會直接說明，執行一次 `grok update` 就好。比這更早的版本 Howlbox 不去問，因為其中有些一執行就會刪掉舊對話。Howlbox 不給 `grok` 任何提示詞，所以查詢不消耗你的額度。之後卡片顯示較新的那個數字：`grok` 剛說的，或者 Grok Bot 剛查的。在舊方案裡這是兩份額度，卡片會把兩份都列出來，各寫各的名字。兩邊登入的不是同一個帳號時，也會列出兩份，沒寫名字的那一份是 Grok Bot 的。只在終端機裡用 Grok 的人不需要 Grok Bot：第一次打開 Howlbox 時，同樣可以連接 Grok。你在終端機裡和 Grok 說的話不會被讀取，Howlbox 只顯示 Grok Bot 的回覆。

**Hermes 背後的 Kimi 方案。** Hermes 自己沒有限額，用的是你給它的方案和金鑰。如果它主要的 Agent 有 Kimi coding plan 的金鑰，Howlbox 可以問 Hermes 這個方案用了多少，再由 Hermes 去問 Kimi。Hermes 目前內建的功能還做不到這一點，需要裝上[我們寫的一個小外掛](../integrations/hermes/kimi-coding-usage/README.md)（英文說明）。在終端機執行一次：

```bash
hermes -p default plugins install MidnightDarling/howlbox/integrations/hermes/kimi-coding-usage
```

Hermes 可能會提示外掛沒有啟用，不用管它，一裝上就能用。裝好之後，用量頁會出現開關；沒裝外掛，就沒有這個開關。同一個方案的所有金鑰共用額度，所以卡片上是所有共用者加起來的用量。舊方案有每週限額，新方案沒有。Kimi 沒有公開說明這種查詢方式，哪天它改了，這張卡片就可能消失。

**近 7 天。** 展開 Claude、GPT、Antigravity 和 Hermes 的卡片，還能看到最近七天每天用掉的 token（最右邊是今天）和總數。它們由 Claude Code、Codex、Antigravity 和 Hermes 寫在本機對話紀錄裡的數字加總得來，不連網，也不算從快取裡重複讀的部分。Hermes 只記每段對話的總數，跨了幾天的對話依每天回覆的次數分到各天，所以它的每日數字是大概的；把指標停在「近 7 天」上會顯示「估算值」。在別的電腦或網頁上的用量不在這些紀錄裡，所以這個總數不是訂閱額度實際採計的數字。

**本機統計。** Antigravity 的紀錄還寫明了這些 token 是誰用掉的。它的卡片把你自己的對話和子代理分開（「子代理等」也包括 Swarm 和已經不在 Antigravity 對話列表裡的，例如封存的對話），並依模型列出比例、讀入多少、寫出多少，以及讀入裡有多少來自快取。對話太長，或者你輸入 `/compact` 時，Antigravity 會把前面的內容壓縮成摘要，這也要用 token。紀錄裡沒寫是哪個模型做的，所以單獨列為「壓縮」一項。比例和「近 7 天」一樣，不算從快取裡重複讀的部分；「讀入」包括這部分，所以會比「近 7 天」的總數大得多。這些都不需要 `agy`，也不連網：沒裝或沒允許 `agy` 時，卡片就單獨顯示本機的近 7 天。

Hermes 的卡片也有同樣的模型明細，把它所有的 Agent 加在一起，不管模型是從哪家接來的。這裡算的是 Hermes 在這台電腦上用掉的，包括所有模型；上面的額度則是 Kimi 方案的，和你共用這個方案的人也算在內。沒有 Kimi 方案可問時，卡片就單獨顯示近 7 天。

Claude 和 GPT 的卡片也有同樣的模型明細，由 Claude Code 和 Codex 在本機的紀錄加總得來：Claude Code 在每則回答旁寫明模型，Codex 在每一輪開始時寫明。每則回答算一步。這兩張表不區分你自己的對話和子代理，也沒有單獨的「壓縮」一項。在 Claude 桌面版或網頁上的聊天不在這些紀錄裡。

讀取 Claude、Grok 和本機 GPT 的用量時，不會碰任何登入資訊或權杖。`agy`、`claude`、`codex` 與 `grok` 使用的登入資訊，以及 `hermes` 使用的金鑰，Howlbox 也接觸不到。數字過了重置時間就不再顯示。Claude 針對單一模型的每週限額，只有向 `claude` 查詢時才知道。

如果要讀取 Claude Code 較新的數字，請讓 Claude Code（2.1.80 或更新版本）把狀態列資料交給 `usage.py`。在 `~/.claude/settings.json` 中加入以下內容，並換成你自己的路徑（Windows 上的 Python 位於 `panel\.venv\Scripts\python.exe`）：

```json
{
  "statusLine": {
    "type": "command",
    "command": "'/path/to/howlbox/panel/.venv/bin/python' -B '/path/to/howlbox/src/howlbox/usage.py'"
  }
}
```

這個指令只儲存限額百分比、重置時間和讀取時間。不帶額外參數時它不輸出任何內容，狀態列會是空的。如果你已經有狀態列程式，只要在上面的指令末尾加上 `-- /path/to/your-status-script`（連同它原有的參數），`usage.py` 就會把收到的 JSON 原樣轉交給你的程式，由它繼續輸出狀態列。
