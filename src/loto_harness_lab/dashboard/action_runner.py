from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


@dataclass(frozen=True)
class AppAction:
    key: str
    label: str
    command: list[str]
    description: str
    group: str
    timeout_seconds: int = 180
    risky: bool = False


BASE_ACTIONS: list[AppAction] = [
    AppAction("doctor", "環境診断", ["doctor"], "uv/git/codex/ollama/pytest等を診断します。", "診断"),
    AppAction("dashboard_diagnose", "ダッシュボード診断", ["dashboard-diagnose", "--start-port", "8520"], "ポート・HTTP応答・保存URLを確認します。", "診断"),
    AppAction("browser_diagnose", "ブラウザ診断", ["browser-diagnose"], "Playwright/Chromiumの状態を確認します。", "診断"),
    AppAction("inventory", "リポジトリ棚卸し", ["inventory"], "対象プロジェクトのmanifestを生成します。", "証跡生成"),
    AppAction("scan_safety", "安全検査", ["scan-safety"], "危険コマンド・DB破壊SQL・Secrets候補を確認します。", "証跡生成"),
    AppAction("checks_smoke", "品質ゲート smoke", ["run-checks", "--profile", "smoke"], "最小品質ゲートを実行します。", "証跡生成"),
    AppAction("checks_standard", "品質ゲート standard", ["run-checks", "--profile", "standard"], "ruff/mypy/pytest対象を実行します。", "証跡生成", timeout_seconds=300),
    AppAction("collect_metrics", "メトリクス集計", ["collect-metrics"], "runsを横断して時系列メトリクスを作成します。", "分析"),
    AppAction("monitor_once", "監視スナップショット", ["monitor", "--samples", "1"], "CPU/メモリ/GPU/Ollama状態を記録します。", "監視"),
    AppAction("analyze_traces", "トレース解析", ["analyze-traces"], "JSONLとrun成果物から失敗/遅延を解析します。", "分析"),
    AppAction("observability_report", "監視レポート生成", ["observability-report"], "Markdown/HTMLの観測性レポートを生成します。", "レポート"),
    AppAction("visualize_agent", "Agent可視化生成", ["visualize-agent", "--limit", "100"], "MMDとHTMLグラフを生成します。", "可視化"),
    AppAction("visualize_agent_svg", "MMDをSVG化", ["visualize-agent", "--limit", "100", "--compile", "--output-format", "svg"], "mmdcがある場合にSVGへコンパイルします。", "可視化", timeout_seconds=300),
    AppAction("evidence_analyze", "深層証跡分析", ["evidence-analyze", "--limit", "100"], "モデル/ブラウザ/図/レポートを横断分析します。", "分析"),
    AppAction("cost_effect", "費用対効果分析", ["cost-effect-analyze", "--limit", "200"], "モデル別効果・寄与率・コスト・検定を集計します。", "分析"),
    AppAction("research_radar", "研究・リポジトリRadar", ["research-radar"], "AIエージェント/観測性/ハーネス研究ソースを分析します。", "研究"),
    AppAction("app_audit", "空タブ/画面監査", ["app-audit"], "WebAppページ、データ、プレースホルダーを監査します。", "UI/UX"),
    AppAction("pack_upload", "ブラウザモデル用ZIP", ["pack-upload", "--all-runs", "--limit", "20", "--output-dir", "/mnt/e/env/fc/zips"], "証跡一式をアップロード用ZIPにまとめます。", "エクスポート", timeout_seconds=300),
    AppAction("pack_upload_success_only", "正常画面だけでZIP作成", ["pack-upload", "--all-runs", "--limit", "20", "--output-dir", "/mnt/e/env/fc/zips", "--exclude-failed-browser"], "Internal Server Error等の失敗ブラウザrunを除外してZIP化します。", "エクスポート", timeout_seconds=300),
]


def command_prefix() -> list[str]:
    exe = shutil.which("loto-harness")
    if exe:
        return [exe]
    candidate = Path(sys.executable).parent / "loto-harness"
    if candidate.exists():
        return [str(candidate)]
    return [sys.executable, "-m", "loto_harness_lab.cli"]


def run_action(args: Sequence[str], cwd: str | Path | None = None, timeout_seconds: int = 180) -> dict[str, object]:
    cmd = command_prefix() + list(args)
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    started_cmd = " ".join(shlex.quote(x) for x in cmd)
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=env,
            text=True,
            capture_output=True,
            timeout=timeout_seconds,
            check=False,
        )
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "command": started_cmd,
            "stdout": proc.stdout[-12000:],
            "stderr": proc.stderr[-12000:],
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "ok": False,
            "returncode": None,
            "command": started_cmd,
            "stdout": (exc.stdout or "")[-12000:] if isinstance(exc.stdout, str) else "",
            "stderr": f"TimeoutExpired: {exc}",
        }


def action_map() -> dict[str, AppAction]:
    return {a.key: a for a in BASE_ACTIONS}


def grouped_actions() -> dict[str, list[AppAction]]:
    out: dict[str, list[AppAction]] = {}
    for action in BASE_ACTIONS:
        out.setdefault(action.group, []).append(action)
    return out


def maybe_json(text: str) -> object | None:
    text = text.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        return None
