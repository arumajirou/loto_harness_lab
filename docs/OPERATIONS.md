# 運用手順

## 日次運用

```bash
cd /mnt/e/env/fc/loto_harness_lab
source .venv/bin/activate
loto-harness inventory
loto-harness scan-safety
loto-harness run-checks --profile smoke
loto-harness report --latest
```

## 改修後運用

```bash
loto-harness run-checks --profile standard
loto-harness ollama-review --model qwen3-coder:30b --prompt "今回の差分をレビューしてください" --context-files /mnt/e/env/fc/loto_forecast_project/README.md
```

## ダッシュボード

```bash
./scripts/run_dashboard.sh
```

## Browser recording / Screenshot capture

Playwright を使うと、ブラウザ画面のスクリーンショット、HTMLスナップショット、trace.zip を run 単位で保存できます。

```bash
uv sync --extra browser
uv run playwright install chromium
# Ubuntu/WSLで依存が不足する場合
uv run playwright install-deps chromium

loto-harness browser-diagnose
loto-harness browser-screenshot --url http://localhost:8521
loto-harness browser-record --url http://localhost:8521 --actions-file config/browser_actions_dashboard.json
```

成果物は `runs/<run_id>/browser_recordings/` に保存され、ダッシュボードの `Browser Recordings` ページで確認できます。

## Dashboard / Browser capture troubleshooting

If a screenshot only shows `Internal Server Error`, the browser capture itself worked, but the URL returned a server error page.

1. Confirm the dashboard URL written by the launcher:

```bash
cat reports/dashboard_url.txt
cat reports/dashboard_port.json
```

2. Diagnose occupied ports and HTTP response bodies:

```bash
loto-harness dashboard-diagnose --start-port 8520 --url http://localhost:8521
```

3. Start the dashboard with automatic port selection and capture the saved URL:

```bash
loto-harness dashboard --port 8521 --auto-port
# in another terminal
./scripts/browser_capture_dashboard.sh
```

`browser-record` and `browser-screenshot` mark runs as failed if the rendered page contains common server-side error text such as `Internal Server Error`, `Traceback`, or `StreamlitAPIException`.

## Full-page screenshot / browser recording

ページ全体を記録する場合は `--full-page` を使います。既定でも full-page です。

```bash
loto-harness browser-screenshot \
  --url http://localhost:8526 \
  --full-page

loto-harness browser-record \
  --url http://localhost:8526 \
  --actions-file config/browser_actions_dashboard.json \
  --full-page
```

表示範囲だけに限定したい場合は `--viewport-only` を指定します。

```bash
loto-harness browser-screenshot \
  --url http://localhost:8526 \
  --viewport-only
```

## Agent behavior visualization / Mermaid

run、browser recording、check results から Mermaid(mmd) と Plotly HTML グラフを生成します。

```bash
loto-harness visualize-agent --limit 50
```

出力先:

```text
reports/visualizations/
├── agent_flow.mmd
├── agent_sequence.mmd
├── agent_state.mmd
├── agent_flow.html
├── agent_sequence.html
├── agent_state.html
├── agent_timeline.html
├── run_status_graph.html
├── duration_graph.html
├── agent_events.csv
├── agent_events.jsonl
└── agent_visualization_summary.json
```

Mermaid CLI がある場合は SVG/PNG にコンパイルできます。

```bash
./scripts/install_mermaid_tools.sh
loto-harness visualize-agent --limit 50 --compile --output-format svg
```


## Model execution evidence / モデル実行証跡

Ollamaモデルを実行し、入力プロンプト、コンテキスト、出力、評価、MMD、HTMLグラフを `runs/<run_id>/model_evidence/` に保存します。

```bash
loto-harness model-run \
  --model qwen3:latest \
  --prompt "loto_forecast_project の品質リスクを分析してください" \
  --context-files /mnt/e/env/fc/loto_forecast_project/README.md \
  --visualize
```

WebAppでは `Model Evidence / 作業証跡` ページで確認できます。

## v0.7.0 Cost / Effect / Contribution Lab

モデルごとのリポジトリ文脈効果、寄与率、リソースコスト、傾向、統計検定を生成します。

```bash
loto-harness repo-effect-study --model qwen3:latest
loto-harness cost-effect-analyze --limit 200
```

WebApp画面を証跡として保存します。

```bash
loto-harness capture-app-evidence --url "$(cat reports/dashboard_url.txt)" --full-page
```

MMD/シーケンス図をSVG化してWebAppで確認します。

```bash
./scripts/install_mermaid_tools.sh
loto-harness visualize-agent --limit 100 --compile --output-format svg
```

左メニューの `Cost / Effect / Contribution Lab` と `Visualizations / MMD / Sequence` で確認できます。


## v0.8.2 安全キャプチャ/共有

正常画面だけを外部モデルに渡す場合は次を使います。

```bash
loto-harness capture-app-evidence --url "$(cat reports/dashboard_url.txt)" --full-page
loto-harness lab-refresh --compile-diagrams
loto-harness pack-upload --all-runs --limit 20 --output-dir /mnt/e/env/fc/zips --exclude-failed-browser
```

`capture-app-evidence` は既定で dashboard health を事前診断します。成功時は `reports/latest_successful_capture.json` と `reports/latest_successful_capture.txt` を更新します。
