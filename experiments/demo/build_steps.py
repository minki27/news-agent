"""세트 A~C의 단계별 출력을 한 문서(steps.md)로 정리해요. 시연 결과 캡처용이에요.

    .venv/bin/python experiments/demo/build_steps.py

세트 A는 trace.py로 단계마다 입력·출력을 그대로 남긴 실행(trace_A_jobs_report.json)을 쓰고,
세트 B·C는 실험의 v5 첫 실행 기록(results/<세트>/v5/run1.json)을 써요.
"""

from __future__ import annotations

import json
from pathlib import Path

EXP = Path(__file__).resolve().parents[1]
OUT = Path(__file__).with_name("steps.md")
SETS = {"A_jobs_report": "세트 A: 12월 4일 고용보고서 발표 전후 (큰 이슈)",
        "B_weekday": "세트 B: 12월 1일 평범한 평일",
        "C_weekend": "세트 C: 추수감사절 연휴 주말 (조용한 시간)"}
DIR_KO = {"positive": "긍정", "negative": "부정", "mixed": "혼재", "neutral": "중립"}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def from_trace(set_name: str) -> dict | None:
    path = Path(__file__).with_name(f"trace_{set_name}.json")
    if not path.exists():
        return None
    calls = {c["step"][0]: c for c in load(path)["calls"]}
    first = lambda s: [c for c in load(path)["calls"] if c["step"].startswith(s)]
    filt = json.loads(calls["1"]["output"])
    briefs = first("4")
    verifies = first("5")
    return {"source": f"`demo/{path.name}` (단계마다 입력·출력 전체 기록)",
            "kept": [k["id"] for k in filt["kept"]], "dropped": filt["dropped"],
            "issues": json.loads(calls["2"]["output"])["issues"], "mood": json.loads(calls["3"]["output"]),
            "briefing": json.loads(briefs[-1]["output"]),
            "verify_rounds": [json.loads(v["output"])["problems"] for v in verifies],
            "tokens": sum(c["input_tokens"] or 0 for c in load(path)["calls"]), "calls": len(calls)}


def from_record(set_name: str) -> dict:
    path = EXP / "results" / set_name / "v5" / "run1.json"
    r = load(path)
    return {"source": f"`results/{set_name}/v5/run1.json` (실험 실행 기록)", "kept": r["kept"], "dropped": None,
            "issues": r["issues"], "mood": r["mood"], "briefing": r["briefing"], "verify_rounds": r["verify_rounds"],
            "tokens": sum(s.get("input_tokens") or 0 for s in r["steps"]), "calls": len(r["steps"])}


def section(set_name: str, title: str) -> list[str]:
    data = load(EXP / "sets" / f"{set_name}.json")
    by_id = {a["id"]: a for a in data["articles"]}
    d = from_trace(set_name) or from_record(set_name)
    lines = [f"## {title}", "", f"출처: {d['source']} · Claude 호출 {d['calls']}번 · 입력 토큰 {d['tokens']:,}", ""]

    kept = set(d["kept"])
    lines += [f"### [1] 관련성 분류: 기사 {len(data['articles'])}건 중 {len(kept)}건 남김", ""]
    if d["dropped"]:
        lines += ["| 뺀 기사 | 이유 |", "|---|---|"]
        lines += [f"| {by_id[x['id']]['title']} | {x.get('reason', '')} |" for x in d["dropped"] if x["id"] in by_id]
    else:
        dropped = [a for a in data["articles"] if a["id"] not in kept]
        lines += ["뺀 기사:", ""] + [f"- {a['title']}" for a in dropped]
    lines.append("")

    lines += [f"### [2] 이슈 묶기·중요도: 이슈 {len(d['issues'])}개", "", "| 중요도 | 방향 | 이슈 | 기사 수 |", "|---|---|---|---|"]
    for i in sorted(d["issues"], key=lambda i: -i["importance"]):
        lines.append(f"| {i['importance']} | {DIR_KO.get(i['direction'], i['direction'])} | {i['title_ko']} | {len(i['article_ids'])} |")
    lines.append("")

    m = d["mood"]
    lines += [f"### [3] 분위기 판단 (CoT): **{m['label']}** (확신 {m.get('confidence')})", "",
              f"- 긍정 근거 {len(m.get('evidence_for', []))}개, 부정 근거 {len(m.get('evidence_against', []))}개",
              f"- 무게 비교: {m.get('weighing', '')}", ""]

    b = d["briefing"]
    lines += ["### [4] 한국어 브리핑", "", f"> **{b['headline']}**", ""]
    lines += [f"- {r}" for r in b.get("mood_reasons", [])]
    lines += ["", "주요 이슈: " + " / ".join(t["title"] for t in b["top_issues"]), ""]

    lines += ["### [5] 자체 검증", ""]
    for n, probs in enumerate(d["verify_rounds"], 1):
        lines.append(f"- {n}차 검증: " + ("통과" if not probs else f"문제 {len(probs)}건"))
        lines += [f"  - [{p.get('type')}] {p.get('detail')}" for p in probs]
    lines.append("")
    return lines


def main() -> Path:
    lines = ["# 시연: 세트별 단계 출력", "",
             "최종 체인(v5)이 같은 기사 묶음을 다섯 단계에 걸쳐 어떻게 바꾸는지 보여줘요. "
             "프롬프트 전문은 [../prompts.md](../prompts.md), 단계 설명은 [../../WORKFLOW.md](../../WORKFLOW.md)에 있어요.", "",
             "웹사이트 화면: [홈](screens/1_home.png), [브리핑 자세히 보기](screens/2_detail_jobs_report.png), "
             "[휴대폰 홈](screens/3_mobile_home.png), [휴대폰 자세히 보기](screens/4_mobile_detail.png), [다크 모드](screens/1_home_dark.png)", ""]
    for name, title in SETS.items():
        lines += section(name, title)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(main())
