import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from news_agent import brief

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "prompts"
SETTINGS = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
NOW = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)
STEP_FILES = {"filter": "1_filter.md", "cluster": "2_cluster.md", "mood": "3_mood.md",
              "briefing": "4_briefing.md", "verify": "5_verify.md"}


def make_articles(state_dir: Path, n: int, seen_at: datetime) -> list[dict]:
    arts = [{"id": f"a{i}", "source_id": "s", "outlet": "Test News", "title": f"Story {i}",
             "lead": f"Lead {i}", "url": f"https://example.com/{i}",
             "published_at": (seen_at - timedelta(minutes=i)).isoformat(),
             "first_seen_at": seen_at.isoformat()} for i in range(n)]
    path = state_dir / "articles" / f"{seen_at:%Y-%m-%d}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for a in arts:
            f.write(json.dumps(a) + "\n")
    return arts


class FakeClaude:
    """시스템 프롬프트로 단계를 알아내고, 단계별로 준비한 응답을 차례로 돌려줘요."""

    def __init__(self, responses: dict[str, list]):
        self.prompts = {(PROMPTS / f).read_text(encoding="utf-8"): step for step, f in STEP_FILES.items()}
        self.responses = responses
        self.calls = []

    def __call__(self, system: str, user: str) -> dict:
        step = self.prompts[system]
        payload = user.split("\n\n[형식 오류]")[0]
        self.calls.append((step, json.loads(payload)))
        queue = self.responses[step]
        reply = queue.pop(0) if len(queue) > 1 else queue[0]
        text = reply(json.loads(payload)) if callable(reply) else reply
        return {"text": text if isinstance(text, str) else json.dumps(text, ensure_ascii=False),
                "duration_ms": 1, "input_tokens": 10, "output_tokens": 5}


def keep_all(payload):
    return {"kept": [{"id": a["id"], "category": "macro"} for a in payload["articles"]], "dropped": []}


def one_issue(payload, ref="new"):
    return {"issues": [{"issue_ref": ref, "title_ko": "고용 둔화", "importance": 5, "direction": "negative",
                        "article_ids": [a["id"] for a in payload["articles"]], "importance_reason": "x"}]}


def mood(payload):
    return {"evidence_for": [], "evidence_against": [{"issue_id": payload["issues"][0]["issue_id"], "point": "p"}],
            "weighing": "w", "label": "다소 비관", "score": 5, "confidence": "high", "change_vs_last": "unknown"}


def write_brief(payload, sources=None):
    issue = payload["issues"][0]
    return {"headline": "고용이 식고 있어요", "mood_reasons": ["고용 둔화"],
            "top_issues": [{"issue_id": issue["issue_id"], "title": "고용 둔화", "status": "new",
                            "what": "고용이 줄었어요.", "why_it_matters": "소비가 줄 수 있어요.",
                            "sources": sources or [issue["articles"][0]["id"]]}],
            "changes_since_last": "", "alert": {"level": "watch", "reason": "r"}, "watchlist": ["다음 고용 보고서"]}


PASS = {"problems": [], "pass": True}
FAIL = {"problems": [{"type": "숫자 불일치", "location": "i1", "detail": "d", "fix": "f"}], "pass": False}


def responses(**overrides):
    base = {"filter": [keep_all], "cluster": [one_issue], "mood": [mood], "briefing": [write_brief], "verify": [PASS]}
    base.update(overrides)
    return base


def run_brief(tmp_path, fake, now=NOW):
    return brief.run(now=now, settings=SETTINGS, state_dir=tmp_path / "state", data_dir=tmp_path / "data",
                     prompts_dir=PROMPTS, glossary={"Fed": "연준"}, runner=fake)


def test_full_run_publishes_briefing_with_sources(tmp_path):
    make_articles(tmp_path / "state", 8, NOW - timedelta(hours=1))
    fake = FakeClaude(responses())
    result = run_brief(tmp_path, fake)

    assert result["status"] == "published"
    assert [c[0] for c in fake.calls] == ["filter", "cluster", "mood", "briefing", "verify"]
    b = json.loads((tmp_path / "data" / "briefings" / f"{result['id']}.json").read_text(encoding="utf-8"))
    assert b["mood"]["score"] == -1  # 점수는 라벨에서 코드가 정해요
    assert b["top_issues"][0]["sources"][0]["url"] == "https://example.com/0"
    index = json.loads((tmp_path / "data" / "index.json").read_text(encoding="utf-8"))
    assert index["briefings"][0]["id"] == result["id"]
    store = json.loads((tmp_path / "state" / "issues.json").read_text(encoding="utf-8"))
    assert list(store["issues"]) == ["i1"]


