from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Optional

import pandas as pd
import typer
from rich.console import Console
from rich.table import Table

from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.context.context_builder import ContextBuilder
from loto_harness_lab.evaluation.forecast_accuracy_grader import forecast_metrics
from loto_harness_lab.evaluation.rubric_grader import simple_rubric_score
from loto_harness_lab.observability.run_artifact_store import RunArtifactStore
from loto_harness_lab.observability.metrics_collector import MetricsCollector
from loto_harness_lab.observability.realtime_monitor import RealtimeMonitor
from loto_harness_lab.observability.run_index import RunIndex
from loto_harness_lab.observability.port_utils import find_free_port, is_port_available
from loto_harness_lab.analysis.trace_analyzer import analyze_traces
from loto_harness_lab.reports.observability_reporter import write_observability_report
from loto_harness_lab.packaging.upload_packager import UploadPackager
from loto_harness_lab.orchestrator import LabOrchestrator
from loto_harness_lab.reports.markdown_reporter import render_run_report
from loto_harness_lab.runners.ollama_runner import OllamaRunner

from loto_harness_lab.browser.browser_recorder import BrowserRecorder, PlaywrightUnavailableError, playwright_diagnostics
from loto_harness_lab.visualization.agent_visualizer import AgentVisualizer
from loto_harness_lab.modeling.model_evidence import ModelEvidenceRunner
from loto_harness_lab.analytics.evidence_analyzer import EvidenceAnalyzer
from loto_harness_lab.analytics.cost_effect_analyzer import CostEffectAnalyzer
from loto_harness_lab.analytics.research_radar import ResearchRadar
from loto_harness_lab.analytics.app_audit import AppAuditor

app = typer.Typer(help="Loto Harness Lab CLI")
console = Console()


@app.command()
def init(
    base_dir: str = typer.Option("/mnt/e/env/fc", help="fc base directory"),
    target_project: str = typer.Option("/mnt/e/env/fc/loto_forecast_project", help="target project path"),
) -> None:
    """ラボ用ディレクトリを作成し、設定の存在を確認する。"""
    lab_dir = Path(base_dir) / "loto_harness_lab"
    for rel in ["runs", "logs", "reports", "mlruns", "quarantine/zips", "quarantine/extracted", "data", "data/metrics"]:
        (lab_dir / rel).mkdir(parents=True, exist_ok=True)
    console.print(f"[green]initialized[/green] lab={lab_dir} target={target_project}")


@app.command()
def doctor() -> None:
    """環境診断を行う。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    cfg = loader.load_all()
    table = Table(title="Loto Harness Doctor")
    table.add_column("Item")
    table.add_column("Status")
    table.add_column("Detail")
    checks = {
        "lab_dir": paths.lab_dir.exists(),
        "target_project": paths.target_project.exists(),
        "uv": shutil.which("uv") is not None,
        "git": shutil.which("git") is not None,
        "codex": shutil.which("codex") is not None,
        "ollama": shutil.which("ollama") is not None,
        "ruff": shutil.which("ruff") is not None,
        "mypy": shutil.which("mypy") is not None,
        "pytest": shutil.which("pytest") is not None,
    }
    for k, ok in checks.items():
        table.add_row(k, "OK" if ok else "WARN", str(ok))
    ollama = OllamaRunner(cfg.ollama.base_url, cfg.ollama.timeout_seconds)
    table.add_row("ollama_api", "OK" if ollama.health() else "WARN", cfg.ollama.base_url)
    console.print(table)


@app.command("inventory")
def inventory(max_files: int = typer.Option(20000, help="maximum files to scan")) -> None:
    """対象プロジェクトのファイル棚卸しを保存する。"""
    result = LabOrchestrator().inventory(max_files=max_files)
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("scan-safety")
def scan_safety() -> None:
    """DB破壊操作・危険SQLを検出する。"""
    result = LabOrchestrator().scan_safety()
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("run-checks")
def run_checks(profile: str = typer.Option("smoke", help="smoke|standard|full")) -> None:
    """品質ゲートを段階実行する。"""
    result = LabOrchestrator().run_checks(profile=profile)
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("ollama-review")
def ollama_review(
    prompt: str = typer.Option(..., help="review prompt"),
    model: list[str] = typer.Option(["qwen3-coder:30b"], help="Ollama model. repeatable."),
    context_files: list[str] = typer.Option([], help="files to include as context"),
    temperature: float = typer.Option(0.1),
    max_tokens: int = typer.Option(2048),
) -> None:
    """Ollamaローカルモデルでレビュー・分析を実行する。"""
    loader = ConfigLoader()
    cfg = loader.load_all()
    paths = loader.ensure_dirs()
    store = RunArtifactStore(paths.runs_dir)
    run = store.create_run("ollama_review", str(paths.target_project), str(paths.lab_dir), "ollama")
    bundle = ContextBuilder(paths.target_project).build(prompt, list(context_files))
    full_prompt = ContextBuilder(paths.target_project).to_prompt_context(bundle)
    runner = OllamaRunner(cfg.ollama.base_url, cfg.ollama.timeout_seconds)
    results = []
    for m in model:
        res = runner.chat(m, full_prompt, system=cfg.prompts.ollama_review_system, temperature=temperature, max_tokens=max_tokens)
        row = res.to_dict()
        if res.content:
            row.update(simple_rubric_score(res.content))
        results.append(row)
    store.write_json(run.run_id, "ollama_review.json", {"prompt": prompt, "context": bundle.to_dict(), "results": results})
    md = render_run_report(run.run_id, "Ollama Review Report", {"prompt": prompt, "results": results})
    store.write_text(run.run_id, "report.md", md)
    console.print_json(json.dumps({"run_id": run.run_id, "results": results, "report_path": str(store.run_dir(run.run_id) / "report.md")}, ensure_ascii=False))


@app.command("analyze-forecast")
def analyze_forecast(
    csv_path: str = typer.Option(..., help="CSV containing actual and prediction columns"),
    actual_col: str = typer.Option("y"),
    pred_col: str = typer.Option("yhat"),
) -> None:
    """予測結果CSVから精度メトリクスを算出する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    store = RunArtifactStore(paths.runs_dir)
    run = store.create_run("forecast_analysis", str(paths.target_project), str(paths.lab_dir), "forecast")
    df = pd.read_csv(csv_path)
    metrics = forecast_metrics(df, actual_col, pred_col)
    store.write_json(run.run_id, "forecast_metrics.json", {"csv_path": csv_path, "metrics": metrics})
    md = render_run_report(run.run_id, "Forecast Accuracy Report", {"metrics": metrics})
    store.write_text(run.run_id, "report.md", md)
    console.print_json(json.dumps({"run_id": run.run_id, "metrics": metrics, "report_path": str(store.run_dir(run.run_id) / "report.md")}, ensure_ascii=False))


