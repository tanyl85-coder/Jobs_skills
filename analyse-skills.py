#!/usr/bin/env python3
"""Read what each agency asks for out of its own job postings, and compare.

Inputs are the {slug}-job-postings.json files written by fetch-agency-jobs.py.
For each agency this strips recruitment boilerplate, matches a curated skill
dictionary against what is left, and reports how many postings ask for each
skill. It then lines the agencies up side by side on the measures that are
comparable across posting platforms.

WHAT IS COMPARABLE. HTX and DSTA post through HRP; GovTech posts through
Greenhouse, which leaves field, employmentType, closingDate and the split
responsibilities/requirements text empty. So cross-agency comparison here is
built only on the job title (seniority, role family, combined-grade postings)
and on the free text (skills). Nothing is computed off the structured fields.

This is dictionary matching, not inference. It finds what SKILLS looks for and
nothing else, so recall is bounded by the dictionary. Treat every count as
"postings mentioning X", never as "the agency needs exactly X".

Usage:
    python3 analyse-skills.py                 # every {slug}-job-postings.json here
    python3 analyse-skills.py htx govtech     # named slugs only
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import html
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent

# A line repeated across more than this share of one agency's postings is that
# agency's recruitment boilerplate (the agency blurb, contract clause, EEO text).
# 15%, not higher: GovTech's blurb exists in several template variants, each in
# under a quarter of its postings, and the blurb names "Data Science & AI" and
# "Cybersecurity" — left in, it inflates exactly the skills worth comparing.
# Checked by hand: at 15% every stripped line is blurb, benefits or a header.
BOILERPLATE_SHARE = 0.15
# ...but never fewer than this many postings, or a small agency loses real
# requirement lines that two or three of its postings happen to share.
BOILERPLATE_MIN_POSTINGS = 5

# Below this many postings a percentage moves too much on one posting to quote.
SMALL_N = 20

# Seniority from explicit title markers only, highest wins. Deliberately coarse
# so it means the same thing at every agency. "Manager" is NOT a grade here: at
# GovTech it is a role family (Product Manager), at HTX it is a grade.
SENIORITY = [
    ("Director / Head", r"\bdirector\b|\bhead\b|\bchief\b"),
    ("Principal / Staff", r"\bprincipal\b|\bstaff\b(?!\s+officer)|\bdistinguished\b"),
    ("Lead", r"\blead\b"),
    ("Senior", r"\bsenior\b|\bsnr\b|\bsr\.?\b"),
    ("Entry", r"\bassociate\b|\bjunior\b|\bintern(?:ship)?\b|\bgraduate\b|\bexecutive\b"),
]
UNMARKED = "No grade marker"

# A title advertising two grades at once: "Lead Engineer / Engineer",
# "Senior / Software Engineer", "Manager/Senior Manager".
GRADE = r"(?:senior|snr|sr|lead|principal|staff|assistant|deputy|associate|engineer|manager|executive|director|specialist|scientist)"
# Words may sit either side of the slash: "Senior / Software Engineer" is
# Senior Software Engineer or Software Engineer.
COMBINED_GRADE = re.compile(rf"\b{GRADE}\b[^/,()]{{0,25}}/[^/,()]{{0,25}}\b{GRADE}\b", re.I)

# Role family from the title. Titles follow two conventions: GovTech writes
# "Product Manager, AI Programme" (function, then client or domain); HTX writes
# "Head, Cyber Threat Intelligence, xCyber" (grade, then function). So the title
# is split into segments and the first segment that says more than a grade is
# classified — see role_family(). Within a segment the first pattern wins, so
# order matters: a Lead Cybersecurity Engineer is cyber, a Data Engineer is data.
ROLE_FAMILY = [
    ("Cybersecurity", r"cyber|\bsecurity\b|threat|\bCISO\b|offensive|\bGRC\b|vulnerab|\bCVDP?\b"),
    ("Science & forensics", r"forensic|scientist|chemist|\bCBRNE\b|biometric|crime scene"),
    ("AI & data", r"\bAI\b|machine learning|\bML\b|\bMLOps\b|\bLLM\b|\bdata\b|analytics|\bxdata\b"),
    ("Design", r"designer|\bUX\b|\bUI\b|product design|\bdesign\b"),
    ("Product", r"\bproduct\b"),
    ("Corporate & policy", r"communicat|\bcomms\b|media|marketing|finance|procure|human resources|\bHR\b|scholarship|audit|legal|\bpolic(?:y|ies)\b|strateg|partnership|engagement|plans\b|secretary|licensing|building|estate|facilit|corporate"),
    ("Engineering", r"engineer|developer|\bdevops\b|\bSRE\b|\bcloud\b|platform|infrastructure|infra\b|architect|robotics|software|network|wireless|mobile core|transmission|sensor|systems"),
    ("Programme & delivery", r"programme|program\b|project|delivery"),
]
# A graduate or internship scheme name ("Technology Associate Programme") says
# how someone enters, not what they do — read past it to the discipline.
SCHEME = re.compile(r"(?:associate|graduate|internship|intern)\s+programme", re.I)
# A segment made only of these words names a grade, not a function.
GRADE_ONLY = re.compile(
    r"^(?:\s|/|&|-|senior|snr|sr|lead|principal|staff|assistant|deputy|associate|junior|"
    r"head|director|chief|manager|engineer|officer|executive|specialist)*$",
    re.I,
)
OTHER_FAMILY = "Corporate & policy"

# Curated skill dictionary. Patterns are deliberately tight — a loose pattern
# inflates a count and the count is the whole point.
SKILLS: dict[str, dict[str, str]] = {
    "AI & data": {
        "Machine learning": r"machine learning|\bML\b|deep learning|neural network",
        "Generative AI / LLM": r"\bLLM\b|large language model|generative ai|\bgenai\b|foundation model|prompt engineer|agentic",
        "Computer vision": r"computer vision|vision-ai|image (?:analysis|processing|recognition)|video analytic",
        "MLOps": r"\bMLOps\b|model (?:deployment|serving|lifecycle|monitoring)|ml pipeline",
        "Data engineering": r"data (?:engineer|pipeline|ingestion|warehous|lake)|\bETL\b",
        "Data analytics": r"data (?:analytic|analysis|scien)|\banalytics\b|statistical (?:analysis|model)",
        "Data governance": r"data (?:governance|quality|stewardship)",
    },
    "Cloud & platform": {
        "Cloud engineering": r"\bcloud\b",
        "Kubernetes / containers": r"kubernetes|\bk8s\b|container|docker|openshift",
        "DevOps / CI-CD": r"devops|\bCI/?CD\b|continuous (?:integration|deployment|delivery)",
        "Infrastructure as code": r"infrastructure[- ]as[- ]code|terraform|ansible|\bIaC\b",
        "Site reliability": r"\bSRE\b|site reliability|observability|reliability engineer",
    },
    "Software engineering": {
        "Software development": r"software (?:develop|engineer|applicat)|programming|\bcoding\b",
        "Programming languages": r"\bpython\b|\bjava\b|\bc\+\+|javascript|typescript|\bgolang\b|\.NET\b|\bc#|\breact\b|\bnode\.?js\b",
        "APIs & integration": r"\bAPIs?\b|microservice|systems? integration|integration (?:test|layer|platform|architecture)",
        "Testing & QA": r"\btesting\b|\bQA\b|quality assurance|test (?:plan|case|automation)|\bUAT\b",
        "Solution architecture": r"\barchitect",
        "Product design / UX": r"\bUX\b|\bUI/UX\b|user experience|human[- ]cent|product design|user research",
    },
    "Cybersecurity": {
        "Cybersecurity": r"cyber ?security|\bcyber\b|information security|infosec",
        "Threat & incident response": r"threat (?:intel|hunt|detect|model)|incident response|\bSOC\b|penetration test|vulnerabilit",
        "Security governance": r"security (?:governance|policy|polic|compliance|audit|architecture)|\bISO ?27",
    },
    "Infrastructure & operations": {
        "ICT infrastructure": r"\bICT\b|IT infrastructure|\bnetwork(?:s|ing)?\b|data ?cent(?:re|er)|\bserver",
        "Systems administration": r"systems? (?:admin|sustainment|maintenance)|service (?:desk|management)|\bITIL\b",
        "Operational technology": r"operational (?:system|technology|readiness)|ops systems|command and control",
    },
    "Engineering & sciences": {
        "Electronics / hardware": r"electronic|hardware|\bsensor|robotic|\bIoT\b|embedded|\bUAV\b|aerial system",
        "Forensics": r"forensic",
        "Systems engineering": r"systems engineering|requirements engineering|verification and validation",
        "Research & development": r"\bR&D\b|research and development|prototyp",
    },
    "Delivery & product": {
        "Project management": r"project manage|\bPMP\b|programme manage|program manage",
        "Product management": r"product manage|product owner|product road ?map|\bbacklog\b",
        "Agile ways of working": r"\bagile\b|\bscrum\b|\bsprint\b|iterative deliver",
        "Vendor & procurement": r"\bvendor|procure|\bRFP\b|\btender\b|contract manage|contract administration",
        "Budget & resource planning": r"\bbudget|resource (?:plan|alloc)|cost manage",
    },
    "Governance & assurance": {
        "Policy & governance": r"\bgovernance\b|\bpolic(?:y|ies)\b|standard operating|\bSOP\b",
        "Compliance & audit": r"complian|\baudit\b|regulatory|accredit",
        "Risk management": r"risk (?:manage|mitigat|register|assessment)|\brisks\b",
    },
    "Working with people": {
        "Stakeholder management": r"stakeholder|\bliais|cross[- ]functional|\bpartnership",
        "Communication": r"communicat|presentation skill|written and (?:verbal|oral)|articulat",
        "Team leadership": r"lead(?:ing)? (?:a |the )?team|people manage|mentor|coach|supervis",
        "Working independently": r"work(?:s|ing)? independently|self[- ]motivat|self[- ]start|minimal supervision",
        "Analytical & problem solving": r"analytical|problem[- ]solving|critical thinking|troubleshoot",
    },
}


def key(job: dict) -> str:
    return f"{job['platform']}|{job['jobId']}|{job['postingNo']}"


def html_to_lines(text: str) -> str:
    """Greenhouse text is raw HTML. Turn block elements into line breaks."""
    text = re.sub(r"(?i)<\s*(?:br|/p|/li|/h\d|/div|/tr)\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(text)


def role_lines(job: dict) -> list[str]:
    parts = [job["jobDescription"], job["jobResponsibilities"], job["jobRequirements"]]
    text = "\n".join(html_to_lines(p) if "<" in p else p for p in parts)
    out = []
    for line in re.split(r"[\n\r]+", text):
        line = re.sub(r"\s+", " ", line.replace("•", " ").replace(" ", " "))
        line = line.strip(" \t-–—*·")
        if len(line) > 15:
            out.append(line)
    return out


def strip_boilerplate(jobs: list[dict]) -> tuple[dict[str, str], int]:
    """Drop lines that repeat across most of one agency's postings."""
    per_job, freq = {}, collections.Counter()
    for job in jobs:
        lines = role_lines(job)
        per_job[key(job)] = lines
        freq.update(set(lines))
    cutoff = max(len(jobs) * BOILERPLATE_SHARE, BOILERPLATE_MIN_POSTINGS)
    boiler = {line for line, n in freq.items() if n > cutoff}
    return {k: " ".join(l for l in v if l not in boiler) for k, v in per_job.items()}, len(boiler)


