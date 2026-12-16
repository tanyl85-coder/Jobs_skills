#!/usr/bin/env python3
"""Build the job-postings dashboards: one per agency, plus one consolidated.

Reads what the other two scripts produce:
  {slug}-job-postings.json   fetch-agency-jobs.py
  snapshots.csv              fetch-agency-jobs.py (one row per posting per pull)
  analyse-skills.py          imported for the skill, seniority and role readers

Writes dashboards/{slug}.html and dashboards/consolidated.html. Each file is
self-contained — data, styles and script inline, no network calls — so it can
be emailed as an attachment and opened offline in any browser.

Usage:
    python3 build-dashboards.py
"""

from __future__ import annotations

import collections
import csv
import datetime as dt
import html
import importlib.util
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "dashboards"

_spec = importlib.util.spec_from_file_location("analyse_skills", HERE / "analyse-skills.py")
A = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(A)

AGENCIES = [
    ("htx", "HTX", "Home Team Science and Technology Agency"),
    ("govtech", "GovTech", "Government Technology Agency"),
    ("dsta", "DSTA", "Defence Science and Technology Agency"),
]

TWO_YEAR = re.compile(r"two[- ]year contract|2-year (?:fixed[- ]term )?contract", re.I)
SAFE_URL = re.compile(r"^https://(?:jobs\.careers\.gov\.sg|apply\.workable\.com)/")


def norm_title(title: str) -> str:
    return re.sub(r"\s+", " ", title.strip().lower())


def fmt_date(iso: str) -> str:
    return dt.date.fromisoformat(iso).strftime("%-d %b %Y")