@app.command("report")
def report(latest: bool = typer.Option(False, "--latest", help="show latest run report")) -> None:
    """レポートを表示する。"""
    orch = LabOrchestrator()
    if latest:
        text = orch.latest_report()
        console.print(text or "レポートがありません")
    else:
        console.print("--latest を指定してください")


@app.command("pack-upload")
def pack_upload(
    run_id: list[str] = typer.Option([], "--run-id", help="run_id to include. Repeatable."),
    latest: bool = typer.Option(False, "--latest", help="include latest run. Default when no run_id/all_runs is given."),
    all_runs: bool = typer.Option(False, "--all-runs", help="include recent run directories up to --limit"),
    limit: int = typer.Option(20, help="maximum number of runs when --all-runs is used"),
    output_dir: Optional[str] = typer.Option(None, help="output directory. Default: <lab>/exports"),
    name_prefix: str = typer.Option("browser_model_upload", help="output zip filename prefix"),
    include_logs: bool = typer.Option(False, help="include logs directory. Usually false to keep upload small."),
    no_config: bool = typer.Option(False, help="exclude config directory"),
    no_docs: bool = typer.Option(False, help="exclude docs directory"),
    no_reports: bool = typer.Option(False, help="exclude reports directory"),
    no_target_manifest: bool = typer.Option(False, help="exclude target project lightweight manifest"),
    max_file_mb: int = typer.Option(10, help="maximum single file size in MB"),
    max_total_mb: int = typer.Option(200, help="maximum uncompressed package budget in MB"),
    exclude_failed_browser: bool = typer.Option(False, "--exclude-failed-browser", help="exclude failed browser capture runs such as Internal Server Error screenshots"),
) -> None:
    """ブラウザモデルへアップロードしやすい、軽量・マスク済みZIPを作成する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    packager = UploadPackager(paths)
    result = packager.create_package(
        run_ids=run_id,
        latest=latest or (not run_id and not all_runs),
        all_runs=all_runs,
        all_runs_limit=limit,
        output_dir=output_dir,
        name_prefix=name_prefix,
        include_config=not no_config,
        include_docs=not no_docs,
        include_reports=not no_reports,
        include_logs=include_logs,
        include_target_manifest=not no_target_manifest,
        max_file_mb=max_file_mb,
        max_total_mb=max_total_mb,
        exclude_failed_browser=exclude_failed_browser,
    )
    console.print_json(json.dumps(result.to_dict(), ensure_ascii=False))


@app.command("export-upload")
def export_upload(
    run_id: list[str] = typer.Option([], "--run-id", help="run_id to include. Repeatable."),
    latest: bool = typer.Option(False, "--latest", help="include latest run. Default when no run_id/all_runs is given."),
    all_runs: bool = typer.Option(False, "--all-runs", help="include recent run directories up to --limit"),
    limit: int = typer.Option(20, help="maximum number of runs when --all-runs is used"),
    output_dir: Optional[str] = typer.Option(None, help="output directory. Default: <lab>/exports"),
    max_file_mb: int = typer.Option(10, help="maximum single file size in MB"),
    max_total_mb: int = typer.Option(200, help="maximum uncompressed package budget in MB"),
    exclude_failed_browser: bool = typer.Option(False, "--exclude-failed-browser", help="exclude failed browser capture runs such as Internal Server Error screenshots"),
) -> None:
    """pack-upload の短縮別名。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    result = UploadPackager(paths).create_package(
        run_ids=run_id,
        latest=latest or (not run_id and not all_runs),
        all_runs=all_runs,
        all_runs_limit=limit,
        output_dir=output_dir,
        max_file_mb=max_file_mb,
        max_total_mb=max_total_mb,
        exclude_failed_browser=exclude_failed_browser,
    )
    console.print_json(json.dumps(result.to_dict(), ensure_ascii=False))


