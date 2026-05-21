from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class ConfigError(RuntimeError):
    """設定読み込みに失敗した場合の例外。"""


class ConfigDict(dict):
    """dictをドット記法で読める軽量ラッパー。"""

    def __init__(self, value: dict[str, Any] | None = None):
        super().__init__()
        for key, item in (value or {}).items():
            self[key] = ConfigDict(item) if isinstance(item, dict) else item

    def __getattr__(self, key: str) -> Any:
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, value in self.items():
            out[key] = value.to_dict() if isinstance(value, ConfigDict) else value
        return out


@dataclass(frozen=True)
class LabPaths:
    """ラボと対象プロジェクトの主要パス。"""

    lab_dir: Path
    target_project: Path
    runs_dir: Path
    logs_dir: Path
    reports_dir: Path
    mlruns_dir: Path
    quarantine_dir: Path


class ConfigLoader:
    """YAML設定ファイルを読み込む。

    Args:
        lab_dir: `loto_harness_lab` のルート。未指定なら環境変数またはカレントから推定。
    """

    def __init__(self, lab_dir: str | Path | None = None):
        inferred = lab_dir or os.environ.get("LOTO_HARNESS_HOME") or self._find_lab_dir()
        self.lab_dir = Path(inferred).expanduser().resolve()
        self.config_dir = self.lab_dir / "config"

    def _find_lab_dir(self) -> Path:
        p = Path.cwd().resolve()
        for candidate in [p, *p.parents]:
            if (candidate / "config" / "lab.yaml").exists():
                return candidate
        return Path.cwd().resolve()

    def load_yaml(self, name: str) -> ConfigDict:
        path = self.config_dir / name
        if not path.exists():
            raise ConfigError(f"設定ファイルが見つかりません: {path}")
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return ConfigDict(data)

    def load_all(self) -> ConfigDict:
        merged: dict[str, Any] = {}
        for name in [
            "lab.yaml",
            "target_project.yaml",
            "policy.yaml",
            "models.yaml",
            "context_budget.yaml",
            "eval_suites.yaml",
            "metrics.yaml",
            "prompts.yaml",
            "dashboards.yaml",
            "research_sources.yaml",
        ]:
            if (self.config_dir / name).exists():
                self._deep_update(merged, self.load_yaml(name).to_dict())
        return ConfigDict(merged)

    def paths(self) -> LabPaths:
        cfg = self.load_all()
        lab_dir = Path(os.environ.get("LOTO_HARNESS_HOME", cfg.lab.lab_dir)).expanduser()
        target = Path(os.environ.get("LOTO_TARGET_PROJECT", cfg.lab.target_project)).expanduser()
        storage = cfg.storage
        return LabPaths(
            lab_dir=lab_dir,
            target_project=target,
            runs_dir=Path(storage.runs_dir),
            logs_dir=Path(storage.logs_dir),
            reports_dir=Path(storage.reports_dir),
            mlruns_dir=Path(storage.mlruns_dir),
            quarantine_dir=Path(storage.quarantine_dir),
        )

    def ensure_dirs(self) -> LabPaths:
        paths = self.paths()
        for p in [paths.runs_dir, paths.logs_dir, paths.reports_dir, paths.mlruns_dir, paths.quarantine_dir]:
            p.mkdir(parents=True, exist_ok=True)
        return paths

    @staticmethod
    def _deep_update(base: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
        for k, v in new.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                ConfigLoader._deep_update(base[k], v)
            else:
                base[k] = v
        return base
