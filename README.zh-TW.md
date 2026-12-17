# Agent Inbox｜桌面通知中心

[English](README.md) · [下載 Windows x64 單檔 EXE](https://github.com/dunsberg/agent-inbox/releases/latest/download/AgentInbox.exe) · [介面截圖](#介面截圖) · [MIT 授權](LICENSE)

<a href="docs/screenshots/zh-CN-expanded.png"><img align="right" width="32%" src="docs/screenshots/zh-CN-expanded.png" alt="簡體中文展開面板，顯示五個應用程式的回覆與三則未讀通知"></a>

在 Windows 桌面同時追蹤 **GPT（Codex 桌面版）、Antigravity、Claude Code、ZCode、Kimi 桌面版** 的回覆。每個應用程式各有一區，新回覆排在最上面。未讀訊息和圖示會持續閃動，直到標為已讀。介面支援簡體中文、英文與德文。

點上方的箭頭可在**展開面板**和**收合列**之間切換。展開時能查看回覆摘要，收合後仍能看到各應用程式的未讀數。

<a href="docs/screenshots/zh-CN-compact.png"><img width="58%" src="docs/screenshots/zh-CN-compact.png" alt="簡體中文收合列，GPT、Claude Code 和 Kimi 各有一則未讀通知"></a>

## 開始使用

1. [下載 AgentInbox.exe](https://github.com/dunsberg/agent-inbox/releases/latest/download/AgentInbox.exe)，放在打算長期使用的資料夾。已內建 Python、三款音效與跳轉工具，無須另行安裝。測試環境為 Windows 11 x64。
2. 如果舊版仍在執行，請先從系統匣選單結束。雙擊新版 EXE，程式會沿用原有的已讀紀錄與視窗設定。
3. 點面板上的 **⋯ → 提醒设置**，也可從系統匣右鍵選單開啟。調整後點 **保存**。

程式尚未加上數位簽章，Windows 可能顯示未知發行者。發行頁提供 SHA-256 校驗檔，可在 PowerShell 使用 `Get-FileHash .\AgentInbox.exe` 比對。

<br clear="right">

## 切換語言

預設使用簡體中文。在「⋯ → 提醒设置 → 语言」選擇 **简体中文**、**English** 或 **Deutsch**。設定視窗會立即預覽，按「保存」、「Save」或「Speichern」套用。展開面板、收合列和系統匣選單一起更新，重啟後仍保留選擇。對話標題和回覆維持原文。

英文介面從 **⋯ → Notification settings → Language** 進入，德文介面從 **⋯ → Benachrichtigungen → Sprache** 進入。

## 介面截圖

上排是收合列，下排是展開面板。三種語言都使用示範對話，保留相同的三則未讀通知，方便對照。點擊任一張圖即可查看原圖。

| 简体中文 | English | Deutsch |
| :---: | :---: | :---: |
| [![簡體中文收合列](docs/screenshots/zh-CN-compact.png)](docs/screenshots/zh-CN-compact.png) | [![英文收合列](docs/screenshots/en-compact.png)](docs/screenshots/en-compact.png) | [![德文收合列](docs/screenshots/de-compact.png)](docs/screenshots/de-compact.png) |
| [![簡體中文展開面板](docs/screenshots/zh-CN-expanded.png)](docs/screenshots/zh-CN-expanded.png) | [![英文展開面板](docs/screenshots/en-expanded.png)](docs/screenshots/en-expanded.png) | [![德文展開面板](docs/screenshots/de-expanded.png)](docs/screenshots/de-expanded.png) |

## 自動同步已讀

直接在原應用程式開啟對話，等它記錄查看狀態後，通知中心會在下次檢查時更新未讀數，已讀回覆停止閃動並保留在歷史中。其他對話各自計算。每約 2.5 秒檢查一次。若想只用手動點擊，在「提醒设置」取消勾選「在原应用查看对话后，自动标为已读」並儲存。

同步是單向的，通知中心不會回寫原應用程式的已讀狀態。GPT 採用 Codex 的回合已讀紀錄，Antigravity 採用查看時間，Claude 桌面版採用對話取得焦點的時間。ZCode 和 Kimi 依對話完成狀態和未讀標記推斷，可能延遲或有誤差。純終端機的 Claude Code 或無法取得查看狀態的對話仍需手動點擊。

## 自選顯示的應用程式

在「提醒设置」勾選要顯示的應用程式，按「保存」。收合列和展開面板會同步更新。預設顯示五個，隱藏的應用程式仍會在本機記錄通知，但不會播放音效或計入未讀總數。全部隱藏後仍可點面板重新選擇。螢幕高度不足時會自動減少每組顯示的行數，可用滑鼠滾輪瀏覽。

## 提示音與登入啟動

| 應用程式 | 預設音效 |
| --- | --- |
| GPT | 木魚雙擊，兩下由高到低的敲擊聲 |
| Antigravity | 水滴上滑，短促的上揚音 |
| Claude Code | 三拍撥弦，依序上行的三個音 |
| ZCode | 木魚雙擊 |
| Kimi | 水滴上滑 |

每組可自由選擇以上音效或靜音。點「试听」可預聽。「新回复提示音」預設開啟，音量僅影響本程式。收合或隱藏至系統匣時仍會提醒。程式每 2.5 秒檢查一次，同一組每輪最多響一次。啟動時不會為舊通知補響。

「登录 Windows 后自动启动」預設關閉。開啟後，當前使用者登入 Windows 即自動執行。設定保存在 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 的 `AgentInbox` 項目。移動 EXE 後請從新位置開啟並重新儲存設定。刪除程式前請關閉自動啟動。

## 操作

| 動作 | 效果 |
| --- | --- |
| 點擊一則通知 | 只將這則通知標為已讀，並嘗試開啟原對話。 |
| 點擊應用程式圖示或標題 | 將整組標為已讀，開啟最新未讀對話。全部已讀時開啟最近一則。 |
| 移入滑鼠、捲動或按右鍵 | 閱讀較長摘要、查看該組歷史訊息、複製標題或調整顯示行數。 |
| 拖曳頂欄、點擊圖釘或箭頭 | 移動、置頂或收合面板。 |
| 點擊 × | 隱藏至系統匣，繼續監看。要停止請在系統匣選單點「退出」。 |

## 支援範圍

五個來源各自運作，不需要 API 金鑰。缺少對應應用程式或本機格式不相容時，該區可能顯示「读取异常」。

- **GPT** 讀取 Codex 桌面版的本機已完成回合，透過對話編號開啟。未涵蓋 ChatGPT Classic 與瀏覽器聊天。
- **Antigravity** 在主對話回到閒置、末則回覆完成索引後提醒。PowerShell 透過 Windows UI 自動化尋找相符的側欄連結，請保持側欄展開。面板關閉期間同一對話的多則回覆可能只補到最後一則。
- **Claude Code** 讀取本機專案中回合結束的文字訊息。桌面工作階段會嘗試跳回原對話。純終端機工作階段可按右鍵複製恢復指令，在原專案目錄執行。
- **ZCode** 讀取本機互動式工作階段的最終文字回覆。
- **Kimi** 讀取桌面版已在本機建立索引的 Agent 對話，未涵蓋瀏覽器或獨立 Kimi CLI。

ZCode 和 Kimi 會依唯一標題尋找側欄對話。請保持側欄展開。標題重複或找不到時，只會嘗試切換到應用程式。應用程式更新可能影響資料讀取與跳轉。點擊即標為已讀。若只開啟應用程式，可按右鍵複製對話標題搜尋。

## 隱私與移除

程式讀取本機的 `~\.codex`、`~\.gemini\antigravity`、`~\.claude\projects`、`%APPDATA%\Claude\claude-code-sessions`、`~\.zcode\cli\db`、`~\.zcode\v2\tasks-index.sqlite`、`%APPDATA%\kimi-desktop\daimon-share\daimon` 和 `%APPDATA%\kimi-desktop\kimi-agent`。通知中心不會上傳對話內容。

對話編號、標題、最多 220 字的摘要、時間與已讀狀態會以**明文**存放在 `%LOCALAPPDATA%\AgentInbox\inbox.sqlite`。通常每區保留最近 100 則及更早的未讀通知。請勿在公開問題回報中附上資料庫、對話紀錄或含私人內容的截圖。

結束程式後，刪除 `inbox.sqlite` 可清空通知紀錄。解除安裝時，先關閉自動啟動並結束程式，再刪除 EXE 或原始碼資料夾。設定與紀錄保留在上述本機資料夾，需另外移除。

若要從原始碼執行，請安裝 64 位元 Python 3.14，解壓縮原始碼後雙擊 Start.cmd。自行打包的步驟請見[英文說明](README.md#development)。

本專案採用 [MIT 授權](LICENSE)。[各相依套件](THIRD_PARTY.md)沿用原授權。圖示取自使用者本機安裝的應用程式。
