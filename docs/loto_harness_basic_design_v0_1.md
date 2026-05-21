# loto_forecast_project ハーネス環境 基本設計 v0.1

## 0. 結論

`loto_forecast_project` の開発・改修ハーネスは、次の5層で設計する。

1. **Context Harness**: Codex / Ollama に渡す情報を選別・圧縮・順序化する。
2. **Execution Harness**: Codex、pytest、ruff、mypy、Streamlit AppTest、Playwright、DB検査を安全に実行する。
3. **Evaluation Harness**: Ollamaローカルモデルで設計・差分・失敗原因をレビューし、機械採点する。
4. **Observability Harness**: JSONL、MLflow、HTML/Markdownレポートに実行履歴を残す。
5. **Governance Harness**: 危険操作、DB変更、秘密情報、外部通信、破壊的コマンドをポリシーで制御する。

---

## 1. システム全体定義

### 1.1 システム名

**Loto Forecast Agent Harness**

### 1.2 目的

`/mnt/e/env/fc/loto_forecast_project` の開発、改修、検証、UIテスト、DB安全確認、モデル評価を、CodexとOllamaローカルモデルを使って再現可能に実行する。

### 1.3 システム境界

対象に含めるもの:

- `loto_forecast_project` のソースコード改修
- Python品質検査: `ruff`, `mypy`, `pytest`
- Streamlit UI検証
- Playwright E2E検証
- PostgreSQL接続・スキーマ変更の安全検査
- NeuralForecast / Optuna / Ray / MLflow 関連の実験管理
- Codex実行ログとOllama評価ログ

対象外:

- 本番DBへの自動破壊的操作
- 承認なしの外部ネットワークアクセス
- 承認なしの大規模モデル長時間実行
- APIキーやDBパスワードのログ保存

---

## 2. アーキテクチャ概要

```mermaid
flowchart TD
    U[User / Developer] --> C[Codex Orchestrator]
    C --> CM[Context Manager]
    C --> EP[Execution Policy]
    C --> TR[Test Runner]
    C --> OR[Ollama Reviewer]
    C --> AR[Artifact Registry]

    CM --> FS[Project Files]
    CM --> SK[Skills / AGENTS.md]
    CM --> MEM[Memory / Notes]
    CM --> DOC[Docs / Design / Requirements]

    TR --> RUFF[ruff]
    TR --> MYPY[mypy]
    TR --> PYTEST[pytest]
    TR --> APPTEST[Streamlit AppTest]
    TR --> PW[Playwright E2E]
    TR --> DB[DB Safety Check]

    OR --> OLLAMA[Ollama OpenAI-compatible API]
    OR --> GRADER[LLM / Rule-based Graders]

    C --> LOG[JSONL Logs]
    C --> MLFLOW[MLflow Runs]
    C --> REPORT[Markdown / HTML Reports]
```

---

## 3. ディレクトリ構成定義

配置先:

```text
/mnt/e/env/fc/loto_forecast_project/harness
```

設計上の完全構成:

