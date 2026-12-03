// 메인 화면: 최신 한 줄 요약을 가운데 크게, 그 아래로 지난 한 줄 요약을 날짜별로 쭉 보여줘요.
// 지난 요약이 많아지면 20개씩 페이지(1, 2, 3 …)로 나눠요. 주소: #/p/2
// ">"를 누르면 화면이 옆으로 넘어가 그 시간대의 이슈와 원문 기사를 보여줘요. 주소: #/b/<id>
// 기사 제목과 LLM이 쓴 글은 모두 textContent로 넣어서, 그 안의 HTML이 실행되지 않아요.

const DATA = "data/";
const PAGE_SIZE = 20;
const MOOD_CLASS = { "비관": "m-2", "다소 비관": "m-1", "중립": "m0", "다소 낙관": "m1", "낙관": "m2" };
const STATUS_LABEL = { new: "새 이슈", ongoing: "진행 중", escalating: "악화", easing: "완화" };
const CHANGE_LABEL = { better: "직전보다 나아짐", worse: "직전보다 나빠짐", same: "직전과 비슷" };
const ALERT_LABEL = { watch: "주의", alert: "경보" };

const TZ = { timeZone: "Asia/Seoul" };
const dayFmt = new Intl.DateTimeFormat("ko-KR", { ...TZ, month: "numeric", day: "numeric", weekday: "short" });
const dayLongFmt = new Intl.DateTimeFormat("ko-KR", { ...TZ, year: "numeric", month: "long", day: "numeric", weekday: "long" });
const timeFmt = new Intl.DateTimeFormat("ko-KR", { ...TZ, hour: "2-digit", minute: "2-digit", hour12: false });
const fullFmt = (iso) => `${dayFmt.format(new Date(iso))} ${timeFmt.format(new Date(iso))} (한국 시간)`;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false || child === "") continue;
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

const moodChip = (label) => label ? el("span", { class: `chip ${MOOD_CLASS[label] || "m0"}` }, label) : null;
const alertChip = (level) => ALERT_LABEL[level] ? el("span", { class: `chip ${level}` }, ALERT_LABEL[level]) : null;
let listScroll = 0;  // 상세 화면에서 돌아오면 보던 위치로 돌아가요
const openDetail = (id) => {
  listScroll = window.scrollY;
  location.hash = `#/b/${encodeURIComponent(id)}`;
};

// ---------- 메인 화면 ----------

function renderHero(entry) {
  const hero = document.getElementById("hero");
  if (!entry) {
    hero.replaceChildren(el("p", { class: "empty" }, "아직 브리핑이 없어요."));
    return;
  }
  hero.replaceChildren(
    el("p", { class: "hero-label" }, "지금 미국 경제 한 줄 요약"),
    el("h1", { class: "hero-headline" }, entry.headline),
    el("div", { class: "hero-meta" },
      moodChip(entry.mood), alertChip(entry.alert),
      el("span", {}, `${fullFmt(entry.window_end)} 요약`)),
    el("button", { type: "button", class: "hero-more", onclick: () => openDetail(entry.id) },
      "이슈와 원문 기사 보기", el("span", { class: "arrow", "aria-hidden": "true" }, "›")),
  );
}

function pageNumbers(page, pages) {
  // 페이지가 많으면 1 … 4 5 6 … 12 처럼 앞뒤와 현재 근처만 보여줘요
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1);
  const keep = new Set([1, pages, page - 1, page, page + 1]);
  const out = [];
  for (let p = 1; p <= pages; p++) {
    if (keep.has(p)) out.push(p);
    else if (out[out.length - 1] !== "…") out.push("…");
  }
  return out;
}

function renderPager(page, pages) {
  const nav = document.getElementById("pager");
  if (pages <= 1) {
    nav.replaceChildren();
    nav.hidden = true;
    return;
  }
  const link = (p, label, extra = {}) => el("a", { href: `#/p/${p}`, class: "page", ...extra }, label);
  nav.hidden = false;
  nav.replaceChildren(
    page > 1 ? link(page - 1, "‹ 이전", { class: "page step", "aria-label": "이전 페이지" }) : null,
    ...pageNumbers(page, pages).map((p) => p === "…"
      ? el("span", { class: "page gap", "aria-hidden": "true" }, "…")
      : link(p, String(p), { "aria-current": p === page ? "page" : null, "aria-label": `${p}페이지` })),
    page < pages ? link(page + 1, "다음 ›", { class: "page step", "aria-label": "다음 페이지" }) : null,
  );
}