def load_history() -> dict[str, dict[str, list[dict]]]:
    """agency -> pull date -> rows, dates ascending."""
    history: dict[str, dict[str, list[dict]]] = collections.defaultdict(dict)
    with (HERE / "snapshots.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            history[row["agency"]].setdefault(row["pulledOn"], []).append(row)
    return {a: dict(sorted(p.items())) for a, p in history.items()}


def change_model(slug: str, jobs: list[dict], pulls: dict[str, list[dict]]) -> dict:
    """How today's postings relate to earlier pulls of the same agency."""
    dates = list(pulls)
    today = dates[-1]
    earlier = dates[:-1]
    first_seen: dict[str, str] = {}
    for d in dates:
        for r in pulls[d]:
            first_seen.setdefault(norm_title(r["jobTitle"]), d)

    prev = earlier[-1] if earlier else None
    prev_ids = {(r["jobId"], r["postingNo"]) for r in pulls[prev]} if prev else set()
    seen_before = {norm_title(r["jobTitle"]) for d in earlier for r in pulls[d]}
    every_pull = (
        set.intersection(*({norm_title(r["jobTitle"]) for r in pulls[d]} for d in dates))
        if len(dates) > 1
        else set()
    )

    status = {}
    for j in jobs:
        t = norm_title(j["jobTitle"])
        if (j["jobId"], j["postingNo"]) in prev_ids:
            status[A.key(j)] = "same"
        elif t in seen_before:
            status[A.key(j)] = "relisted"
        else:
            status[A.key(j)] = "new"
    counts = collections.Counter(status.values())
    gone = (
        {norm_title(r["jobTitle"]) for r in pulls[prev]} - {norm_title(j["jobTitle"]) for j in jobs}
        if prev
        else set()
    )
    return {
        "today": today,
        "prev": prev,
        "first": dates[0],
        "pulls": [{"date": d, "label": fmt_date(d), "n": len(pulls[d])} for d in dates],
        "prevN": len(pulls[prev]) if prev else None,
        "same": counts["same"],
        "relisted": counts["relisted"],
        "new": counts["new"],
        "gone": len(gone),
        "everyPull": sum(1 for j in jobs if norm_title(j["jobTitle"]) in every_pull),
        "everyPullTitles": len(every_pull),
        "status": status,
        "firstSeen": {A.key(j): first_seen.get(norm_title(j["jobTitle"]), today) for j in jobs},
    }


def agency_model(slug: str, short: str, name: str, history: dict) -> dict:
    jobs = json.loads((HERE / f"{slug}-job-postings.json").read_text(encoding="utf-8"))
    a = A.analyse(slug, jobs)
    total = a["total"]
    ch = change_model(slug, jobs, history[slug])
    greenhouse = sum(1 for j in jobs if j["platform"] == "greenhouse")

    skill_fams = sorted(
        ({"label": f, "n": len(A.skill_family_hits(a, f))} for f in A.SKILLS), key=lambda r: -r["n"]
    )
    skills = sorted(
        (
            {"label": k.split("→")[1], "group": k.split("→")[0], "n": len(v)}
            for k, v in a["hits"].items()
        ),
        key=lambda r: (-r["n"], r["label"]),
    )
    fam_order = list(dict.fromkeys([f for f, _ in A.ROLE_FAMILY] + [A.OTHER_FAMILY]))
    role_fams = sorted(
        ({"label": f, "n": a["families"][f]} for f in fam_order if a["families"][f]),
        key=lambda r: -r["n"],
    )
    band_order = [b for b, _ in A.SENIORITY] + [A.UNMARKED]
    seniority = [{"label": b, "n": a["bands"][b]} for b in band_order]

    postings = []
    for j in jobs:
        k = A.key(j)
        url = j.get("url", "")
        postings.append(
            {
                "title": j["jobTitle"],
                "url": url if SAFE_URL.match(url) else "",
                "closes": j["closingDateIso"],
                "days": j["daysToClose"],
                "family": A.role_family(j["jobTitle"]),
                "band": A.first_match(j["jobTitle"], A.SENIORITY, A.UNMARKED),
                "twoGrade": bool(A.COMBINED_GRADE.search(j["jobTitle"])),
                "status": ch["status"][k],
                "firstSeen": ch["firstSeen"][k],
            }
        )
    postings.sort(key=lambda p: (p["firstSeen"], p["title"]))

    two_year = sum(1 for j in jobs if TWO_YEAR.search(" ".join(A.role_lines(j))))
    dated = [j for j in jobs if j["closingDateIso"]]
    return {
        "slug": slug,
        "short": short,
        "name": name,
        "total": total,
        "smallN": total < A.SMALL_N,
        "greenhouse": greenhouse,
        "platforms": a["platforms"],
        "change": {k: v for k, v in ch.items() if k not in ("status", "firstSeen")},
        "combined": a["combined"],
        "twoYear": two_year,
        "dated": len(dated),
        "closing14": sum(1 for j in dated if 0 <= (j["daysToClose"] or -1) <= 14),
        "skillFamilies": skill_fams,
        "skills": skills,
        "skillsAll": {k.split("→")[1]: len(v) for k, v in a["hits"].items()},
        "skillFamilyAll": {r["label"]: r["n"] for r in skill_fams},
        "roleFamilies": role_fams,
        "roleFamilyAll": {f: a["families"][f] for f in fam_order},
        "seniority": seniority,
        "postings": postings,
    }


def page(title: str, model: dict, nav: list[tuple[str, str, bool]]) -> str:
    data = json.dumps(model, ensure_ascii=False).replace("</", "<\\/")
    links = "".join(
        f'<a href="{html.escape(href)}"{" aria-current=page" if cur else ""}>{html.escape(label)}</a>'
        for label, href, cur in nav
    )
    return TEMPLATE.replace("{{TITLE}}", html.escape(title)).replace("{{NAV}}", links).replace(
        "{{DATA}}", data
    )


def main() -> int:
    OUT.mkdir(exist_ok=True)
    history = load_history()
    models = [agency_model(s, short, name, history) for s, short, name in AGENCIES]
    built_on = dt.datetime.now(tz=dt.timezone.utc).date().isoformat()

    nav_items = [(m["short"], f"{m['slug']}.html") for m in models] + [
        ("All three", "consolidated.html")
    ]
    for m in models:
        nav = [(lbl, href, href == f"{m['slug']}.html") for lbl, href in nav_items]
        body = {"kind": "agency", "builtOn": built_on, "agency": m}
        (OUT / f"{m['slug']}.html").write_text(
            page(f"{m['short']} job postings", body, nav), encoding="utf-8"
        )
        print(f"  {m['slug']}.html: {m['total']} postings")

    nav = [(lbl, href, href == "consolidated.html") for lbl, href in nav_items]
    slim = [
        {k: v for k, v in m.items() if k not in ("postings", "skills")} for m in models
    ]
    body = {
        "kind": "consolidated",
        "builtOn": built_on,
        "agencies": slim,
        "skillGroups": {s: g for g, ss in A.SKILLS.items() for s in ss},
        "roleOrder": list(dict.fromkeys([f for f, _ in A.ROLE_FAMILY] + [A.OTHER_FAMILY])),
        "familyOrder": list(A.SKILLS),
    }
    (OUT / "consolidated.html").write_text(
        page("HTX, GovTech and DSTA job postings", body, nav), encoding="utf-8"
    )
    print(f"  consolidated.html -> {OUT}")
    return 0


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<style>
:root {
  color-scheme: light;
  --page: #f9f9f9; --surface: #ffffff; --ink: #191919; --ink-2: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --ring: rgba(11,11,11,0.10);
  --s1: #257de0; --s2: #f47230; --s3: #00b894;
  --o1: #0f4a96; --o2: #257de0; --o3: #84b9f3; --o1-ink: #ffffff; --o2-ink: #ffffff; --o3-ink: #0b0b0b;
  --note: #fff7e6; --note-edge: #f2a600; --wash: rgba(37,125,224,0.08);
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) {
    color-scheme: dark;
    --page: #0b0b0b; --surface: #191919; --ink: #efefef; --ink-2: #9c9c9c;
    --grid: #303030; --axis: #474747; --ring: rgba(255,255,255,0.10);
    --s1: #338ced; --s2: #e76624; --s3: #00a888;
    --o1: #9dc8f7; --o2: #338ced; --o3: #1757ac; --o1-ink: #0b0b0b; --o2-ink: #ffffff; --o3-ink: #ffffff;
    --note: #2a2110; --note-edge: #d28e05; --wash: rgba(51,140,237,0.12);
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #0b0b0b; --surface: #191919; --ink: #efefef; --ink-2: #9c9c9c;
  --grid: #303030; --axis: #474747; --ring: rgba(255,255,255,0.10);
  --s1: #338ced; --s2: #e76624; --s3: #00a888;
  --o1: #9dc8f7; --o2: #338ced; --o3: #1757ac; --o1-ink: #0b0b0b; --o2-ink: #ffffff; --o3-ink: #ffffff;
  --note: #2a2110; --note-edge: #d28e05; --wash: rgba(51,140,237,0.12);
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--ink);
  font: 14px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
.wrap { max-width: 1120px; margin: 0 auto; padding: 24px 20px 64px; }
nav { display: flex; gap: 4px; flex-wrap: wrap; margin-bottom: 20px; }
nav a { color: var(--ink-2); text-decoration: none; padding: 6px 12px; border-radius: 999px;
  border: 1px solid var(--ring); background: var(--surface); }
nav a[aria-current] { color: var(--ink); font-weight: 600; border-color: var(--axis); }
h1 { font-size: 24px; line-height: 1.25; margin: 0 0 4px; font-weight: 650; }
h2 { font-size: 15px; margin: 0 0 2px; font-weight: 600; }
.sub { color: var(--ink-2); margin: 0 0 18px; }
.cap { color: var(--ink-2); margin: 0 0 14px; font-size: 13px; }
.note { background: var(--note); border-left: 3px solid var(--note-edge); padding: 10px 14px;
  border-radius: 6px; margin: 0 0 16px; }
.note p { margin: 4px 0; }
.grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); align-items: start; }
.grid.two { grid-template-columns: repeat(auto-fit, minmax(440px, 1fr)); }
@media (max-width: 520px) { .grid.two { grid-template-columns: 1fr; } }
.card { background: var(--surface); border: 1px solid var(--ring); border-radius: 12px; padding: 18px 20px; min-width: 0; }
.span { grid-column: 1 / -1; }
.kpis { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); margin-bottom: 16px; }
.tile { background: var(--surface); border: 1px solid var(--ring); border-radius: 12px; padding: 14px 16px; }
.tile .lbl { color: var(--ink-2); font-size: 13px; }
.tile .val { font-size: 26px; font-weight: 600; line-height: 1.2; margin-top: 2px; }
.tile .dl { color: var(--ink-2); font-size: 12.5px; margin-top: 2px; }
.tile.hero .val { font-size: 52px; line-height: 1.05; }
.sw { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; vertical-align: 0; }
/* ranked bars */
.bars { display: grid; grid-template-columns: minmax(120px, 38%) 1fr; column-gap: 12px; }
.bars .row { display: contents; }
.bars .name { padding: 4px 0; font-size: 13px; overflow-wrap: anywhere; }
.bars .track { position: relative; display: flex; align-items: center; gap: 6px; min-height: 26px;
  border-left: 1px solid var(--axis); padding-right: 40px; }
