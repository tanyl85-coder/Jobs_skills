# HTX, GovTech and DSTA: what their job postings say

**As at 27 September 2026, with one correction dated 1 December 2026 (§5).** For current
figures, open the dashboards in [`dashboards/`](dashboards/). Written from that day's pull of Careers@Gov and the generated
[`skills-comparison.md`](skills-comparison.md). The data refreshes by script; this report is
judgement and does not. Re-run both scripts, then re-read this against the new numbers.

---

## In one paragraph

HTX and GovTech recruit for the same technical talent pool, but their postings describe two
different organisations. GovTech advertises like a product company that builds software in
house: product managers, designers, agile delivery, DevOps and site reliability. HTX advertises
like an engineering agency that acquires, integrates and sustains systems for operational users:
project management, vendors, budgets, infrastructure, hardware and cyber. They also make
different offers. 95% of HTX postings carry a two-year first contract, and 73% advertise two
grades at once. DSTA posts permanent roles, but its 12 postings on
Careers@Gov are too few, and too corporate, to show its engineering demand.

---

## 1. Before comparing anything

Three things limit what can be compared, and each one would lead to a wrong conclusion if
ignored.

| | HTX | GovTech | DSTA |
|---|---:|---:|---:|
| Postings on Careers@Gov | 66 | 275 | 12 |
| Posting platform | HRP | Greenhouse (274 of 275) | HRP |
| Postings with a closing date | 66 | 8 | 12 |
| Structured field / employment type filled | Yes | No (274 of 275 blank) | Yes |

- **Posting counts are not hiring volume.** GovTech's 275 against DSTA's 12 does not mean
  GovTech hires 23 times more. Agencies route different shares of hiring through Careers@Gov.
  DSTA's 12 are implausibly few for an agency of its scale, and half are corporate roles
  (Secretary, Procurement, HR scholarship, building projects). Before drawing any conclusion,
  confirm where DSTA's engineering hiring actually goes. It very likely runs through a channel
  this data does not see.
- **The platforms record different things.** GovTech posts through Greenhouse, which leaves
  field, employment type and closing date empty and puts the whole posting in one HTML block. So
  every comparison here uses only the **job title** (role family, seniority, grade design) and
  the **free text** (skills). Nothing is computed from the structured fields.
- **Compare shares, not levels, and only where the gap is large.** Each figure is a share of
  that agency's own postings. After boilerplate is removed, GovTech's median posting is about
  17% longer than HTX's, which nudges its skill mentions up slightly. The gaps discussed below
  are several times larger than that nudge.

**DSTA is shown in the tables but left out of the findings.** With 12 postings, one posting
moves a share by 8 points.

## 2. Two operating models

The clearest finding is what each agency asks its technical people to do.

| Skill (share of postings mentioning it) | HTX | GovTech | Gap |
|---|---:|---:|---|
| Product management | 12% | 58% | GovTech ×5 |
| Product design / UX | 8% | 40% | GovTech ×5 |
| Agile ways of working | 8% | 37% | GovTech ×5 |
| Site reliability | 3% | 19% | GovTech ×6 |
| DevOps / CI-CD | 15% | 30% | GovTech ×2 |
| Project management | 32% | 12% | HTX ×3 |
| Budget & resource planning | 33% | 12% | HTX ×3 |
| Vendor & procurement | 41% | 25% | HTX ×1.6 |
| ICT infrastructure | 56% | 22% | HTX ×2.5 |
| Cybersecurity | 44% | 15% | HTX ×3 |
| Electronics / hardware | 38% | 15% | HTX ×2.5 |
| Systems administration | 11% | 1% | HTX ×11 |

The job titles tell the same story:

| Role family (from title) | HTX | GovTech |
|---|---:|---:|
| Product + Design | 5% | 43% |
| Engineering | 33% | 34% |
| AI & data | 21% | 4% |
| Cybersecurity | 18% | 8% |
| Science & forensics | 8% | 1% |

**GovTech builds.** Its skills centre on product management, user design, agile teams and
running live services (SRE, CI/CD, infrastructure as code). Forty-three percent of its titles
are product or design roles. That is how a software company staffs up.

