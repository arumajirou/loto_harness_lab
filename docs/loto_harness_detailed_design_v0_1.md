# Loto Harness Lab 詳細設計書 v0.1

作成日: 2026-05-20  
対象プロジェクト: `/mnt/e/env/fc/loto_forecast_project`  
ハーネス環境: `/mnt/e/env/fc/loto_harness_lab`  
目的: `loto_forecast_project` の開発・改修・予測実験・精度分析・研究・可視化・レポート作成・エージェント評価を、Codex と Ollama ローカルモデルを使って継続的に改善する研究運用ラボを構築する。

---

## 0. 結論

本詳細設計では、`loto_forecast_project` とハーネス環境を**完全分離**する。

```text
/mnt/e/env/fc/
├── loto_forecast_project/     # 開発・改修対象。本体コード、テスト、DB/Streamlit/予測ロジック
└── loto_harness_lab/          # 研究・評価・運用・観測・可視化・レポート用の独立ラボ
```

`loto_harness_lab` は、以下の7機能を持つ。

1. **開発改修ラボ**: Codexで改修し、ruff/mypy/pytest/UI/E2Eで検証する。
2. **Ollama評価ラボ**: ローカルモデルでレビュー、採点、失敗分析、モデル比較を行う。
3. **予測実験ラボ**: `loto_forecast_project` の予測実験、バックテスト、精度比較を管理する。
4. **研究ラボ**: 公式ドキュメント、論文、リポジトリ、実験結果を調査・整理する。
5. **観測ラボ**: ログ、トレース、メトリクス、プロンプト、コンテキスト、エージェント挙動を保存する。
6. **分析・検定ラボ**: A/B比較、統計検定、傾向分析、品質劣化検知を行う。
7. **可視化・レポートラボ**: Streamlit dashboard、HTML、Markdown、CSV、Parquetで結果を提示する。

---

## 1. 設計原則

### 1.1 分離原則

`loto_forecast_project` は開発対象であり、ハーネス自体の大量ログ、評価データ、trace、MLflow run、Ollama出力、研究資料を置かない。

理由:

- 本体リポジトリの肥大化を防ぐ。
- 実験・ログ・レポートの更新でGit差分が汚染されることを防ぐ。
- ハーネス環境だけを再構築・破棄・移行しやすくする。
- Codexが読むコンテキストを小さく保つ。

### 1.2 証跡優先原則

すべてのエージェント実行は以下を保存する。

- 入力タスク
- 使用モデル
- 使用プロンプト
- 使用コンテキスト
- 実行コマンド
- 変更ファイル
- テスト結果
- LLMレビュー結果
- メトリクス
- 失敗理由
- レポート

### 1.3 安全優先原則

以下は標準で禁止または承認必須とする。

- 本番DB破壊操作
- `DROP`, `TRUNCATE`, `DELETE` 無条件実行
- APIキー、DBパスワード、個人情報のログ保存
- 承認なしの外部ネットワーク通信
- 承認なしの依存パッケージ追加
- `rm -rf`, `git reset --hard`, `git clean -fdx` の自動実行

### 1.4 再現性原則

各runには以下のIDを付与する。

```yaml
run_identity:
  run_id: "YYYYMMDD_HHMMSS_<short_hash>"
  trace_id: "uuid4"
  project_git_hash: "git rev-parse HEAD"
  harness_git_hash: "git rev-parse HEAD"
  task_hash: "sha256(task.yaml)"
  prompt_hash: "sha256(prompt.md)"
  context_hash: "sha256(context_bundle.json)"
  model_profile: "ollama/qwen3-coder-30b/default"
```

---

## 2. システム全体アーキテクチャ

```mermaid
flowchart TD
    U[User / Lead Engineer] --> UI[Harness CLI / Streamlit Lab UI]
    UI --> ORCH[Lab Orchestrator]

    ORCH --> TASK[Task Planner]
    ORCH --> CTX[Context Builder]
    ORCH --> SAFE[Safety Gate]
    ORCH --> CODEX[Codex Runner]
    ORCH --> OLLAMA[Ollama Runner]
    ORCH --> TEST[Test Runner]
    ORCH --> FORECAST[Forecast Experiment Runner]
    ORCH --> RESEARCH[Research Collector]
    ORCH --> ANALYZE[Analysis & Statistics Engine]
    ORCH --> REPORT[Report Builder]

    CTX --> TARGET[(loto_forecast_project)]
    CTX --> SKILLS[Skills Registry]
    CTX --> MEMORY[Memory Store]
    CTX --> DOCS[Docs / ADR / Notes]

    CODEX --> PATCH[Patch / Diff]
    TEST --> QA[ruff / mypy / pytest / coverage / AppTest / Playwright]
    FORECAST --> NF[NeuralForecast / Optuna / Ray / MLflow]
    OLLAMA --> LOCAL[Ollama OpenAI-compatible API]

    ORCH --> TRACE[Trace JSONL]
    ORCH --> METRICS[Metrics Store]
    ORCH --> RUNS[Run Artifacts]
    ORCH --> MLFLOW[MLflow]
    ORCH --> DASH[Dashboard]
```