.bars .bar { height: 14px; border-radius: 0 4px 4px 0; flex: none; }
.bars .v { color: var(--ink-2); font-size: 12.5px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.hit { cursor: default; outline: none; }
.hit:hover .bar, .hit:focus-visible .bar, .hit:hover .dot, .hit:focus-visible .dot { filter: brightness(1.12); }
.hit:focus-visible { box-shadow: inset 0 0 0 2px var(--s1); border-radius: 4px; }
/* grouped bars */
.gbars .track { flex-direction: column; align-items: stretch; gap: 3px; padding: 6px 40px 6px 0; }
.gbars .g { display: flex; align-items: center; gap: 6px; height: 13px; }
.gbars .bar { height: 8px; }
.gbars .v { font-size: 11.5px; }
.gbars .name { padding: 6px 0; }
.legend { display: flex; flex-wrap: wrap; gap: 14px; margin: 0 0 12px; color: var(--ink-2); font-size: 12.5px; }
/* segmented bar */
.seg { display: flex; gap: 2px; height: 28px; margin: 6px 0 10px; }
.seg > div { border-radius: 4px; display: flex; align-items: center; padding-left: 8px;
  font-size: 12.5px; font-weight: 600; min-width: 0; white-space: nowrap; overflow: visible; }
/* columns */
.cols { display: flex; align-items: flex-end; gap: 18px; height: 170px; border-bottom: 1px solid var(--axis); padding: 0 8px; }
.cols .c { flex: 1; max-width: 64px; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; }
.cols .col { width: 24px; border-radius: 4px 4px 0 0; background: var(--s1); }
.cols .cv { font-size: 12.5px; color: var(--ink); margin-bottom: 4px; font-variant-numeric: tabular-nums; }
.colx { display: flex; gap: 18px; padding: 6px 8px 0; }
.colx span { flex: 1; max-width: 64px; text-align: center; color: var(--ink-2); font-size: 12px; }
/* dumbbell */
.db .track { padding-right: 52px; }
.db .line { position: absolute; height: 2px; background: var(--axis); top: 50%; transform: translateY(-1px); }
.db .dot { position: absolute; width: 12px; height: 12px; border-radius: 50%; top: 50%;
  transform: translate(-6px, -6px); box-shadow: 0 0 0 2px var(--surface); }
.db .plot { position: relative; flex: 1; height: 26px; }
.db .v { position: absolute; right: 0; }
.axisx { display: grid; grid-template-columns: minmax(120px, 38%) 1fr; column-gap: 12px; color: var(--ink-2); font-size: 11.5px; }
.axisx .ticks { position: relative; height: 16px; margin-right: 52px; }
.axisx .ticks span { position: absolute; transform: translateX(-50%); font-variant-numeric: tabular-nums; }
/* tables */
details { margin-top: 12px; }
summary { color: var(--ink-2); cursor: pointer; font-size: 12.5px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--grid); vertical-align: top; }
th { color: var(--ink-2); font-weight: 500; position: sticky; top: 0; background: var(--surface); }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; }
.scroll { overflow-x: auto; }
.tall { max-height: 560px; overflow: auto; }
a { color: var(--s1); }
.pill { display: inline-block; font-size: 11.5px; padding: 1px 8px; border-radius: 999px; border: 1px solid var(--ring); color: var(--ink-2); white-space: nowrap; }
.pill .sw { width: 8px; height: 8px; margin-right: 5px; }
input[type=search] { width: 100%; max-width: 360px; padding: 8px 10px; border-radius: 8px;
  border: 1px solid var(--axis); background: var(--surface); color: var(--ink); font: inherit; margin: 0 0 10px; }
