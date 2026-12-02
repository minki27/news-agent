"""시간 창에 들어갈 기사를 골라요. 기준은 수집기가 처음 본 시각(first_seen_at)이에요."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path


def load_articles(articles_dir: Path, since: datetime, until: datetime) -> list[dict]:
    """since < first_seen_at <= until 인 기사를 돌려줘요."""
    found = []
    day = since.date()
    while day <= until.date():
        path = articles_dir / f"{day:%Y-%m-%d}.jsonl"
        if path.exists():
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        a = json.loads(line)
                        seen = datetime.fromisoformat(a["first_seen_at"])
                        if since < seen <= until:
                            found.append(a)
        day += timedelta(days=1)
    return found


def pick_latest(articles: list[dict], limit: int) -> list[dict]:
    """발행 시각이 최신인 기사부터 limit개를 골라요. 발행 시각이 없으면 처음 본 시각을 써요."""
    key = lambda a: a.get("published_at") or a["first_seen_at"]
    return sorted(articles, key=key, reverse=True)[:limit]


def compact(article: dict) -> dict:
    """프롬프트에 넣을 최소 정보만 남겨요."""
    return {"id": article["id"], "outlet": article["outlet"], "title": article["title"], "lead": article["lead"]}