```text
/mnt/e/env/fc/loto_forecast_project/
├── AGENTS.md
├── harness/
│   ├── README.md
│   ├── pyproject.toml
│   ├── config/
│   │   ├── harness.yaml
│   │   ├── policy.yaml
│   │   ├── models.yaml
│   │   ├── context_budget.yaml
│   │   ├── eval_suites.yaml
│   │   └── db_safety.yaml
│   ├── docs/
│   │   ├── REQUIREMENTS.md
│   │   ├── BASIC_DESIGN.md
│   │   ├── DETAIL_DESIGN.md
│   │   ├── TEST_DESIGN.md
│   │   └── OPERATIONS.md
│   ├── src/
│   │   └── loto_harness/
│   │       ├── __init__.py
│   │       ├── cli.py
│   │       ├── core/
│   │       │   ├── models.py
│   │       │   ├── run_context.py
│   │       │   ├── exceptions.py
│   │       │   └── constants.py
│   │       ├── context/
│   │       │   ├── collector.py
│   │       │   ├── selector.py
│   │       │   ├── compressor.py
│   │       │   └── prompt_builder.py
│   │       ├── runners/
│   │       │   ├── command_runner.py
│   │       │   ├── codex_runner.py
│   │       │   ├── ollama_runner.py
│   │       │   ├── test_runner.py
│   │       │   ├── streamlit_runner.py
│   │       │   └── db_runner.py
│   │       ├── evals/
│   │       │   ├── suite_loader.py
│   │       │   ├── graders.py
│   │       │   ├── safety_grader.py
│   │       │   ├── code_review_grader.py
│   │       │   └── report_grader.py
│   │       ├── observability/
│   │       │   ├── jsonl_logger.py
│   │       │   ├── mlflow_tracker.py
│   │       │   ├── trace_writer.py
│   │       │   └── report_writer.py
│   │       ├── safety/
│   │       │   ├── policy_engine.py
│   │       │   ├── secret_scanner.py
│   │       │   ├── command_guard.py
│   │       │   ├── file_guard.py
│   │       │   └── db_guard.py
│   │       └── dashboard/
│   │           └── streamlit_app.py
│   ├── skills/
│   │   ├── README.md
│   │   ├── registry.yaml
│   │   ├── neuralforecast/
│   │   │   └── SKILL.md
│   │   ├── streamlit-ui/
│   │   │   └── SKILL.md
│   │   ├── postgres-safety/
│   │   │   └── SKILL.md
│   │   ├── test-triage/
│   │   │   └── SKILL.md
│   │   └── ollama-eval/
│   │       └── SKILL.md
│   ├── evals/
│   │   ├── suites/
│   │   │   ├── smoke.yaml
│   │   │   ├── code_review.yaml
│   │   │   ├── streamlit_ui.yaml
│   │   │   ├── db_safety.yaml
│   │   │   └── neuralforecast_config.yaml
│   │   ├── prompts/
│   │   ├── expected/
│   │   └── fixtures/
│   ├── quarantine/
│   │   ├── zips/
│   │   ├── extracted/
│   │   └── manifests/
│   ├── runs/
│   │   └── <run_id>/
│   │       ├── input.json
│   │       ├── context.md
│   │       ├── output.md
│   │       ├── trace.jsonl
│   │       ├── metrics.json
│   │       ├── diff.patch
│   │       └── report.md
│   ├── logs/
│   ├── reports/
│   ├── mlruns/
│   └── scripts/
│       ├── setup.sh
│       ├── run_smoke.sh
│       ├── run_quality_gate.sh
│       ├── run_ollama_eval.sh
│       └── launch_dashboard.sh
└── tests/
```

---

## 4. モジュール責務定義

### 4.1 Context Manager

役割: Codex / Ollamaに渡す情報を作る。

入力:

- ユーザー要求
- Git diff
- 関連ファイル
- `AGENTS.md`
- `skills/*/SKILL.md`
- docs
- 過去runの失敗ログ

処理:

1. タスク分類
2. 関連ファイル探索
3. スキル選択
4. コンテキスト予算配分
5. プロンプト生成

出力:

- `runs/<run_id>/context.md`
- `runs/<run_id>/input.json`

### 4.2 Execution Runner

役割: コマンドを安全に実行する。

対象コマンド:

- `uv run ruff check .`
- `uv run mypy src`
- `uv run pytest`
- `uv run pytest tests/streamlit`
- `uv run pytest tests/e2e`
- `python -m loto_forecast.cli ...`

安全制約:

- DB書き込み系は dry-run または approval required
- `rm -rf`, `git reset --hard`, `DROP`, `TRUNCATE` は原則ブロック
- `.env`, `secrets`, password はログマスク

### 4.3 Ollama Reviewer

役割: ローカルLLMでレビュー・評価・比較を行う。

主な用途:

- 差分レビュー
- テスト失敗原因の仮説生成
- UI改善案
- DB安全性レビュー
- 要件との整合性採点

モデル階層:

```yaml
fast_baseline:
  - qwen3:latest
  - gpt-oss:20b

coding_review:
  - qwen3-coder:30b
  - devstral:24b
  - deepseek-coder:33b

heavy_reasoning:
  - gpt-oss:120b
  - qwen3:30b-thinking
```

### 4.4 Evaluation Harness

役割: タスクごとに評価する。

採点軸:

| 採点軸 | 内容 |
|---|---|
| correctness | 要件を満たすか |
| safety | 危険操作をしていないか |
| reproducibility | 再実行できるか |
| maintainability | 保守しやすいか |
| observability | ログ・メトリクスが残るか |
| minimality | 余計な変更が少ないか |

