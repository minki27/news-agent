"""Claude Code를 헤드리스(-p)로 한 번 호출해요.

- Pro 구독으로 인증된 Claude Code를 써요. API 요금으로 넘어가지 않도록 ANTHROPIC_API_KEY는 지워요.
- 요약에는 도구가 필요 없어요. `--tools ""`로 도구를 하나도 주지 않아요. 기사 속 문장이 명령처럼
  실행될 수 없고, 도구 설명이 빠져서 호출당 입력이 약 29K → 2K 토큰으로 줄어요 (구독 사용량 절약).
- 프로젝트 설정(CLAUDE.md 등)이 섞이지 않게 빈 임시 폴더에서 실행해요.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile


class ClaudeError(RuntimeError):
    pass


def make_runner(model: str | None = None, timeout: int = 300, binary: str = "claude"):
    exe = shutil.which(binary)
    if exe is None:
        raise ClaudeError("claude 명령을 찾을 수 없어요. Claude Code를 설치해 주세요.")

    def run(system_prompt: str, user_input: str) -> dict:
        cmd = [exe, "-p", "--output-format", "json", "--system-prompt", system_prompt,
               "--tools", "", "--strict-mcp-config"]
        if model:
            cmd += ["--model", model]
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        with tempfile.TemporaryDirectory() as cwd:
            proc = subprocess.run(cmd, input=user_input, capture_output=True, text=True,
                                  timeout=timeout, cwd=cwd, env=env)
        try:
            out = json.loads(proc.stdout)
        except json.JSONDecodeError:
            raise ClaudeError(f"Claude Code 출력이 JSON이 아니에요 (exit {proc.returncode}): {(proc.stderr or proc.stdout)[:500]}")
        if out.get("is_error") or out.get("subtype") != "success":
            raise ClaudeError(f"Claude Code 오류: {str(out.get('result'))[:500]}")
        usage = out.get("usage", {})
        return {
            "text": out.get("result", ""),
            "duration_ms": out.get("duration_ms"),
            "input_tokens": usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0)
            + usage.get("cache_creation_input_tokens", 0),
            "output_tokens": usage.get("output_tokens", 0),
        }

    return run