**HTX acquires, integrates and sustains.** Its skills centre on managing projects, vendors and
budgets, and on keeping infrastructure, hardware and security running for operational users.
Its product-type work is not titled as such. HTX's product designers and product managers are
advertised as "Lead Engineer / Engineer (Product Design)" and "(Product Management)". The
title-based 5% therefore understates what HTX actually does, and that understatement is itself
a finding.

**Why this matters.** The two agencies are not competing for the same engineer, even when the
titles match. An HTX "engineer" is often closer to a technical programme manager who works
through vendors. A GovTech "software engineer" writes code in a product team. A candidate, a
hiring manager or a workforce planner who treats the two titles as equivalent will mis-hire,
mis-sell the role, or mis-plan.

**What to check internally.** Does HTX intend its engineers to be acquisition and integration
specialists? If it does, the postings are honest and the title "Engineer" undersells the
commercial and programme skills required. If HTX wants more in-house build capability, which
is what the AI-platform hiring in §5 suggests, then its postings do not yet ask for the skills
that build requires. On this data, agile appears in only 8% of HTX postings.

## 3. HTX advertises most roles across two grades. GovTech mostly does not.

| | HTX | GovTech | DSTA |
|---|---:|---:|---:|
| Postings advertising two grades at once | **73%** | 21% | 42% |

Examples: "Lead Engineer / Engineer" (HTX), "Senior / Lead Software Engineer" (GovTech),
"Project Executive / Senior Project Executive" (DSTA).

Combined-grade postings are not wrong. They cast a wide net and let assessment decide the
grade. At 73%, though, this is HTX's default rather than a tactic, and the costs are the ones
identified in the earlier HTX-only read:

- **The grading decision moves from the posting to the panel.** Each hire takes more
  assessment, and grades vary more between panels.
- **Candidates cannot place themselves.** Someone with four years' experience reading
  "03–15 year(s)" cannot tell whether they are the target, and nobody sees the people who
  decide not to apply.
- **The postings cannot be used for workforce planning.** A requisition that spans two grades
  cannot be counted or costed as one role.

GovTech shows the alternative is workable. It hires at comparable scale and states a single
grade on nearly four postings in five.

**One reading note.** In the seniority table, combined postings are counted at the higher
grade. HTX's "61% Lead" is therefore mostly "Lead Engineer / Engineer" postings, and does not
mean HTX is hiring senior people at an unusual rate.

## 4. The offers differ, and the structured data hides it

| | HTX | GovTech | DSTA |
|---|---:|---:|---:|
| Postings stating a two-year contract | **95%** | 13% | 0% |
| What the contract means | First contract, then assessed for permanent tenure | Fixed-term role | — (all 12 posted "Permanent") |

Nearly every HTX posting says the hire will start on a two-year contract and then be assessed
for permanent tenure.
The structured `employmentType` field says "Permanent/Contract", which is accurate but
misleading, because the actual entry route is a two-year probationary contract. GovTech's
contract language is different in kind. Its 13% are roles that are fixed-term by design, not a
probation route. DSTA posts all 12 roles as permanent.

**Why this matters.** For an experienced AI, cloud or cyber engineer choosing between these
agencies, or between any of them and industry, a two-year contract before permanence is a
material part of the offer. It should be weighed deliberately when positioning hard-to-fill
roles, not inherited from a template. Anyone benchmarking HTX's offer should read the free text,
not the field.

## 5. HTX, three weeks on

HTX has now been pulled three times: 3, 6 and 27 September.

**Roles are re-listed on a cycle. Two pulls suggested it; three confirm it.**

| | Count |
|---|---:|
| HTX postings on 27 Sep | 66 |
| — same job ID as on 6 Sep | 20 |
| — title seen before, re-listed under a new job ID | 31 |
| — title not seen in any earlier pull | 15 |
| Titles advertised in all three pulls | 43 |
| Job IDs present in all three pulls | 18 |

Two-thirds of today's HTX postings (44 of 66) have titles that have been advertised
continuously since at least 3 September. The titles stay, the job IDs change. This supports the
reading already set out: **posting count is not vacancy count**, and a title that keeps
returning is a sign the role is **hard to fill**.