function renderTimeline(past, page) {
  const list = document.getElementById("timeline");
  const pages = Math.max(1, Math.ceil(past.length / PAGE_SIZE));
  page = Math.min(Math.max(1, page), pages);
  document.getElementById("timeline-count").textContent = past.length ? `총 ${past.length}건` : "";

  if (!past.length) {
    list.replaceChildren(el("li", { class: "empty-row" }, "아직 지난 요약이 없어요."));
    renderPager(1, 1);
    return;
  }
  const rows = [];
  let lastDay = null;
  for (const e of past.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)) {
    const d = new Date(e.window_end);
    const day = dayLongFmt.format(d);
    if (day !== lastDay) {
      rows.push(el("li", { class: "day" }, day));  // 날짜가 바뀌는 곳에 날짜 제목을 넣어요
      lastDay = day;
    }
    rows.push(el("li", {}, el("button", {
      type: "button", class: "row", onclick: () => openDetail(e.id), "aria-label": `${timeFmt.format(d)} ${e.headline} 자세히 보기`,
    }, el("span", { class: "when" }, timeFmt.format(d)),
      el("span", { class: "line" }, moodChip(e.mood), e.headline),
      el("span", { class: "go", "aria-hidden": "true" }, "›"))));
  }
  list.replaceChildren(...rows);
  renderPager(page, pages);
}

// ---------- 자세히 보기 화면 ----------

function renderDetail(b) {
  const root = document.getElementById("detail");
  const mood = b.mood || {};
  const analyzed = b.stats ? b.stats.picked : b.window.article_count;
  const level = b.alert && b.alert.level;

  const issues = el("ol", { class: "issues" }, (b.top_issues || []).map((t) =>
    el("li", { class: "issue" },
      el("div", { class: "issue-head" },
        el("span", { class: `chip status ${t.status}` }, STATUS_LABEL[t.status] || t.status),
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
    el("div", { class: "detail-meta" }, moodChip(mood.label),
      CHANGE_LABEL[mood.change_vs_last] ? el("span", {}, CHANGE_LABEL[mood.change_vs_last]) : null,
      el("span", {}, `${fullFmt(b.window.end)} · 기사 ${analyzed}건 분석`)),
    el("h2", { class: "detail-headline" }, b.headline),
    ALERT_LABEL[level] ? el("p", { class: `alert-box ${level}` }, el("strong", {}, ALERT_LABEL[level]), b.alert.reason) : null,
    mood.reasons && mood.reasons.length ? el("ul", { class: "reasons" }, mood.reasons.map((r) => el("li", {}, r))) : null,
    b.changes_since_last ? el("p", { class: "changes" }, `지난 브리핑 대비: ${b.changes_since_last}`) : null,
    el("p", { class: "section-label" }, "주요 이슈"),
    issues,
    b.watchlist && b.watchlist.length ? el("p", { class: "section-label" }, "앞으로 지켜볼 점") : null,
    b.watchlist && b.watchlist.length ? el("ul", { class: "watchlist" }, b.watchlist.map((w) => el("li", {}, w))) : null,
  ].filter(Boolean));
}

// ---------- 화면 전환 ----------

const track = document.getElementById("track");
const listScreen = document.getElementById("list-screen");
const detailScreen = document.getElementById("detail-screen");
let past = [];
let cameFromList = false;
let onDetail = false;

let slideTimer;
function slideTo(detail) {
  const [incoming, outgoing] = detail ? [detailScreen, listScreen] : [listScreen, detailScreen];
  // 들어오는 화면을 먼저 펼치고, 나가는 화면은 inert로 키보드·화면 읽기 프로그램이 가지 않게 해요
  clearTimeout(slideTimer);
  incoming.classList.remove("off");
  incoming.inert = false;
  outgoing.inert = true;
  requestAnimationFrame(() => track.classList.toggle("show-detail", detail));
  slideTimer = setTimeout(() => outgoing.classList.add("off"), 360);
}

async function route() {
  const detail = location.hash.match(/^#\/b\/(.+)$/);
  if (detail) {
    try {
      renderDetail(await getJson(`briefings/${encodeURIComponent(decodeURIComponent(detail[1]))}.json`));
    } catch {
      document.getElementById("detail").replaceChildren(el("p", { class: "empty" }, "브리핑을 불러오지 못했어요."));
    }
    slideTo(true);
    onDetail = true;
    window.scrollTo({ top: 0 });
    document.getElementById("back").focus({ preventScroll: true });
    return;
  }
  const pageMatch = location.hash.match(/^#\/p\/(\d+)$/);
  const page = pageMatch ? Number(pageMatch[1]) : 1;
  renderTimeline(past, page);
  slideTo(false);
  if (onDetail) {
    window.scrollTo({ top: listScroll });
  } else if (pageMatch) {
    document.getElementById("timeline-title").scrollIntoView({ block: "start" });  // 페이지를 넘기면 목록 처음으로
  }
  onDetail = false;
}

document.getElementById("back").addEventListener("click", () => {
  if (cameFromList) history.back();
  else location.hash = "";
});
window.addEventListener("hashchange", () => {
  cameFromList = cameFromList || !location.hash.startsWith("#/b/");
  route();
});

async function main() {
  let entries = [];
  try {
    entries = (await getJson("index.json")).briefings || [];
  } catch { /* 아직 데이터가 없으면 빈 화면을 보여줘요 */ }
  entries = entries.filter((e) => !e.quiet);  // 기사가 적어 건너뛴 시간대는 보여주지 않아요
  renderHero(entries[0]);
  past = entries.slice(1);
  cameFromList = !location.hash.startsWith("#/b/");
  route();
}

main();