def first_match(title: str, table: list[tuple[str, str]], default: str) -> str:
    for label, pattern in table:
        if re.search(pattern, title, re.I):
            return label
    return default


def title_segments(title: str) -> list[str]:
    """'Lead Engineer / Engineer (Product Design), AI Products' ->
    ['Lead Engineer / Engineer', 'Product Design', 'AI Products']."""
    out = []
    for part in re.split(r",| [-–] ", title):
        outside = re.sub(r"\([^)]*\)?", " ", part).strip()
        if outside:
            out.append(outside)
        out.extend(p.strip() for p in re.findall(r"\(([^)]*)\)?", part) if p.strip())
    return out


def role_family(title: str) -> str:
    """Classify the first segment that matches a family, reading left to right.
    Grade-only segments and scheme names are skipped; so is a segment that
    matches nothing (a team name like "Central Services"), because a later
    segment ("ICT Infra") usually says what the work is. Checked against 100
    hand-labelled titles — see the README."""
    for segment in title_segments(title):
        if GRADE_ONLY.match(segment) or SCHEME.search(segment):
            continue
        family = first_match(segment, ROLE_FAMILY, "")
        if family:
            return family
    return OTHER_FAMILY


def pct(n: int, total: int) -> str:
    return f"{100 * n / total:.0f}%" if total else "—"