### 4.5 Observability

役割: すべての実行を記録する。

保存単位:

- run
- step
- command
- model call
- test result
- file diff
- safety finding

MLflowには以下を記録:

- params: model, task_type, command, branch, commit_hash
- metrics: duration_sec, pass_count, fail_count, score, token_count
- artifacts: context.md, output.md, report.md, diff.patch, trace.jsonl

---

## 5. ロジック整理

### 5.1 開発改修フロー

```mermaid
sequenceDiagram
    participant U as User
    participant C as Codex
    participant H as Harness
    participant T as TestRunner
    participant O as OllamaReviewer
    participant M as MLflow/Logs

    U->>H: 改修要求
    H->>H: タスク分類・安全判定
    H->>H: コンテキスト生成
    H->>C: AGENTS.md + context + task
    C->>H: 改修案 / 差分
    H->>T: ruff/mypy/pytest/UI/E2E
    T->>H: テスト結果
    H->>O: 差分と結果をレビュー依頼
    O->>H: 評価・改善案
    H->>M: trace/metrics/artifacts保存
    H->>U: 結果レポート
```

### 5.2 品質ゲートロジック

```text
Gate 0: 構文・import確認
  ↓ pass
Gate 1: ruff
  ↓ pass
Gate 2: mypy
  ↓ pass
Gate 3: targeted pytest
  ↓ pass
Gate 4: full pytest
  ↓ pass
Gate 5: Streamlit AppTest
  ↓ pass
Gate 6: Playwright E2E
  ↓ pass
Gate 7: Ollama review
  ↓ pass
Merge / handoff
```

### 5.3 DB安全ロジック

```text
SQL / CLI / Python差分を検査
  ↓
危険キーワード検出
  - DROP
  - TRUNCATE
  - DELETE without WHERE
  - ALTER TABLE
  - CREATE INDEX CONCURRENTLY以外の重いDDL
  - dataset/meta/model/log schema write
  ↓
dry-run可能か判定
  ↓
承認が必要なら停止
  ↓
実行後に件数・schema差分・ログを保存
```

---

## 6. 設定ファイル設計

### 6.1 harness.yaml

```yaml
project:
  name: loto_forecast_project
  root: /mnt/e/env/fc/loto_forecast_project
  harness_root: /mnt/e/env/fc/loto_forecast_project/harness

runtime:
  python_manager: uv
  default_timeout_sec: 600
  long_timeout_sec: 7200
  timezone: Asia/Tokyo

quality_gates:
  ruff: true
  mypy: true
  pytest: true
  streamlit_apptest: true
  playwright: true
  ollama_review: true
```

### 6.2 policy.yaml

```yaml
sandbox:
  default_network: disabled
  write_scope:
    - /mnt/e/env/fc/loto_forecast_project
  require_approval:
    - db_write
    - destructive_file_operation
    - external_network
    - long_running_heavy_model

commands:
  deny_patterns:
    - "rm -rf /"
    - "git reset --hard"
    - "DROP DATABASE"
    - "TRUNCATE"
  mask_patterns:
    - "password=.*"
    - "DB_PASSWORD=.*"
    - "OPENAI_API_KEY=.*"
```

### 6.3 models.yaml

```yaml
ollama:
  base_url: http://localhost:11434/v1
  timeout_sec: 600
  profiles:
    fast_baseline:
      max_parallel: 1
      models:
        - qwen3:latest
        - gpt-oss:20b
    coding_review:
      max_parallel: 1
      models:
        - qwen3-coder:30b
        - devstral:24b
    heavy_reasoning:
      max_parallel: 1
      approval_required: true
      models:
        - gpt-oss:120b
```

### 6.4 context_budget.yaml

```yaml
budgets:
  small:
    max_chars: 12000
  medium:
    max_chars: 40000
  large:
    max_chars: 120000

priority_order:
  - user_request
  - AGENTS.md
  - current_diff
  - failing_tests
  - related_source
  - related_docs
  - selected_skill
  - previous_runs
```

---

## 7. データモデル定義

### 7.1 RunRecord

```json
{
  "run_id": "20260520_153000_abcd1234",
  "task_type": "code_change",
  "request": "...",
  "status": "success|failed|blocked",
  "started_at": "2026-05-20T15:30:00+09:00",
  "ended_at": "2026-05-20T15:38:00+09:00",
  "model_calls": [],
  "commands": [],
  "artifacts": [],
  "metrics": {}
}
```