@app.command("collect-metrics")
def collect_metrics(
    limit: int = typer.Option(500, help="maximum recent runs to index"),
) -> None:
    """runs/logs/reports を横断集計し、時系列メトリクスを生成する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    result = MetricsCollector(paths.runs_dir, paths.reports_dir).collect(limit=limit)
    console.print_json(json.dumps(result.to_dict(), ensure_ascii=False))


@app.command("monitor")
def monitor(
    interval: float = typer.Option(5.0, help="sampling interval seconds"),
    samples: int = typer.Option(1, help="number of samples"),
    no_ollama: bool = typer.Option(False, help="skip Ollama API check"),
) -> None:
    """CPU/メモリ/ディスク/GPU/Ollama/run数を監視し、JSONLへ保存する。"""
    loader = ConfigLoader()
    cfg = loader.load_all()
    paths = loader.ensure_dirs()
    mon = RealtimeMonitor(paths.lab_dir, paths.target_project, paths.runs_dir, paths.reports_dir, cfg.ollama.base_url)
    rows = mon.run_loop(interval_seconds=interval, samples=samples, check_ollama=not no_ollama)
    console.print_json(json.dumps({"samples": len(rows), "latest": rows[-1] if rows else {}}, ensure_ascii=False))


@app.command("analyze-traces")
def analyze_trace_command() -> None:
    """trace JSONL と check_results からイベント頻度・失敗・遅延を分析する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    summary = analyze_traces(paths.logs_dir, paths.runs_dir)
    out = paths.reports_dir / "trace_analysis.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    console.print_json(json.dumps({"summary": summary, "path": str(out)}, ensure_ascii=False))


@app.command("observability-report")
def observability_report(
    limit: int = typer.Option(500, help="maximum recent runs to include"),
) -> None:
    """可視化・分析用の統合レポート Markdown/HTML を生成する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    collection = MetricsCollector(paths.runs_dir, paths.reports_dir).collect(limit=limit)
    trace_summary = analyze_traces(paths.logs_dir, paths.runs_dir)
    rows = RunIndex(paths.runs_dir).build_rows(limit=limit)
    files = write_observability_report(paths.reports_dir, collection.summary, trace_summary, rows)
    console.print_json(json.dumps({"metrics": collection.to_dict(), "trace_summary": trace_summary, "files": files}, ensure_ascii=False))


@app.command("tail-runs")
def tail_runs(
    limit: int = typer.Option(20, help="number of recent runs"),
) -> None:
    """最近のrunを表形式で確認する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    df = RunIndex(paths.runs_dir).to_dataframe(limit=limit)
    table = Table(title="Recent Loto Harness Runs")
    cols = ["run_id", "task", "status", "primary_metric", "primary_value", "pass_rate", "finding_count", "total_duration_seconds"]
    for col in cols:
        table.add_column(col)
    if not df.empty:
        for _, row in df.iterrows():
            table.add_row(*[str(row.get(col, "")) for col in cols])
    console.print(table)


@app.command("browser-diagnose")
def browser_diagnose() -> None:
    """ブラウザ操作・スクリーンショット記録に必要なPlaywright環境を診断する。"""
    console.print_json(json.dumps(playwright_diagnostics(), ensure_ascii=False))


