"""5단계 프롬프트 체인. 단계마다 Claude Code를 한 번씩 부르고, 응답 JSON을 코드로 검사해요.

형식이 틀리면 무엇이 틀렸는지 알려 주고 그 단계만 한 번 다시 실행해요.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

CATEGORIES = {"macro", "fed_policy", "markets", "corporate", "trade", "labor", "energy", "tech", "other"}
DIRECTIONS = {"positive", "negative", "mixed", "neutral"}
MOOD_SCORES = {"비관": -2, "다소 비관": -1, "중립": 0, "다소 낙관": 1, "낙관": 2}
STATUSES = {"new", "ongoing", "escalating", "easing"}
ALERT_LEVELS = {"none", "watch", "alert"}
PROBLEM_TYPES = {"출처 없음", "숫자 불일치", "과장", "누락", "투자 권유"}


class StepError(ValueError):
    pass


def extract_json(text: str) -> dict:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise StepError("응답에서 JSON 객체를 찾지 못했어요")
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        raise StepError(f"JSON 문법 오류: {e}")
    if not isinstance(data, dict):
        raise StepError("JSON 최상위가 객체가 아니에요")
    return data


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise StepError(msg)


def _str_list(value) -> list[str]:
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


class Chain:
    def __init__(self, runner, prompts_dir: Path, retries: int = 1):
        self.runner = runner
        self.prompts_dir = Path(prompts_dir)
        self.retries = retries
        self.log: list[dict] = []

    def _prompt(self, filename: str) -> str:
        return (self.prompts_dir / filename).read_text(encoding="utf-8")

    def _run(self, step: str, filename: str, payload: dict, check) -> dict:
        system = self._prompt(filename)
        base = json.dumps(payload, ensure_ascii=False, indent=1)
        user, last_error = base, None
        for attempt in range(self.retries + 1):
            res = self.runner(system, user)
            entry = {"step": step, "attempt": attempt + 1, "duration_ms": res.get("duration_ms"),
                     "input_tokens": res.get("input_tokens"), "output_tokens": res.get("output_tokens")}
            try:
                result = check(extract_json(res["text"]))
                self.log.append({**entry, "ok": True})
                return result
            except StepError as e:
                last_error = str(e)
                # 어떤 응답이 형식을 어겼는지 나중에 볼 수 있게 앞뒤 일부를 남겨요
                text = res.get("text") or ""
                self.log.append({**entry, "ok": False, "error": last_error,
                                 "raw_head": text[:300], "raw_tail": text[-300:] if len(text) > 300 else ""})
                user = (f"{base}\n\n[형식 오류] 이전 응답에 문제가 있었어요: {last_error}\n"
                        "지시한 형식에 맞는 JSON 하나만 다시 출력해.")
        raise StepError(f"{step} 단계 실패: {last_error}")

    # [1] 관련성 분류
    def filter(self, articles: list[dict]) -> dict:
        ids = {a["id"] for a in articles}

        def check(d):
            kept, dropped = d.get("kept"), d.get("dropped")
            _require(isinstance(kept, list) and isinstance(dropped, list), "kept와 dropped는 배열이어야 해요")
            seen = []
            for item in kept + dropped:
                _require(isinstance(item, dict) and item.get("id") in ids, f"입력에 없는 id가 있어요: {item}")
                seen.append(item["id"])
            _require(len(seen) == len(set(seen)), "같은 id가 두 번 나왔어요")
            missing = ids - set(seen)
            _require(not missing, f"분류하지 않은 id가 있어요: {sorted(missing)}")
            for item in kept:
                if item.get("category") not in CATEGORIES:
                    item["category"] = "other"
            return {"kept": kept, "dropped": dropped}

        return self._run("filter", "1_filter.md", {"articles": articles}, check)

    # [2] 이슈 묶기·중요도
    def cluster(self, articles: list[dict], active_issues: list[dict]) -> dict:
        ids = {a["id"] for a in articles}
        active_ids = {i["issue_id"] for i in active_issues}

        def check(d):
            issues = d.get("issues")
            _require(isinstance(issues, list) and issues, "issues는 비어 있지 않은 배열이어야 해요")
            used = set()
            for issue in issues:
                _require(isinstance(issue, dict), "이슈는 객체여야 해요")
                art = _str_list(issue.get("article_ids"))
                unknown = [a for a in art if a not in ids]
                _require(not unknown, f"입력에 없는 기사 id가 있어요: {unknown}")
                art = [a for a in art if a not in used]  # 두 이슈에 들어간 기사는 처음 이슈에만 남겨요
                used.update(art)
                issue["article_ids"] = art
                _require(isinstance(issue.get("title_ko"), str) and issue["title_ko"].strip(), "title_ko가 비어 있어요")
                imp = issue.get("importance")
                _require(isinstance(imp, int) and 1 <= imp <= 5, f"importance는 1~5 정수여야 해요: {imp}")
                _require(issue.get("direction") in DIRECTIONS, f"direction 값이 잘못됐어요: {issue.get('direction')}")
                if issue.get("issue_ref") not in active_ids:
                    issue["issue_ref"] = "new"
            issues = [i for i in issues if i["article_ids"]]
            _require(issues, "기사가 들어간 이슈가 없어요")
            issues.sort(key=lambda i: -i["importance"])
            return {"issues": issues}

        return self._run("cluster", "2_cluster.md", {"articles": articles, "active_issues": active_issues}, check)

    # [3] 분위기 판단
    def mood(self, issues: list[dict], previous: dict | None) -> dict:
        issue_ids = {i["issue_id"] for i in issues}

        def check(d):
            _require(d.get("label") in MOOD_SCORES, f"label 값이 잘못됐어요: {d.get('label')}")
            d["score"] = MOOD_SCORES[d["label"]]
            for key in ("evidence_for", "evidence_against"):
                items = d.get(key) if isinstance(d.get(key), list) else []
                d[key] = [e for e in items if isinstance(e, dict) and e.get("issue_id") in issue_ids]
            if d.get("confidence") not in {"low", "medium", "high"}:
                d["confidence"] = "low"
            if d.get("change_vs_last") not in {"better", "worse", "same", "unknown"}:
                d["change_vs_last"] = "unknown"
            return d

        return self._run("mood", "3_mood.md", {"issues": issues, "previous": previous}, check)

    # [4] 한국어 브리핑 작성
    def briefing(self, issues: list[dict], mood: dict, previous: dict | None, glossary: dict,
                 fix_requests: list[dict] | None = None) -> dict:
        issue_articles = {i["issue_id"]: {a["id"] for a in i["articles"]} for i in issues}
        all_articles = set().union(*issue_articles.values())

        def check(d):
            _require(isinstance(d.get("headline"), str) and d["headline"].strip(), "headline이 비어 있어요")
            tops = d.get("top_issues")
            _require(isinstance(tops, list) and 1 <= len(tops) <= 6, "top_issues는 1~6개여야 해요")
            for t in tops:
                _require(isinstance(t, dict) and t.get("issue_id") in issue_articles,
                         f"입력에 없는 issue_id예요: {t.get('issue_id') if isinstance(t, dict) else t}")
                for key in ("title", "what", "why_it_matters"):
                    _require(isinstance(t.get(key), str) and t[key].strip(), f"{t['issue_id']}의 {key}가 비어 있어요")
                sources = _str_list(t.get("sources"))
                _require(sources, f"{t['issue_id']}에 출처가 없어요")
                unknown = [s for s in sources if s not in all_articles]
                _require(not unknown, f"{t['issue_id']}에 입력에 없는 출처 id가 있어요: {unknown}")
                t["sources"] = sources
                if t.get("status") not in STATUSES:
                    t["status"] = "ongoing"
            alert = d.get("alert") if isinstance(d.get("alert"), dict) else {}
            if alert.get("level") not in ALERT_LEVELS:
                alert = {"level": "none", "reason": ""}
            d["alert"] = {"level": alert["level"], "reason": str(alert.get("reason", ""))}
            d["mood_reasons"] = _str_list(d.get("mood_reasons"))
            d["watchlist"] = _str_list(d.get("watchlist"))
            d["changes_since_last"] = str(d.get("changes_since_last") or "")
            return d

        payload = {"issues": issues, "mood": mood, "previous": previous, "glossary": glossary,
                   "fix_requests": fix_requests or []}
        return self._run("briefing", "4_briefing.md", payload, check)

    # [5] 자체 검증
    def verify(self, briefing: dict, articles: list[dict]) -> dict:
        def check(d):
            problems = d.get("problems")
            _require(isinstance(problems, list), "problems는 배열이어야 해요")
            _require(isinstance(d.get("pass"), bool), "pass는 true/false여야 해요")
            problems = [p for p in problems if isinstance(p, dict)]
            for p in problems:
                if p.get("type") not in PROBLEM_TYPES:
                    p["type"] = "누락"
            # 문제를 적어 놓고 통과라고 하면 문제가 있는 쪽으로 봐요
            return {"problems": problems, "pass": d["pass"] and not problems}

        return self._run("verify", "5_verify.md", {"briefing": briefing, "articles": articles}, check)
