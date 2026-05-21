# Loto Harness Lab v0.8.3 Release Notes

## 修正内容

- `reports/dashboard_url.txt` が無い新規展開直後でも `capture-app-evidence` が失敗しないように修正。
- `capture-app-evidence` が起動済みDashboardを自動検出し、見つからない場合はStreamlit Dashboardをバックグラウンド起動するように修正。
- `scripts/safe_capture_pack.sh` が `reports/dashboard_url.txt` 不在で即終了しないように修正。
- 自動起動したDashboardのURLを `reports/dashboard_url.txt` と `reports/dashboard_port.json` に保存。
- 自動起動ログを `logs/dashboard_capture_autostart.log` に保存。

## 目的

v0.8.2導入直後、旧 `runs/` がバックアップ側へ移動し、新環境の `reports/dashboard_url.txt` がまだ存在しない状態で
`capture-app-evidence` / `safe_capture_pack.sh` を実行すると、画面キャプチャ前に停止していました。
v0.8.3では安全キャプチャの初回実行時にDashboardの自動検出・自動起動まで行います。

## 追加スクリプト

- `scripts/restore_latest_backup_runs.sh`: 最新の `loto_harness_lab_backup_*` から `runs/` と `logs/` を復元し、再集計します。
