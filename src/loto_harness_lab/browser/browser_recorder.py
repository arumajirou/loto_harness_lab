from __future__ import annotations

import base64
import json
import shutil
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


class BrowserRecorderError(RuntimeError):
    """ブラウザ操作・記録に失敗した場合の例外。"""


class PlaywrightUnavailableError(BrowserRecorderError):
    """Playwright が利用できない場合の例外。"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_name(value: str, fallback: str = "page") -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in value.strip())
    cleaned = cleaned.strip("_")
    return (cleaned or fallback)[:80]




def _detect_page_error(text: str, html: str = "") -> str | None:
    """ブラウザ上に出た代表的なサーバー/アプリエラーを検出する。"""
    haystack = f"{text}\n{html}".lower()
    patterns = [
        "internal server error",
        "traceback",
        "streamlitapiexception",
        "uncaught app exception",
        "500 internal",
        "keyerror",
        "modulenotfounderror",
        "attributeerror",
    ]
    for pattern in patterns:
        if pattern in haystack:
            snippet = (text or html).strip().replace("\n", " ")[:500]
            return f"Detected page error pattern '{pattern}': {snippet}"
    return None

def _try_import_playwright():
    try:
        from playwright.sync_api import Error as PlaywrightError  # type: ignore
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError  # type: ignore
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on optional extra
        raise PlaywrightUnavailableError(
            "Playwright がインストールされていません。\n"
            "次を実行してください: uv sync --extra browser && uv run playwright install chromium\n"
            "Ubuntu/WSLで依存が不足する場合: uv run playwright install-deps chromium"
        ) from exc
    return sync_playwright, PlaywrightError, PlaywrightTimeoutError


@dataclass
class BrowserActionResult:
    index: int
    action: str
    ok: bool
    started_at: str
    ended_at: str
    duration_seconds: float
    screenshot_path: str | None = None
    html_path: str | None = None
    error: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "action": self.action,
            "ok": self.ok,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "duration_seconds": self.duration_seconds,
            "screenshot_path": self.screenshot_path,
            "html_path": self.html_path,
            "error": self.error,
            "details": self.details,
        }


@dataclass
class BrowserSessionResult:
    ok: bool
    run_id: str
    url: str
    output_dir: str
    started_at: str
    ended_at: str
    duration_seconds: float
    actions: list[BrowserActionResult]
    screenshots: list[str]
    video_path: str | None = None
    trace_zip_path: str | None = None
    report_path: str | None = None
    manifest_path: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "run_id": self.run_id,
            "url": self.url,
            "output_dir": self.output_dir,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "duration_seconds": self.duration_seconds,
            "actions": [a.to_dict() for a in self.actions],
            "screenshots": self.screenshots,
            "video_path": self.video_path,
            "trace_zip_path": self.trace_zip_path,
            "report_path": self.report_path,
            "manifest_path": self.manifest_path,
            "error": self.error,
        }


DEFAULT_ACTIONS = [
    {"type": "goto"},
    {"type": "wait", "ms": 1000},
    {"type": "screenshot", "name": "initial"},
]


class BrowserRecorder:
    """Playwrightでブラウザを操作し、スクリーンショット・HTML・traceをrun配下に保存する。"""

    def __init__(self, output_dir: str | Path, run_id: str):
        self.output_dir = Path(output_dir)
        self.run_id = run_id
        self.session_dir = self.output_dir / "browser_recordings" / run_id
        self.screenshot_dir = self.session_dir / "screenshots"
        self.html_dir = self.session_dir / "html"
        self.video_dir = self.session_dir / "videos"
        self.trace_dir = self.session_dir / "traces"
        for d in [self.screenshot_dir, self.html_dir, self.video_dir, self.trace_dir]:
            d.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def load_actions(actions_json: str | None = None, actions_file: str | None = None) -> list[dict[str, Any]]:
        if actions_file:
            text = Path(actions_file).read_text(encoding="utf-8")
            data = json.loads(text)
        elif actions_json:
            data = json.loads(actions_json)
        else:
            data = list(DEFAULT_ACTIONS)
        if not isinstance(data, list):
            raise BrowserRecorderError("actions は JSON list で指定してください。")
        return [dict(item) for item in data]

    def record(
        self,
        url: str,
        actions: Iterable[dict[str, Any]] | None = None,
        *,
        browser: str = "chromium",
        headless: bool = True,
        viewport_width: int = 1440,
        viewport_height: int = 1000,
        timeout_ms: int = 15000,
        full_page: bool = True,
        record_video: bool = False,
        record_trace: bool = True,
        snapshot_html: bool = True,
        slow_mo_ms: int = 0,
    ) -> BrowserSessionResult:
        sync_playwright, PlaywrightError, PlaywrightTimeoutError = _try_import_playwright()
        started_at = _utc_now()
        start = time.perf_counter()
        action_results: list[BrowserActionResult] = []
        screenshots: list[str] = []
        trace_zip: Path | None = None
        video_path: Path | None = None
        session_error: str | None = None

        plan = list(actions or DEFAULT_ACTIONS)
        if not plan or plan[0].get("type") != "goto":
            plan = [{"type": "goto", "url": url}, *plan]
        else:
            plan[0].setdefault("url", url)

        try:
            with sync_playwright() as pw:  # pragma: no cover - requires browser runtime
                browser_type = getattr(pw, browser)
                launch_kwargs: dict[str, Any] = {"headless": headless}
                if slow_mo_ms:
                    launch_kwargs["slow_mo"] = slow_mo_ms
                br = browser_type.launch(**launch_kwargs)
                context_kwargs: dict[str, Any] = {
                    "viewport": {"width": viewport_width, "height": viewport_height},
                    "ignore_https_errors": True,
                }
                if record_video:
                    context_kwargs["record_video_dir"] = str(self.video_dir)
                    context_kwargs["record_video_size"] = {"width": viewport_width, "height": viewport_height}
                context = br.new_context(**context_kwargs)
                context.set_default_timeout(timeout_ms)
                if record_trace:
                    context.tracing.start(screenshots=True, snapshots=True, sources=True)
                page = context.new_page()

                for idx, action in enumerate(plan):
                    ar = self._perform_action(
                        idx,
                        action,
                        page,
                        base_url=url,
                        full_page=full_page,
                        snapshot_html=snapshot_html,
                    )
                    action_results.append(ar)
                    if ar.screenshot_path:
                        screenshots.append(ar.screenshot_path)

                if record_trace:
                    trace_zip = self.trace_dir / "trace.zip"
                    context.tracing.stop(path=str(trace_zip))
                if record_video and page.video:
                    try:
                        video_path = Path(page.video.path())
                    except Exception:
                        video_path = None
                context.close()
                br.close()
        except (PlaywrightError, PlaywrightTimeoutError, Exception) as exc:
            session_error = f"{type(exc).__name__}: {exc}"

        ended_at = _utc_now()
        duration = round(time.perf_counter() - start, 4)
        ok = session_error is None and all(a.ok for a in action_results)
        result = BrowserSessionResult(
            ok=ok,
            run_id=self.run_id,
            url=url,
            output_dir=str(self.session_dir),
            started_at=started_at,
            ended_at=ended_at,
            duration_seconds=duration,
            actions=action_results,
            screenshots=screenshots,
            video_path=str(video_path) if video_path else None,
            trace_zip_path=str(trace_zip) if trace_zip else None,
            error=session_error,
        )
        result.manifest_path = str(self._write_manifest(result))
        result.report_path = str(self._write_report(result))
        return result

    def _perform_action(self, idx: int, action: dict[str, Any], page: Any, *, base_url: str, full_page: bool, snapshot_html: bool) -> BrowserActionResult:
        kind = str(action.get("type", "screenshot"))
        started_at = _utc_now()
        start = time.perf_counter()
        screenshot_path: Path | None = None
        html_path: Path | None = None
        error: str | None = None
        details: dict[str, Any] = {k: v for k, v in action.items() if k not in {"password", "secret", "token"}}
        try:  # pragma: no cover - requires browser runtime
            if kind == "goto":
                page.goto(str(action.get("url") or base_url), wait_until=str(action.get("wait_until", "networkidle")))
            elif kind == "click":
                page.click(str(action["selector"]))
            elif kind == "fill":
                page.fill(str(action["selector"]), str(action.get("value", "")))
            elif kind == "press":
                page.press(str(action["selector"]), str(action.get("key", "Enter")))
            elif kind == "wait_for_selector":
                page.wait_for_selector(str(action["selector"]))
            elif kind == "wait":
                page.wait_for_timeout(int(action.get("ms", 1000)))
            elif kind == "evaluate":
                page.evaluate(str(action["script"]))
            elif kind == "scroll":
                x = int(action.get("x", 0))
                y = int(action.get("y", 1000))
                page.mouse.wheel(x, y)
            elif kind == "screenshot":
                pass
            else:
                raise BrowserRecorderError(f"未対応のbrowser actionです: {kind}")
            capture = bool(action.get("capture", True)) or kind == "screenshot"
            if capture:
                name = _safe_name(str(action.get("name") or f"{idx:03d}_{kind}"))
                screenshot_path = self.screenshot_dir / f"{idx:03d}_{name}.png"
                action_full_page = bool(action.get("full_page", full_page))
                page.screenshot(path=str(screenshot_path), full_page=action_full_page)
                details["full_page"] = action_full_page
                details["viewport"] = page.viewport_size
                page_text = ""
                page_html = ""
                try:
                    page_text = page.locator("body").inner_text(timeout=1000)
                    details["page_text_snippet"] = page_text.strip()[:500]
                    details["page_title"] = page.title()
                    details["current_url"] = page.url
                except Exception:
                    page_text = ""
                if snapshot_html:
                    html_path = self.html_dir / f"{idx:03d}_{name}.html"
                    page_html = page.content()
                    html_path.write_text(page_html, encoding="utf-8")
                detected = _detect_page_error(page_text, page_html)
                if detected:
                    error = detected
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            try:
                name = _safe_name(f"{idx:03d}_{kind}_error")
                screenshot_path = self.screenshot_dir / f"{name}.png"
                page.screenshot(path=str(screenshot_path), full_page=full_page)
            except Exception:
                screenshot_path = None
        ended_at = _utc_now()
        return BrowserActionResult(
            index=idx,
            action=kind,
            ok=error is None,
            started_at=started_at,
            ended_at=ended_at,
            duration_seconds=round(time.perf_counter() - start, 4),
            screenshot_path=str(screenshot_path) if screenshot_path else None,
            html_path=str(html_path) if html_path else None,
            error=error,
            details=details,
        )

    def _write_manifest(self, result: BrowserSessionResult) -> Path:
        path = self.session_dir / "browser_recording_manifest.json"
        path.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def _write_report(self, result: BrowserSessionResult) -> Path:
        path = self.session_dir / "browser_recording_report.md"
        lines = [
            "# Browser Recording Report",
            "",
            f"- run_id: `{result.run_id}`",
            f"- url: {result.url}",
            f"- ok: {result.ok}",
            f"- duration_seconds: {result.duration_seconds}",
            f"- screenshots: {len(result.screenshots)}",
            f"- trace_zip: {result.trace_zip_path or ''}",
            f"- error: {result.error or ''}",
            "",
            "## Actions",
            "",
        ]
        for a in result.actions:
            lines.append(f"- {a.index}: {a.action} ok={a.ok} duration={a.duration_seconds}s screenshot={a.screenshot_path or ''} error={a.error or ''}")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path


def playwright_diagnostics() -> dict[str, Any]:
    """Playwright実行環境の簡易診断。"""
    available = True
    error = ""
    try:
        _try_import_playwright()
    except Exception as exc:
        available = False
        error = str(exc)
    return {
        "playwright_python_available": available,
        "playwright_cli": shutil.which("playwright") or shutil.which("uv"),
        "chromium_install_hint": "uv sync --extra browser && uv run playwright install chromium",
        "linux_deps_hint": "uv run playwright install-deps chromium",
        "error": error,
    }