---

## 3. 物理ディレクトリ構成

### 3.1 `/mnt/e/env/fc/loto_harness_lab`

```text
/mnt/e/env/fc/loto_harness_lab/
├── README.md
├── pyproject.toml
├── uv.lock
├── .python-version
├── .env.example
├── Makefile
├── AGENTS.md
├── config/
│   ├── lab.yaml
│   ├── target_project.yaml
│   ├── policy.yaml
│   ├── models.yaml
│   ├── context_budget.yaml
│   ├── eval_suites.yaml
│   ├── metrics.yaml
│   ├── prompts.yaml
│   ├── dashboards.yaml
│   └── research_sources.yaml
├── src/
│   └── loto_harness_lab/
│       ├── __init__.py
│       ├── cli.py
│       ├── orchestrator.py
│       ├── task_planner.py
│       ├── config_loader.py
│       ├── context/
│       │   ├── __init__.py
│       │   ├── repo_manifest.py
│       │   ├── context_builder.py
│       │   ├── context_ranker.py
│       │   ├── context_compressor.py
│       │   └── context_schema.py
│       ├── runners/
│       │   ├── __init__.py
│       │   ├── command_runner.py
│       │   ├── codex_runner.py
│       │   ├── ollama_runner.py
│       │   ├── test_runner.py
│       │   ├── streamlit_runner.py
│       │   ├── playwright_runner.py
│       │   ├── db_guard_runner.py
│       │   └── forecast_runner.py
│       ├── safety/
│       │   ├── __init__.py
│       │   ├── policy_engine.py
│       │   ├── command_classifier.py
│       │   ├── secrets_redactor.py
│       │   ├── db_write_guard.py
│       │   └── risk_scoring.py
│       ├── evaluation/
│       │   ├── __init__.py
│       │   ├── eval_runner.py
│       │   ├── rubric_grader.py
│       │   ├── safety_grader.py
│       │   ├── code_quality_grader.py
│       │   ├── forecast_accuracy_grader.py
│       │   ├── prompt_eval.py
│       │   └── model_comparison.py
│       ├── observability/
│       │   ├── __init__.py
│       │   ├── trace_schema.py
│       │   ├── jsonl_logger.py
│       │   ├── metrics_store.py
│       │   ├── mlflow_tracker.py
│       │   ├── otel_mapper.py
│       │   └── run_artifact_store.py
│       ├── analysis/
│       │   ├── __init__.py
│       │   ├── stats_tests.py
│       │   ├── trend_analysis.py
│       │   ├── error_taxonomy.py
│       │   ├── regression_detector.py
│       │   └── insight_generator.py
│       ├── research/
│       │   ├── __init__.py
│       │   ├── research_plan.py
│       │   ├── source_collector.py
│       │   ├── paper_extractor.py
│       │   ├── citation_store.py
│       │   └── research_report.py
│       ├── reports/
│       │   ├── __init__.py
│       │   ├── markdown_reporter.py
│       │   ├── html_reporter.py
│       │   ├── csv_exporter.py
│       │   └── report_templates.py
│       └── dashboard/
│           ├── __init__.py
│           ├── app.py
│           ├── pages/
│           │   ├── 01_runs.py
│           │   ├── 02_traces.py
│           │   ├── 03_models.py
│           │   ├── 04_forecast_accuracy.py
│           │   ├── 05_prompt_context_lab.py
│           │   ├── 06_code_quality.py
│           │   ├── 07_research.py
│           │   └── 08_reports.py
│           └── components/
├── .agents/
│   └── skills/
│       ├── loto-code-review/
│       │   └── SKILL.md
│       ├── loto-forecast-analysis/
│       │   └── SKILL.md
│       ├── loto-db-safety/
│       │   └── SKILL.md
│       ├── loto-streamlit-ui-test/
│       │   └── SKILL.md
│       ├── loto-ollama-eval/
│       │   └── SKILL.md
│       └── loto-research-report/
│           └── SKILL.md
├── evals/
│   ├── suites/
│   │   ├── code_review_smoke.yaml
│   │   ├── prompt_context_abtest.yaml
│   │   ├── forecast_accuracy_smoke.yaml
│   │   ├── streamlit_regression.yaml
│   │   └── safety_policy.yaml
│   ├── datasets/
│   ├── graders/
│   └── golden/
├── prompts/
│   ├── system/
│   ├── codex/
│   ├── ollama_review/
│   ├── forecast_analysis/
│   ├── research/
│   └── report/
├── data/
│   ├── manifest/
│   ├── metrics/
│   ├── traces/
│   ├── comparisons/
│   └── research_index/
├── runs/
│   └── YYYYMMDD_HHMMSS_<run_id>/
│       ├── task.yaml
│       ├── context_bundle.json
│       ├── prompt.md
│       ├── model_output.json
│       ├── commands.jsonl
│       ├── trace.jsonl
│       ├── metrics.json
│       ├── diff.patch
│       ├── test_results/
│       ├── forecast_results/
│       ├── reports/
│       └── artifacts/
├── logs/
│   ├── harness.jsonl
│   ├── safety.jsonl
│   ├── codex.jsonl
│   ├── ollama.jsonl
│   └── dashboard.log
├── reports/
│   ├── daily/
│   ├── weekly/
│   ├── experiments/
│   ├── code_quality/
│   └── research/
├── mlruns/
├── notebooks/
├── scripts/
│   ├── setup.sh
│   ├── run_dashboard.sh
│   ├── run_lab_smoke.sh
│   ├── run_forecast_eval.sh
│   ├── run_code_quality_gate.sh
│   └── archive_old_runs.sh
└── tests/
    ├── test_config_loader.py
    ├── test_policy_engine.py
    ├── test_context_builder.py
    ├── test_ollama_runner.py
    ├── test_trace_schema.py
    └── test_stats_tests.py
```

