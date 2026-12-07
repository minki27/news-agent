"""최종 체인(v5)을 한 번 돌리면서 단계마다 Claude에 넣은 입력과 받은 출력을 그대로 남겨요.
워크플로우 매뉴얼의 입출력 예시와 시연 자료로 써요.

    .venv/bin/python experiments/demo/trace.py A_jobs_report
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from news_agent.brief import run_chain
from news_agent.chain import Chain
from news_agent.claude_runner import make_runner

STEP_FILES = {"1_filter.md": "1 관련성 분류", "2_cluster.md": "2 이슈 묶기·중요도", "3_mood.md": "3 분위기 판단",
              "4_briefing.md": "4 한국어 브리핑", "5_verify.md": "5 자체 검증"}


def main(set_name: str) -> Path:
    settings = yaml.safe_load(Path("config/settings.yaml").read_text(encoding="utf-8"))["briefing"]
    glossary = yaml.safe_load(Path("config/glossary.yaml").read_text(encoding="utf-8"))
    prompts = {(Path("prompts") / f).read_text(encoding="utf-8"): name for f, name in STEP_FILES.items()}
    base_runner = make_runner(settings.get("model"), settings["step_timeout_sec"])
    calls = []

    def runner(system: str, user: str) -> dict:
        res = base_runner(system, user)
        calls.append({"step": prompts.get(system, "?"), "input": user, "output": res["text"],
                      "input_tokens": res.get("input_tokens"), "output_tokens": res.get("output_tokens"),
                      "duration_ms": res.get("duration_ms")})
        return res

    set_data = json.loads(Path(f"experiments/sets/{set_name}.json").read_text(encoding="utf-8"))
    out = run_chain(Chain(runner, Path("prompts")), set_data["articles"], active=[], previous=None,
                    glossary=glossary, verify=True, min_kept=1)
    path = Path(__file__).with_name(f"trace_{set_name}.json")
    path.write_text(json.dumps({"set": set_name, "model": settings.get("model"),
                                "at": datetime.now(timezone.utc).isoformat(), "passed": out.get("passed"),
                                "calls": calls}, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


if __name__ == "__main__":
    print(main(sys.argv[1] if len(sys.argv) > 1 else "A_jobs_report"))
