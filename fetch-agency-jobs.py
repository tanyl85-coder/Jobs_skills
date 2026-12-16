#!/usr/bin/env python3
"""Pull one or more agencies' postings out of the Careers@Gov open dataset.

Source: https://github.com/opengovsg/careersgovsg-jobs-data — a GitHub Action
mirrors every listing on jobs.careers.gov.sg into data/job-listings.json. This
script downloads that whole-of-government file ONCE, splits out the agencies
named below, adds the fields a reader needs (a working URL, readable dates),
and writes JSON, CSV and a markdown index per agency.

Agencies do not post through the same platform, and that changes what the data
contains. See PLATFORM NOTES below and the README before comparing them.

Usage:
    python3 fetch-agency-jobs.py                     # every agency in AGENCIES
    python3 fetch-agency-jobs.py htx dsta            # named slugs only
    python3 fetch-agency-jobs.py --source PATH       # local file, no download
    python3 fetch-agency-jobs.py --agency "Ministry of Manpower" --slug mom
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import pathlib
import sys
import urllib.request

SOURCE_URL = (
    "https://raw.githubusercontent.com/opengovsg/"
    "careersgovsg-jobs-data/main/data/job-listings.json"
)
OUT_DIR = pathlib.Path(__file__).resolve().parent

# slug -> exact agency name as it appears upstream. Exact, not substring: a
# substring match on "Home Team" also catches the Home Team Academy.
AGENCIES = {
    "htx": "Home Team Science and Technology Agency (HTX)",
    "govtech": "Government Technology Agency",
    "dsta": "Defence Science and Technology Agency",
}

# PLATFORM NOTES
# hrp (HTX, DSTA): full structured data — field, employmentType, closingDate,
#   and free text split across jobDescription / jobResponsibilities /
#   jobRequirements.
# greenhouse (GovTech): jobResponsibilities and jobRequirements are EMPTY, the
#   whole posting sits in jobDescription as raw HTML, and field, employmentType,
#   workArrangement and closingDate are mostly blank or null. Anything computed
#   off those fields is not comparable with an hrp agency.

# One row per posting per pull: the history that change tracking (re-listing,
# how long a title has been open) is computed from. Small on purpose — no text.
SNAPSHOT_FILE = "snapshots.csv"
SNAPSHOT_FIELDS = ("agency", "pulledOn", "jobId", "postingNo", "jobTitle")

# Long free-text fields. Kept in the JSON, dropped from the CSV so the CSV
# stays openable in a spreadsheet.
LONG_FIELDS = (
    "agencyDescription",
    "jobDescription",
    "jobResponsibilities",
    "jobRequirements",
)


def load(source: str | None) -> list[dict]:
    if source:
        return json.loads(pathlib.Path(source).read_text(encoding="utf-8"))
    with urllib.request.urlopen(SOURCE_URL, timeout=600) as response:
        return json.loads(response.read().decode("utf-8"))


def iso(ms: int | None) -> str:
    """Unix milliseconds -> YYYY-MM-DD. Upstream leaves this null on greenhouse,
    and some HRP postings use 9999-12-30 to mean "no deadline" — both become ""."""
    if not ms:
        return ""
    date = dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc).date()
    return "" if date.year >= 9000 else date.isoformat()


def posting_url(job: dict) -> str:
    platform, job_id, posting_no = job["platform"], job["jobId"], job["postingNo"]
    if platform == "hrp":
        return f"https://jobs.careers.gov.sg/jobs/hrp/{job_id}/{posting_no}"
    if platform == "greenhouse":
        return f"https://jobs.careers.gov.sg/jobs/greenhouse/{job_id}?gh_jid={job_id}"
    if platform == "workable":
        return f"https://apply.workable.com/j/{posting_no}"
    return ""


def enrich(job: dict, today: dt.date) -> dict:
    closing = iso(job.get("closingDate"))
    out = dict(job)
    out["url"] = posting_url(job)
    out["startDateIso"] = iso(job.get("startDate"))
    out["closingDateIso"] = closing
    out["daysToClose"] = (
        (dt.date.fromisoformat(closing) - today).days if closing else None
    )
    return out


def write_csv(jobs: list[dict], path: pathlib.Path) -> None:
    columns = [k for k in jobs[0] if k not in LONG_FIELDS]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(jobs)


def record_snapshot(path: pathlib.Path, slug: str, jobs: list[dict], pulled_on: str) -> None:
    """Add this pull to the history, replacing any earlier pull of the same agency
    on the same day, so re-running a refresh is safe."""
    rows = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as handle:
            rows = [
                r for r in csv.DictReader(handle)
                if not (r["agency"] == slug and r["pulledOn"] == pulled_on)
            ]
    rows += [
        {
            "agency": slug,
            "pulledOn": pulled_on,
            "jobId": j["jobId"],
            "postingNo": j["postingNo"],
            "jobTitle": j["jobTitle"],
        }
        for j in jobs
    ]
    rows.sort(key=lambda r: (r["agency"], r["pulledOn"], r["jobTitle"], r["jobId"]))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SNAPSHOT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def write_index(jobs: list[dict], path: pathlib.Path, agency: str, today: dt.date) -> None:
    no_deadline = sum(1 for j in jobs if not j["closingDateIso"])
    past = sum(1 for j in jobs if j["daysToClose"] is not None and j["daysToClose"] < 0)
    notes = [f"{len(jobs)} postings, as at {today.isoformat()}."]
    if past:
        notes.append(
            f"{past} are marked (past) — still listed upstream, but the closing date has gone by."
        )
    if no_deadline:
        notes.append(
            f"{no_deadline} publish no closing date (the platform does not provide one)."
        )
    notes.append("Generated by `fetch-agency-jobs.py` — edit the script, not this file.")

    lines = [
        f"# {agency} postings on Careers@Gov",
        "",
        " ".join(notes),
        "",
        "| Closes | Job title | Field | Experience | Employment type |",
        "|---|---|---|---|---|",
    ]
    for job in jobs:
        title = job["jobTitle"].replace("|", "\\|")
        days = job["daysToClose"]
        closes = job["closingDateIso"] or "—"
        if days is not None and days < 0:
            closes += " (past)"
        lines.append(
            f"| {closes} "
            f"| [{title}]({job['url']}) "
            f"| {job['field'] or '—'} "
            f"| {job['experienceRequired'] or '—'} "
            f"| {job['employmentType'] or '—'} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "slugs",
        nargs="*",
        help=f"which agencies to write (default all): {', '.join(AGENCIES)}",
    )
    parser.add_argument("--source", help="local job-listings.json instead of fetching")
    parser.add_argument("--agency", help="an agency name not in AGENCIES (substring match)")
    parser.add_argument("--slug", help="output prefix for --agency")
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()

    if args.agency and not args.slug:
        parser.error("--agency also needs --slug (it names the output files)")

    wanted = {s: AGENCIES[s] for s in args.slugs} if args.slugs else dict(AGENCIES)
    for slug in args.slugs:
        if slug not in AGENCIES:
            parser.error(f"unknown slug '{slug}'. Known: {', '.join(AGENCIES)}")

    listings = load(args.source)
    today = dt.datetime.now(tz=dt.timezone.utc).date()
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    targets = [(s, n, False) for s, n in wanted.items()]
    if args.agency:
        targets.append((args.slug, args.agency, True))

    failed = False
    for slug, name, substring in targets:
        if substring:
            matched = [j for j in listings if name.lower() in (j.get("agency") or "").lower()]
        else:
            matched = [j for j in listings if j.get("agency") == name]
        if not matched:
            print(f"  {slug}: NO POSTINGS matched '{name}'", file=sys.stderr)
            failed = True
            continue

        jobs = [enrich(j, today) for j in matched]
        # Soonest closing first; postings without a deadline last.
        jobs.sort(
            key=lambda j: (j["closingDateIso"] == "", j["closingDateIso"], j["jobTitle"])
        )
        (out_dir / f"{slug}-job-postings.json").write_text(
            json.dumps(jobs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        write_csv(jobs, out_dir / f"{slug}-job-postings.csv")
        write_index(jobs, out_dir / f"{slug}-job-postings.md", matched[0]["agency"], today)
        record_snapshot(out_dir / SNAPSHOT_FILE, slug, jobs, today.isoformat())
        platforms = sorted({j["platform"] for j in jobs})
        print(f"  {slug}: {len(jobs)} postings ({'/'.join(platforms)})")

    print(f"from {len(listings)} listings -> {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
