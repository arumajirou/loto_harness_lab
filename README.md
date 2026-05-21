# Loto Harness Lab

`loto_harness_lab` は、`loto_forecast_project` を安全に開発・改修・研究・予測実験・精度分析・可視化するための独立ハーネス環境です。

## 目的

- Codex による改修計画・実装・差分レビューを補助する
- Ollama ローカルモデルでレビュー、評価、失敗分析、傾向分析を行う
- `ruff`、`mypy`、`pytest`、Streamlit、Playwright、DB安全検査を段階的に実行する
- ログ、トレース、メトリクス、プロンプト、コンテキスト、モデル出力を保存する
- 研究、運用、予想、分析、解析、可視化、レポート作成をラボとして継続運用する

## 推奨配置

```text
/mnt/e/env/fc/
├── loto_forecast_project/   # 開発・改修対象
├── loto_harness_lab/        # このハーネス環境
└── zips/                    # 配布ZIP配置先
```

## セットアップ

```bash
cd /mnt/e/env/fc
mkdir -p zips
# zips/loto_harness_lab.zip を配置後
unzip -o /mnt/e/env/fc/zips/loto_harness_lab.zip -d /mnt/e/env/fc
cd /mnt/e/env/fc/loto_harness_lab
./scripts/setup.sh
```

## 初期化と診断

```bash
cd /mnt/e/env/fc/loto_harness_lab
source .venv/bin/activate
loto-harness init --base-dir /mnt/e/env/fc --target-project /mnt/e/env/fc/loto_forecast_project
loto-harness doctor
loto-harness inventory
loto-harness scan-safety
```

## 品質ゲート実行

```bash
loto-harness run-checks --profile smoke
loto-harness run-checks --profile standard
```

## Ollamaレビュー

```bash
loto-harness ollama-review \
  --model qwen3-coder:30b \
  --prompt "loto_forecast_project の現在の品質リスクを分析してください" \
  --context-files /mnt/e/env/fc/loto_forecast_project/README.md
```

## ダッシュボード

```bash
./scripts/run_dashboard.sh
# または
loto-harness dashboard --port 8520
```

## 生成物

- `runs/<run_id>/`: 実行単位の入力、出力、レポート
- `logs/*.jsonl`: トレースイベント
- `reports/`: Markdown/HTML/CSVレポート
- `mlruns/`: MLflowローカル保存先

## 安全方針

初期状態では、破壊的コマンド、DB破壊SQL、Secrets出力、外部通信、依存追加を厳しく制限します。
`policy.yaml` で明示的に緩和できますが、本番DB操作や `rm -rf` は原則として承認必須です。

## ブラウザモデルへアップロードする結果ZIPを作る

ChatGPT / Gemini / Claude などのブラウザ上のモデルへ、ハーネス実行結果をまとめて渡す場合は `pack-upload` を使います。

```bash
cd /mnt/e/env/fc/loto_harness_lab
source .venv/bin/activate

# 最新runを中心に、config/docs/reports/target manifestをまとめる
loto-harness pack-upload --latest

# 出力先を /mnt/e/env/fc/zips にする
loto-harness pack-upload --latest --output-dir /mnt/e/env/fc/zips

# 直近runを複数まとめる
loto-harness pack-upload --all-runs --limit 10 --output-dir /mnt/e/env/fc/zips
```

出力ZIPには `PROMPT_FOR_BROWSER_MODEL.md` が含まれます。ブラウザモデルにZIPをアップロードした後、このプロンプトを貼り付けると、品質リスク、改善優先度、テスト観点、ハーネス改善点を分析しやすくなります。

安全のため、`.venv`、`.git`、`node_modules`、キャッシュ、DBファイル、`.pyc`、`Zone.Identifier` は除外し、テキスト内の `api_key`、`password`、`secret`、`token`、PostgreSQL接続URLらしき文字列はマスクします。


## v0.3.0 観測性・リアルタイム監視