@app.command("browser-record")
def browser_record(
    url: str = typer.Option(..., help="URL to open and record"),
    actions_json: Optional[str] = typer.Option(None, help="JSON list of browser actions"),
    actions_file: Optional[str] = typer.Option(None, help="JSON file containing browser actions"),
    browser: str = typer.Option("chromium", help="chromium|firefox|webkit"),
    headed: bool = typer.Option(False, "--headed", help="show browser window"),
    width: int = typer.Option(1440, help="viewport width"),
    height: int = typer.Option(1000, help="viewport height"),
    timeout_ms: int = typer.Option(15000, help="default action timeout in milliseconds"),
    no_trace: bool = typer.Option(False, help="disable Playwright trace.zip"),
    video: bool = typer.Option(False, help="record video if browser supports it"),
    no_html: bool = typer.Option(False, help="do not save HTML snapshots"),
    slow_mo_ms: int = typer.Option(0, help="slow down browser actions for debugging"),
    full_page: bool = typer.Option(True, "--full-page/--viewport-only", help="capture full page screenshots instead of only viewport"),
) -> None:
    """ブラウザを操作し、各ステップのスクリーンショット・HTML・traceをruns配下に保存する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    store = RunArtifactStore(paths.runs_dir)
    run = store.create_run("browser_record", str(paths.target_project), str(paths.lab_dir), "browser")
    try:
        actions = BrowserRecorder.load_actions(actions_json=actions_json, actions_file=actions_file)
        result = BrowserRecorder(paths.runs_dir / run.run_id, run.run_id).record(
            url,
            actions,
            browser=browser,
            headless=not headed,
            viewport_width=width,
            viewport_height=height,
            timeout_ms=timeout_ms,
            record_trace=not no_trace,
            record_video=video,
            snapshot_html=not no_html,
            slow_mo_ms=slow_mo_ms,
            full_page=full_page,
        )
        store.write_json(run.run_id, "browser_recording.json", result.to_dict())
        store.write_text(run.run_id, "report.md", Path(result.report_path).read_text(encoding="utf-8") if result.report_path else "")
        artifacts = [p for p in [result.report_path, result.manifest_path, result.trace_zip_path, *result.screenshots] if p]
        store.update_run(
            run.run_id,
            status="passed" if result.ok else "failed",
            metrics={
                "browser_duration_seconds": result.duration_seconds,
                "browser_screenshot_count": len(result.screenshots),
                "browser_action_count": len(result.actions),
                "browser_error_count": len([a for a in result.actions if not a.ok]) + (1 if result.error else 0),
            },
            artifacts=artifacts,
        )
        if result.ok:
            _write_latest_successful_capture(paths, run.run_id, result_payload, target_url)
        console.print_json(json.dumps({"run_id": run.run_id, **result_payload}, ensure_ascii=False))
        if not result.ok:
            raise typer.Exit(code=1)
    except PlaywrightUnavailableError as exc:
        store.write_json(run.run_id, "browser_error.json", {"error": str(exc), "diagnostics": playwright_diagnostics()})
        console.print_json(json.dumps({"run_id": run.run_id, "ok": False, "error": str(exc), "diagnostics": playwright_diagnostics()}, ensure_ascii=False))
        raise typer.Exit(code=2)


@app.command("browser-screenshot")
def browser_screenshot(
    url: list[str] = typer.Option(..., "--url", help="URL to capture. Repeatable."),
    browser: str = typer.Option("chromium", help="chromium|firefox|webkit"),
    headed: bool = typer.Option(False, "--headed", help="show browser window"),
    width: int = typer.Option(1440, help="viewport width"),
    height: int = typer.Option(1000, help="viewport height"),
    wait_ms: int = typer.Option(1000, help="wait before screenshot"),
    timeout_ms: int = typer.Option(15000, help="default timeout"),
    full_page: bool = typer.Option(True, "--full-page/--viewport-only", help="capture full page screenshots instead of only viewport"),
) -> None:
    """複数URLを開いてスクリーンショットを保存する簡易コマンド。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    store = RunArtifactStore(paths.runs_dir)
    run = store.create_run("browser_screenshot", str(paths.target_project), str(paths.lab_dir), "browser")
    results = []
    try:
        for i, u in enumerate(url):
            actions = [
                {"type": "goto", "url": u},
                {"type": "wait", "ms": wait_ms, "capture": False},
                {"type": "screenshot", "name": f"url_{i:02d}"},
            ]
            result = BrowserRecorder(paths.runs_dir / run.run_id, f"{run.run_id}_{i:02d}").record(
                u,
                actions,
                browser=browser,
                headless=not headed,
                viewport_width=width,
                viewport_height=height,
                timeout_ms=timeout_ms,
                record_trace=True,
                snapshot_html=True,
                full_page=full_page,
            )
            results.append(result.to_dict())
        store.write_json(run.run_id, "browser_screenshots.json", {"results": results})
        md = render_run_report(run.run_id, "Browser Screenshot Report", {"url_count": len(url), "results": results})
        store.write_text(run.run_id, "report.md", md)
        ok_count = len([r for r in results if r.get("ok")])
        screenshot_count = sum(len(r.get("screenshots") or []) for r in results)
        error_count = len(results) - ok_count
        artifacts = []
        for r in results:
            artifacts.extend([p for p in [r.get("report_path"), r.get("manifest_path"), r.get("trace_zip_path"), *(r.get("screenshots") or [])] if p])
        store.update_run(
            run.run_id,
            status="passed" if results and ok_count == len(results) else "failed",
            metrics={
                "browser_url_count": len(url),
                "browser_ok_count": ok_count,
                "browser_error_count": error_count,
                "browser_screenshot_count": screenshot_count,
            },
            artifacts=artifacts,
        )
        console.print_json(json.dumps({"run_id": run.run_id, "results": results}, ensure_ascii=False))
        if any(not r.get("ok") for r in results):
            raise typer.Exit(code=1)
    except PlaywrightUnavailableError as exc:
        store.write_json(run.run_id, "browser_error.json", {"error": str(exc), "diagnostics": playwright_diagnostics()})
        console.print_json(json.dumps({"run_id": run.run_id, "ok": False, "error": str(exc), "diagnostics": playwright_diagnostics()}, ensure_ascii=False))
        raise typer.Exit(code=2)


