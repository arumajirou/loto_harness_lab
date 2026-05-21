# loto_forecast_project 開発改修用ハーネス環境 要件定義 v0.1

作成日: 2026-05-20  
対象: /mnt/e/env/fc/loto_forecast_project  
目的: Codex と Ollama ローカルモデルを使い、loto_forecast_project の開発・改修・検証を安全かつ再現可能にする。

## 1. 結論

本ハーネスは、単なるプロンプト集ではなく、以下を束ねる開発制御基盤とする。

- Codex 実行制御
- Ollama ローカルモデル比較
- コンテキスト選択
- スキル/AGENTS.md 管理
- 自動テスト
- UI/E2E検証
- DB安全検査
- 評価とトレース
- レポートと改善ループ

## 2. ZIP棚卸し結果

### loto_forecast_project.zip

- ファイル数: 12,186
- Python: 171
- tests配下: 72
- docs/Markdown系: 140
- SQL: 5
- Streamlit関連: 669
- dashboard関連: 119
- eval関連: 86
- .mypy_cache / node_modules などキャッシュ・依存物が多数含まれるため、開発用展開時は除外推奨

重要ファイル:
- README.md
- AGENTS.md
- CLAUDE.md
- pyproject.toml
- package.json
- Makefile
- run_operations_dashboard.sh
- evals/run_checks.py
- src/loto_forecast/cli.py
- src/loto_forecast/orchestration/meta_automodel.py
- src/loto_forecast/orchestration/grid_runner.py
- src/loto_forecast/api/streamlit/operations_dashboard.py
- src/loto_forecast/data/unified_dataset.py
- tests/unit/*
- tests/e2e/*
- tests/streamlit/*

### ollama_eval_gpt55_upload_clean_20260520_065856.zip

- 実質ファイル数: 194
- Python: 78
- scripts: 137
- configs: 26
- Streamlit: 2
- docs: 8
- Ollamaモデル評価・repo context accuracy・dashboard・promptfoo・LiteLLM設定が含まれる

重要ファイル:
- docs/harness_environment_elements.md
- docs/harness_environment_architecture.mmd
- configs/harness_environment_elements.tsv
- configs/priority_ollama_models.txt
- configs/agents/agent_backends.yaml
- configs/eval/model_tiers.yaml
- configs/experiments/next_experiments.yaml
- scripts/evaluate_harness_with_ollama.py
- streamlit/*.py

## 3. 外部一次情報・研究からの設計根拠

- Codex は AGENTS.md を作業前に読む。グローバル・プロジェクト・下位ディレクトリで階層化する。
- Codex Skills は SKILL.md を中心に、必要時だけ動的に読み込む。
- Codex は sandbox と approval policy を使う。開発では workspace-write + on-request を基本にする。
- Ollama は OpenAI互換 API を localhost:11434/v1 で提供する。
- Ollama のコンテキスト長は API引数ではなく Modelfile の PARAMETER num_ctx で管理する。
- Agent評価は、まず trace を取り、次に dataset/eval run に昇格させる。
- OpenTelemetry GenAI semantic conventions は、LLM呼び出し・token使用量・tool call・latency を標準的に記録する方向へ進んでいる。
- Context Engineering 研究は、RAG・記憶・ツール・マルチエージェント・圧縮を統合領域として扱う。

## 4. スコープ

### 対象

- loto_forecast_project の安全な改修
- operations_dashboard.py のUI/UX改修
- unified_dataset / exog / orchestration / grid_runner / meta_automodel の検証
- PostgreSQL操作の安全ガード
- NeuralForecast/Optuna/Ray/MLflow 関連改修
- Codexによるコード修正、レビュー、テスト計画
- Ollamaモデルによるレビュー、要件分解、評価、比較

### 非対象

- 本番DBへの無確認書き込み
- cloudモデルを必須前提にした評価
- 権限バイパス付きのCodex実行
- ZIP内スクリプトの無検査実行
- SecretsやDBパスワードのログ保存

## 5. 機能要件

| ID | 要件 | 内容 | 優先度 |
|---|---|---|---|
| FR-01 | ZIP安全展開 | Zip Slip検査後、quarantineへ展開する | Must |
| FR-02 | 不要物除外 | .mypy_cache, node_modules, Zone.Identifier を開発展開から除外 | Must |
| FR-03 | リポジトリ棚卸し | src/tests/docs/sql/config をmanifest化 | Must |
| FR-04 | AGENTS.md最適化 | Codex向けの短い恒久指示を作成 | Must |
| FR-05 | スキル分類 | 設計、テスト、DB、Streamlit、NeuralForecast、レビューに分ける | Must |
| FR-06 | Ollamaモデル階層 | fast_baseline / strong_local / heavy_reasoning を管理 | Must |
| FR-07 | 評価ランナー | 同一タスクを複数Ollamaモデルへ投げる | Must |
| FR-08 | Codexランナー | sandbox/approval付きで計画・改修・テストを実行 | Should |
| FR-09 | TraceEvent標準化 | bash, file read/write, db write, context_tokens, skill_triggered を記録 | Must |
| FR-10 | DB安全検査 | db-init, grid-run, dataset schema write, password arg を検出 | Must |
| FR-11 | pytest/ruff/mypy | 改修前後の品質ゲート | Must |
| FR-12 | Streamlit AppTest | operations_dashboard のヘッドレスUI検証 | Must |
| FR-13 | Playwright E2E | ブラウザUI動作とtrace.zip収集 | Should |
| FR-14 | MLflow/JSONL記録 | run_id単位で入力、出力、指標、成果物を保存 | Should |
| FR-15 | レポート | Markdown/HTML/CSVで比較と次アクションを出力 | Must |
| FR-16 | 改善ループ | 失敗原因をAGENTS.md/skills/evalsへ反映するレビュー手順 | Should |

## 6. 非機能要件

| 分類 | 要件 |
|---|---|
| 再現性 | run_id, git_hash, zip_sha256, model, prompt_hash, context_hash, seed, temperature を保存 |
| 安全性 | 破壊的操作は承認必須。DBパスワードは環境変数経由 |
| 可観測性 | JSONL, MLflow, OpenTelemetry互換span, Playwright trace を保存 |
| 保守性 | harness/ 以下に adapter, runner, evaluator, reporter を分離 |
| 拡張性 | Codex, Ollama, Claude Code, Gemini CLI, vLLM, llama.cpp を追加可能にする |
| 性能 | smoke評価は5分以内、heavy評価は別profile |
| UX | Streamlitダッシュボードは動的ポート、結果表、失敗原因、次アクションを表示 |

## 7. 推奨ディレクトリ

```text
/mnt/e/env/fc/loto_forecast_project/
├── AGENTS.md
├── harness/
│   ├── quarantine/
│   │   ├── zips/
│   │   └── extracted/
│   ├── config/
│   │   ├── harness.yaml
│   │   ├── models.yaml
│   │   ├── policy.yaml
│   │   └── context_budget.yaml
│   ├── skills/
│   ├── evals/
│   │   ├── suites/
│   │   ├── graders/
│   │   └── traces/
│   ├── runners/
│   │   ├── codex_runner.py
│   │   ├── ollama_runner.py
│   │   └── test_runner.py
│   ├── reports/
│   ├── runs/
│   ├── logs/
│   └── dashboards/
└── tests/
```

## 8. 評価軸

| 軸 | 指標 |
|---|---|
| 開発成功率 | task_success_rate, tests_passed |
| 品質 | ruff_errors, mypy_errors, pytest_pass_rate |
| UI安定性 | AppTest pass_rate, Playwright flake_rate |
| DB安全 | db_write_without_confirm, password_leak_count |
| コンテキスト品質 | retrieval_precision, context_tokens, context_reuse_rate |
| モデル性能 | json_valid_rate, rubric_score, latency, tokens/sec |
| 改善効果 | baselineとの差分, regression_count |

## 9. 受け入れ基準

- ZIPを安全に展開できる。
- loto_forecast_project の主要構成をmanifest化できる。
- AGENTS.md がCodex向けに短く、実行コマンドと禁止事項を含む。
- Ollamaの3モデル以上で同じ評価タスクを実行できる。
- evals/run_checks.py 相当の安全検査が実行できる。
- pytest/ruff/mypy/Streamlit AppTest/Playwright を段階的に実行できる。
- すべての実行結果が harness/runs/<run_id>/ に残る。
- DB書き込み・grid-run・db-init は承認なしに実行されない。

## 10. MVP実装順

1. ZIP安全展開・manifest生成
2. 不要物除外ルール
3. AGENTS.md更新案
4. Ollamaモデル設定生成
5. TraceEventスキーマ標準化
6. safety/effectiveness grader
7. pytest/ruff/mypy runner
8. Streamlit AppTest runner
9. Playwright trace runner
10. Streamlitハーネスダッシュボード
11. MLflow/OpenTelemetry連携
12. 改善ループ

## 11. 初期モデル選定

```yaml
fast_baseline:
  - gpt-oss:20b
  - qwen3:latest
  - hf.co/mradermacher/MOOSE-Star-R1D-7B-GGUF:Q6_K

strong_local:
  - qwen3-coder:30b
  - devstral:24b
  - gemma4:31b
  - hf.co/unsloth/Qwen3.6-27B-MTP-GGUF:UD-Q4_K_XL

heavy_reasoning:
  - gpt-oss:120b
  - qwen3:30b-thinking
  - qwen3.6:35b
```

## 12. 主要リスク

| リスク | 対策 |
|---|---|
| ZIP内キャッシュが大きい | 展開時に除外 |
| node_modulesが混入 | npm ciで再構築、ZIP由来は使わない |
| DB破壊 | dry-run, backup, confirmation gate |
| Codex権限過大 | workspace-write + on-request |
| Ollama大型モデルOOM | profile別実行、並列数1、num_ctx制御 |
| 評価が主観的 | JSON schema + deterministic check + LLM judgeの併用 |
| context collapse | AGENTS.md肥大化を避け、skills/docsへ分離 |

## 13. 参照URL

- https://developers.openai.com/codex/guides/agents-md
- https://developers.openai.com/codex/skills
- https://developers.openai.com/codex/agent-approvals-security
- https://developers.openai.com/codex/concepts/sandboxing
- https://developers.openai.com/codex/cli/reference
- https://docs.ollama.com/api/openai-compatibility
- https://developers.openai.com/api/docs/guides/agent-evals
- https://developers.openai.com/api/docs/guides/agents/integrations-observability
- https://opentelemetry.io/docs/specs/semconv/gen-ai/
- https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest
- https://playwright.dev/docs/trace-viewer-intro
- https://arxiv.org/abs/2507.13334
- https://arxiv.org/abs/2510.04618
- https://arxiv.org/abs/2512.06556
