"""Job search core: job sources, screening, CV tailoring, tracker.

Stdlib only; PDF export needs Playwright. All user data lives in JOBJAGUAR_HOME
(default ~/.jobjaguar): profile.json, cv.json, applications.csv, cvs/.
"""
import concurrent.futures as cf
import copy
import csv
import datetime as dt
import html
import json
import os
import re
import shutil
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("JOBJAGUAR_HOME", Path.home() / ".jobjaguar"))
EXAMPLES = Path(__file__).parent / "examples"
TRACKER_FIELDS = ["date", "company", "role", "location", "source", "url", "cv", "status", "notes"]
UA = {"User-Agent": "jobjaguar/0.1"}


# ---------- files ----------

def init_home():
    """Copy the example profile and CV into HOME if they are missing. Returns what was created."""
    HOME.mkdir(parents=True, exist_ok=True)
    made = []
    for name in ("profile.json", "cv.json"):
        if not (HOME / name).exists():
            shutil.copy(EXAMPLES / name.replace(".json", ".example.json"), HOME / name)
            made.append(str(HOME / name))
    return made


def load(name):
    p = HOME / name
    if not p.exists():
        raise FileNotFoundError(f"{p} is missing. Run the setup tool first, then edit it.")
    return json.loads(p.read_text())


# ---------- fetching ----------

def get_json(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.load(r)


def get_text(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return strip_html(r.read().decode("utf-8", "replace"))


def strip_html(s):
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s or "")
    s = re.sub(r"(?i)<br\s*/?>|</(p|li|div|h\d)>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", s)).strip()


def _date(v):
    """ISO date string from ISO text, a date, or epoch seconds/milliseconds."""
    if v in (None, ""):
        return ""
    if isinstance(v, (int, float)):
        return dt.datetime.fromtimestamp(v / 1000 if v > 1e11 else v, dt.timezone.utc).date().isoformat()
    return str(v)[:10]


def _job(company, title, location, url, posted, description, source):
    return {"company": company, "title": (title or "").strip(), "location": location or "", "url": url,
            "posted": _date(posted), "description": description or "", "source": source}


# ---------- sources (public, no login) ----------

def src_greenhouse(slug, name):
    d = get_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    return [_job(name, j["title"], (j.get("location") or {}).get("name"), j["absolute_url"],
                 j.get("first_published") or j.get("updated_at"), strip_html(html.unescape(j.get("content", ""))),
                 "greenhouse") for j in d.get("jobs", [])]


def src_lever(slug, name):
    d = get_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    return [_job(name, j["text"], (j.get("categories") or {}).get("location"), j["hostedUrl"], j.get("createdAt"),
                 (j.get("descriptionPlain") or "") + "\n" + (j.get("additionalPlain") or ""), "lever") for j in d]


def src_ashby(slug, name):
    d = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    return [_job(name, j["title"], j.get("location") + (" (Remote)" if j.get("isRemote") else ""), j["jobUrl"],
                 j.get("publishedAt"), j.get("descriptionPlain"), "ashby") for j in d.get("jobs", [])]


