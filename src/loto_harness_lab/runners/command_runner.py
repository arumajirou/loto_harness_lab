from __future__ import annotations

import shlex
import subprocess
import time
from pathlib import Path
from typing import Any

from loto_harness_lab.observability.trace_schema import CommandResult, utc_now_iso
from loto_harness_lab.safety.policy_engine import PolicyEngine


class CommandRunner:
    """安全検査付きで外部コマンドを実行する。"""

    def __init__(self, policy: PolicyEngine | None = None):
        self.policy = policy or PolicyEngine({})

    def run(
        self,
        command: list[str] | str,
        cwd: str | Path | None = None,
        timeout: int = 600,
        allow_blocked: bool = False,
        env: dict[str, str] | None = None,
    ) -> CommandResult:
        risk = self.policy.classify_command(command)
        cmd_list = shlex.split(command) if isinstance(command, str) else [str(x) for x in command]
        started = utc_now_iso()
        t0 = time.perf_counter()
        cwd_s = str(cwd or Path.cwd())
        if risk.blocked and not allow_blocked:
            return CommandResult(cmd_list, cwd_s, 126, started, utc_now_iso(), 0.0, "", "", True, risk.level, risk.reason)
        try:
            proc = subprocess.run(
                cmd_list,
                cwd=cwd_s,
                timeout=timeout,
                capture_output=True,
                text=True,
                env=env,
            )
            stdout = self.policy.redact(proc.stdout)
            stderr = self.policy.redact(proc.stderr)
            rc = proc.returncode
        except subprocess.TimeoutExpired as exc:
            stdout = self.policy.redact(exc.stdout or "")
            stderr = self.policy.redact((exc.stderr or "") + f"\nTIMEOUT after {timeout}s")
            rc = 124
        except FileNotFoundError as exc:
            stdout = ""
            stderr = str(exc)
            rc = 127
        ended = utc_now_iso()
        return CommandResult(cmd_list, cwd_s, rc, started, ended, round(time.perf_counter() - t0, 4), stdout, stderr, False, risk.level, risk.reason)