**The AI-platform roles are still open.** Of the eight titles that were new on 6 September, all
in AI platform, MLOps and cloud engineering, seven are still listed three weeks later, and six
of those have been re-listed under new IDs. Both Head roles (Agentic Coding Platform and MLOps)
are among them. Three weeks is not long for a Head search, but it is consistent with the reading
that HTX is trying to build an in-house AI platform capability and finding it hard to staff.

**Two unit-level shifts are worth asking about.**

- **xCDI appeared.** Six new titles in network, mobile core, transmission, wireless access,
  sensor deployment and security platform, none of them seen before. That looks like a
  communications and digital-infrastructure build-out.
- **xCode disappeared.** All six xCode titles listed on 6 September have gone: Head of
  Engineering, Head of Product Management, Head of Strategic Planning, Principal Solution
  Architect, Product Design and Product Management. The data cannot say whether they were
  filled, frozen or reorganised. It is worth knowing which, because these were HTX's most
  explicitly product-shaped roles (see §2).

  > **Correction, 1 December 2026.** This was wrong. xCode is back with 8 titles, including
  > Head of Engineering and Head of Product Management. On 27 September its postings were
  > between re-listing cycles, not closed. One pull cannot tell a closure from a gap; only a
  > title missing across several pulls can. The xCDI reading above rests on the same kind of
  > evidence and should be held just as loosely.

One smaller signal: *Head, Country Engagement Group* has gone and *Manager / Senior Manager,
Country Engagement Group* has appeared. That may be a re-grade of the same need. Treat it as a
question, not a finding.

## 6. How to use this alongside the appraisal skills pilot

This is still the **demand side**: what the organisations say they want when they go to
market. The pilot in this repo produces the **supply side**. The same three rules apply as
before.

- **Use it as a sanity check on extraction.** If the pilot's extracted skills barely overlap
  with the vocabulary of 353 live postings, the problem is more likely in the extractor or the
  taxonomy than in the workforce.
- **Use it as a taxonomy input, not as the taxonomy.** Posting language is written to attract
  candidates. It leans towards what is fashionable and easy to name.
- **Never use it to benchmark individuals.** Comparing an officer's extracted skills with what
  another agency advertises would turn a development tool into a covert assessment.

The comparison adds one caution. **The same word means different work at different agencies.**
A skills taxonomy that treats "engineer" or "product" as one thing across HTX and GovTech will
merge two different jobs. If the pilot's taxonomy is meant to travel across agencies, it needs
to capture the work (build, acquire, integrate, sustain), not just the label.

## Method and accuracy

- **Role family, seniority and combined grade are read from job titles.** The two title
  conventions differ. GovTech writes "Product Manager, AI Programme", with the function first.
  HTX writes "Head, Cyber Threat Intelligence", with the grade first. The classifier therefore
  reads past segments that name only a grade. It was checked against two blind samples of 50
  hand-labelled titles each. On titles it had not been tuned on, role family agreed with the
  hand label **96%** of the time, and seniority and combined grade **100%**. The labels are
  mine, so this is a consistency check, not independent validation.
- **Skills are dictionary matching.** The analysis finds the terms in `analyse-skills.py` and
  nothing else, so a skill worded differently scores zero. Counts are "postings mentioning X",
  not "people needed with X".
- **Boilerplate was stripped per agency** (lines in more than 15% of an agency's postings, and
  at least 5 of them). This matters most for GovTech. Its agency blurb names "Data Science &
  AI" and "Cybersecurity", and left in, it added about 200 spurious skill mentions.

## Caveats

- **A snapshot, not a feed.** GovTech and DSTA have only one pull each, so there is no churn
  data for them yet. Further pulls would show whether GovTech re-lists as HTX does.
  Greenhouse's missing closing dates make that harder to see.
- **Posting text is marketing.** It describes the role the agency wants to advertise, which is
  not always the work, or what the person hired ends up doing.
- **Title conventions are themselves a finding, and they create a blind spot.** HTX titles
  product work as engineering, so title-based role families understate HTX's product and design
  work. The skills read partly corrects for this, because it reads the text.
- **DSTA needs a different source.** Do not use this data to describe DSTA's technical hiring.
