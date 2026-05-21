# Loto Harness Lab - Agent Instructions

このリポジトリは `loto_forecast_project` 本体とは分離されたハーネス・ラボ環境です。

## 原則

1. 本体プロジェクトを直接破壊しない。
2. DB書き込み、削除、初期化、依存追加、外部通信は承認前提。
3. すべての実行で `runs/` と `logs/` に証跡を残す。
4. 調査、実装、検証、結果、解釈、次アクションの順で報告する。
5. Secrets、DB_PASSWORD、APIキー、個人情報をログに残さない。

## 推奨コマンド

```bash
loto-harness doctor
loto-harness inventory
loto-harness scan-safety
loto-harness run-checks --profile smoke
loto-harness report --latest
```

## 禁止

- `rm -rf /mnt/e/env/fc/loto_forecast_project`
- `git reset --hard` の自動実行
- `DROP DATABASE`, `DROP SCHEMA`, `TRUNCATE`, 無条件 `DELETE`
- Secretsを含む `.env`、ログ、DB接続文字列の表示
