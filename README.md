# 高雄北區扶輪社網站（公開版）

網址：https://rotarykn.github.io

內容的編輯都在 claude.ai 上的網站後台進行，這裡是自動同步出來的公開版本，請不要直接修改這裡的檔案。

同步時 `tools/build.py` 會：
- 拿掉社友通訊錄的生日、夫人姓名、夫人生日、RI 社籍
- 拿掉後台連結
- 為每則活動花絮產生 `p/<id>.html` 分享頁，臉書分享時會顯示該篇的標題、摘要與照片，點進來直接跳到該篇
- 從行事曆產生 `calendar.ics`，可在 Google 日曆「透過網址新增」訂閱：https://rotarykn.github.io/calendar.ics