def bar(n: int, total: int, width: int = 24) -> str:
    return "█" * round(n / total * width) if total else ""


def analyse(slug: str, jobs: list[dict]) -> dict:
    text_by_job, boiler_count = strip_boilerplate(jobs)
    hits: dict[str, set[str]] = collections.defaultdict(set)
    rows = []
    for job in jobs:
        k = key(job)
        band = first_match(job["jobTitle"], SENIORITY, UNMARKED)
        family = role_family(job["jobTitle"])
        for skill_family, skills in SKILLS.items():
            for skill, pattern in skills.items():
                if re.search(pattern, text_by_job[k], re.I):
                    hits[f"{skill_family}→{skill}"].add(k)
                    rows.append(
                        {
                            "agency": slug,
                            "jobId": job["jobId"],
                            "postingNo": job["postingNo"],
                            "jobTitle": job["jobTitle"],
                            "seniority": band,
                            "roleFamily": family,
                            "skillFamily": skill_family,
                            "skill": skill,
                        }
                    )
    return {
        "slug": slug,
        "agency": jobs[0]["agency"],
        "jobs": jobs,
        "total": len(jobs),
        "platforms": sorted({j["platform"] for j in jobs}),
        "boiler": boiler_count,
        "hits": hits,
        "rows": rows,
        "bands": collections.Counter(first_match(j["jobTitle"], SENIORITY, UNMARKED) for j in jobs),
        "families": collections.Counter(role_family(j["jobTitle"]) for j in jobs),
        "combined": sum(1 for j in jobs if COMBINED_GRADE.search(j["jobTitle"])),
    }


