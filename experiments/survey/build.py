"""유용성 평가 질문지를 만들어요.

    .venv/bin/python experiments/survey/build.py           # experiments/survey/index.html 생성
    .venv/bin/python experiments/survey/build.py import codes.txt   # 응답 코드를 scoring.csv에 반영

세트 A·B에서 버전마다 처음 성공한 실행 하나를 골라, 버전 이름을 가리고 응답자마다 순서를 섞어 보여줘요.
응답자는 마지막에 나오는 결과 코드를 복사해서 보내고, import로 모아 평균을 내요.
"""

from __future__ import annotations

import base64
import csv
import html
import json
import re
import sys
from pathlib import Path

EXP = Path(__file__).resolve().parents[1]
RESULTS = EXP / "results"
OUT = Path(__file__).with_name("index.html")
SETS = {
    "A_jobs_report": "12월 4일(금) 미국 동부 오전 7시~오후 5시. 미국 11월 고용보고서가 나온 날이에요.",
    "B_weekday": "12월 1일(화) 미국 동부 오전 10시~오후 8시. 특별한 발표가 없던 평범한 평일이에요.",
}
VERSIONS = ["v1", "v2", "v3", "v4", "v5"]
STATUS_KO = {"new": "새 이슈", "ongoing": "진행 중", "escalating": "악화", "easing": "완화"}
QUESTIONS = [
    ("easy", "읽기 쉬웠다", "한국어가 자연스럽고 금방 읽혔다"),
    ("grasp", "핵심을 알 수 있었다", "이 시간대 미국 경제에서 중요한 일이 무엇인지 알게 됐다"),
    ("trust", "믿을 만했다", "근거나 출처가 분명해서 내용을 믿을 수 있었다"),
    ("reuse", "또 보고 싶다", "이런 브리핑이 정해진 시간마다 온다면 챙겨 보겠다"),
]


def pick_runs() -> list[dict]:
    picked = []
    for set_name in SETS:
        for v in VERSIONS:
            runs = sorted((RESULTS / set_name / v).glob("run*.json"), key=lambda p: int(p.stem[3:]))
            ok = next((p for p in runs if json.loads(p.read_text(encoding="utf-8")).get("status") == "ok"), None)
            if ok is None:
                raise SystemExit(f"{set_name}/{v}에 성공한 실행이 없어요")
            picked.append({"key": f"{set_name}/{v}/{ok.stem}", "set": set_name,
                           "html": md_to_html(clean(ok.with_suffix(".md").read_text(encoding="utf-8"), outlets(set_name)))})
    return picked


def outlets(set_name: str) -> dict[str, str]:
    data = json.loads((EXP / "sets" / f"{set_name}.json").read_text(encoding="utf-8"))
    return {a["id"]: a["outlet"] for a in data["articles"]}


def clean(md: str, by_id: dict[str, str]) -> str:
    """버전을 짐작하게 하는 표시(기사 id, 자체 검증 기록, 영어 확신도)를 지워요.
    단일 프롬프트가 문장 끝에 붙인 [기사 id]는 웹사이트처럼 매체 이름으로 바꿔요."""
    md = md.split("\n## 자체 검증")[0]
    md = re.sub(r"\[([0-9a-f]{12})\]", lambda m: f"[{by_id.get(m.group(1), '출처')}]", md)
    md = re.sub(r"(\[[^\]]+\])(?:\1)+", r"\1", md)
    md = re.sub(r" \(`[0-9a-f]{12}`\)", "", md)
    md = re.sub(r"^### \[(\w+)\] ", lambda m: f"### [{STATUS_KO.get(m.group(1), m.group(1))}] ", md, flags=re.M)
    md = re.sub(r" \(([+-]?\d+), 확신 \w+\)", "", md)
    return md.strip()


def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])_(.+?)_(?!\w)", r"<em>\1</em>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return text


def md_to_html(md: str) -> str:
    out, lists, table = [], [], []

    def close_lists(depth=0):
        while len(lists) > depth:
            out.append("</ul>")
            lists.pop()

    def flush_table():
        if not table:
            return
        rows = [r for r in table if not re.fullmatch(r"\|[\s:|-]+\|", r)]
        cells = [[inline(c.strip()) for c in r.strip("|").split("|")] for r in rows]
        head = "".join(f"<th>{c}</th>" for c in cells[0])
        body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in cells[1:])
        out.append(f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
        table.clear()

    for line in md.splitlines():
        if line.startswith("|"):
            close_lists()
            table.append(line)
            continue
        flush_table()
        m = re.match(r"^(\s*)[-*] (.*)", line)
        if m:
            depth = len(m.group(1)) // 2 + 1
            while len(lists) < depth:
                out.append("<ul>")
                lists.append(1)
            close_lists(depth)
            out.append(f"<li>{inline(m.group(2))}</li>")
            continue
        close_lists()
        if not line.strip() or line.strip() == "---":
            continue
        h = re.match(r"^(#{1,4}) (.*)", line)
        if h:
            level = min(len(h.group(1)) + 1, 5)
            out.append(f"<h{level}>{inline(h.group(2))}</h{level}>")
        else:
            out.append(f"<p>{inline(line)}</p>")
    flush_table()
    close_lists()
    return "\n".join(out)


def build() -> Path:
    data = {"sets": SETS, "questions": QUESTIONS, "items": pick_runs()}
    template = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    OUT.write_text(template.replace("/*DATA*/null", payload), encoding="utf-8")
    return OUT


def decode(code: str) -> dict:
    body = code.strip().removeprefix("NEWS1-")
    return json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode("utf-8"))


def import_codes(path: Path) -> None:
    answers = [decode(line) for line in path.read_text(encoding="utf-8").split() if line.startswith("NEWS1-")]
    sums: dict[str, list[float]] = {}
    for a in answers:
        for key, scores in a["s"].items():
            vals = [v for v in scores if isinstance(v, int)]
            if vals:
                sums.setdefault(key, []).append(sum(vals) / len(vals))
    scoring = EXP / "scoring.csv"
    with open(scoring, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    for row in rows:
        key = f"{row['set']}/{row['version']}/run{row['run']}"
        if key in sums:
            row["유용성_평균"] = f"{sum(sums[key]) / len(sums[key]):.2f}"
    with open(scoring, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"응답 {len(answers)}명, 브리핑 {len(sums)}개 반영")
    for a in answers:
        for key, text in (a.get("c") or {}).items():
            print(f"- {a.get('n') or '익명'} / {key}: {text}")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "import":
        import_codes(Path(sys.argv[2]))
    else:
        print(build())