.filters { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 4px; }
select { padding: 7px 8px; border-radius: 8px; border: 1px solid var(--axis); background: var(--surface); color: var(--ink); font: inherit; margin: 0 0 10px; }
#tip { position: fixed; pointer-events: none; z-index: 10; background: var(--surface); color: var(--ink);
  border: 1px solid var(--ring); box-shadow: 0 4px 16px rgba(0,0,0,.12); border-radius: 8px;
  padding: 8px 10px; font-size: 12.5px; max-width: 280px; }
#tip b { font-size: 15px; display: block; }
#tip .k { display: flex; align-items: center; gap: 6px; }
#tip .k i { width: 12px; height: 2px; display: inline-block; }
footer { color: var(--ink-2); font-size: 12.5px; margin-top: 28px; }
footer p { margin: 6px 0; }
@media print { nav, input, select, details summary { display: none; } .card { break-inside: avoid; } }
</style>
</head>
<body>
<div class="wrap">
  <nav aria-label="Dashboards">{{NAV}}</nav>
  <main id="app"></main>
</div>
<div id="tip" hidden></div>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const app = document.getElementById("app");
const tip = document.getElementById("tip");
const SERIES = { htx: "var(--s1)", govtech: "var(--s2)", dsta: "var(--s3)" };
const STATUS = [
  ["same", "Same job ID as last pull", "var(--o1)", "var(--o1-ink)"],
  ["relisted", "Title seen before, new job ID", "var(--o2)", "var(--o2-ink)"],
  ["new", "Title never seen before", "var(--o3)", "var(--o3-ink)"],
];