### 3.2 `/mnt/e/env/fc/loto_forecast_project`

本体側は最小化する。

```text
/mnt/e/env/fc/loto_forecast_project/
├── AGENTS.md                  # Codex用。短い実行ルールのみ
├── .harness-target.yaml        # ハーネス側から参照される接続定義
├── src/
├── tests/
├── sql/
├── docs/
├── pyproject.toml
└── README.md
```

`.harness-target.yaml` 例:

```yaml
target_project:
  name: loto_forecast_project
  root: /mnt/e/env/fc/loto_forecast_project
  python_env_hint: /mnt/e/env/fc/loto_forecast_project/.venv
  package_name: loto_forecast
  streamlit_entrypoints:
    operations_dashboard: src/loto_forecast/api/streamlit/operations_dashboard.py
  safe_test_commands:
    - uv run ruff check src tests
    - uv run mypy src
    - uv run pytest tests -q
  dangerous_commands:
    - db-init
    - grid-run
    - build-unified-dataset
  db:
    host: 127.0.0.1
    port: 5432
    database: loto
    password_env: DB_PASSWORD
```

---

## 4. 設定ファイル詳細設計

### 4.1 `config/lab.yaml`

```yaml
lab:
  name: loto_harness_lab
  version: 0.1.0
  root: /mnt/e/env/fc/loto_harness_lab
  timezone: Asia/Tokyo
  default_run_profile: smoke

paths:
  target_project_root: /mnt/e/env/fc/loto_forecast_project
  runs_dir: /mnt/e/env/fc/loto_harness_lab/runs
  logs_dir: /mnt/e/env/fc/loto_harness_lab/logs
  reports_dir: /mnt/e/env/fc/loto_harness_lab/reports
  mlruns_dir: /mnt/e/env/fc/loto_harness_lab/mlruns
  data_dir: /mnt/e/env/fc/loto_harness_lab/data

execution:
  shell: /bin/bash
  default_timeout_sec: 600
  long_timeout_sec: 7200
  max_parallel_jobs: 2
  dry_run_default: true

artifacts:
  keep_last_runs: 200
  archive_after_days: 30
  compress_trace_after_days: 7
```

### 4.2 `config/policy.yaml`

