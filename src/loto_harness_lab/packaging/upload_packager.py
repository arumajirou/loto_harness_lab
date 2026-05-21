from __future__ import annotations

import hashlib
import json
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from loto_harness_lab.config_loader import LabPaths
from loto_harness_lab.safety.secrets_redactor import SecretsRedactor

TEXT_SUFFIXES = {
    ".md",
    ".txt",
    ".json",
    ".jsonl",
    ".yaml",
    ".yml",
    ".toml",
    ".csv",
    ".tsv",
    ".py",
    ".sh",
    ".ps1",
    ".cmd",
    ".html",
    ".log",
    ".sql",
}

DEFAULT_EXCLUDE_PARTS = {
    ".git",
    ".venv",
    "node_modules",
    ".mypy_cache",
    ".pytest_cache",
    "__pycache__",
    ".ruff_cache",
}

DEFAULT_EXCLUDE_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".sqlite",
    ".db",
    ".Identifier",
}


@dataclass
class PackagedFile:
    """A file that was included in the upload package."""

    source: str
    archive_path: str
    size_bytes: int
    sha256: str
    redacted: bool = False


@dataclass
class SkippedFile:
    """A file that was intentionally skipped."""

    source: str
    reason: str
    size_bytes: int = 0


@dataclass
class UploadPackageResult:
    """Result metadata for an upload package."""

    zip_path: str
    created_at: str
    run_ids: list[str]
    included_files: list[PackagedFile] = field(default_factory=list)
    skipped_files: list[SkippedFile] = field(default_factory=list)
    total_uncompressed_bytes: int = 0

    def to_dict(self) -> dict:
        data = asdict(self)
        data["included_files"] = [asdict(x) for x in self.included_files]
        data["skipped_files"] = [asdict(x) for x in self.skipped_files]
        return data


