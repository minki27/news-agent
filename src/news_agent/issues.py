"""이슈 기억. 여러 브리핑에 걸쳐 같은 이슈를 같은 id로 추적해요."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path


def load(path: Path) -> dict:
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {"next_id": 1, "issues": {}}


def active(store: dict, now: datetime, fade_hours: int, close_hours: int) -> list[dict]:
    """오래된 이슈는 정리하고, 프롬프트에 넣을 진행 중 이슈 목록을 돌려줘요."""
    close_cut = (now - timedelta(hours=close_hours)).isoformat()
    store["issues"] = {k: v for k, v in store["issues"].items() if v["last_seen_at"] >= close_cut}
    fade_cut = (now - timedelta(hours=fade_hours)).isoformat()
    return [
        {"issue_id": k, "title_ko": v["title_ko"], "last_seen_at": v["last_seen_at"],
         "state": "fading" if v["last_seen_at"] < fade_cut else "active"}
        for k, v in sorted(store["issues"].items(), key=lambda kv: kv[1]["last_seen_at"], reverse=True)
    ]


def assign_ids(store: dict, clustered: list[dict]) -> list[dict]:
    """"new" 이슈에 새 id를 붙이고, 모든 이슈에 issue_id를 채워요."""
    out = []
    for issue in clustered:
        ref = issue.get("issue_ref")
        if ref in store["issues"]:
            issue_id = ref
        else:
            issue_id = f"i{store['next_id']}"
            store["next_id"] += 1
        out.append({**issue, "issue_id": issue_id, "is_new": ref not in store["issues"]})
    return out


def update(store: dict, issues: list[dict], now: datetime) -> None:
    stamp = now.isoformat()
    for issue in issues:
        entry = store["issues"].setdefault(issue["issue_id"], {"first_seen_at": stamp, "max_importance": 0})
        entry.update({
            "title_ko": issue["title_ko"],
            "last_seen_at": stamp,
            "last_direction": issue["direction"],
            "max_importance": max(entry["max_importance"], issue["importance"]),
        })