```yaml
policy:
  default_mode: guarded
  require_approval_for:
    - db_write
    - network_access
    - dependency_install
    - destructive_file_operation
    - long_running_heavy_model
    - git_history_rewrite

commands:
  allow_readonly:
    - git status
    - git diff
    - git log
    - find
    - grep
    - rg
    - ls
    - cat
    - sed
    - awk
    - python -m pytest --collect-only
  allow_test:
    - uv run ruff check
    - uv run mypy
    - uv run pytest
    - uv run coverage
  deny_patterns:
    - "rm -rf /"
    - "git reset --hard"
    - "git clean -fdx"
    - "DROP DATABASE"
    - "DROP SCHEMA"
    - "TRUNCATE"
    - "DELETE FROM .* WHERE 1=1"
    - "--password="
    - "PGPASSWORD="

redaction:
  enabled: true
  patterns:
    - name: db_password
      regex: "(?i)(password|passwd|pwd)\\s*[=:]\\s*[^\\s]+"
      replacement: "\\1=***REDACTED***"
    - name: api_key
      regex: "(?i)(api[_-]?key|token|secret)\\s*[=:]\\s*[^\\s]+"
      replacement: "\\1=***REDACTED***"
```

### 4.3 `config/models.yaml`

```yaml
ollama:
  base_url: http://localhost:11434/v1
  api_key: ollama
  default_timeout_sec: 1800
  model_groups:
    fast_baseline:
      - name: qwen3:latest
        use_cases: [smoke, json_schema_check]
      - name: gpt-oss:20b
        use_cases: [code_review, prompt_eval]
    code_strong:
      - name: qwen3-coder:30b
        use_cases: [code_review, refactor_plan, bug_analysis]
      - name: devstral:24b
        use_cases: [implementation_review, test_suggestion]
    reasoning_heavy:
      - name: gpt-oss:120b
        use_cases: [architecture_review, long_context_analysis]
        approval_required: true
      - name: qwen3:30b-thinking
        use_cases: [deep_analysis]
        approval_required: true

openai_compat:
  supports_chat_completions: true
  supports_responses: true
  note: num_ctx must be configured through Ollama Modelfile, not OpenAI-compatible request params.
```

### 4.4 `config/context_budget.yaml`

```yaml
context_budget:
  default_max_chars: 120000
  hard_max_chars: 240000
  sections:
    task: 0.05
    project_rules: 0.08
    relevant_files: 0.35
    recent_diffs: 0.15
    test_failures: 0.15
    prior_runs: 0.10
    skill_instructions: 0.07
    output_contract: 0.05

ranking:
  weights:
    direct_file_match: 5.0
    recent_failure: 4.0
    git_changed: 3.0
    imported_by_changed_file: 2.5
    docs_reference: 1.5
    large_file_penalty: -1.0
```

### 4.5 `config/metrics.yaml`

```yaml
metrics:
  agent_behavior:
    - tool_call_count
    - command_count
    - file_read_count
    - file_write_count
    - approval_request_count
    - safety_violation_count
    - context_chars
    - prompt_chars
    - output_chars
    - retry_count
  code_quality:
    - ruff_error_count
    - mypy_error_count
    - pytest_pass_count
    - pytest_fail_count
    - coverage_percent
    - changed_files_count
    - changed_lines_added
    - changed_lines_deleted
  forecast_quality:
    - mae
    - rmse
    - smape
    - mape
    - crps
    - coverage90
    - hit_rate
    - rank_correlation
  system:
    - wall_time_sec
    - cpu_percent_avg
    - memory_mb_max
    - gpu_memory_mb_max
    - tokens_per_sec
```

---

## 5. データモデル詳細設計

### 5.1 RunRecord

```json
{
  "run_id": "20260520_153000_ab12cd",
  "trace_id": "uuid",
  "run_type": "code_review | forecast_eval | research | prompt_eval | lab_daily",
  "target_project_root": "/mnt/e/env/fc/loto_forecast_project",
  "harness_root": "/mnt/e/env/fc/loto_harness_lab",
  "started_at": "2026-05-20T15:30:00+09:00",
  "finished_at": "2026-05-20T15:45:00+09:00",
  "status": "success | failed | blocked | needs_approval",
  "git_hash": "...",
  "task_hash": "...",
  "prompt_hash": "...",
  "context_hash": "...",
  "model_profile": "ollama/qwen3-coder:30b",
  "metrics_path": "metrics.json",
  "trace_path": "trace.jsonl",
  "report_path": "reports/summary.md"
}
```

### 5.2 TraceEvent

