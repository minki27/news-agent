"""브리핑을 웹사이트가 읽는 JSON으로 저장해요 (docs/data/)."""

from __future__ import annotations

import json
from pathlib import Path


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_json(path: Path, default=None):
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def briefing_id(window_end) -> str:
    return window_end.strftime("%Y-%m-%dT%H%MZ")


def attach_sources(briefing: dict, articles: dict[str, dict]) -> dict:
    """출처 id를 매체, 제목, 링크로 바꿔요. 링크는 코드가 넣어서 LLM이 주소를 지어낼 수 없어요."""
    for issue in briefing["top_issues"]:
        issue["sources"] = [
            {"id": s, "outlet": articles[s]["outlet"], "title": articles[s]["title"], "url": articles[s]["url"]}
            for s in issue["sources"] if s in articles
        ]
    return briefing


def publish(data_dir: Path, briefing: dict, index_limit: int) -> None:
    index = load_json(data_dir / "index.json", {"briefings": []})
    if briefing.get("quiet"):
        # 기사가 적어 건너뛴 시간대는 사이트에 올리지 않아요. 마지막으로 확인한 시각만 남겨요
        index["checked_at"] = briefing["generated_at"]
        write_json(data_dir / "index.json", index)
        return
    write_json(data_dir / "briefings" / f"{briefing['id']}.json", briefing)
    entry = {
        "id": briefing["id"],
        "window_end": briefing["window"]["end"],
        "article_count": briefing["window"]["article_count"],
        "quiet": briefing.get("quiet", False),
        "headline": briefing["headline"],
        "mood": briefing.get("mood", {}).get("label"),
        "alert": briefing.get("alert", {}).get("level", "none"),
    }
    rest = [b for b in index["briefings"] if b["id"] != entry["id"] and not b.get("quiet")]
    index = {"updated_at": briefing["generated_at"], "checked_at": briefing["generated_at"],
             "briefings": ([entry] + rest)[:index_limit]}
    write_json(data_dir / "index.json", index)