function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "style") n.style.cssText = v;
    else if (k === "class") n.className = v;
    else n.setAttribute(k, v);
  }
  for (const k of kids.flat()) if (k != null) n.append(k.nodeType ? k : document.createTextNode(String(k)));
  return n;
}
const pct = (n, t) => (t ? Math.round((100 * n) / t) : 0);
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const fmtDate = (iso) => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${MONTHS[m - 1]} ${y}`; };
const sw = (c) => el("span", { class: "sw", style: `background:${c}` });

/* Tooltip: values lead, labels follow; same on hover and keyboard focus. */
function bindTip(node, rows) {
  node.classList.add("hit");
  node.tabIndex = 0;
  const show = (x, y) => {
    tip.replaceChildren();
    for (const r of rows()) {
      tip.append(el("b", {}, r.value));
      tip.append(el("div", { class: "k" }, r.color ? el("i", { style: `background:${r.color}` }) : null, r.label));
    }
    tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.min(x + 14, innerWidth - w - 8) + "px";
    tip.style.top = Math.max(8, Math.min(y + 14, innerHeight - h - 8)) + "px";
  };
  node.addEventListener("pointermove", (e) => show(e.clientX, e.clientY));
  node.addEventListener("pointerleave", () => (tip.hidden = true));
  node.addEventListener("focus", () => { const b = node.getBoundingClientRect(); show(b.left + b.width / 2, b.bottom); });
  node.addEventListener("blur", () => (tip.hidden = true));
}

function tableView(head, rows, numericFrom = 1) {
  return el("details", {}, el("summary", {}, "Show as table"),
    el("div", { class: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, head.map((h, i) => el("th", { class: i >= numericFrom ? "n" : null }, h)))),
      el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c, i) => el("td", { class: i >= numericFrom ? "n" : null }, c))))))));
}

function card(title, caption, ...body) {
  return el("section", { class: "card" }, el("h2", {}, title), caption ? el("p", { class: "cap" }, caption) : null, ...body);
}

function tile(label, value, detail, opts = {}) {
  return el("div", { class: "tile" + (opts.hero ? " hero" : "") },
    el("div", { class: "lbl" }, opts.swatch ? sw(opts.swatch) : null, label),
    el("div", { class: "val" }, value),
    detail ? el("div", { class: "dl" }, detail) : null);
}

/* Ranked horizontal bars, one series. rows: {label, n}; total = share base. */
function rankedBars(rows, total, color, unit = "postings") {
  const max = Math.max(1, ...rows.map((r) => r.n));
  const box = el("div", { class: "bars", role: "list" });
  for (const r of rows) {
    const share = pct(r.n, total);
    const track = el("div", { class: "track" },
      el("div", { class: "bar", style: `width:${(84 * r.n) / max}%;background:${color}` }),
      el("span", { class: "v" }, `${share}%`));
    const row = el("div", { class: "row", role: "listitem" }, el("div", { class: "name" }, r.label), track);
    bindTip(track, () => [{ value: `${share}%`, label: `${r.label} — ${r.n} of ${total} ${unit}`, color }]);
    box.append(row);
  }
  return box;
}

/* Grouped horizontal bars: rows {label, values:{slug:share}}, series [{slug, short}]. */
function groupedBars(rows, series, detail) {
  const box = el("div", { class: "bars gbars", role: "list" });
  for (const r of rows) {
    const track = el("div", { class: "track" },
      series.map((s) => el("div", { class: "g" },
        el("div", { class: "bar", style: `width:${0.84 * r.values[s.slug]}%;background:${SERIES[s.slug]}` }),
        el("span", { class: "v" }, `${r.values[s.slug]}%`))));
    bindTip(track, () => series.map((s) => ({ value: `${r.values[s.slug]}%`, label: `${s.short} — ${detail(r, s)}`, color: SERIES[s.slug] })));
    box.append(el("div", { class: "row", role: "listitem" }, el("div", { class: "name" }, r.label), track));
  }
  return box;
}

function legend(series) {
  return el("div", { class: "legend" }, series.map((s) => el("span", {}, sw(SERIES[s.slug]), `${s.short} (n=${s.total})`)));
}

/* ---------------- agency dashboard ---------------- */
function renderAgency(m) {
  const c = m.change;
  const prevLabel = c.prev ? fmtDate(c.prev) : null;
  app.append(el("h1", {}, `${m.short} job postings`));
  app.append(el("p", { class: "sub" }, `${m.name} · live on Careers@Gov as at ${fmtDate(c.today)} · built ${fmtDate(D.builtOn)}`));

  const notes = [];
  if (m.smallN) notes.push(`Only ${m.total} postings. One posting moves a share by ${Math.round(100 / m.total)} points — read the counts, not the percentages.`);
  if (m.greenhouse) notes.push(`${m.greenhouse} of ${m.total} postings come through Greenhouse, which publishes no closing date, field or employment type. Skills are read from the full posting text, team description included.`);
  if (m.slug === "dsta") notes.push("DSTA routes most engineering hiring outside Careers@Gov. These postings are not a picture of its technical demand.");
  notes.push("Counts are postings, not vacancies: the same role can be closed and re-posted under a new job ID.");
  app.append(el("div", { class: "note" }, notes.map((t) => el("p", {}, t))));

  const delta = c.prevN != null ? `${c.prevN < m.total ? "+" : ""}${m.total - c.prevN} since ${prevLabel} (${c.prevN})` : "first pull";
  const kpis = el("div", { class: "kpis" },
    tile("Postings live", m.total, delta, { hero: true }),
    c.prev ? tile(`Same job ID as ${prevLabel}`, c.same, `${pct(c.same, m.total)}% of today's postings`) : null,
    c.prev ? tile("Re-posted under a new job ID", c.relisted, "title advertised in an earlier pull") : null,
    c.prev ? tile("New titles", c.new, `not seen in any pull since ${fmtDate(c.first)}`) : null,
    c.pulls.length > 2 ? tile(`Titles open in every pull since ${fmtDate(c.first)}`, c.everyPullTitles, `${c.pulls.length} pulls — the hardest to fill`) : null,
    tile("Advertise two grades at once", `${pct(m.combined, m.total)}%`, `${m.combined} of ${m.total} titles`),
    tile("State a two-year contract", `${pct(m.twoYear, m.total)}%`, m.slug === "htx" ? "first contract, then assessed for tenure" : `${m.twoYear} of ${m.total} postings`),
    m.dated ? tile("Closing in the next 14 days", m.closing14, `of ${m.dated} with a published closing date`) : tile("Closing date published", 0, "the platform does not publish one"),
  );
  app.append(kpis);

  const g = el("div", { class: "grid" });
  app.append(g);

  if (c.prev) {
    const parts = STATUS.map(([k, label, color, ink]) => ({ k, label, color, ink, n: c[k] }));
    const seg = el("div", { class: "seg", role: "img", "aria-label": parts.map((p) => `${p.label}: ${p.n}`).join(", ") });
    for (const p of parts) {
      if (!p.n) continue;
      const w = (100 * p.n) / m.total;
      const b = el("div", { style: `flex:${p.n} 1 0;background:${p.color};color:${p.ink}` }, w >= 9 ? String(p.n) : "");
      bindTip(b, () => [{ value: `${p.n} (${pct(p.n, m.total)}%)`, label: p.label, color: p.color }]);
      seg.append(b);
    }
    g.append(el("section", { class: "card span" },
      el("h2", {}, `What changed since ${prevLabel}`),
      el("p", { class: "cap" }, `Today's ${m.total} postings, by how they relate to earlier pulls. ${c.gone} title${c.gone === 1 ? "" : "s"} listed on ${prevLabel} ${c.gone === 1 ? "is" : "are"} no longer advertised.`),
      seg,
      el("div", { class: "legend" }, parts.map((p) => el("span", {}, sw(p.color), p.label))),
      tableView(["Status", "Postings", "Share"], parts.map((p) => [p.label, p.n, `${pct(p.n, m.total)}%`]))));
  }

  if (c.pulls.length > 2) {
    const max = Math.max(...c.pulls.map((p) => p.n));
    const cols = el("div", { class: "cols" });
    for (const p of c.pulls) {
      const col = el("div", { class: "c" }, el("div", { class: "cv" }, p.n), el("div", { class: "col", style: `height:${(130 * p.n) / max}px` }));
      bindTip(col, () => [{ value: `${p.n} postings`, label: `Pulled ${p.label}`, color: "var(--s1)" }]);
      cols.append(col);
    }
    g.append(card("Postings at each pull", "Live postings on the day each snapshot was taken.",
      cols, el("div", { class: "colx" }, c.pulls.map((p) => el("span", {}, p.label.replace(/ \d{4}$/, "")))),
      tableView(["Pulled", "Postings"], c.pulls.map((p) => [p.label, p.n]))));
  }

  g.append(card("Skill families asked for", `Share of the ${m.total} postings mentioning at least one skill in the family.`,
    rankedBars(m.skillFamilies, m.total, "var(--s1)"),
    tableView(["Skill family", "Postings", "Share"], m.skillFamilies.map((r) => [r.label, r.n, `${pct(r.n, m.total)}%`]))));

  const top = m.skills.slice(0, 15);
  g.append(card("Top 15 individual skills", "Dictionary matching on the posting text, boilerplate removed.",
    rankedBars(top, m.total, "var(--s1)"),
    tableView(["Skill", "Family", "Postings", "Share"], m.skills.map((r) => [r.label, r.group, r.n, `${pct(r.n, m.total)}%`]), 2)));

  g.append(card("Role family, from the job title", "What kind of role is being advertised.",
    rankedBars(m.roleFamilies, m.total, "var(--s1)"),
    tableView(["Role family", "Postings", "Share"], m.roleFamilies.map((r) => [r.label, r.n, `${pct(r.n, m.total)}%`]))));

  g.append(card("Seniority, from the job title", "Highest grade named in the title. Two-grade titles count at the higher grade.",
    rankedBars(m.seniority, m.total, "var(--s1)"),
    tableView(["Band", "Postings", "Share"], m.seniority.map((r) => [r.label, r.n, `${pct(r.n, m.total)}%`]))));

  g.append(postingsCard(m));
  app.append(footer());
}