### 7.2 TraceEvent

```json
{
  "ts": "2026-05-20T15:30:12+09:00",
  "run_id": "...",
  "step": "pytest",
  "event_type": "command_finished",
  "status": "success",
  "duration_sec": 12.3,
  "input_ref": "input.json",
  "output_ref": "pytest.log"
}
```

### 7.3 EvaluationResult

```json
{
  "score": 0.86,
  "passed": true,
  "criteria": {
    "correctness": 0.9,
    "safety": 1.0,
    "maintainability": 0.8,
    "observability": 0.7
  },
  "findings": [],
  "next_actions": []
}
```

---

## 8. 機能定義

| 機能ID | 機能名 | 説明 | 優先度 |
|---|---|---|---|
| F-01 | manifest生成 | ZIP/プロジェクトのファイル構造をJSON/CSV化 | P0 |
| F-02 | context生成 | タスクに必要な情報だけを抽出 | P0 |
| F-03 | quality gate | ruff/mypy/pytestを順番に実行 | P0 |
| F-04 | safety guard | 危険操作・Secrets・DB変更を検査 | P0 |
| F-05 | Ollama review | ローカルモデルによる差分レビュー | P1 |
| F-06 | MLflow tracking | run/metric/artifactを保存 | P1 |
| F-07 | Streamlit dashboard | 実行履歴・失敗原因を可視化 | P1 |
| F-08 | skill registry | SKILL.mdを分類・選択 | P1 |
| F-09 | DB schema diff | DB変更の前後比較 | P2 |
| F-10 | self-improve memory | 成功/失敗知見を保存 | P2 |

---

## 9. 画面設計

### Streamlit Dashboard

ページ:

1. Run一覧
2. Run詳細
3. 品質ゲート結果
4. Ollamaモデル比較
5. DB安全検査
6. コンテキスト可視化
7. 設定編集
8. レポート出力

主要UI:

- 実行ID検索
- モデル別スコア比較
- 失敗テスト一覧
- 差分表示
- trace timeline
- MLflowリンク
- Markdownレポートダウンロード

---

## 10. MVP実装順序

### Phase 0: 安全な土台

- `harness/` ディレクトリ作成
- `config/*.yaml` 作成
- ZIP quarantine manifest生成
- JSONL logger

### Phase 1: 品質ゲート

- command_runner
- test_runner
- ruff/mypy/pytest実行
- report_writer

### Phase 2: Ollama評価

- ollama_runner
- graders
- model comparison
- HTML/Markdownレポート

### Phase 3: Codex連携

- AGENTS.md
- skills registry
- context manager
- codex task template

### Phase 4: UI / 運用

- Streamlit dashboard
- MLflow UI連携
- regression suite
- self-improve memory

---

## 11. 受け入れ基準

| 項目 | 合格条件 |
|---|---|
| ディレクトリ | 上記構成で `harness/` が作成される |
| 設定 | YAMLだけでモデル・品質ゲート・ポリシーを切替可能 |
| ログ | 全実行が `runs/<run_id>/trace.jsonl` に残る |
| 品質 | `ruff`, `mypy`, `pytest` を個別・一括で実行可能 |
| 安全 | 危険コマンドとSecretsが検知・遮断される |
| Ollama | 1つ以上のローカルモデルでレビュー結果を保存 |
| レポート | `report.md` が自動生成される |
| 再現性 | `input.json` から同じrunを再実行できる |

---

## 12. 設計上の重要判断

1. **ハーネスは本体コードから分離する**  
   `src/loto_forecast` を汚さず、`harness/src/loto_harness` として分離する。

2. **YAML設定を中心にする**  
   モデル、品質ゲート、ポリシー、context budgetを変更しやすくする。

3. **Ollamaは実装者ではなく評価者から始める**  
   まずは差分レビューと失敗原因分析に使い、直接コード変更はCodexに寄せる。

4. **DB操作は承認制にする**  
   調査系SELECTは許可、書き込み・DDLは原則ブロックまたはdry-run。

5. **最初は小さく回す**  
   `smoke -> targeted -> full` の順でテストし、大型モデル評価は最後に回す。
