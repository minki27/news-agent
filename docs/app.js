// docs/data/의 JSON을 읽어 브리핑을 그려요.
// 기사 제목과 LLM이 쓴 글은 모두 textContent로 넣어서, 그 안의 HTML이 실행되지 않아요.

const DATA = "data/";
const MOOD_CLASS = { "비관": "m-2", "다소 비관": "m-1", "중립": "m0", "다소 낙관": "m1", "낙관": "m2" };
const STATUS_LABEL = { new: "새 이슈", ongoing: "진행 중", escalating: "악화", easing: "완화" };
const CHANGE_LABEL = { better: "직전보다 나아짐", worse: "직전보다 나빠짐", same: "직전과 비슷" };

const kst = new Intl.DateTimeFormat("ko-KR", {
  timeZone: "Asia/Seoul", month: "long", day: "numeric", weekday: "short", hour: "2-digit", minute: "2-digit",
});
const fmt = (iso) => kst.format(new Date(iso)) + " (한국 시간)";

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else node.setAttribute(k, v);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === "") continue;
    node.append(child instanceof Node ? child : String(child));
  }
  return node;
}

function safeUrl(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
  } catch { return null; }
}

async function getJson(path) {
  const res = await fetch(DATA + path, { cache: "no-cache" });
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
}

function renderAlert(b) {
  const box = document.getElementById("alert");
  const level = b.alert && b.alert.level;
  if (!level || level === "none" || b.quiet) { box.hidden = true; return; }
  box.replaceChildren(el("strong", {}, level === "alert" ? "경보" : "주의"), b.alert.reason || "지켜볼 이슈가 있어요.");
  box.className = `alert level-${level}`;
  box.hidden = false;
}

function renderBriefing(b) {
  const root = document.getElementById("briefing");
  const analyzed = b.stats ? b.stats.picked : b.window.article_count;
  const when = `${fmt(b.window.end)} · 기사 ${analyzed}건 분석`;

  if (b.quiet) {
    root.replaceChildren(el("div", { class: "meta" }, when), el("p", { class: "headline" }, b.headline));
    return;
  }

  const mood = b.mood || {};
  const meta = el("div", { class: "meta" },
    el("span", { class: `mood ${MOOD_CLASS[mood.label] || "m0"}` }, `분위기 · ${mood.label}`),
    CHANGE_LABEL[mood.change_vs_last] ? el("span", {}, CHANGE_LABEL[mood.change_vs_last]) : null,
    el("span", {}, when));

  const issues = el("ol", { class: "issues" }, (b.top_issues || []).map((t) =>
    el("li", { class: "issue" },
      el("div", { class: "issue-head" },
        el("span", { class: `status ${t.status}` }, STATUS_LABEL[t.status] || t.status),
        el("h3", { class: "issue-title" }, t.title)),
      el("p", {}, t.what),
      el("p", { class: "why" }, t.why_it_matters),
      el("ul", { class: "sources", "aria-label": "원문 기사" }, (t.sources || []).map((s) => {
        const href = safeUrl(s.url);
        return el("li", {}, el("span", { class: "outlet" }, s.outlet),
          href ? el("a", { href, target: "_blank", rel: "noopener noreferrer" }, s.title) : s.title);
      })))));

  // replaceChildren은 null을 "null" 글자로 넣어서, 빈 칸은 미리 걸러요
  root.replaceChildren(...[
    meta,
    el("h2", { class: "headline" }, b.headline),
    mood.reasons && mood.reasons.length ? el("ul", { class: "reasons" }, mood.reasons.map((r) => el("li", {}, r))) : null,
    b.changes_since_last ? el("p", { class: "changes" }, `지난 브리핑 대비: ${b.changes_since_last}`) : null,
    el("p", { class: "section-label" }, "주요 이슈"),
    issues,
    b.watchlist && b.watchlist.length ? el("p", { class: "section-label" }, "앞으로 지켜볼 점") : null,
    b.watchlist && b.watchlist.length ? el("ul", { class: "watchlist" }, b.watchlist.map((w) => el("li", {}, w))) : null,
  ].filter(Boolean));
}

function renderHistory(entries, currentId, onPick) {
  const list = document.getElementById("history");
  list.replaceChildren(...entries.map((e) =>
    el("li", { class: e.quiet ? "quiet" : "" },
      el("button", { type: "button", "aria-current": e.id === currentId ? "true" : null, "data-id": e.id },
        el("span", { class: "when" }, fmt(e.window_end).replace(" (한국 시간)", "")),
        el("span", { class: "line" }, e.quiet ? "특이사항 없음" : `${e.mood ? `[${e.mood}] ` : ""}${e.headline}`)))));
  list.onclick = (ev) => {
    const btn = ev.target.closest("button[data-id]");
    if (btn) onPick(btn.dataset.id);
  };
}

async function main() {
  let index;
  try {
    index = await getJson("index.json");
  } catch {
    document.getElementById("briefing").replaceChildren(el("p", { class: "empty" }, "아직 브리핑이 없어요."));
    return;
  }
  const entries = index.briefings || [];
  if (!entries.length) {
    document.getElementById("briefing").replaceChildren(el("p", { class: "empty" }, "아직 브리핑이 없어요."));
    return;
  }
  document.getElementById("updated").textContent = `마지막 업데이트: ${fmt(index.updated_at)}`;

  const latestFull = entries.find((e) => !e.quiet) || entries[0];

  async function show(id, push) {
    try {
      const b = await getJson(`briefings/${encodeURIComponent(id)}.json`);
      renderBriefing(b);
      renderAlert(b);
      renderHistory(entries, id, (next) => show(next, true));
      if (push) {
        history.replaceState(null, "", `#${id}`);
        document.getElementById("briefing").scrollIntoView({ behavior: "smooth", block: "start" });
      }
    } catch {
      document.getElementById("briefing").replaceChildren(el("p", { class: "empty" }, "브리핑을 불러오지 못했어요."));
    }
  }

  const fromHash = decodeURIComponent(location.hash.slice(1));
  await show(entries.some((e) => e.id === fromHash) ? fromHash : latestFull.id, false);
}

main();