def src_smartrecruiters(slug, name):
    d = get_json(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100")
    out = []
    for j in d.get("content", []):
        loc = j.get("location") or {}
        where = ", ".join(x for x in (loc.get("city"), loc.get("country", "").upper()) if x)
        if loc.get("remote"):
            where += " (Remote)"
        out.append(_job(name, j["name"], where, f"https://jobs.smartrecruiters.com/{slug}/{j['id']}",
                        j.get("releasedDate"), "", "smartrecruiters"))
    return out


def src_workable(slug, name):
    d = get_json(f"https://apply.workable.com/api/v1/widget/accounts/{slug}")
    return [_job(name, j["title"], ", ".join(x for x in (j.get("city"), j.get("country")) if x)
                 + (" (Remote)" if j.get("telecommuting") else ""), j["url"], j.get("published_on"), "", "workable")
            for j in d.get("jobs", [])]


def src_arbeitnow(query, pages=3):
    out = []
    for p in range(1, pages + 1):
        for j in get_json(f"https://www.arbeitnow.com/api/job-board-api?page={p}").get("data", []):
            out.append(_job(j["company_name"], j["title"], j.get("location", "") + (" (Remote)" if j.get("remote") else ""),
                            j["url"], j.get("created_at"), strip_html(j.get("description")), "arbeitnow"))
    return out


def src_remotive(query):
    d = get_json("https://remotive.com/api/remote-jobs?search=" + urllib.parse.quote(query or "qa"))
    return [_job(j["company_name"], j["title"], (j.get("candidate_required_location") or "") + " (Remote)", j["url"],
                 j.get("publication_date"), strip_html(j.get("description")), "remotive") for j in d.get("jobs", [])]


ATS = {"greenhouse": src_greenhouse, "lever": src_lever, "ashby": src_ashby,
       "smartrecruiters": src_smartrecruiters, "workable": src_workable}
BOARDS = {"arbeitnow": src_arbeitnow, "remotive": src_remotive}


# ---------- filtering ----------

def _any(words, text):
    t = (text or "").lower()
    return next((w for w in words if re.search(r"(?<![a-z])" + re.escape(w.lower()) + r"(?![a-z])", t)), None)


def keep(job, search, today=None):
    """Title, location and age filter. Returns None if kept, else the reason."""
    if not _any(search["titles"], job["title"]):
        return "title"
    if _any(search.get("exclude_titles", []), job["title"]):
        return "excluded title"
    loc = job["location"]
    if _any(search.get("blocked_locations", []), loc):
        return "blocked location"
    if search.get("locations") and loc and not _any(search["locations"], loc):
        return "location"
    age = search.get("max_age_days")
    if age and job["posted"]:
        try:
            days = ((today or dt.date.today()) - dt.date.fromisoformat(job["posted"])).days
            if days > age:
                return "old"
        except ValueError:
            pass
    return None


def search_jobs(max_age_days=None, query=""):
    """Scan every source in profile.json. Returns (matches newest first, per-source counts, errors)."""
    prof = load("profile.json")
    s = dict(prof["search"])
    if max_age_days:
        s["max_age_days"] = max_age_days
    if query:
        s["titles"] = [query]
    calls = [(ATS[c["ats"]], (c["slug"], c["name"]), c["name"]) for c in prof.get("companies", []) if c["ats"] in ATS]
    calls += [(BOARDS[b], (query or s["titles"][0],), b) for b in prof.get("boards", []) if b in BOARDS]
    applied = {r["company"].lower() for r in read_tracker()}
    jobs, counts, errors = [], {}, {}
    with cf.ThreadPoolExecutor(8) as ex:
        futs = {ex.submit(fn, *args): label for fn, args, label in calls}
        for f in cf.as_completed(futs):
            label = futs[f]
            try:
                got = f.result()
            except Exception as e:  # one dead board must not stop the scan
                errors[label] = str(e)[:120]
                continue
            kept = [j for j in got if not keep(j, s)]
            counts[label] = f"{len(kept)}/{len(got)}"
            jobs += kept
    seen, out = set(), []
    for j in sorted(jobs, key=lambda j: j["posted"], reverse=True):
        if j["url"] in seen:
            continue
        seen.add(j["url"])
        j["already_applied_company"] = j["company"].lower() in applied
        out.append(j)
    return out, counts, errors


# ---------- screening ----------

YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-|to|–)?\s*(?:\d{1,2}\s*)?\+?\s*years?", re.I)
NATIONAL = re.compile(r"\b(?:\w+ )?nationals? only|citizens? only|\b(?:saudi|emirati|qatari|kuwaiti|omani|bahraini) nationals?\b|"
                      r"security clearance|\b(?:sc|dv) clear|no (?:visa )?sponsorship|(?:unable|not able) to (?:offer|provide) "
                      r"(?:visa )?sponsorship|sponsorship is not|must (?:already )?have (?:the )?right to work|"
                      r"authori[sz]ed to work in", re.I)