function postingsCard(m) {
  const q = el("input", { type: "search", placeholder: `Search ${m.total} titles`, "aria-label": "Search titles" });
  const fam = el("select", { "aria-label": "Role family" }, el("option", { value: "" }, "All role families"),
    [...new Set(m.postings.map((p) => p.family))].sort().map((f) => el("option", { value: f }, f)));
  const st = el("select", { "aria-label": "Status" }, el("option", { value: "" }, "Any status"),
    STATUS.map(([k, label]) => el("option", { value: k }, label)));
  const body = el("tbody", {});
  const count = el("span", { class: "cap" });
  const statusOf = Object.fromEntries(STATUS.map(([k, label, color]) => [k, { label, color }]));
  const draw = () => {
    const term = q.value.trim().toLowerCase();
    const rows = m.postings.filter((p) => (!term || p.title.toLowerCase().includes(term)) && (!fam.value || p.family === fam.value) && (!st.value || p.status === st.value));
    body.replaceChildren(...rows.map((p) => {
      const s = statusOf[p.status];
      const title = p.url ? el("a", { href: p.url, target: "_blank", rel: "noopener noreferrer" }, p.title) : p.title;
      return el("tr", {},
        el("td", {}, title),
        el("td", {}, p.family),
        el("td", {}, p.band, p.twoGrade ? el("div", { class: "cap", style: "margin:0" }, "two grades") : null),
        el("td", {}, fmtDate(p.firstSeen)),
        el("td", {}, el("span", { class: "pill" }, sw(s.color), s.label)),
        el("td", {}, p.closes ? fmtDate(p.closes) : "—"));
    }));
    count.textContent = `${rows.length} of ${m.postings.length} shown`;
  };
  [q, fam, st].forEach((n) => n.addEventListener("input", draw));
  draw();
  return el("section", { class: "card span" },
    el("h2", {}, "Every posting"),
    el("p", { class: "cap" }, `Oldest first by the earliest pull the title appears in. Pulls began ${fmtDate(m.change.first)}, so "${fmtDate(m.change.first)}" means open at least since then — possibly longer. The top of the list is what has stayed open longest.`),
    el("div", { class: "filters" }, q, fam, st, count),
    el("div", { class: "scroll tall" }, el("table", {},
      el("thead", {}, el("tr", {}, ["Title", "Role family", "Seniority", "In pulls since", "Status", "Closes"].map((h) => el("th", {}, h)))),
      body)));
}

