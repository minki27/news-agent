"""브리핑 한 번 실행: 시간 창 기사 고르기 → 5단계 체인 → 웹사이트용 JSON 저장.

    python -m news_agent.brief            # 실제 실행 (Claude Code 호출)
    python -m news_agent.brief --dry-run  # 어떤 기사가 들어갈지만 보기
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import issues as issue_store
from .chain import Chain, StepError
from .claude_runner import ClaudeError, make_runner
from .publish import attach_sources, briefing_id, load_json, publish, write_json
from .window import compact, load_articles, pick_latest

QUIET_HEADLINE = "새 기사가 적어 이번 시간대 브리핑은 건너뛰었어요"


def load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def previous_summary(data_dir: Path, state: dict) -> dict | None:
    prev_id = state.get("last_full_briefing_id")
    prev = load_json(data_dir / "briefings" / f"{prev_id}.json") if prev_id else None
    if not prev:
        return None
    return {"window_end": prev["window"]["end"], "headline": prev["headline"], "mood": prev["mood"]["label"]}


def append_run(state_dir: Path, record: dict) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    with open(state_dir / "runs.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def run(*, now: datetime, settings: dict, state_dir: Path, data_dir: Path, prompts_dir: Path,
        glossary: dict, runner, max_articles: int | None = None, dry_run: bool = False) -> dict:
    cfg = settings["briefing"]
    state_path = state_dir / "briefing_state.json"
    state = load_json(state_path, {})
    since = (datetime.fromisoformat(state["last_window_end"]) if state.get("last_window_end")
             else now - timedelta(hours=cfg["first_window_hours"]))
    window_articles = load_articles(state_dir / "articles", since, now)
    picked = pick_latest(window_articles, max_articles or cfg["max_articles"])
    bid = briefing_id(now)
    window = {"start": since.isoformat(), "end": now.isoformat(), "article_count": len(window_articles)}

    if dry_run:
        return {"status": "dry_run", "window": window, "picked": [compact(a) for a in picked]}

    base = {"id": bid, "generated_at": now.isoformat(), "window": window}
    record = {"at": now.isoformat(), "id": bid, "window": window, "picked": len(picked)}

    def finish_quiet(reason: str) -> dict:
        quiet = {**base, "quiet": True, "headline": QUIET_HEADLINE, "top_issues": [],
                 "alert": {"level": "none", "reason": ""}}
        publish(data_dir, quiet, cfg["index_limit"])
        write_json(state_path, {**state, "last_window_end": now.isoformat()})
        append_run(state_dir, {**record, "status": "quiet", "reason": reason})
        return {"status": "quiet", "id": bid, "reason": reason}

    if len(picked) < cfg["min_articles"]:
        return finish_quiet(f"새 기사 {len(picked)}건")

    chain = Chain(runner, prompts_dir)
    by_id = {a["id"]: a for a in picked}
    try:
        # [1] 관련성 분류
        kept_ids = [k["id"] for k in chain.filter([compact(a) for a in picked])["kept"]]
        if len(kept_ids) < cfg["min_articles"]:
            record["steps"] = chain.log
            return finish_quiet(f"경제 기사 {len(kept_ids)}건")
        kept = [compact(by_id[i]) for i in kept_ids]

        # [2] 이슈 묶기·중요도
        store = issue_store.load(state_dir / "issues.json")
        active = issue_store.active(store, now, settings["issues"]["fade_hours"], settings["issues"]["close_hours"])
        clustered = issue_store.assign_ids(store, chain.cluster(kept, active)["issues"])
        kept_by_id = {a["id"]: a for a in kept}
        for issue in clustered:
            issue["articles"] = [kept_by_id[i] for i in issue["article_ids"]]

        # [3] 분위기 판단
        previous = previous_summary(data_dir, state)
        mood_input = [{"issue_id": i["issue_id"], "title_ko": i["title_ko"], "importance": i["importance"],
                       "direction": i["direction"], "is_new": i["is_new"],
                       "article_titles": [a["title"] for a in i["articles"]]} for i in clustered]
        mood = chain.mood(mood_input, previous)

        # [4] 한국어 브리핑 → [5] 자체 검증 (실패하면 지적 사항을 넣어 한 번 다시 작성)
        brief_issues = [{k: i[k] for k in ("issue_id", "title_ko", "importance", "direction", "is_new", "articles")}
                        for i in clustered]
        mood_brief = {k: mood[k] for k in ("label", "score", "evidence_for", "evidence_against", "change_vs_last")}
        draft = chain.briefing(brief_issues, mood_brief, previous, glossary)
        check = chain.verify(draft, kept)
        record["verify_rounds"] = [check["problems"]]  # 팩트체커가 잡은 문제는 실험 기록용으로 남겨요
        if not check["pass"]:
            draft = chain.briefing(brief_issues, mood_brief, previous, glossary, fix_requests=check["problems"])
            check = chain.verify(draft, kept)
            record["verify_rounds"].append(check["problems"])
    except (StepError, ClaudeError) as e:
        append_run(state_dir, {**record, "status": "error", "error": str(e), "steps": chain.log})
        return {"status": "error", "id": bid, "error": str(e)}

    record["steps"] = chain.log
    if not check["pass"]:
        # 검증을 끝내 통과하지 못하면 공개하지 않고, 다음 실행에서 이 기사들을 다시 다뤄요
        write_json(state_dir / "failed" / f"{bid}.json", {"draft": draft, "problems": check["problems"]})
        append_run(state_dir, {**record, "status": "verify_failed", "problems": check["problems"]})
        return {"status": "verify_failed", "id": bid, "problems": check["problems"]}

    briefing = attach_sources({
        **base,
        "quiet": False,
        "headline": draft["headline"],
        "mood": {"label": mood["label"], "score": mood["score"], "confidence": mood["confidence"],
                 "change_vs_last": mood["change_vs_last"], "reasons": draft["mood_reasons"]},
        "top_issues": draft["top_issues"],
        "changes_since_last": draft["changes_since_last"],
        "alert": draft["alert"],
        "watchlist": draft["watchlist"],
        "stats": {"picked": len(picked), "kept": len(kept), "issues": len(clustered)},
    }, by_id)
    publish(data_dir, briefing, cfg["index_limit"])
    issue_store.update(store, clustered, now)
    write_json(state_dir / "issues.json", store)
    write_json(state_path, {"last_window_end": now.isoformat(), "last_full_briefing_id": bid})
    append_run(state_dir, {**record, "status": "published"})
    return {"status": "published", "id": bid, "headline": briefing["headline"], "mood": mood["label"],
            "issues": len(briefing["top_issues"])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="경제 브리핑 한 번 실행")
    parser.add_argument("--settings", type=Path, default=Path("config/settings.yaml"))
    parser.add_argument("--glossary", type=Path, default=Path("config/glossary.yaml"))
    parser.add_argument("--prompts-dir", type=Path, default=Path("prompts"))
    parser.add_argument("--state-dir", type=Path, default=Path("state"))
    parser.add_argument("--data-dir", type=Path, default=Path("docs/data"))
    parser.add_argument("--max-articles", type=int, help="이번 실행에서만 기사 수 상한을 바꿔요")
    parser.add_argument("--dry-run", action="store_true", help="Claude를 부르지 않고 들어갈 기사만 보여줘요")
    args = parser.parse_args(argv)

    settings = load_yaml(args.settings)
    cfg = settings["briefing"]
    runner = None if args.dry_run else make_runner(cfg.get("model"), cfg["step_timeout_sec"])
    result = run(now=datetime.now(timezone.utc).replace(microsecond=0), settings=settings,
                 state_dir=args.state_dir, data_dir=args.data_dir, prompts_dir=args.prompts_dir,
                 glossary=load_yaml(args.glossary), runner=runner,
                 max_articles=args.max_articles, dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in {"published", "quiet", "dry_run"} else 1


if __name__ == "__main__":
    sys.exit(main())