@app.command("model-run")
def model_run(
    prompt: str = typer.Option(..., help="model task prompt"),
    model: list[str] = typer.Option(["qwen3:latest"], help="Ollama model. Repeatable."),
    context_files: list[str] = typer.Option([], help="files to include as context"),
    system: Optional[str] = typer.Option(None, help="system prompt override"),
    temperature: float = typer.Option(0.1),
    max_tokens: int = typer.Option(2048),
    visualize: bool = typer.Option(True, "--visualize/--no-visualize", help="write MMD and HTML graphs"),
) -> None:
    """Ollamaモデルを実行し、作業証跡・出力・評価・可視化をruns配下へ保存する。"""
    result = ModelEvidenceRunner().run(
        prompt=prompt,
        models=model,
        context_files=list(context_files),
        system=system,
        temperature=temperature,
        max_tokens=max_tokens,
        visualize=visualize,
    )
    console.print_json(json.dumps(result, ensure_ascii=False))
    if result.get("status") != "passed":
        raise typer.Exit(code=1)


@app.command("agent-work")
def agent_work(
    prompt: str = typer.Option(..., help="agent/model task prompt"),
    model: list[str] = typer.Option(["qwen3:latest"], help="Ollama model. Repeatable."),
    context_files: list[str] = typer.Option([], help="files to include as context"),
    visualize: bool = typer.Option(True, "--visualize/--no-visualize"),
) -> None:
    """model-run の短縮別名。エージェント作業証跡を作る。"""
    result = ModelEvidenceRunner().run(prompt=prompt, models=model, context_files=list(context_files), visualize=visualize)
    console.print_json(json.dumps(result, ensure_ascii=False))
    if result.get("status") != "passed":
        raise typer.Exit(code=1)