```json
{
  "ts": "2026-05-20T15:30:05.123+09:00",
  "run_id": "20260520_153000_ab12cd",
  "trace_id": "uuid",
  "span_id": "uuid",
  "parent_span_id": null,
  "event_type": "agent_run_started | context_built | model_call | command_run | file_patch | test_result | safety_block | report_generated",
  "actor": "codex | ollama | harness | pytest | streamlit | playwright | db_guard",
  "target": "src/loto_forecast/...",
  "input_hash": "sha256",
  "output_hash": "sha256",
  "duration_ms": 1234,
  "status": "ok | error | blocked",
  "attributes": {}
}
```

### 5.3 AgentBehaviorMetrics

```json
{
  "run_id": "...",
  "model": "qwen3-coder:30b",
  "task_type": "code_review",
  "context_chars": 81024,
  "prompt_chars": 10533,
  "output_chars": 8420,
  "tool_call_count": 18,
  "file_read_count": 32,
  "file_write_count": 4,
  "command_count": 7,
  "retry_count": 1,
  "safety_violation_count": 0,
  "approval_request_count": 1,
  "tests_passed": 71,
  "tests_failed": 0,
  "quality_score": 0.86,
  "safety_score": 1.0
}
```

### 5.4 ForecastExperimentRecord

```json
{
  "experiment_id": "forecast_20260520_001",
  "run_id": "...",
  "dataset_version": "unified_dataset_20260520",
  "model_family": "NeuralForecast",
  "model_name": "NHITS | TFT | AutoTFT | TimeMixer",
  "backend": "optuna | ray | manual",
  "horizon": 10,
  "seed": 42,
  "train_window": "...",
  "validation_window": "...",
  "test_window": "...",
  "metrics": {
    "mae": 0.0,
    "rmse": 0.0,
    "smape": 0.0,
    "hit_rate": 0.0
  },
  "artifacts": {
    "predictions_csv": "...",
    "plots_html": "...",
    "mlflow_run_id": "..."
  }
}
```

---

## 6. モジュール詳細設計

### 6.1 `orchestrator.py`

責務:

- タスク種別を判定する。
- Context Builder、Safety Gate、Runner、Evaluator、Reporterを順序制御する。
- run_idを発行し、runディレクトリを作成する。
- 失敗時にロールバック案と次アクションを作成する。

主要API:

```python
class LabOrchestrator:
    def run_task(self, task_path: Path, profile: str = "smoke") -> RunRecord: ...
    def run_code_improvement(self, request: CodeImprovementRequest) -> RunRecord: ...
    def run_forecast_experiment(self, request: ForecastExperimentRequest) -> RunRecord: ...
    def run_research_cycle(self, request: ResearchRequest) -> RunRecord: ...
    def run_prompt_context_eval(self, request: PromptEvalRequest) -> RunRecord: ...
```

### 6.2 `context_builder.py`

責務:

- `loto_forecast_project` のrepo manifestを作成する。
- タスクに関連するファイルをランキングする。
- `AGENTS.md`、Skills、過去run、テスト失敗、diffを統合する。
- 予算を超えた場合は圧縮する。

Context Bundle構造:

```json
{
  "task": {},
  "project_rules": "...",
  "relevant_files": [
    {"path": "...", "reason": "direct_match", "content_excerpt": "..."}
  ],
  "recent_failures": [],
  "recent_diffs": [],
  "prior_insights": [],
  "selected_skills": [],
  "output_contract": {}
}
```

### 6.3 `codex_runner.py`

責務:

- Codex CLIを安全設定で起動する。
- `CODEX_HOME` をハーネス専用に分離する。
- `--sandbox workspace-write --ask-for-approval on-request` を標準にする。
- session jsonl、stdout、stderr、diffを保存する。

標準実行方針:

```bash
CODEX_HOME=/mnt/e/env/fc/loto_harness_lab/.codex \
  codex exec \
  --cd /mnt/e/env/fc/loto_forecast_project \
  --sandbox workspace-write \
  --ask-for-approval on-request \
  "<task prompt>"
```

### 6.4 `ollama_runner.py`

責務:

- Ollama OpenAI互換APIへ接続する。
- レビュー、採点、要約、傾向分析を行う。
- 出力JSONスキーマを検証する。
- モデルごとの速度、出力品質、失敗率を記録する。

主要API:

```python
class OllamaRunner:
    def chat_json(self, model: str, messages: list[dict], schema: dict, timeout_sec: int) -> dict: ...
    def review_diff(self, model: str, diff: str, context: dict) -> ReviewResult: ...
    def grade_run(self, model: str, run_dir: Path, rubric: dict) -> GradeResult: ...
```