```bash
# run履歴からメトリクス時系列を生成
loto-harness collect-metrics

# CPU/メモリ/ディスク/GPU/Ollamaを1回取得
loto-harness monitor --samples 1

# 5秒間隔で12回監視
loto-harness monitor --interval 5 --samples 12

# trace/失敗/遅延を分析
loto-harness analyze-traces

# Markdown/HTMLの統合観測性レポートを生成
loto-harness observability-report

# ダッシュボード
loto-harness dashboard --port 8520
```

生成物:

- `reports/run_index.csv`
- `reports/metrics_timeseries.csv`
- `reports/realtime_metrics.jsonl`
- `reports/latest_monitor_snapshot.json`
- `reports/trace_analysis.json`
- `reports/observability_report.md`
- `reports/observability_report.html`


## v0.3.1 Dashboard hardening

- `loto-harness dashboard` now auto-selects a free port when the requested Streamlit port is busy.
- `loto-harness dashboard-diagnose` checks available ports and key report paths.
- Dashboard pages catch malformed or missing report files and display an in-page error instead of crashing.

```bash
loto-harness dashboard-diagnose --start-port 8520
loto-harness dashboard --port 8521 --auto-port
./scripts/run_dashboard.sh 8521
```

## Browser screenshot recording

ブラウザ操作と画面スクリーンショットを run 単位で保存できます。Playwright は任意依存です。

```bash
./scripts/install_browser_tools.sh
source .venv/bin/activate
loto-harness browser-diagnose
loto-harness browser-screenshot --url http://localhost:8521
loto-harness browser-record --url http://localhost:8521 --actions-file config/browser_actions_dashboard.json
```

保存先:

```text
runs/<run_id>/browser_recordings/<run_id>/screenshots/
runs/<run_id>/browser_recordings/<run_id>/html/
runs/<run_id>/browser_recordings/<run_id>/traces/trace.zip
```

## Full-page screenshots and agent visualization

```bash
# full-page browser capture
loto-harness browser-record --url http://localhost:8526 --actions-file config/browser_actions_dashboard.json --full-page

# generate Mermaid .mmd and Plotly HTML graphs
loto-harness visualize-agent --limit 50

# optional: compile Mermaid diagrams with mmdc
./scripts/install_mermaid_tools.sh
loto-harness visualize-agent --limit 50 --compile --output-format svg
```

Generated files are saved under `reports/visualizations/`.

## v0.8.0 UI/UX Enhancement

- `Action Center / 全機能ボタン操作` から主要CLIをWebApp内ボタンで実行できます。
- `Research Radar` でAIエージェント観測性、ハーネスエンジニアリング、プロンプト/コンテキスト評価の先行研究・OSS候補を整理します。
- `App Audit` で空タブ、プレースホルダー、ボタン不足、グラフ不足を検出します。
- プレースホルダーだった Models / Forecast Accuracy / Prompt Context / Research / Reports を実データ表示・実行ボタン付きに変更しました。

```bash
loto-harness lab-refresh --compile-diagrams
loto-harness research-radar
loto-harness app-audit
loto-harness dashboard --port 8526 --auto-port
```


## v0.8.1

- Fixed missing `loto_harness_lab.reports` package in v0.8.0.
- Restored observability reporter imports so all CLI commands and Streamlit dashboard can start.
- Keeps v0.8.0 Action Center / Research Radar / App Audit features.


## v0.8.2

- `pack-upload --exclude-failed-browser` で Internal Server Error 等の失敗ブラウザrunを除外できます。
- `capture-app-evidence` は既定で dashboard診断を事前実行し、成功時は `reports/latest_successful_capture.json` を更新します。
- `trace_analysis.json` は logs JSONL に加えて model/browser run成果物も統合します。
- Evidence Cockpit は model/browser の採点基準を分離し、Internal Server Error run を赤系の `error` 品質として扱います。