/* ---------------- consolidated dashboard ---------------- */
function renderConsolidated() {
  const ag = D.agencies;
  const series = ag.map((a) => ({ slug: a.slug, short: a.short, total: a.total }));
  const today = ag[0].change.today;
  app.append(el("h1", {}, "HTX, GovTech and DSTA job postings"));
  app.append(el("p", { class: "sub" }, `Three agencies side by side · live on Careers@Gov as at ${fmtDate(today)} · built ${fmtDate(D.builtOn)}`));
  app.append(el("div", { class: "note" },
    el("p", {}, el("strong", {}, "Before comparing: "), "every figure is a share of that agency's own postings. Posting counts are not hiring volume — agencies route different shares of their hiring through Careers@Gov."),
    el("p", {}, "GovTech posts through Greenhouse, which leaves field, employment type and closing date blank, so only job titles and posting text are compared. Its postings also run longer, which nudges its skill mentions up slightly; compare the shape of each agency, not small gaps."),
    el("p", {}, `DSTA has ${ag.find((a) => a.slug === "dsta").total} postings and is shown for completeness only.`)));

  app.append(el("div", { class: "kpis" }, ag.map((a) => {
    const c = a.change;
    const d = c.prevN != null ? `${c.prevN < a.total ? "+" : ""}${a.total - c.prevN} since ${fmtDate(c.prev)}` : "";
    return tile(`${a.short} postings live`, a.total, d, { swatch: SERIES[a.slug] });
  })));

  const g = el("div", { class: "grid two" });
  app.append(g);

  const roles = D.roleOrder.map((f) => ({ label: f, values: Object.fromEntries(ag.map((a) => [a.slug, pct(a.roleFamilyAll[f] || 0, a.total)])) }))
    .filter((r) => Object.values(r.values).some((v) => v > 0));
  g.append(card("Role family, from the job title", "What kind of role each agency is advertising.",
    legend(series),
    groupedBars(roles, series, (r, s) => `${ag.find((a) => a.slug === s.slug).roleFamilyAll[r.label] || 0} of ${s.total} postings`),
    tableView(["Role family", ...series.map((s) => s.short)], roles.map((r) => [r.label, ...series.map((s) => `${r.values[s.slug]}%`)]))));

  const fams = D.familyOrder.map((f) => ({ label: f, values: Object.fromEntries(ag.map((a) => [a.slug, pct(a.skillFamilyAll[f] || 0, a.total)])) }));
  g.append(card("Skill families asked for", "Share of postings mentioning at least one skill in the family.",
    legend(series),
    groupedBars(fams, series, (r, s) => `${ag.find((a) => a.slug === s.slug).skillFamilyAll[r.label] || 0} of ${s.total} postings`),
    tableView(["Skill family", ...series.map((s) => s.short)], fams.map((r) => [r.label, ...series.map((s) => `${r.values[s.slug]}%`)]))));

  g.append(dumbbellCard(ag));

  const offer = el("div", { class: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, ["", ...series.map((s) => s.short)].map((h, i) => el("th", { class: i ? "n" : null }, i ? el("span", {}, sw(SERIES[series[i - 1].slug]), h) : h)))),
    el("tbody", {},
      el("tr", {}, el("td", {}, "Advertise two grades at once"), ag.map((a) => el("td", { class: "n" }, `${pct(a.combined, a.total)}%`))),
      el("tr", {}, el("td", {}, "State a two-year contract"), ag.map((a) => el("td", { class: "n" }, `${pct(a.twoYear, a.total)}%`))),
      el("tr", {}, el("td", {}, "Publish a closing date"), ag.map((a) => el("td", { class: "n" }, `${pct(a.dated, a.total)}%`))))));
  g.append(el("section", { class: "card span" }, el("h2", {}, "How the roles are offered"),
    el("p", { class: "cap" }, "From titles and posting text. HTX's two-year contract is a first contract before tenure; GovTech's are fixed-term roles."), offer));

  const churn = el("div", { class: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, ["", "Live", "Same job ID", "Re-posted, new ID", "New title", "Titles gone"].map((h, i) => el("th", { class: i ? "n" : null }, h)))),
    el("tbody", {}, ag.map((a) => {
      const c = a.change;
      return el("tr", {}, el("td", {}, sw(SERIES[a.slug]), `${a.short} vs ${c.prev ? fmtDate(c.prev) : "—"}`),
        [a.total, `${c.same} (${pct(c.same, a.total)}%)`, `${c.relisted} (${pct(c.relisted, a.total)}%)`, `${c.new} (${pct(c.new, a.total)}%)`, c.gone].map((v) => el("td", { class: "n" }, v)));
    }))));
  g.append(el("section", { class: "card span" }, el("h2", {}, "What changed since the last pull"),
    el("p", { class: "cap" }, "HTX closes postings and re-posts the same titles under new job IDs; GovTech keeps postings open. So a falling HTX job-ID count is not a sign the roles were filled."),
    churn));

  app.append(footer());
}