@app.command("visualize-agent")
def visualize_agent(
    limit: int = typer.Option(50, help="maximum recent runs to visualize"),
    compile_mmd: bool = typer.Option(False, "--compile/--no-compile", help="compile .mmd to svg/png using mmdc if available"),
    output_format: str = typer.Option("svg", help="compiled diagram format: svg or png"),
) -> None:
    """run/trace/browser操作から Mermaid(mmd) と Plotly HTMLグラフを生成する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    result = AgentVisualizer(paths.runs_dir, paths.reports_dir).generate(
        limit=limit,
        compile_mmd=compile_mmd,
        output_format=output_format,
    )
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("compile-mmd")
def compile_mmd_command(
    mmd_path: list[str] = typer.Argument(..., help="mmd files to compile"),
    output_format: str = typer.Option("svg", help="svg or png"),
) -> None:
    """既存の Mermaid .mmd を mmdc で SVG/PNG にコンパイルする。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    result = AgentVisualizer(paths.runs_dir, paths.reports_dir).compile_mermaid(mmd_path, output_format=output_format)
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("evidence-analyze")
def evidence_analyze(
    limit: int = typer.Option(100, help="maximum recent runs to analyze"),
) -> None:
    """モデル実行・ブラウザ記録・証跡ファイルを横断分析し、WebApp用の分析成果物を生成する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    result = EvidenceAnalyzer(paths.runs_dir, paths.reports_dir).generate(limit=limit)
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("research-radar")
def research_radar() -> None:
    """AIエージェント/ハーネス/観測性の研究・リポジトリRadarを生成する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    result = ResearchRadar(paths.reports_dir).generate()
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("app-audit")
def app_audit() -> None:
    """Streamlitアプリの空タブ・プレースホルダー・操作不足を監査する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    result = AppAuditor(paths.lab_dir, paths.reports_dir).generate()
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("lab-refresh")
def lab_refresh(
    limit: int = typer.Option(100, help="analysis limit"),
    compile_diagrams: bool = typer.Option(False, "--compile-diagrams", help="compile Mermaid diagrams when mmdc is available"),
) -> None:
    """WebAppの主要ページで使う分析成果物を一括更新する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    cfg = loader.load_all()
    outputs: dict[str, object] = {}
    outputs["metrics"] = MetricsCollector(paths.runs_dir, paths.reports_dir).collect(limit=limit).to_dict()
    mon = RealtimeMonitor(paths.lab_dir, paths.target_project, paths.runs_dir, paths.reports_dir, cfg.ollama.base_url)
    outputs["monitor"] = mon.write_snapshot(mon.snapshot(scan_target=True))
    trace_summary = analyze_traces(paths.logs_dir, paths.runs_dir)
    (paths.reports_dir / "trace_analysis.json").write_text(json.dumps(trace_summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    outputs["trace"] = trace_summary
    outputs["observability"] = write_observability_report(paths.reports_dir, outputs["metrics"].get("summary", {}), trace_summary, RunIndex(paths.runs_dir).build_rows(limit=limit))
    outputs["visualize"] = AgentVisualizer(paths.runs_dir, paths.reports_dir).generate(limit=limit, compile_mmd=compile_diagrams, output_format="svg")
    outputs["evidence"] = EvidenceAnalyzer(paths.runs_dir, paths.reports_dir).generate(limit=limit)
    outputs["cost_effect"] = CostEffectAnalyzer(paths.runs_dir, paths.reports_dir).generate(limit=max(limit, 200))
    outputs["research_radar"] = ResearchRadar(paths.reports_dir).generate()
    outputs["app_audit"] = AppAuditor(paths.lab_dir, paths.reports_dir).generate()
    console.print_json(json.dumps({"ok": True, "outputs": outputs}, ensure_ascii=False, default=str))


@app.command("dashboard")
def dashboard(
    port: int = typer.Option(8520, help="preferred Streamlit port"),
    host: str = typer.Option("0.0.0.0", help="bind address"),
    auto_port: bool = typer.Option(True, "--auto-port/--strict-port", help="auto-increment if the requested port is busy"),
    max_tries: int = typer.Option(100, help="maximum ports to try when --auto-port is enabled"),
) -> None:
    """Streamlitダッシュボードを起動する。ポート使用中なら自動で空きポートへ切り替える。"""
    app_path = Path(__file__).parent / "dashboard" / "app.py"
    selected_port = int(port)
    if auto_port:
        selected_port = find_free_port(selected_port, host=host, max_tries=max_tries)
        if selected_port != int(port):
            console.print(f"[yellow]Port {port} is busy. Using {selected_port} instead.[/yellow]")
    elif not is_port_available(host, selected_port):
        raise typer.BadParameter(f"Port {selected_port} is not available. Use --auto-port or choose another port.")
    try:
        paths = ConfigLoader().ensure_dirs()
        url = f"http://localhost:{selected_port}"
        (paths.reports_dir / "dashboard_url.txt").write_text(url, encoding="utf-8")
        (paths.reports_dir / "dashboard_port.json").write_text(json.dumps({"url": url, "port": selected_port, "host": host}, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        url = f"http://localhost:{selected_port}"
    console.print(f"[green]Starting dashboard:[/green] {url}")
    os.execvp("streamlit", ["streamlit", "run", str(app_path), "--server.address", host, "--server.port", str(selected_port)])


def _probe_url(url: str, timeout: float = 2.0) -> dict[str, object]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as res:
            body = res.read(2000).decode("utf-8", errors="replace")
            lowered = body.lower()
            return {
                "url": url,
                "ok": "internal server error" not in lowered,
                "status": getattr(res, "status", None),
                "contains_internal_server_error": "internal server error" in lowered,
                "contains_loto_harness_lab": "loto harness lab" in lowered,
                "body_snippet": body[:300],
            }
    except Exception as exc:
        return {"url": url, "ok": False, "error": f"{type(exc).__name__}: {exc}"}


@app.command("dashboard-diagnose")
def dashboard_diagnose(
    start_port: int = typer.Option(8520, help="first port to test"),
    host: str = typer.Option("0.0.0.0"),
    count: int = typer.Option(20, help="number of ports to inspect"),
    url: Optional[str] = typer.Option(None, help="URL to probe, e.g. http://localhost:8521"),
) -> None:
    """ダッシュボード起動前後に空きポート・主要ファイル・HTTP応答を診断する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    rows = []
    for p in range(start_port, start_port + count):
        rows.append({"port": p, "available": is_port_available(host, p), "probe": _probe_url(f"http://localhost:{p}") if not is_port_available(host, p) else None})
    saved_url_path = paths.reports_dir / "dashboard_url.txt"
    saved_url = saved_url_path.read_text(encoding="utf-8").strip() if saved_url_path.exists() else ""
    probes = []
    for candidate in [url, saved_url]:
        if candidate:
            probes.append(_probe_url(candidate))
            if not candidate.endswith("/_stcore/health"):
                probes.append(_probe_url(candidate.rstrip("/") + "/_stcore/health"))
    result = {
        "lab_dir": str(paths.lab_dir),
        "reports_dir": str(paths.reports_dir),
        "runs_dir": str(paths.runs_dir),
        "latest_monitor_snapshot": str(paths.reports_dir / "latest_monitor_snapshot.json"),
        "observability_report": str(paths.reports_dir / "observability_report.html"),
        "saved_dashboard_url": saved_url,
        "probes": probes,
        "ports": rows,
        "recommended_port": find_free_port(start_port, host=host, max_tries=count),
    }
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("cost-effect-analyze")
def cost_effect_analyze(
    limit: int = typer.Option(200, help="maximum recent runs to analyze"),
) -> None:
    """モデル別の効果・寄与率・コスト・傾向・リポジトリ文脈効果を分析する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    result = CostEffectAnalyzer(paths.runs_dir, paths.reports_dir).generate(limit=limit)
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("repo-effect-study")
def repo_effect_study(
    prompt: str = typer.Option("loto_forecast_project の品質リスク、改善優先度、必要なテストを結論から分析してください。", help="comparison prompt"),
    model: list[str] = typer.Option(["qwen3:latest"], help="Ollama model. Repeatable."),
    context_files: list[str] = typer.Option([], help="repository context files. Defaults to target README if omitted."),
    temperature: float = typer.Option(0.1),
    max_tokens: int = typer.Option(1536),
    no_execute: bool = typer.Option(False, "--no-execute", help="do not run models; only analyze existing runs"),
) -> None:
    """リポジトリ文脈あり/なしでモデルを実行し、寄与率・費用対効果を比較する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    selected_context = list(context_files) or [str(paths.target_project / "README.md")]
    created: list[dict] = []
    if not no_execute:
        runner = ModelEvidenceRunner()
        baseline_prompt = "[NO_REPOSITORY_CONTEXT]\n" + prompt
        context_prompt = "[WITH_REPOSITORY_CONTEXT]\n" + prompt
        created.append(runner.run(prompt=baseline_prompt, models=model, context_files=[], temperature=temperature, max_tokens=max_tokens, visualize=True))
        created.append(runner.run(prompt=context_prompt, models=model, context_files=selected_context, temperature=temperature, max_tokens=max_tokens, visualize=True))
    analysis = CostEffectAnalyzer(paths.runs_dir, paths.reports_dir).generate(limit=200)
    console.print_json(json.dumps({"created_runs": created, "analysis": analysis}, ensure_ascii=False))


def _dashboard_probe_ok(url: str) -> tuple[bool, dict[str, object]]:
    """Return whether dashboard looks healthy enough for browser capture."""
    main = _probe_url(url)
    health = _probe_url(url.rstrip("/") + "/_stcore/health")
    ok = bool(main.get("ok")) and bool(health.get("ok")) and not bool(main.get("contains_internal_server_error"))
    return ok, {"main": main, "health": health}


def _ensure_dashboard_for_capture(paths, url: str | None, start_port: int = 8530, host: str = "0.0.0.0") -> tuple[str, dict[str, object]]:
    """Find or start a healthy dashboard URL for capture-app-evidence.

    The dashboard command normally writes reports/dashboard_url.txt, but after a clean
    reinstall the file may not exist yet. This helper first probes the provided/saved
    URL, then common lab ports, and finally starts Streamlit in the background.
    """
    diagnostics: dict[str, object] = {"strategy": "reuse_or_autostart", "probes": []}
    saved_path = paths.reports_dir / "dashboard_url.txt"
    candidates: list[str] = []
    if url:
        candidates.append(url)
    if saved_path.exists():
        saved = saved_path.read_text(encoding="utf-8").strip()
        if saved:
            candidates.append(saved)
    for port in [8526, 8530, 8520, 8501, 8502, 8503, 8504, 8505]:
        candidates.append(f"http://localhost:{port}")
    # de-duplicate while preserving order
    seen: set[str] = set()
    unique_candidates = []
    for cand in candidates:
        if cand and cand not in seen:
            seen.add(cand)
            unique_candidates.append(cand)

    for cand in unique_candidates:
        ok, diag = _dashboard_probe_ok(cand)
        diagnostics["probes"].append({"url": cand, "ok": ok, "diagnostics": diag})
        if ok:
            paths.reports_dir.mkdir(parents=True, exist_ok=True)
            saved_path.write_text(cand, encoding="utf-8")
            (paths.reports_dir / "dashboard_port.json").write_text(
                json.dumps({"url": cand, "source": "auto_detected"}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            diagnostics["selected"] = cand
            diagnostics["started"] = False
            return cand, diagnostics

    selected_port = find_free_port(start_port, host=host, max_tries=100)
    app_path = Path(__file__).parent / "dashboard" / "app.py"
    paths.logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = paths.logs_dir / "dashboard_capture_autostart.log"
    streamlit_bin = shutil.which("streamlit") or "streamlit"
    with log_path.open("ab") as log_file:
        proc = subprocess.Popen(
            [streamlit_bin, "run", str(app_path), "--server.address", host, "--server.port", str(selected_port)],
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    started_url = f"http://localhost:{selected_port}"
    diagnostics["autostart"] = {"pid": proc.pid, "url": started_url, "log_path": str(log_path)}
    for _ in range(30):
        time.sleep(0.5)
        ok, diag = _dashboard_probe_ok(started_url)
        diagnostics["probes"].append({"url": started_url, "ok": ok, "diagnostics": diag})
        if ok:
            paths.reports_dir.mkdir(parents=True, exist_ok=True)
            saved_path.write_text(started_url, encoding="utf-8")
            (paths.reports_dir / "dashboard_port.json").write_text(
                json.dumps({"url": started_url, "port": selected_port, "host": host, "pid": proc.pid, "source": "capture_autostart"}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            diagnostics["selected"] = started_url
            diagnostics["started"] = True
            return started_url, diagnostics
    raise RuntimeError(f"dashboard autostart failed: {started_url}. See {log_path}")


def _write_latest_successful_capture(paths, run_id: str, result_dict: dict[str, object], target_url: str) -> None:
    latest = {
        "run_id": run_id,
        "url": target_url,
        "created_at": result_dict.get("ended_at"),
        "screenshots": result_dict.get("screenshots", []),
        "trace_zip_path": result_dict.get("trace_zip_path"),
        "manifest_path": result_dict.get("manifest_path"),
        "report_path": result_dict.get("report_path"),
    }
    paths.reports_dir.mkdir(parents=True, exist_ok=True)
    (paths.reports_dir / "latest_successful_capture.json").write_text(json.dumps(latest, ensure_ascii=False, indent=2), encoding="utf-8")
    shots = [str(x) for x in latest.get("screenshots") or []]
    if shots:
        (paths.reports_dir / "latest_successful_capture.txt").write_text(shots[-1], encoding="utf-8")



@app.command("capture-app-evidence")
def capture_app_evidence(
    url: Optional[str] = typer.Option(None, help="dashboard URL. Defaults to reports/dashboard_url.txt"),
    full_page: bool = typer.Option(True, "--full-page/--viewport-only", help="capture full page screenshot"),
    width: int = typer.Option(1600),
    height: int = typer.Option(1200),
    auto_diagnose: bool = typer.Option(True, "--auto-diagnose/--no-diagnose", help="run dashboard health probes before browser capture"),
) -> None:
    """起動中のWebApp画面を証跡としてスクリーンショット・HTML・trace保存する。"""
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    saved = paths.reports_dir / "dashboard_url.txt"
    target_url = url or (saved.read_text(encoding="utf-8").strip() if saved.exists() else "")
    diagnostics: dict[str, object] = {}
    if auto_diagnose:
        try:
            target_url, diagnostics = _ensure_dashboard_for_capture(paths, target_url or None, start_port=8530)
        except Exception as exc:
            console.print_json(json.dumps({
                "ok": False,
                "error": f"dashboard auto-diagnose/autostart failed: {type(exc).__name__}: {exc}",
                "url": target_url,
                "diagnostics": diagnostics,
                "hint": "Run manually: loto-harness dashboard --port 8530 --auto-port",
            }, ensure_ascii=False))
            raise typer.Exit(code=2)
    elif not target_url:
        console.print_json(json.dumps({"ok": False, "error": "dashboard URL not found. Run: loto-harness dashboard --auto-port"}, ensure_ascii=False))
        raise typer.Exit(code=2)
    store = RunArtifactStore(paths.runs_dir)
    run = store.create_run("app_screen_capture", str(paths.target_project), str(paths.lab_dir), "browser")
    try:
        result = BrowserRecorder(paths.runs_dir / run.run_id, run.run_id).record(
            target_url,
            [
                {"type": "goto", "url": target_url, "wait_until": "networkidle"},
                {"type": "wait", "ms": 1200, "capture": False},
                {"type": "screenshot", "name": "app_full_page", "full_page": full_page},
            ],
            viewport_width=width,
            viewport_height=height,
            record_trace=True,
            snapshot_html=True,
            full_page=full_page,
        )
        result_payload = result.to_dict()
        if diagnostics:
            result_payload["pre_capture_diagnostics"] = diagnostics
        store.write_json(run.run_id, "app_screen_capture.json", result_payload)
        store.update_run(
            run.run_id,
            status="passed" if result.ok else "failed",
            metrics={"browser_duration_seconds": result.duration_seconds, "browser_screenshot_count": len(result.screenshots)},
            artifacts=[p for p in [result.report_path, result.manifest_path, result.trace_zip_path, *result.screenshots] if p],
        )
        if result.ok:
            _write_latest_successful_capture(paths, run.run_id, result_payload, target_url)
        console.print_json(json.dumps({"run_id": run.run_id, **result_payload}, ensure_ascii=False))
        if not result.ok:
            raise typer.Exit(code=1)
    except PlaywrightUnavailableError as exc:
        store.write_json(run.run_id, "browser_error.json", {"error": str(exc), "diagnostics": playwright_diagnostics()})
        store.update_run(run.run_id, status="failed", metrics={"browser_error_count": 1})
        console.print_json(json.dumps({"run_id": run.run_id, "ok": False, "error": str(exc), "diagnostics": playwright_diagnostics()}, ensure_ascii=False))
        raise typer.Exit(code=2)


if __name__ == "__main__":
    app()