def screen(text, company="", rules=None):
    """Rule-based fit check. Returns {"verdict": "OK"|"SKIP", "reasons": [...], "notes": [...]}."""
    r = rules or load("profile.json")["screen"]
    t = re.sub(r"\s+", " ", text or "")
    reasons, notes = [], []
    if not t.strip():
        return {"verdict": "UNKNOWN", "reasons": ["no job text; pass the description or a reachable URL"], "notes": []}
    for term in r.get("blocked_skills", []):
        if _any([term], t):
            reasons.append(f"needs {term}")
    langs = "|".join(map(re.escape, r.get("languages_i_lack", [])))
    if langs:
        m = re.search(rf"(?:fluent|native|proficien\w*|business[- ]level|excellent|good|strong|very good)\W+(?:\w+\W+){{0,3}}?({langs})\b|"
                      rf"\b({langs})\W+(?:\w+\W+){{0,2}}?(?:is |are )?(?:required|mandatory|essential|speaking|speaker|native|a must)",
                      t, re.I)
        if m:
            reasons.append(f"language: {m.group(0)[:60]}")
    m = NATIONAL.search(t)
    if m:
        reasons.append(f"eligibility: {m.group(0)}")
    yrs = [int(y) for y in YEARS.findall(t) if 0 < int(y) < 25]
    if yrs and r.get("max_years") and min(yrs) > r["max_years"]:
        reasons.append(f"asks {min(yrs)}+ years")
    for term in r.get("flag_terms", []):
        if _any([term], t):
            notes.append(f"mentions {term}")
    if company and company.lower() in {x["company"].lower() for x in read_tracker()}:
        reasons.append("already applied to this company")
    return {"verdict": "SKIP" if reasons else "OK", "reasons": reasons, "notes": notes}


# ---------- CV ----------

STOP = set("the and for with you your our are will this that from have has job role team work able about who what into "
           "their they them be to of in on a an or as at by is it we us all any can may must more other such".split())


def _terms(text):
    return {w for w in re.findall(r"[a-z][a-z+#/.-]{1,}", (text or "").lower()) if w not in STOP}


def tailor(cv, jd_text, headline=None):
    """Reorder bullets and skills by overlap with the job text. Never adds or rewrites a claim."""
    jd = _terms(jd_text)
    score = lambda s: sum(1 for w in _terms(s) if w in jd)
    out = copy.deepcopy(cv)
    for job in out["jobs"]:
        job["bullets"].sort(key=lambda b: -score(b))
    for items in out["skills"].values():
        items.sort(key=lambda s: -score(s))
    if headline:
        out["headline"] = headline
    out["_matched"] = sorted({s for v in out["skills"].values() for s in v if score(s)}, key=lambda s: -score(s))
    return out


def cv_html(cv):
    e = html.escape
    lst = lambda v: v if isinstance(v, list) else [v]
    jobs = "".join(
        f'<div class=job><b>{e(j["title"])}</b><span class=d>{e(j["dates"])}</span><div class=o>{e(j["org"])}</div><ul>'
        + "".join(f"<li>{e(b)}</li>" for b in j["bullets"]) + "</ul></div>" for j in cv["jobs"])
    skills = "".join(f"<p><b>{e(k)}:</b> {e(', '.join(v))}</p>" for k, v in cv["skills"].items())
    edu = "".join(f"<p>{e(x)}</p>" for x in lst(cv.get("education", [])))
    langs = e(" · ".join(lst(cv.get("languages", []))))
    return f"""<html><head><meta charset=utf-8><style>
body{{font:10.5pt Georgia,serif;margin:0;color:#111}} h1{{text-align:center;color:#1f3a6e;margin:0;font:700 22pt Helvetica}}
.hl{{text-align:center;font:700 10pt Helvetica}} .c{{text-align:center;color:#555;font-size:9.5pt}}
h2{{color:#1f3a6e;font:700 11pt Helvetica;border-bottom:1px solid #1f3a6e;margin:12px 0 4px}} p{{margin:2px 0}}
.job{{margin-top:6px}} .d{{float:right;font-style:italic;color:#444}} .o{{font-style:italic;color:#555;font-size:9.5pt}}
ul{{margin:2px 0 0 18px;padding:0}} li{{margin:1px 0}} .job b{{color:#1f3a6e}}</style></head><body>
<h1>{e(cv["name"])}</h1><div class=hl>{e(cv.get("headline", ""))}</div><div class=c>{e(cv.get("contact", ""))}</div>
<h2>PROFESSIONAL SUMMARY</h2><p style="text-align:justify">{e(cv.get("summary", ""))}</p>
<h2>CORE SKILLS</h2>{skills}<h2>WORK EXPERIENCE</h2>{jobs}
<h2>EDUCATION</h2>{edu}<h2>LANGUAGES</h2><p>{langs}</p></body></html>"""


