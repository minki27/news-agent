import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml

from news_agent import experiment
from test_brief import FakeClaude, keep_all, mood, one_issue, write_brief, PASS

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = yaml.safe_load((ROOT / "experiments" / "versions.yaml").read_text(encoding="utf-8"))
ARTICLES = [{"id": f"a{i}", "outlet": "Test", "title": f"Story {i}", "lead": "Lead", "url": f"https://x/{i}",
             "published_at": f"2026-12-01T1{i}:00:00+00:00", "first_seen_at": "2026-12-02T08:00:00+00:00"}
            for i in range(5)]
SET = {"name": "T", "articles": ARTICLES}


def test_find_mood_label_prefers_specific_label():
    assert experiment.find_mood_label("분위기는 다소 비관적이에요. 비관할 필요는…") == "다소 비관"
    assert experiment.find_mood_label("**분위기**: 중립") == "중립"
    # 분위기 라벨이 아닌 곳의 "낙관"은 무시해요
    assert experiment.find_mood_label("# 경제 분위기 요약\n젠슨 황의 낙관적 발언") is None


def test_freeze_selects_window_and_refuses_overwrite(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(experiment, "SETS", tmp_path / "sets")
    arts = tmp_path / "articles"
    arts.mkdir()
    (arts / "2026-12-02.jsonl").write_text("\n".join(json.dumps(a) for a in ARTICLES), encoding="utf-8")
    start = datetime(2026, 12, 1, 11, tzinfo=timezone.utc)
    end = datetime(2026, 12, 1, 14, tzinfo=timezone.utc)
    path = experiment.freeze("T", start, end, "published", 40, "note", arts)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert [a["id"] for a in data["articles"]] == ["a3", "a2", "a1"]  # 11~14시, 최신순
    assert (tmp_path / "sets" / "T.answer.md").exists()
    try:
        experiment.freeze("T", start, end, "published", 40, "note", arts)
        assert False, "덮어쓰면 안 돼요"
    except SystemExit:
        pass


def test_single_version_records_text_and_label(monkeypatch):
    monkeypatch.chdir(ROOT)
    runner = lambda system, user: {"text": "요약이에요. 분위기는 중립이에요.", "input_tokens": 100, "output_tokens": 10}
    record, md = experiment.run_once(SET, "v1", VERSIONS["v1"], runner, {})
    assert record["status"] == "ok" and record["mood_label"] == "중립"
    assert "요약이에요" in md


def test_chain_versions_use_their_prompts_and_verify_flag(monkeypatch):
    monkeypatch.chdir(ROOT)
    # v3 프롬프트도 알아보도록 가짜 Claude에 등록해요
    fake = FakeClaude({"filter": [keep_all], "cluster": [one_issue], "mood": [mood], "briefing": [write_brief],
                       "verify": [PASS]})
    for f, step in [("1_filter.md", "filter"), ("2_cluster.md", "cluster"), ("3_mood.md", "mood"),
                    ("4_briefing.md", "briefing")]:
        fake.prompts[(ROOT / "experiments/versions/v3" / f).read_text(encoding="utf-8")] = step

    record, md = experiment.run_once(SET, "v3", VERSIONS["v3"], fake, {"Fed": "연준"})
    assert record["status"] == "ok" and "verify" not in [c[0] for c in fake.calls]
    briefing_payload = next(c[1] for c in fake.calls if c[0] == "briefing")
    assert briefing_payload["glossary"] == {}  # v3에는 용어집이 없어요

    fake.calls.clear()
    record, md = experiment.run_once(SET, "v5", VERSIONS["v5"], fake, {"Fed": "연준"})
    assert [c[0] for c in fake.calls][-1] == "verify" and record["verify_rounds"] == [[]]
    assert "자체 검증" in md


def test_report_builds_table_and_keeps_manual_scores(tmp_path, monkeypatch):
    monkeypatch.setattr(experiment, "EXP", tmp_path)
    monkeypatch.setattr(experiment, "RESULTS", tmp_path / "results")
    for n, label in [(1, "중립"), (2, "중립"), (3, "다소 비관")]:
        base = tmp_path / "results" / "T" / "v1"
        base.mkdir(parents=True, exist_ok=True)
        (base / f"run{n}.json").write_text(json.dumps({"set": "T", "version": "v1", "status": "ok", "mood_label": label,
                                                       "steps": [{"ok": True, "input_tokens": 100}]}), encoding="utf-8")
    experiment.report()
    path = tmp_path / "scoring.csv"
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    rows[0].update({"정답_이슈_수": "4", "맞힌_이슈_수": "2"})
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    report = experiment.report().read_text(encoding="utf-8")
    assert "| T | v1 | 3 | 중립, 중립, 다소 비관 | 2/3 |" in report
    assert "50%" in report  # 사람이 적은 값이 남아 있어요