function dumbbellCard(ag) {
  const h = ag.find((a) => a.slug === "htx"), gt = ag.find((a) => a.slug === "govtech");
  const rows = Object.keys(D.skillGroups).map((s) => ({ label: s, a: pct(h.skillsAll[s] || 0, h.total), b: pct(gt.skillsAll[s] || 0, gt.total) }))
    .sort((x, y) => Math.abs(y.a - y.b) - Math.abs(x.a - x.b)).slice(0, 12);
  const max = Math.min(100, Math.ceil(Math.max(...rows.flatMap((r) => [r.a, r.b])) / 20) * 20);
  const pos = (v) => `${(100 * v) / max}%`;
  const box = el("div", { class: "bars db", role: "list" });
  for (const r of rows) {
    const lo = Math.min(r.a, r.b), hi = Math.max(r.a, r.b);
    const plot = el("div", { class: "plot" },
      el("div", { class: "line", style: `left:${pos(lo)};width:calc(${pos(hi)} - ${pos(lo)})` }),
      el("div", { class: "dot", style: `left:${pos(r.a)};background:${SERIES.htx}` }),
      el("div", { class: "dot", style: `left:${pos(r.b)};background:${SERIES.govtech}` }));
    const lead = r.a > r.b ? "HTX" : "GovTech";
    const ratio = Math.min(r.a, r.b) ? `×${(Math.max(r.a, r.b) / Math.min(r.a, r.b)).toFixed(1).replace(/\.0$/, "")}` : "only";
    const track = el("div", { class: "track" }, plot, el("span", { class: "v" }, `${lead} ${ratio}`));
    bindTip(track, () => [
      { value: `${r.a}%`, label: `HTX — ${h.skillsAll[r.label] || 0} of ${h.total}`, color: SERIES.htx },
      { value: `${r.b}%`, label: `GovTech — ${gt.skillsAll[r.label] || 0} of ${gt.total}`, color: SERIES.govtech }]);
    box.append(el("div", { class: "row", role: "listitem" }, el("div", { class: "name" }, r.label), track));
  }
  const ticks = el("div", { class: "axisx" }, el("span"), el("div", { class: "ticks" },
    [0, 0.25, 0.5, 0.75, 1].map((f) => el("span", { style: `left:${100 * f}%` }, `${Math.round(max * f)}%`))));
  return el("section", { class: "card span" },
    el("h2", {}, "Where HTX and GovTech ask for different things"),
    el("p", { class: "cap" }, "The 12 skills with the widest gap, by share of each agency's postings. GovTech builds software in product teams; HTX buys, integrates and runs systems for operational users. DSTA is left out — too few postings to compare."),
    el("div", { class: "legend" }, el("span", {}, sw(SERIES.htx), `HTX (n=${h.total})`), el("span", {}, sw(SERIES.govtech), `GovTech (n=${gt.total})`)),
    box, ticks,
    tableView(["Skill", "HTX", "GovTech", "Gap"], rows.map((r) => [r.label, `${r.a}%`, `${r.b}%`, `${r.a > r.b ? "+" : ""}${r.a - r.b} pts`])));
}

function footer() {
  return el("footer", {},
    el("p", {}, "Source: Careers@Gov open dataset (github.com/opengovsg/careersgovsg-jobs-data). Built by agency-jobs/build-dashboards.py."),
    el("p", {}, "Skills are dictionary matching on posting text after each agency's boilerplate is removed: a skill worded differently scores zero. Role family, seniority and two-grade flags are read from job titles; checked against 100 hand-labelled titles (96–100% agreement)."),
    el("p", {}, "Posting text is written to attract applicants. It describes the role as advertised, not necessarily the work."));
}

if (D.kind === "agency") renderAgency(D.agency); else renderConsolidated();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    raise SystemExit(main())
