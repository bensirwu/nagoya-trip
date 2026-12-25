# Lighthouse 效能檢查

對象：https://bensirwu.github.io/nagoya-trip/（GitHub Pages 線上版）

## 狀態：workflow 尚待手動加入

2026-12-25 嘗試用 Muse 的 GitHub App 直接加
`.github/workflows/lighthouse.yml`，GitHub 回
`403 Resource not accessible by integration`（App 沒有 workflow 權限），
所以自動排程還沒生效。`.lighthouserc.json` 已先放進 repo，
手動檢查可以直接用（見下）。

要啟用自動檢查，把下面整段存成 repo 的
`.github/workflows/lighthouse.yml`（在 GitHub 網頁 Add file →
Create new file，檔名打 `.github/workflows/lighthouse.yml` 貼上即可）：

```yaml
# Lighthouse CI 效能檢查（只警告、不擋部署）
# push 到 main 時與每週一排程各跑一次，對 GitHub Pages 線上版評分。
# assertions 全部設 warn（見 .lighthouserc.json），分數低只在 Actions 顯示警告，
# 不會讓 workflow 失敗，也不會擋 Pages 部署。
name: Lighthouse CI

on:
  push:
    branches: [main]
  schedule:
    # 每週一 03:23 UTC（台北時間 11:23）
    - cron: "23 3 * * 1"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  lighthouse:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: 等 Pages 部署新版（push 觸發時給部署一點時間）
        if: github.event_name == 'push'
        run: sleep 60

      - name: Run Lighthouse CI
        uses: treosh/lighthouse-ci-action@v12
        with:
          urls: |
            https://bensirwu.github.io/nagoya-trip/
          configPath: ./.lighthouserc.json
          uploadArtifacts: true
          temporaryPublicStorage: true
```

啟用後：push 到 `main` 時（先等 60 秒讓 Pages 部署新版）與
每週一 03:23 UTC（台北時間 11:23）各跑一次，也可在 Actions 分頁
手動 Run workflow。結果看該次 run 的 log 與 artifact（HTML 報告），
log 裡也有 temporary public storage 的報告連結（約保留 7 天）。

## 門檻（寬鬆、只警告）

`.lighthouserc.json` 的 assertions 全部是 `warn`，低於門檻只顯示警告，
不會讓 workflow 失敗、不擋部署：

| 類別 | 警告門檻 |
|---|---|
| Performance | < 0.70 |
| Accessibility | < 0.85 |
| Best Practices | < 0.80 |
| SEO | < 0.80 |

每次跑 3 次取中位數（`numberOfRuns: 3`），desktop preset。

## 手動檢查（現在就能用）

```bash
# 1) Lighthouse CI CLI（用 repo 內的 .lighthouserc.json）
npx @lhci/cli autorun

# 2) 單次 Lighthouse
npx lighthouse https://bensirwu.github.io/nagoya-trip/ --view
```

或用 Chrome DevTools → Lighthouse 分頁，對線上版直接跑；
也可以用 https://pagespeed.web.dev/ 輸入網址看。

排程替代：在 workflow 加入前，可每週手動跑一次上面任一方式，
或請阿芝排程每週開 PageSpeed/Lighthouse 查一次並回報分數趨勢。

## 看到警告時先看什麼

1. Performance：圖片大小、未壓縮的 JS/CSS、render-blocking 資源。
2. Accessibility：圖片 alt、對比度、按鈕/連結可辨識文字。
3. 分數每次浮動 ±5 分屬正常，先看趨勢不要追單次數字。
