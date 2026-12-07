"""프롬프트 버전별 실험 도구. 같은 입력 세트로 v1~v5를 돌려 비교해요.

    python -m news_agent.experiment freeze --name B --start 2026-12-01T15:00Z --end 2026-12-02T01:00Z --note "..."
    python -m news_agent.experiment run --set B --version v3 --repeat 3
    python -m news_agent.experiment report        # experiments/report.md, scoring.csv 갱신
    python -m news_agent.experiment prompts-md    # 모든 버전의 프롬프트 전문을 experiments/prompts.md로

실험에서는 이슈 기억과 직전 브리핑을 쓰지 않아요. 매번 같은 조건에서 프롬프트만 바꿔 비교하려고요.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import yaml

from .brief import run_chain
from .chain import Chain, StepError
from .claude_runner import ClaudeError, make_runner
from .publish import load_json, write_json
from .window import compact

EXP = Path("experiments")
SETS = EXP / "sets"
RESULTS = EXP / "results"
MOOD_LABELS = ["다소 비관", "다소 낙관", "비관", "중립", "낙관"]  # 긴 라벨부터 찾아요
SCORE_FIELDS = ["출처_없는_주장", "사실_오류", "정답_이슈_수", "맞힌_이슈_수", "유용성_평균", "메모"]


def parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def load_all_articles(articles_dir: Path) -> list[dict]:
    arts = {}
    for path in sorted(articles_dir.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                a = json.loads(line)
                arts[a["id"]] = a
    return list(arts.values())


# ---------- freeze ----------

def freeze(name: str, start: datetime, end: datetime, by: str, limit: int, note: str,
           articles_dir: Path, force: bool = False) -> Path:
    path = SETS / f"{name}.json"
    if path.exists() and not force:
        raise SystemExit(f"{path}가 이미 있어요. 입력 세트는 고정해야 해서 덮어쓰지 않아요 (--force로 강제).")
    key = "published_at" if by == "published" else "first_seen_at"
    picked = [a for a in load_all_articles(articles_dir)
              if a.get(key) and start <= parse_time(a[key]) < end]
    picked.sort(key=lambda a: a[key], reverse=True)
    picked = picked[:limit]
    write_json(path, {"name": name, "note": note, "frozen_at": datetime.now(timezone.utc).isoformat(),
                      "window": {"start": start.isoformat(), "end": end.isoformat(), "by": key},
                      "articles": picked})

    answer = SETS / f"{name}.answer.md"
    if not answer.exists():
        lines = [f"# 세트 {name} 정답 이슈 목록", "",
                 f"{note}", "",
                 "실험 결과를 보기 **전에** 사람이 직접 기사를 읽고 주요 이슈를 적어요. 재현율(정답 이슈 중 브리핑이 담은 비율)의 기준이에요.", "",
                 f"## 기사 ({len(picked)}건)", ""]
        lines += [f"- `{a['id']}` {a['outlet']} — {a['title']}" for a in picked]
        lines += ["", "## 정답 이슈", "", "1. (이슈 이름) — 관련 기사: `id`, `id`", "2. ", "3. ", ""]
        answer.write_text("\n".join(lines), encoding="utf-8")
    return path


# ---------- run ----------

MOOD_PATTERN = re.compile(r"분위기[^\n]{0,30}?(" + "|".join(MOOD_LABELS) + ")")


def find_mood_label(text: str) -> str | None:
    """단일 프롬프트 결과에서 "분위기" 바로 뒤에 나온 라벨만 찾아요.
    본문 아무 데나 있는 "낙관적" 같은 말을 라벨로 착각하지 않게요. 못 찾으면 None이에요."""
    m = MOOD_PATTERN.search(text)
    return m.group(1) if m else None


def render_chain_md(out: dict, by_id: dict) -> str:
    d, mood = out["draft"], out["mood"]
    lines = [f"# {d['headline']}", "", f"**분위기**: {mood['label']} ({mood['score']:+d}, 확신 {mood['confidence']})", ""]
    lines += [f"- {r}" for r in d["mood_reasons"]]
    lines += ["", "## 주요 이슈", ""]
    for t in d["top_issues"]:
        lines += [f"### [{t['status']}] {t['title']}", "", t["what"], "", f"_{t['why_it_matters']}_", ""]
        lines += [f"- {by_id[s]['outlet']}: {by_id[s]['title']} (`{s}`)" for s in t["sources"] if s in by_id]
        lines.append("")
    if d["watchlist"]:
        lines += ["## 지켜볼 점", ""] + [f"- {w}" for w in d["watchlist"]]
    if out["verify_rounds"]:
        lines += ["", "## 자체 검증", ""]
        for i, probs in enumerate(out["verify_rounds"], 1):
            lines.append(f"- {i}차 검증: 문제 {len(probs)}건" + ("" if probs else " (통과)"))
            lines += [f"  - [{p.get('type')}] {p.get('location')}: {p.get('detail')}" for p in probs]
    return "\n".join(lines) + "\n"


def run_once(set_data: dict, version: str, cfg: dict, runner, glossary: dict, model: str | None = None) -> tuple[dict, str]:
    articles = set_data["articles"]
    by_id = {a["id"]: a for a in articles}
    started = datetime.now(timezone.utc)
    # 모델이 다르면 결과를 비교할 수 없어서, 어떤 모델로 돌렸는지 함께 남겨요
    record = {"set": set_data["name"], "version": version, "desc": cfg["desc"], "model": model or "default",
              "started_at": started.isoformat()}

    if cfg["type"] == "single":
        system = Path(cfg["prompt"]).read_text(encoding="utf-8")
        res = runner(system, json.dumps({"articles": [compact(a) for a in articles]}, ensure_ascii=False, indent=1))
        text = res["text"]
        record.update(status="ok", mood_label=find_mood_label(text), output_text=text,
                      steps=[{"step": "single", "attempt": 1, "ok": True, **{k: res.get(k) for k in
                                                                            ("duration_ms", "input_tokens", "output_tokens")}}])
        return record, text + "\n"

    chain = Chain(runner, Path(cfg["prompts_dir"]))
    try:
        out = run_chain(chain, articles, active=[], previous=None, glossary=glossary if cfg.get("glossary") else {},
                        verify=cfg.get("verify", False), min_kept=1)
    except (StepError, ClaudeError) as e:
        record.update(status="error", error=str(e), steps=chain.log)
        return record, f"# 실행 실패\n\n{e}\n"
    record["steps"] = chain.log
    if out["quiet"]:
        record.update(status="quiet", kept=out["kept"])
        return record, "# 경제 기사가 없어 브리핑을 만들지 않았어요\n"
    record.update(
        status="ok" if out["passed"] else "verify_failed",
        mood_label=out["mood"]["label"],
        kept=[a["id"] for a in out["kept"]],
        issues=[{k: i[k] for k in ("issue_id", "title_ko", "importance", "direction", "article_ids")}
                for i in out["clustered"]],
        mood=out["mood"], briefing=out["draft"], verify_rounds=out["verify_rounds"],
    )
    return record, render_chain_md(out, by_id)


def next_run_dir(set_name: str, version: str) -> tuple[Path, int]:
    base = RESULTS / set_name / version
    base.mkdir(parents=True, exist_ok=True)
    n = 1 + max([int(p.stem[3:]) for p in base.glob("run*.json")] or [0])
    return base, n


# ---------- report ----------

def collect_results() -> list[dict]:
    rows = []
    for path in sorted(RESULTS.glob("*/*/run*.json")):
        r = load_json(path)
        r["_path"] = path
        r["_run"] = int(path.stem[3:])
        rows.append(r)
    return rows


def sync_scoring(rows: list[dict]) -> dict:
    path = EXP / "scoring.csv"
    existing = {}
    if path.exists():
        with open(path, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                existing[(row["set"], row["version"], row["run"])] = row
    for r in rows:
        key = (r["set"], r["version"], str(r["_run"]))
        existing.setdefault(key, {"set": key[0], "version": key[1], "run": key[2], **{k: "" for k in SCORE_FIELDS}})
    with open(path, "w", encoding="utf-8-sig", newline="") as f:  # 엑셀에서 한글이 깨지지 않게 BOM
        w = csv.DictWriter(f, fieldnames=["set", "version", "run"] + SCORE_FIELDS)
        w.writeheader()
        for key in sorted(existing):
            w.writerow(existing[key])
    return existing


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def num(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def fmt(v, digits=1):
    return "-" if v is None else f"{v:.{digits}f}"


def report() -> Path:
    rows = collect_results()
    scores = sync_scoring(rows)
    groups: dict[tuple, list] = {}
    for r in rows:
        groups.setdefault((r["set"], r["version"]), []).append(r)

    lines = ["# 실험 결과", "",
             "자동 지표는 실행 기록에서 계산하고, 사람 평가 지표는 `scoring.csv`에 적은 값을 평균 내요.", "",
             "| 세트 | 버전 | 실행 | 분위기 라벨 | 일관성 | 형식 오류 | 검증 지적(1차) | 입력 토큰 | 출처 없는 주장 | 사실 오류 | 재현율 | 유용성 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for (set_name, version), rs in sorted(groups.items()):
        labels = [r.get("mood_label") or "?" for r in rs]
        found = [lb for lb in labels if lb != "?"]
        # 라벨을 못 찾은 실행은 일관된 것으로 세지 않아요 (전부 못 찾으면 "라벨 없음")
        consistency = f"{Counter(found).most_common(1)[0][1]}/{len(rs)}" if found else "라벨 없음"
        retries = sum(1 for r in rs for s in r.get("steps", []) if not s.get("ok", True))
        first_verify = [len(r["verify_rounds"][0]) for r in rs if r.get("verify_rounds")]
        tokens = mean([sum(s.get("input_tokens") or 0 for s in r.get("steps", [])) for r in rs])
        sc = [scores.get((set_name, version, str(r["_run"])), {}) for r in rs]
        recall = mean([num(s.get("맞힌_이슈_수")) / num(s.get("정답_이슈_수"))
                       for s in sc if num(s.get("맞힌_이슈_수")) is not None and num(s.get("정답_이슈_수"))])
        errors = [r for r in rs if r.get("status") not in {"ok", "quiet"}]
        lines.append(
            f"| {set_name} | {version} | {len(rs)}" + (f" (실패 {len(errors)})" if errors else "")
            + f" | {', '.join(labels)} | {consistency} | {retries} | {fmt(mean(first_verify))} | {fmt(tokens, 0)}"
            + f" | {fmt(mean([num(s.get('출처_없는_주장')) for s in sc]))} | {fmt(mean([num(s.get('사실_오류')) for s in sc]))}"
            + f" | {'-' if recall is None else f'{recall:.0%}'} | {fmt(mean([num(s.get('유용성_평균')) for s in sc]))} |")

    lines += ["", "## 결과 파일", ""]
    for (set_name, version), rs in sorted(groups.items()):
        links = ", ".join(f"[run{r['_run']}]({r['_path'].with_suffix('.md').relative_to(EXP)})" for r in rs)
        lines.append(f"- {set_name} / {version}: {links}")
    lines += ["", "## 지표 설명", "",
              "- **일관성**: 같은 입력으로 여러 번 돌렸을 때 가장 많이 나온 분위기 라벨의 비율 (v1은 정해진 라벨 없이 자유롭게 써서 라벨을 못 찾으면 ?로 표시하고 일관성에 넣지 않아요)",
              "- **형식 오류**: JSON 형식이 틀려 다시 시킨 횟수 (단일 프롬프트 버전은 형식을 검사하지 않아요)",
              "- **검증 지적(1차)**: 자체 검증(v5)이 첫 초안에서 찾은 문제 수의 평균",
              "- **입력 토큰**: 실행 한 번에 Claude에 넣은 토큰 수의 평균 (구독 사용량의 기준)",
              "- **출처 없는 주장, 사실 오류, 재현율, 유용성**: 사람이 `scoring.csv`에 적어요. 재현율 = 맞힌 이슈 수 / 정답 이슈 수",
              ""]
    out = EXP / "report.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


# ---------- prompts-md ----------

def prompts_md(versions: dict) -> Path:
    lines = ["# 사용한 프롬프트 전체", "",
             "버전마다 기법을 하나씩 더했어요. 결과 비교는 [report.md](report.md)에 있어요.", ""]
    for name, cfg in versions.items():
        lines += [f"## {name} — {cfg['desc']}", ""]
        files = [Path(cfg["prompt"])] if cfg["type"] == "single" else sorted(Path(cfg["prompts_dir"]).glob("[1-5]_*.md"))
        if cfg["type"] == "chain" and not cfg.get("verify"):
            files = [f for f in files if not f.name.startswith("5_")]
        for f in files:
            lines += [f"### `{f}`", "", "````markdown", f.read_text(encoding="utf-8").rstrip(), "````", ""]
    out = EXP / "prompts.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="프롬프트 버전별 실험")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("freeze", help="수집한 기사로 입력 세트를 고정해요")
    p.add_argument("--name", required=True)
    p.add_argument("--start", required=True, help="UTC, 예: 2026-12-01T15:00Z")
    p.add_argument("--end", required=True)
    p.add_argument("--by", choices=["published", "first_seen"], default="published")
    p.add_argument("--max", type=int, default=40)
    p.add_argument("--note", default="")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("run", help="세트 하나에 버전 하나를 돌려요")
    p.add_argument("--set", required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--repeat", type=int, default=1)
    sub.add_parser("report", help="report.md와 scoring.csv를 갱신해요")
    sub.add_parser("prompts-md", help="모든 버전의 프롬프트를 prompts.md로 모아요")
    args = parser.parse_args(argv)

    versions = yaml.safe_load((EXP / "versions.yaml").read_text(encoding="utf-8"))
    if args.cmd == "freeze":
        path = freeze(args.name, parse_time(args.start), parse_time(args.end), args.by, args.max, args.note,
                      Path("state/articles"), args.force)
        print(f"{path}: 기사 {len(load_json(path)['articles'])}건")
    elif args.cmd == "run":
        if args.version not in versions:
            raise SystemExit(f"없는 버전이에요: {args.version}")
        set_data = load_json(SETS / f"{args.set}.json")
        if set_data is None:
            raise SystemExit(f"없는 세트예요: {args.set}")
        settings = yaml.safe_load(Path("config/settings.yaml").read_text(encoding="utf-8"))["briefing"]
        runner = make_runner(settings.get("model"), settings["step_timeout_sec"])
        glossary = yaml.safe_load(Path("config/glossary.yaml").read_text(encoding="utf-8"))
        for _ in range(args.repeat):
            record, md = run_once(set_data, args.version, versions[args.version], runner, glossary, settings.get("model"))
            base, n = next_run_dir(args.set, args.version)
            write_json(base / f"run{n}.json", record)
            (base / f"run{n}.md").write_text(md, encoding="utf-8")
            calls = len(record.get("steps", []))
            print(f"{args.set}/{args.version}/run{n}: {record['status']}, 분위기 {record.get('mood_label')}, 호출 {calls}번")
        print(f"보고서: {report()}")
    elif args.cmd == "report":
        print(report())
    elif args.cmd == "prompts-md":
        print(prompts_md(versions))
    return 0


if __name__ == "__main__":
    sys.exit(main())