def test_few_articles_is_quiet_without_calling_claude(tmp_path):
    make_articles(tmp_path / "state", 2, NOW - timedelta(hours=1))
    fake = FakeClaude(responses())
    result = run_brief(tmp_path, fake)
    assert result["status"] == "quiet" and fake.calls == []
    # 건너뛴 시간대는 목록에 올리지 않고, 확인한 시각만 남겨요
    index = json.loads((tmp_path / "data" / "index.json").read_text(encoding="utf-8"))
    assert index["briefings"] == [] and index["checked_at"] == NOW.isoformat()
    assert not (tmp_path / "data" / "briefings").exists()


def test_quiet_run_keeps_previous_briefings_in_index(tmp_path):
    make_articles(tmp_path / "state", 6, NOW - timedelta(hours=1))
    first = run_brief(tmp_path, FakeClaude(responses()))
    later = NOW + timedelta(hours=3)
    make_articles(tmp_path / "state", 1, later - timedelta(hours=1))
    assert run_brief(tmp_path, FakeClaude(responses()), now=later)["status"] == "quiet"
    index = json.loads((tmp_path / "data" / "index.json").read_text(encoding="utf-8"))
    assert [b["id"] for b in index["briefings"]] == [first["id"]]
    assert index["checked_at"] == later.isoformat()


def test_bad_json_is_retried_once(tmp_path):
    make_articles(tmp_path / "state", 6, NOW - timedelta(hours=1))
    fake = FakeClaude(responses(filter=["네, 분류해 볼게요!", keep_all]))
    assert run_brief(tmp_path, fake)["status"] == "published"
    assert [c[0] for c in fake.calls].count("filter") == 2


def test_unknown_source_id_is_rejected_then_fixed(tmp_path):
    make_articles(tmp_path / "state", 6, NOW - timedelta(hours=1))
    fake = FakeClaude(responses(briefing=[lambda p: write_brief(p, ["made_up"]), write_brief]))
    assert run_brief(tmp_path, fake)["status"] == "published"
    assert [c[0] for c in fake.calls].count("briefing") == 2


def test_verify_failure_rewrites_then_holds_back(tmp_path):
    make_articles(tmp_path / "state", 6, NOW - timedelta(hours=1))
    fake = FakeClaude(responses(verify=[FAIL]))
    result = run_brief(tmp_path, fake)

    assert result["status"] == "verify_failed"
    briefing_calls = [c for c in fake.calls if c[0] == "briefing"]
    assert briefing_calls[1][1]["fix_requests"] == FAIL["problems"]  # 지적 사항을 넣어 다시 써요
    assert (tmp_path / "state" / "failed" / f"{result['id']}.json").exists()
    assert not (tmp_path / "data" / "index.json").exists()
    assert not (tmp_path / "state" / "briefing_state.json").exists()  # 다음 실행에서 다시 다뤄요


def test_second_run_keeps_issue_id_and_sees_previous(tmp_path):
    make_articles(tmp_path / "state", 6, NOW - timedelta(hours=1))
    assert run_brief(tmp_path, FakeClaude(responses()))["status"] == "published"

    later = NOW + timedelta(hours=3)
    make_articles(tmp_path / "state", 6, later - timedelta(hours=1))
    fake = FakeClaude(responses(cluster=[lambda p: one_issue(p, ref="i1")]))
    assert run_brief(tmp_path, fake, now=later)["status"] == "published"

    cluster_input = next(c[1] for c in fake.calls if c[0] == "cluster")
    assert cluster_input["active_issues"][0]["issue_id"] == "i1"
    mood_input = next(c[1] for c in fake.calls if c[0] == "mood")
    assert mood_input["previous"]["headline"] == "고용이 식고 있어요"
    assert mood_input["issues"][0]["is_new"] is False
    store = json.loads((tmp_path / "state" / "issues.json").read_text(encoding="utf-8"))
    assert list(store["issues"]) == ["i1"]


@pytest.mark.parametrize("text", ['```json\n{"a": 1}\n```', 'Here: {"a": 1} done'])
def test_extract_json_tolerates_fences_and_chatter(text):
    from news_agent.chain import extract_json
    assert extract_json(text) == {"a": 1}