def make_cv(job_description, slug, headline=None):
    """Tailored PDF at HOME/cvs/<slug>/<Name>_CV.pdf. Returns (path, matched skills)."""
    from playwright.sync_api import sync_playwright  # only needed for PDFs
    cv = tailor(load("cv.json"), job_description, headline)
    slug = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-") or "job"
    out = HOME / "cvs" / slug / (re.sub(r"\W+", "_", cv["name"].title()).strip("_") + "_CV.pdf")
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.set_content(cv_html(cv))
        page.pdf(path=str(out), format="A4", margin={"top": "14mm", "bottom": "14mm", "left": "16mm", "right": "16mm"})
        b.close()
    return str(out), cv["_matched"][:10]


# ---------- writing check ----------

# Strong: things a person almost never leaves in a form answer.
STRONG = {
    "chatbot leftover": r"\b(?:i hope this helps|let me know if you(?:'d| would) like|as an ai\b|certainly! |here(?:'s| is) (?:a|an|your) "
                        r"(?:draft|version|cover letter)|feel free to (?:adjust|customi[sz]e|tweak))",
    "placeholder": r"\[(?:company|company name|your name|role|position|job title|hiring manager|date)[^\]]*\]|\{\{[^}]+\}\}",
}
# Weak: fine once, a sign when several stack up.
BUZZ = ("delve leverage leveraging pivotal tapestry testament showcase showcasing foster fostering vibrant seamless seamlessly "
        "robust synergy synergies spearhead spearheaded meticulous meticulously multifaceted holistic paramount realm "
        "invaluable unwavering dynamic passionate thrive thriving cutting-edge game-changer navigate navigating elevate "
        "empower empowering streamline underscore underscores commendable intricate").split()
WEAK = {
    "stock opener": r"\bi am (?:thrilled|excited|eager|delighted) to (?:apply|submit|express)|\bi am writing to express\b|"
                    r"in today's (?:fast-paced|ever-evolving|dynamic)",
    "stock closer": r"\b(?:i look forward to the opportunity to contribute|thank you for considering my application|"
                    r"would be a valuable addition to your team)",
    "not just X but Y": r"\bnot (?:just|only|merely) [^.;]{1,60}?,? but (?:also )?",
    "puffery": r"\b(?:proven track record|results-driven|detail-oriented|team player|go-getter|wealth of experience|"
               r"strong passion for|deep passion for|plays? a (?:crucial|key|vital|pivotal) role)\b",
}


def check_writing(text):
    """Flag patterns that make a form answer, cover letter or CV text read as machine-written.
    Rule-based and blunt: it points at phrases, it doesn't prove anything and doesn't rewrite."""
    t = text or ""
    low = t.lower()
    strong = [f"{k}: \"{m.group(0).strip()}\"" for k, p in STRONG.items() for m in re.finditer(p, low)]
    weak = [f"{k}: \"{m.group(0).strip()}\"" for k, p in WEAK.items() for m in re.finditer(p, low)]
    words = [w for w in BUZZ if re.search(rf"\b{re.escape(w)}\b", low)]
    if words:
        weak.append("buzzwords: " + ", ".join(words))
    n = max(len(t.split()), 1)
    dashes = t.count("—") + t.count(" – ")
    if dashes >= 2 or (dashes and n < 60):
        weak.append(f"{dashes} long dash(es); plain commas or full stops read more natural")
    if re.search(r"\*\*[^*]+\*\*", t):
        weak.append("bold markdown (**...**) left in plain text")
    if re.search(r"[\U0001F300-\U0001FAFF✅✨]", t):
        weak.append("emoji")
    if len(re.findall(r"\b\w+, \w+(?: \w+)?,? and \w+", low)) >= 2:
        weak.append("several lists of three")
    score = 3 * len(strong) + len(weak) + max(len(words) - 1, 0)
    verdict = "likely AI" if strong or score >= 5 else "possibly AI-assisted" if score >= 2 else "reads natural"
    return {"verdict": verdict, "strong": strong, "weak": weak,
            "tip": "Cut the flagged phrases and say the plain fact instead (what you did, with what, and the result)."
            if verdict != "reads natural" else ""}