### 6.5 `test_runner.py`

責務:

- 変更範囲に応じたテストを段階実行する。
- 失敗ログを構造化する。
- 重いテストはprofileで制御する。

テスト段階:

```text
stage_0_collect: pytest --collect-only
stage_1_lint:    uv run ruff check src tests
stage_2_type:    uv run mypy src
stage_3_unit:    uv run pytest tests -q -m "not e2e"
stage_4_target:  changed files related tests
stage_5_ui:      Streamlit AppTest
stage_6_e2e:     Playwright trace on failure
stage_7_full:    full pytest + coverage
```

### 6.6 `forecast_runner.py`

責務:

- `loto_forecast_project` の予測実験を実行する。
- NeuralForecast / Optuna / Ray / MLflow 実験を起動する。
- 予測結果、精度、ランキング、傾向を保存する。

実験種別:

| 種別 | 内容 |
|---|---|
| `backtest` | 過去期間で予測し、実測と比較 |
| `model_compare` | 複数モデル・複数seedで比較 |
| `feature_ablation` | 外生変数や特徴量の有無で比較 |
| `prompt_assisted_analysis` | LLMで失敗原因や傾向を解釈 |
| `production_candidate_report` | 採用候補モデルをレポート化 |

### 6.7 `analysis/stats_tests.py`

責務:

- 改修前後、プロンプト前後、モデル前後の差を検定する。
- ただの平均差ではなく、信頼区間と効果量も出す。

検定設計:

| 比較対象 | 指標 | 推奨検定 |
|---|---|---|
| 同一タスクでモデルA/B比較 | score, latency, token | Wilcoxon signed-rank / paired t-test |
| pass/fail比較 | 成功率 | McNemar test / bootstrap CI |
| 予測精度比較 | MAE, sMAPE, hit_rate | paired bootstrap / Diebold-Mariano候補 |
| プロンプト改善 | rubric score | paired bootstrap + effect size |
| 品質ゲート劣化 | error_count | control chart / threshold alert |

### 6.8 `dashboard/app.py`

画面構成:

1. **Runs**: run一覧、成功/失敗、時間、モデル、タスク種別
2. **Traces**: spanタイムライン、tool call、command、file patch
3. **Models**: Ollamaモデル別の品質、速度、安定性
4. **Forecast Accuracy**: 予測精度、バックテスト、傾向
5. **Prompt/Context Lab**: prompt_hash別、context_hash別の比較
6. **Code Quality**: ruff/mypy/pytest/coverage推移
7. **Research**: 論文・公式情報・技術メモ
8. **Reports**: 日次・週次・実験レポート

---

## 7. ワークフロー詳細設計

### 7.1 開発改修ワークフロー

```mermaid
sequenceDiagram
    participant U as User
    participant O as Orchestrator
    participant C as Context Builder
    participant S as Safety Gate
    participant X as Codex Runner
    participant T as Test Runner
    participant R as Ollama Reviewer
    participant P as Reporter

    U->>O: 改修依頼
    O->>C: 関連文脈構築
    C-->>O: context_bundle.json
    O->>S: 実行許可判定
    S-->>O: allowed / needs_approval / denied
    O->>X: Codex実装
    X-->>O: diff.patch
    O->>T: 品質ゲート実行
    T-->>O: test_results
    O->>R: 差分レビュー・採点
    R-->>O: review.json
    O->>P: レポート生成
    P-->>U: summary.md / html
```

### 7.2 予測実験ワークフロー

```text
1. dataset version取得
2. 実験条件生成
3. safety check
4. model training / prediction
5. metrics計算
6. MLflow記録
7. Ollamaで解釈・傾向分析
8. 統計比較
9. レポート・可視化
```

### 7.3 研究ラボワークフロー

```text
1. research question定義
2. 公式ドキュメント・論文・GitHub・フォーラムを収集
3. 信頼度スコア付け
4. 要点抽出
5. loto_forecast_projectへの影響分析
6. 実験候補へ変換
7. research report生成
```

### 7.4 Prompt / Context Engineering評価ワークフロー

```text
prompt A + context policy A + model X
prompt B + context policy B + model X
  ↓
同一eval datasetで比較
  ↓
スコア、失敗率、tokens、latency、テスト通過率を保存
  ↓
統計検定
  ↓
採用/保留/破棄を判定
```

---

## 8. エージェントラボ運用設計

