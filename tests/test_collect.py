import json
from datetime import datetime, timedelta, timezone

from news_agent import collect

RSS = b"""<?xml version="1.0"?>
<rss version="2.0"><channel><title>Test</title>
<item><title>Fed holds rates steady</title><link>https://example.com/a/fed-holds/?utm_source=rss</link>
<description>&lt;p&gt;The Federal Reserve &lt;b&gt;kept&lt;/b&gt; rates unchanged.&lt;/p&gt;</description>
<pubDate>Wed, 02 Dec 2026 05:00:00 +0000</pubDate></item>
<item><title>Fed Holds Rates Steady!</title><link>https://other.com/fed-holds-copy</link>
<description>Same wire story.</description></item>
<item><title>Oil prices rise</title><link>https://example.com/a/oil</link></item>
</channel></rss>"""

SOURCE = {"id": "test", "outlet": "Test News", "url": "https://example.com/rss"}
NOW = datetime(2026, 12, 2, 6, 0, tzinfo=timezone.utc)


def test_canonical_url_drops_query_and_trailing_slash():
    assert collect.canonical_url("https://Example.com/a/b/?utm_source=x#top") == "https://example.com/a/b"


def test_parse_feed_cleans_html_and_keeps_fields():
    articles = collect.parse_feed(SOURCE, RSS)
    first = articles[0]
    assert first["lead"] == "The Federal Reserve kept rates unchanged."
    assert first["outlet"] == "Test News"
    assert first["published_at"] == "2026-12-02T05:00:00+00:00"
    assert first["id"] == collect.article_id("https://example.com/a/fed-holds")


def test_collect_skips_seen_and_near_duplicate_titles(tmp_path):
    summary = collect.collect([SOURCE], tmp_path, now=NOW, fetcher=lambda url: RSS)
    # 제목이 거의 같은 두 번째 기사는 걸러져요
    assert summary["fetched"] == 3 and summary["new"] == 2

    lines = (tmp_path / "articles" / "2026-12-02.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(l)["title"] for l in lines] == ["Fed holds rates steady", "Oil prices rise"]
    assert json.loads(lines[0])["first_seen_at"] == NOW.isoformat()

    # 다시 돌리면 새 기사가 없어요
    again = collect.collect([SOURCE], tmp_path, now=NOW + timedelta(hours=1), fetcher=lambda url: RSS)
    assert again["new"] == 0


def test_seen_entries_expire_after_retention(tmp_path):
    collect.collect([SOURCE], tmp_path, now=NOW, fetcher=lambda url: RSS)
    later = NOW + collect.SEEN_RETENTION + timedelta(hours=1)
    summary = collect.collect([SOURCE], tmp_path, now=later, fetcher=lambda url: RSS)
    assert summary["new"] == 2


def test_failed_feed_does_not_stop_others(tmp_path):
    def fetcher(url):
        if "broken" in url:
            raise OSError("boom")
        return RSS

    sources = [{**SOURCE, "id": "broken", "url": "https://broken.example/rss"}, SOURCE]
    summary = collect.collect(sources, tmp_path, now=NOW, fetcher=fetcher)
    assert summary["errors"] == {"broken": "boom"}
    assert summary["new"] == 2