# ---------- application pack ----------

FILL_RULES = [
    "The person is watching and applies themselves. Fill one form at a time, with real clicks and typing.",
    "Use only the values in `applicant`, `answers` and the CV. Never invent experience, dates, numbers or employers.",
    "If a required question isn't covered here, stop and ask the person. Write nothing on their behalf.",
    "Keep free-text answers short and plain, in the person's own words from `answers`.",
    "Tick only the consent boxes the form requires. Decline optional cookies and marketing.",
    "Never type passwords, create accounts, or solve CAPTCHAs. Leave those to the person.",
    "Stop before the final Submit. The person reviews the form and clicks it. Then call log_application.",
]


def prepare_application(company, role, job_description="", url="", slug="", pdf=True):
    """Everything needed to fill one application by hand: details, answers, tailored CV, screening, rules."""
    prof = load("profile.json")
    if not job_description and url:
        try:
            job_description = get_text(url)
        except Exception:  # still useful without the text; screening will say UNKNOWN
            job_description = ""
    a = dict(prof.get("applicant", {}))
    answers = a.pop("answers", {})
    cv = load("cv.json")
    pack = {"company": company, "role": role, "url": url, "applicant": a, "answers": answers,
            "cv_summary": cv.get("summary", ""), "screen": screen(job_description, company, prof["screen"]),
            "cv_pdf": None, "rules": FILL_RULES}
    texts = {**{f"answer: {q}": v for q, v in answers.items()}, "cv summary": cv.get("summary", "")}
    flags = {k: c for k, v in texts.items() if (c := check_writing(v))["verdict"] != "reads natural"}
    if flags:
        pack["writing_warnings"] = flags  # show these to the person before using the text
    if pdf and job_description:
        try:
            pack["cv_pdf"], pack["matched_skills"] = make_cv(job_description, slug or f"{company}-{role}")
        except ImportError:
            pack["cv_pdf_note"] = "Install the [pdf] extra for tailored PDFs."
    return pack


# ---------- tracker ----------

def read_tracker():
    p = HOME / "applications.csv"
    return list(csv.DictReader(p.open())) if p.exists() else []


def write_tracker(rows):
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = HOME / "applications.csv.tmp"
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, TRACKER_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(HOME / "applications.csv")


def log_application(company, role, location="", source="", url="", cv="", notes=""):
    rows = read_tracker()
    if any(r["company"].lower() == company.lower() and r["role"].lower() == role.lower() for r in rows):
        return False, len(rows)
    rows.append({"date": dt.date.today().isoformat(), "company": company, "role": role, "location": location,
                 "source": source, "url": url, "cv": cv, "status": "Applied", "notes": notes})
    write_tracker(rows)
    return True, len(rows)


STATUSES = ["Applied", "Acknowledged", "Viewed", "Assessment", "Interview", "Offer", "Rejected", "Withdrawn", "Hired"]


def update_status(company, status, role="", note=""):
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    rows = read_tracker()
    hit = [r for r in rows if r["company"].lower() == company.lower() and (not role or role.lower() in r["role"].lower())]
    for r in hit:
        r["status"] = status
        if note:
            r["notes"] = (r.get("notes") + " | " if r.get("notes") else "") + f"{dt.date.today()}: {note}"
    if hit:
        write_tracker(rows)
    return len(hit)


def stats(days=None):
    rows = read_tracker()
    if days:
        since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
        rows = [r for r in rows if r["date"] >= since]
    by = {}
    for r in rows:
        by[r["status"]] = by.get(r["status"], 0) + 1
    replied = sum(v for k, v in by.items() if k not in ("Applied", "Viewed"))
    per_day = {}
    for r in rows:
        per_day[r["date"]] = per_day.get(r["date"], 0) + 1
    return {"total": len(rows), "by_status": by, "response_rate": round(replied / len(rows), 3) if rows else 0,
            "interviews": by.get("Interview", 0) + by.get("Offer", 0) + by.get("Hired", 0),
            "last_7_days": dict(sorted(per_day.items())[-7:])}