def skill_family_hits(a: dict, family: str) -> set[str]:
    return set().union(*(a["hits"].get(f"{family}→{s}", set()) for s in SKILLS[family]))


def band_order(counter: collections.Counter) -> list[str]:
    order = [b for b, _ in SENIORITY] + [UNMARKED]
    return [b for b in order if counter[b]]


def write_agency(a: dict, out_dir: pathlib.Path, today: dt.date) -> None:
    total = a["total"]
    small = total < SMALL_N
    out = [
        f"# What {a['agency']} is asking for: skills across {total} job postings",
        "",
        f"Generated by `analyse-skills.py` on {today.isoformat()} from "
        f"`{a['slug']}-job-postings.json`. Edit the script, not this file.",
        "",
    ]
    if small:
        out += [
            f"> **Only {total} postings.** Every percentage below moves by "
            f"{100 / total:.0f} points on a single posting. Read the counts, not the shares,"
            " and do not rank skills against each other on this basis.",
            "",
        ]
    if "greenhouse" in a["platforms"]:
        out += [
            "> **Posted through Greenhouse.** The whole posting is one HTML block with no"
            " separate requirements section, and structured fields (field, employment type,"
            " closing date) are mostly empty. Skills are read from the full text after HTML is"
            " stripped, so they include what the team does as well as what the candidate"
            " needs.",
            "",
        ]
    out += [
        "## How to read this",
        "",
        f"Each number is **how many of the {total} postings mention that skill at least once** —"
        " not how many people the agency wants.",
        "",
        f"Recruitment boilerplate was removed first ({a['boiler']} lines repeated across more"
        f" than {int(BOILERPLATE_SHARE * 100)}% of this agency's postings, and at least"
        f" {BOILERPLATE_MIN_POSTINGS} of them), so the counts reflect role-specific text only.",
        "",
        "**This is dictionary matching, not inference.** It finds the terms listed in the script"
        " and nothing else. A skill worded differently reads as zero.",
        "",
        "## Demand by skill",
        "",
    ]
    fam_totals = sorted(
        ((f, len(skill_family_hits(a, f))) for f in SKILLS), key=lambda t: -t[1]
    )
    for family, n in fam_totals:
        out += [
            f"### {family} — {n} of {total} postings ({pct(n, total)})",
            "",
            "| Skill | Postings | Share | |",
            "|---|---:|---:|---|",
        ]
        for skill in sorted(SKILLS[family], key=lambda s: -len(a["hits"].get(f"{family}→{s}", ()))):
            m = len(a["hits"].get(f"{family}→{skill}", ()))
            out.append(f"| {skill} | {m} | {pct(m, total)} | {bar(m, total)} |")
        out.append("")

    out += ["## Seniority, from title markers", "", "| Band | Postings | Share |", "|---|---:|---:|"]
    for b in band_order(a["bands"]):
        out.append(f"| {b} | {a['bands'][b]} | {pct(a['bands'][b], total)} |")
    out += [
        "",
        f"**{a['combined']} of {total} postings ({pct(a['combined'], total)}) advertise two grades"
        " at once** (e.g. \"Lead Engineer / Engineer\", \"Senior / Software Engineer\"). They are"
        " counted at the higher grade above.",
        "",
        "## Role family, from title",
        "",
        "| Family | Postings | Share |",
        "|---|---:|---:|",
    ]
    for fam, n in a["families"].most_common():
        out.append(f"| {fam} | {n} | {pct(n, total)} |")
    out += [
        "",
        "## Files",
        "",
        f"- `{a['slug']}-skills-analysis.md` — this file.",
        "- `skills-by-posting.csv` — one row per posting-skill pair, all agencies, for pivoting.",
        "- `skills-comparison.md` — the agencies side by side.",
        "",
    ]
    (out_dir / f"{a['slug']}-skills-analysis.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def write_comparison(analyses: list[dict], out_dir: pathlib.Path, today: dt.date) -> None:
    head = " | ".join(f"{a['slug'].upper()} (n={a['total']})" for a in analyses)
    sep = "|---|" + "---:|" * len(analyses)
    small = [a for a in analyses if a["total"] < SMALL_N]

    out = [
        "# Agencies side by side",
        "",
        f"Generated by `analyse-skills.py` on {today.isoformat()}. Edit the script, not this file.",
        "",
        "## Before you compare anything",
        "",
        "Every figure below is **a share of that agency's own postings on Careers@Gov**. That is"
        " the only unit that survives the differences between agencies, and it has limits:",
        "",
        "- **Posting counts are not comparable.** Agencies differ in how much of their hiring"
        " goes through Careers@Gov at all. A low count may mean a separate careers portal, not"
        " low demand. Never read the n= figures as relative hiring volume.",
        "- **Platforms differ.** Greenhouse postings carry the whole posting as one text block"
        " (team description included); HRP postings separate requirements. Greenhouse text is"
        " longer, so it will mention more skills per posting for reasons unrelated to demand."
        " Compare the *shape* of each column, not the level across columns.",
        "- **Only title and free text are used.** Structured fields (field, employment type,"
        " closing date) are empty on Greenhouse and so are not compared at all.",
    ]
    for a in small:
        out.append(
            f"- **{a['slug'].upper()} has only {a['total']} postings.** One posting moves its"
            f" shares by {100 / a['total']:.0f} points. Treat its column as indicative."
        )
    out += [
        "",
        "| | " + " | ".join(a["slug"].upper() for a in analyses) + " |",
        "|---|" + "---|" * len(analyses),
        "| Postings on Careers@Gov | " + " | ".join(str(a["total"]) for a in analyses) + " |",
        "| Platform | " + " | ".join("/".join(a["platforms"]) for a in analyses) + " |",
        "",
        "## Role family, from title",
        "",
        "What kind of role each agency is advertising. Title-based, so comparable across platforms.",
        "",
        f"| Family | {head} |",
        sep,
    ]
    fam_order = list(dict.fromkeys([f for f, _ in ROLE_FAMILY] + [OTHER_FAMILY]))
    for fam in fam_order:
        cells = [pct(a["families"][fam], a["total"]) for a in analyses]
        out.append(f"| {fam} | " + " | ".join(cells) + " |")

    out += ["", "## Seniority, from title markers", "", f"| Band | {head} |", sep]
    for b in [b for b, _ in SENIORITY] + [UNMARKED]:
        cells = [pct(a["bands"][b], a["total"]) for a in analyses]
        out.append(f"| {b} | " + " | ".join(cells) + " |")
    out.append(
        "| **Advertise two grades at once** | "
        + " | ".join(f"**{pct(a['combined'], a['total'])}**" for a in analyses)
        + " |"
    )

    out += [
        "",
        "## Skill families",
        "",
        "Share of each agency's postings mentioning at least one skill in the family.",
        "",
        f"| Skill family | {head} |",
        sep,
    ]
    for fam in SKILLS:
        cells = [pct(len(skill_family_hits(a, fam)), a["total"]) for a in analyses]
        out.append(f"| {fam} | " + " | ".join(cells) + " |")

    out += ["", "## Individual skills", "", f"| Skill | {head} |", sep]
    for fam, skills in SKILLS.items():
        out.append(f"| **{fam}** |" + " |" * len(analyses))
        for skill in skills:
            cells = [pct(len(a["hits"].get(f"{fam}→{skill}", ())), a["total"]) for a in analyses]
            out.append(f"| {skill} | " + " | ".join(cells) + " |")
    out.append("")
    (out_dir / "skills-comparison.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slugs", nargs="*", help="agency slugs (default: every *-job-postings.json)")
    parser.add_argument("--dir", default=str(HERE), help="where the postings JSON lives")
    parser.add_argument("--out-dir", default=str(HERE))
    args = parser.parse_args()

    src = pathlib.Path(args.dir)
    slugs = args.slugs or sorted(p.name.removesuffix("-job-postings.json") for p in src.glob("*-job-postings.json"))
    # Stable, meaningful column order for the known agencies.
    preferred = ["htx", "govtech", "dsta"]
    slugs = sorted(slugs, key=lambda s: (preferred.index(s) if s in preferred else len(preferred), s))

    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    today = dt.datetime.now(tz=dt.timezone.utc).date()

    analyses = []
    for slug in slugs:
        jobs = json.loads((src / f"{slug}-job-postings.json").read_text(encoding="utf-8"))
        a = analyse(slug, jobs)
        write_agency(a, out_dir, today)
        analyses.append(a)
        print(f"  {slug}: {a['total']} postings, {len(a['rows'])} posting-skill pairs, "
              f"{a['boiler']} boilerplate lines stripped")

    rows = [r for a in analyses for r in a["rows"]]
    with (out_dir / "skills-by-posting.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    if len(analyses) > 1:
        write_comparison(analyses, out_dir, today)
    print(f"-> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
