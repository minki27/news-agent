"""경제 뉴스 RSS를 읽어 새 기사만 저장해요.

- 기사 ID는 쿼리스트링을 뗀 URL의 해시예요. 같은 기사를 두 번 저장하지 않아요.
- 제목이 거의 같은 기사(같은 통신사 기사를 여러 매체가 받아쓴 경우)도 걸러요.
- 시간 창은 피드의 발행 시각이 아니라 처음 본 시각(first_seen_at)으로 나눠요.
- 기사 전문은 저장하지 않고 제목, 리드문, 링크만 남겨요.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import feedparser
import yaml

USER_AGENT = "news-agent-student-project/0.1 (+https://github.com)"
LEAD_MAX_CHARS = 500
SEEN_RETENTION = timedelta(days=7)


def load_sources(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["sources"]


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower() or "https", parts.netloc.lower(), path, "", ""))


def article_id(url: str) -> str:
    return hashlib.sha1(canonical_url(url).encode("utf-8")).hexdigest()[:12]


def normalize_title(title: str) -> str:
    text = re.sub(r"[^\w\s]", " ", title.lower())
    return re.sub(r"\s+", " ", text).strip()


def clean_text(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    if len(text) > LEAD_MAX_CHARS:
        text = text[:LEAD_MAX_CHARS].rsplit(" ", 1)[0] + "…"
    return text


def parse_feed(source: dict, raw: bytes) -> list[dict]:
    feed = feedparser.parse(raw)
    articles = []
    for entry in feed.entries:
        url = entry.get("link")
        title = clean_text(entry.get("title", ""))
        if not url or not title:
            continue
        published = None
        if entry.get("published_parsed"):
            published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc).isoformat()
        articles.append({
            "id": article_id(url),
            "source_id": source["id"],
            "outlet": source["outlet"],
            "title": title,
            "lead": clean_text(entry.get("summary", "")),
            "url": url,
            "published_at": published,
        })
    return articles


def fetch(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def load_seen(path: Path) -> dict:
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {"articles": {}, "titles": {}}


def prune_seen(seen: dict, now: datetime) -> None:
    cutoff = (now - SEEN_RETENTION).isoformat()
    seen["articles"] = {k: v for k, v in seen["articles"].items() if v >= cutoff}
    seen["titles"] = {k: v for k, v in seen["titles"].items() if v in seen["articles"]}


def select_new(articles: list[dict], seen: dict, now: datetime) -> list[dict]:
    """처음 보는 기사만 골라 seen에 기록해요. 같은 실행 안의 중복도 걸러요."""
    new = []
    stamp = now.isoformat()
    for a in articles:
        title_key = normalize_title(a["title"])
        if a["id"] in seen["articles"] or title_key in seen["titles"]:
            continue
        seen["articles"][a["id"]] = stamp
        seen["titles"][title_key] = a["id"]
        new.append({**a, "first_seen_at": stamp})
    return new


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")


def append_articles(articles_dir: Path, articles: list[dict], now: datetime) -> Path:
    path = articles_dir / f"{now:%Y-%m-%d}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for a in articles:
            f.write(json.dumps(a, ensure_ascii=False, sort_keys=True) + "\n")
    return path


def collect(sources: list[dict], state_dir: Path, now: datetime | None = None, fetcher=fetch) -> dict:
    now = now or datetime.now(timezone.utc).replace(microsecond=0)
    seen_path = state_dir / "seen.json"
    seen = load_seen(seen_path)
    prune_seen(seen, now)

    fetched, errors = [], {}
    per_source = {}
    for source in sources:
        try:
            items = parse_feed(source, fetcher(source["url"]))
        except Exception as e:  # 피드 하나가 실패해도 나머지는 계속해요
            errors[source["id"]] = str(e)
            continue
        per_source[source["id"]] = len(items)
        fetched.extend(items)

    new = select_new(fetched, seen, now)
    if new:
        append_articles(state_dir / "articles", new, now)
    write_json(seen_path, seen)
    return {"at": now.isoformat(), "fetched": len(fetched), "new": len(new), "per_source": per_source, "errors": errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="경제 뉴스 RSS 수집")
    # 경로는 실행한 위치(저장소 루트) 기준이에요. 설치된 패키지 위치와 상관없어요
    parser.add_argument("--sources", type=Path, default=Path("config/sources.yaml"))
    parser.add_argument("--state-dir", type=Path, default=Path("state"))
    args = parser.parse_args(argv)

    sources = load_sources(args.sources)
    summary = collect(sources, args.state_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    # 모든 피드가 실패했을 때만 실패로 처리해요
    return 1 if len(summary["errors"]) == len(sources) else 0


if __name__ == "__main__":
    sys.exit(main())