class UploadPackager:
    """Create a compact, redacted ZIP for browser LLM upload.

    The package is optimized for manual upload to ChatGPT/Gemini/Claude-like
    browser models. It includes selected run artifacts, reports, config files,
    and a prompt template while excluding caches, virtual environments, DB files,
    and large binaries.
    """

    def __init__(self, paths: LabPaths, redactor: SecretsRedactor | None = None):
        self.paths = paths
        self.redactor = redactor or SecretsRedactor()
        self.lab_dir = paths.lab_dir.resolve()
        self.runs_dir = paths.runs_dir.resolve()
        self.reports_dir = paths.reports_dir.resolve()
        self.logs_dir = paths.logs_dir.resolve()
        self.config_dir = self.lab_dir / "config"
        self.docs_dir = self.lab_dir / "docs"
        self.exports_dir = self.lab_dir / "exports"

    def latest_run_id(self) -> str | None:
        latest = self.runs_dir / "latest"
        if not latest.exists():
            return None
        value = latest.read_text(encoding="utf-8", errors="ignore").strip()
        return value or None

    def resolve_run_ids(
        self,
        run_ids: Iterable[str] | None = None,
        *,
        latest: bool = False,
        all_runs: bool = False,
        limit: int = 20,
    ) -> list[str]:
        explicit = [x for x in (run_ids or []) if x]
        if explicit:
            return explicit
        if all_runs:
            dirs = [p for p in self.runs_dir.iterdir() if p.is_dir() and p.name != "latest"] if self.runs_dir.exists() else []
            dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            return [p.name for p in dirs[:limit]]
        if latest:
            value = self.latest_run_id()
            return [value] if value else []
        value = self.latest_run_id()
        return [value] if value else []

    def _read_json(self, path: Path) -> dict:
        try:
            return json.loads(path.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            return {}

    def _has_internal_server_error(self, run_dir: Path) -> bool:
        patterns = ["internal server error", "streamlitapiexception", "traceback"]
        for rel in ["app_screen_capture.json", "browser_error.json", "browser_recording.json", "browser_screenshots.json"]:
            path = run_dir / rel
            if path.exists():
                text = path.read_text(encoding="utf-8", errors="ignore").lower()
                if any(p in text for p in patterns):
                    return True
        for html in run_dir.rglob("html/*.html"):
            text = html.read_text(encoding="utf-8", errors="ignore").lower()
            if any(p in text for p in patterns):
                return True
        return False

    def _is_failed_browser_run(self, run_id: str) -> bool:
        run_dir = self.runs_dir / run_id
        record = self._read_json(run_dir / "run_record.json")
        task = str(record.get("task") or "")
        status = str(record.get("status") or "")
        browserish = task in {"app_screen_capture", "browser_record", "browser_screenshot"} or (run_dir / "app_screen_capture.json").exists() or (run_dir / "browser_error.json").exists()
        return browserish and (status == "failed" or (run_dir / "browser_error.json").exists() or self._has_internal_server_error(run_dir))

    def filter_run_ids(
        self,
        run_ids: list[str],
        *,
        exclude_failed_browser: bool = False,
    ) -> tuple[list[str], list[SkippedFile]]:
        skipped: list[SkippedFile] = []
        if not exclude_failed_browser:
            return run_ids, skipped
        kept: list[str] = []
        for rid in run_ids:
            if self._is_failed_browser_run(rid):
                skipped.append(SkippedFile(str(self.runs_dir / rid), "excluded failed browser run"))
            else:
                kept.append(rid)
        return kept, skipped

    def create_package(
        self,
        *,
        run_ids: Iterable[str] | None = None,
        latest: bool = False,
        all_runs: bool = False,
        output_dir: str | Path | None = None,
        name_prefix: str = "browser_model_upload",
        include_config: bool = True,
        include_docs: bool = True,
        include_reports: bool = True,
        include_logs: bool = False,
        include_target_manifest: bool = True,
        max_file_mb: int = 10,
        max_total_mb: int = 200,
        all_runs_limit: int = 20,
        exclude_failed_browser: bool = False,
    ) -> UploadPackageResult:
        raw_run_ids = self.resolve_run_ids(
            run_ids,
            latest=latest,
            all_runs=all_runs,
            limit=all_runs_limit,
        )
        selected_run_ids, excluded_run_skips = self.filter_run_ids(raw_run_ids, exclude_failed_browser=exclude_failed_browser)
        created_at = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_dir = Path(output_dir).expanduser() if output_dir else self.exports_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        zip_path = out_dir / f"{name_prefix}_{created_at}.zip"

        result = UploadPackageResult(
            zip_path=str(zip_path),
            created_at=datetime.now(timezone.utc).isoformat(),
            run_ids=selected_run_ids,
        )
        result.skipped_files.extend(excluded_run_skips)
        max_file_bytes = int(max_file_mb * 1024 * 1024)
        max_total_bytes = int(max_total_mb * 1024 * 1024)

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            self._write_generated_files(zf, result, selected_run_ids)

            if include_config:
                self._add_tree(zf, self.config_dir, "config", result, max_file_bytes, max_total_bytes)
            if include_docs:
                self._add_tree(zf, self.docs_dir, "docs", result, max_file_bytes, max_total_bytes)
            if include_reports:
                self._add_tree(zf, self.reports_dir, "reports", result, max_file_bytes, max_total_bytes)
            if include_logs:
                self._add_tree(zf, self.logs_dir, "logs", result, max_file_bytes, max_total_bytes)
            for run_id in selected_run_ids:
                run_dir = self.runs_dir / run_id
                if run_dir.exists():
                    self._add_tree(zf, run_dir, f"runs/{run_id}", result, max_file_bytes, max_total_bytes)
                else:
                    result.skipped_files.append(SkippedFile(str(run_dir), "run directory not found"))
            if include_target_manifest:
                self._add_target_manifest(zf, result)

            # Write final manifest at the end, after collecting all included files.
            zf.writestr("MANIFEST.json", json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
            zf.writestr("CHECKSUMS.sha256", self._render_checksums(result))

        return result

    def _write_generated_files(self, zf: zipfile.ZipFile, result: UploadPackageResult, run_ids: list[str]) -> None:
        summary = self._render_upload_summary(run_ids)
        prompt = self._render_browser_prompt(run_ids)
        for archive_path, text in {
            "UPLOAD_SUMMARY.md": summary,
            "PROMPT_FOR_BROWSER_MODEL.md": prompt,
        }.items():
            encoded = text.encode("utf-8")
            digest = hashlib.sha256(encoded).hexdigest()
            zf.writestr(archive_path, text)
            result.included_files.append(
                PackagedFile(
                    source="<generated>",
                    archive_path=archive_path,
                    size_bytes=len(encoded),
                    sha256=digest,
                    redacted=False,
                )
            )
            result.total_uncompressed_bytes += len(encoded)

    def _render_upload_summary(self, run_ids: list[str]) -> str:
        return f"""# Loto Harness Browser Upload Package

このZIPは、ChatGPT / Gemini / Claude などのブラウザ上のモデルへアップロードし、`loto_forecast_project` の開発・運用・予測実験・ハーネス改善をレビューしてもらうための圧縮パッケージです。

## 含まれる主な情報

- 選択された run artifacts: `{', '.join(run_ids) if run_ids else 'なし'}`
- ハーネス設定: `config/*.yaml`
- 設計・運用資料: `docs/*.md`
- レポート: `reports/` と `runs/<run_id>/report.md`
- 観測性データ: `reports/run_index.csv`, `metrics_timeseries.csv`, `realtime_metrics.jsonl`, `observability_report.html`
- 深層証跡分析: `reports/evidence_cockpit/` の evidence_matrix / model comparison / screenshot gallery / Sankey graph
- ブラウザ操作記録: `runs/<run_id>/browser_recordings/` の screenshot PNG / HTML snapshot / trace.zip
- 対象プロジェクトの軽量manifest: `target_project_manifest.json`
- アップロード先モデル用の依頼文: `PROMPT_FOR_BROWSER_MODEL.md`

## 安全処理

- `.venv`, `.git`, `node_modules`, `__pycache__`, `.mypy_cache`, `.pytest_cache` は除外しています。
- `.sqlite`, `.db`, `.pyc`, `Zone.Identifier` 相当は除外しています。
- テキスト系ファイルは API key / password / token / secret / PostgreSQL接続URLらしき文字列をマスクしています。
- `--exclude-failed-browser` 使用時は Internal Server Error 等の失敗ブラウザrunを除外します。

## 推奨する使い方

1. このZIPをブラウザモデルへアップロードします。
2. `PROMPT_FOR_BROWSER_MODEL.md` の内容を貼り付けます。
3. モデルに「品質リスク」「改善優先度」「次の実装タスク」「評価観点」を分析させます。
"""

    def _render_browser_prompt(self, run_ids: list[str]) -> str:
        return f"""あなたは `loto_forecast_project` の外部レビュー担当AIです。
添付ZIP内のハーネス実行結果、設定、レポート、manifestを読み、以下を日本語で結論から分析してください。

## 対象run
{', '.join(run_ids) if run_ids else '- runが選択されていません。設定・docs・manifestを中心に確認してください。'}

## 分析してほしいこと

1. 現在の品質リスク
2. 精度分析・予測実験の改善余地
3. ハーネスエンジニアリング上の改善点
4. コンテキストエンジニアリング上の改善点
5. プロンプトエンジニアリング上の改善点
6. ログ・トレース・メトリクス設計の不足
7. `run_index.csv`, `metrics_timeseries.csv`, `realtime_metrics.jsonl` から見える傾向
8. `browser_recordings` のスクリーンショットから見えるUI/UX問題、画面遷移問題、監視画面の不足
9. 次に実装すべきタスクを優先度順に10個
10. 危険操作・DB破壊・Secrets漏洩の可能性
11. 追加すべきテスト
12. 経営者・研究者・開発者向けの短い要約

## 出力形式

- 結論
- 重要リスクTOP5
- 改善タスク表
- 追加で確認すべきファイル
- 次回ハーネス実行コマンド案
"""

    def _add_tree(
        self,
        zf: zipfile.ZipFile,
        root: Path,
        archive_root: str,
        result: UploadPackageResult,
        max_file_bytes: int,
        max_total_bytes: int,
    ) -> None:
        if not root.exists():
            result.skipped_files.append(SkippedFile(str(root), "directory not found"))
            return
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel_parts = set(path.relative_to(root).parts)
            if rel_parts & DEFAULT_EXCLUDE_PARTS:
                result.skipped_files.append(SkippedFile(str(path), "excluded cache or environment path"))
                continue
            if path.suffix in DEFAULT_EXCLUDE_SUFFIXES:
                result.skipped_files.append(SkippedFile(str(path), f"excluded suffix {path.suffix}"))
                continue
            try:
                size = path.stat().st_size
            except OSError:
                result.skipped_files.append(SkippedFile(str(path), "stat failed"))
                continue
            if size > max_file_bytes:
                result.skipped_files.append(SkippedFile(str(path), "file too large", size))
                continue
            if result.total_uncompressed_bytes + size > max_total_bytes:
                result.skipped_files.append(SkippedFile(str(path), "package size budget exceeded", size))
                continue
            archive_path = f"{archive_root}/{path.relative_to(root).as_posix()}"
            self._add_file(zf, path, archive_path, result)

    def _add_file(
        self,
        zf: zipfile.ZipFile,
        path: Path,
        archive_path: str,
        result: UploadPackageResult,
    ) -> None:
        redacted = False
        if path.suffix in TEXT_SUFFIXES:
            text = path.read_text(encoding="utf-8", errors="replace")
            new_text = self.redactor.redact(text)
            redacted = new_text != text
            data = new_text.encode("utf-8")
            zf.writestr(archive_path, data)
        else:
            data = path.read_bytes()
            zf.writestr(archive_path, data)
        result.included_files.append(
            PackagedFile(
                source=str(path),
                archive_path=archive_path,
                size_bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
                redacted=redacted,
            )
        )
        result.total_uncompressed_bytes += len(data)

    def _add_target_manifest(self, zf: zipfile.ZipFile, result: UploadPackageResult, max_files: int = 5000) -> None:
        target = self.paths.target_project
        entries: list[dict[str, object]] = []
        if target.exists():
            for path in sorted(target.rglob("*")):
                if len(entries) >= max_files:
                    break
                if not path.is_file():
                    continue
                rel = path.relative_to(target).as_posix()
                parts = set(Path(rel).parts)
                if parts & DEFAULT_EXCLUDE_PARTS:
                    continue
                if path.suffix in DEFAULT_EXCLUDE_SUFFIXES:
                    continue
                try:
                    size = path.stat().st_size
                except OSError:
                    continue
                entries.append({"path": rel, "suffix": path.suffix or "<none>", "size_bytes": size})
        payload = {
            "target_project": str(target),
            "file_count": len(entries),
            "files": entries,
        }
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        zf.writestr("target_project_manifest.json", data)
        result.included_files.append(
            PackagedFile(
                source=str(target),
                archive_path="target_project_manifest.json",
                size_bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
                redacted=False,
            )
        )
        result.total_uncompressed_bytes += len(data)

    @staticmethod
    def _render_checksums(result: UploadPackageResult) -> str:
        return "\n".join(f"{x.sha256}  {x.archive_path}" for x in result.included_files) + "\n"
