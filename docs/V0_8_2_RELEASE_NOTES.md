# v0.8.2 Release Notes

## 目的

v0.8.2 は、ブラウザ証跡の品質を安定化し、外部ブラウザモデルに共有するZIPから失敗キャプチャを除外できるようにする改修です。

## 追加・改修

- `pack-upload --exclude-failed-browser`
  - `status=failed` の `app_screen_capture` run
  - `browser_error.json` があるrun
  - HTML/JSON内に `Internal Server Error`, `StreamlitAPIException`, `Traceback` を含むrun
  をアップロードZIPから除外します。
- `capture-app-evidence` は既定で `dashboard-diagnose` 相当の事前HTTP/health診断を行います。
- 正常キャプチャ成功時に `reports/latest_successful_capture.json` と `reports/latest_successful_capture.txt` を更新します。
- `trace_analysis.json` に `model_evidence/evidence_events.jsonl` と `app_screen_capture.json` のブラウザ操作イベントを統合します。
- Evidence Cockpit は model run と browser run の採点基準を分離します。
- Internal Server Error などの画面証跡は `quality_level=error` として赤系グラフで可視化します。
- Action Center に「正常画面だけでZIP作成」ボタンを追加しました。

## 推奨コマンド

```bash
cd /mnt/e/env/fc/loto_harness_lab
source .venv/bin/activate

loto-harness capture-app-evidence \
  --url "$(cat reports/dashboard_url.txt)" \
  --full-page

loto-harness lab-refresh --compile-diagrams

loto-harness pack-upload \
  --all-runs \
  --limit 20 \
  --output-dir /mnt/e/env/fc/zips \
  --exclude-failed-browser
```