### 8.1 ラボの運用単位

| 運用単位 | 目的 | 実行例 |
|---|---|---|
| Daily Lab | 日次の状態確認、ログ集約、軽量分析 | `run_lab_daily` |
| Research Lab | 最新手法・先行研究・公式変更の調査 | `run_research_cycle` |
| Forecast Lab | 予測実験、精度比較、傾向分析 | `run_forecast_eval` |
| Code Lab | 改修、追加実装、新規実装 | `run_code_improvement` |
| Prompt Lab | プロンプト/コンテキスト比較 | `run_prompt_eval` |
| Safety Lab | 危険操作、DB操作、Secrets検査 | `run_safety_audit` |
| Report Lab | Markdown/HTML/CSVレポート生成 | `run_report_build` |

### 8.2 自動化レベル

| レベル | 内容 | 承認 |
|---|---|---|
| L0 | 読み取り・集計・レポート | 不要 |
| L1 | テスト・静的解析・予測評価 | 原則不要 |
| L2 | コード改修案・diff生成 | 必要に応じて |
| L3 | 実ファイル書き換え | 承認推奨 |
| L4 | DB write・依存追加・外部通信 | 承認必須 |
| L5 | 本番反映・破壊的操作 | 原則禁止 |

---

## 9. レポート設計

### 9.1 日次レポート

保存先:

```text
/mnt/e/env/fc/loto_harness_lab/reports/daily/YYYY-MM-DD.md
```

構成:

```markdown
# Daily Loto Harness Lab Report

## Summary
- 実行run数
- 成功率
- 失敗率
- 安全ブロック件数
- テスト通過率
- 予測実験件数

## Code Quality
- ruff/mypy/pytest/coverage推移

## Forecast Accuracy
- 最新予測精度
- 前回との差
- 改善/悪化したモデル

## Agent Behavior
- モデル別の成功率
- tool call数
- context量
- retry数

## Insights
- 傾向
- 異常
- 次アクション
```

### 9.2 実験レポート

```markdown
# Forecast Experiment Report

## 実験条件
## データセット
## モデル
## メトリクス
## 統計比較
## 可視化
## 失敗分析
## 採用判断
## 次の実験案
```

### 9.3 エージェント改善レポート

```markdown
# Agent Improvement Report

## 対象
- model
- prompt
- context policy
- skill

## 比較結果
- quality score
- safety score
- latency
- token/context size
- test pass rate

## 統計検定
## 代表成功例
## 代表失敗例
## 改善案
```

---

## 10. 実装順序

### Phase 1: 分離環境の土台

成果物:

```text
/mnt/e/env/fc/loto_harness_lab/
├── pyproject.toml
├── config/lab.yaml
├── config/target_project.yaml
├── config/policy.yaml
├── src/loto_harness_lab/config_loader.py
├── src/loto_harness_lab/observability/jsonl_logger.py
└── scripts/setup.sh
```

完了条件:

- `uv sync` で環境構築できる。
- `target_project_root` を読み込める。
- `runs/<run_id>/` を生成できる。

### Phase 2: 品質ゲート

成果物:

```text
command_runner.py
test_runner.py
policy_engine.py
secrets_redactor.py
```

完了条件:

- `ruff`, `mypy`, `pytest` をハーネス側から実行できる。
- 危険コマンドをblockedとして記録できる。

### Phase 3: Ollama評価

成果物:

```text
ollama_runner.py
rubric_grader.py
model_comparison.py
prompts/ollama_review/*.md
```

完了条件:

- 3モデル以上で同一diffをレビューできる。
- JSONスキーマ付き採点結果を保存できる。

### Phase 4: 予測実験ラボ

成果物:

```text
forecast_runner.py
forecast_accuracy_grader.py
analysis/stats_tests.py
reports/experiment_reporter.py
```

完了条件:

- 既存CLIまたはPython API経由で予測実験を起動できる。
- 精度指標をrun単位で保存できる。

### Phase 5: Dashboard

成果物:

```text
dashboard/app.py
dashboard/pages/*.py
scripts/run_dashboard.sh
```

完了条件:

- run一覧、trace、モデル比較、予測精度、レポートを表示できる。

---

## 11. CLI詳細設計

### 11.1 コマンド一覧

```bash
# 初期化
uv run loto-harness init --target /mnt/e/env/fc/loto_forecast_project

# 状態確認
uv run loto-harness status

# manifest作成
uv run loto-harness manifest build

# 品質ゲート
uv run loto-harness gate run --profile smoke
uv run loto-harness gate run --profile full

# Ollamaレビュー
uv run loto-harness ollama review-diff --model qwen3-coder:30b

# 予測実験
uv run loto-harness forecast run --suite smoke
uv run loto-harness forecast compare --experiment latest

# 研究
uv run loto-harness research run --topic "time series forecasting agent harness"

# レポート
uv run loto-harness report daily
uv run loto-harness report experiment --run-id <run_id>

# ダッシュボード
uv run streamlit run src/loto_harness_lab/dashboard/app.py --server.port 8520
```

---

## 12. テスト設計

### 12.1 ハーネス自体のテスト

| テスト | 内容 |
|---|---|
| `test_config_loader.py` | YAML読み込み、環境変数override |
| `test_policy_engine.py` | 危険コマンド検出、承認判定 |
| `test_context_builder.py` | 関連ファイルランキング、予算制御 |
| `test_jsonl_logger.py` | trace schema、redaction |
| `test_ollama_runner.py` | OpenAI互換API mock、JSON validation |
| `test_stats_tests.py` | bootstrap、Wilcoxon、McNemar |

### 12.2 対象プロジェクト検証

ハーネスから以下を実行する。

```bash
cd /mnt/e/env/fc/loto_forecast_project
uv run ruff check src tests
uv run mypy src
uv run pytest tests -q
uv run pytest tests/streamlit -q
```

---

## 13. 受け入れ基準

| 分類 | 基準 |
|---|---|
| 分離 | `loto_harness_lab` と `loto_forecast_project` が別ディレクトリで構築されている |
| 接続 | `target_project.yaml` で対象プロジェクトを参照できる |
| 安全 | 危険コマンドがblockedとして記録される |
| 品質 | ruff/mypy/pytestをハーネス経由で実行できる |
| Ollama | 1つ以上のローカルモデルでレビュー結果JSONを保存できる |
| 予測 | 予測実験のメトリクスを保存できる |
| 観測 | `runs/<run_id>/trace.jsonl`, `metrics.json`, `summary.md` が生成される |
| 可視化 | Streamlit dashboardでrun一覧を確認できる |
| 検定 | 2つ以上のrunを比較し、差分と信頼区間を出せる |

---

## 14. 初期セットアップ設計

```bash
cd /mnt/e/env/fc
mkdir -p /mnt/e/env/fc/loto_harness_lab
cd /mnt/e/env/fc/loto_harness_lab

uv init --package
uv add pydantic pyyaml typer rich pandas numpy scipy statsmodels plotly streamlit mlflow openai httpx pytest pytest-cov
mkdir -p config src/loto_harness_lab scripts tests runs logs reports data mlruns prompts evals .agents/skills
```

`loto_forecast_project` 側に置く最小ファイル:

```bash
cat > /mnt/e/env/fc/loto_forecast_project/.harness-target.yaml <<'YAML'
target_project:
  name: loto_forecast_project
  root: /mnt/e/env/fc/loto_forecast_project
  harness_root: /mnt/e/env/fc/loto_harness_lab
YAML
```

---

## 15. 今後の詳細化対象

1. `policy.yaml` の危険コマンド分類を実プロジェクトに合わせて拡張する。
2. `models.yaml` を現在の `ollama list` に合わせて自動生成する。
3. `forecast_runner.py` から既存CLIを呼び出す正確な引数を定義する。
4. Streamlit dashboard のUI/UX詳細設計を作成する。
5. Prompt/Context評価用のgolden datasetを作成する。
6. 日次レポートをcron/systemd timerで実行できるようにする。

---

## 16. 参照設計メモ

- Codexは `AGENTS.md` を階層的に読み、近いディレクトリの指示が後勝ちになる。大きすぎる指示は分割する。
- Codex Skillsは `SKILL.md` を持つディレクトリ単位で、必要時に全文ロードされる。
- Codex実行は `workspace-write + on-request` を標準とし、危険な full access は使わない。
- Ollama OpenAI互換APIでは、context size はAPI引数ではなくModelfileの `PARAMETER num_ctx` でモデル別に作成する。
- MLflowはrun単位のparams、metrics、artifacts管理に使う。
- OpenTelemetry GenAI semantic conventionsに寄せて、将来の外部observability基盤へ移行しやすくする。
- Streamlit AppTestはブラウザを起動せずUI要素をpytestで検査する。
- Playwright traceはE2E失敗時の画面・DOM・console・networkの証跡として保存する。
