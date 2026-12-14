"""MCP server: job search, screening, tailored CVs and an application tracker."""
from mcp.server.mcpserver import MCPServer

from . import core

mcp = MCPServer("jobjaguar", instructions=(
    "Job search helper. Run `setup` first. Workflow: search_jobs -> screen_job -> prepare_application -> fill the form in the browser "
    "while the person watches; they click Submit -> log_application. Never submit applications for the person, never invent experience, and "
    "write any form answers in their own plain voice from cv.json only."))


@mcp.tool()
def setup() -> dict:
    """Create the data folder with an example profile.json and cv.json to edit. Safe to re-run."""
    made = core.init_home()
    return {"home": str(core.HOME), "created": made,
            "next": "Edit profile.json (titles, locations, companies, screening rules) and cv.json (your real CV)."}


@mcp.tool()
def search_jobs(max_age_days: int = 0, query: str = "", limit: int = 50) -> dict:
    """Scan the company boards and job boards in profile.json. Returns matching jobs, newest first.

    max_age_days overrides the profile's age limit; query replaces the title keywords for this run.
    Jobs at companies already in the tracker are flagged, not hidden.
    """
    jobs, counts, errors = core.search_jobs(max_age_days or None, query)
    slim = [{k: j[k] for k in ("company", "title", "location", "posted", "url", "source", "already_applied_company")}
            for j in jobs[:limit]]
    return {"found": len(jobs), "jobs": slim, "per_source_kept_of_total": counts, "errors": errors}


@mcp.tool()
def screen_job(description: str = "", url: str = "", company: str = "") -> dict:
    """Check a job against the screening rules: blocked skills, required languages, nationality or
    clearance limits, years asked, and repeat companies. Pass the job text, or a URL to fetch it."""
    if not description and url:
        try:
            description = core.get_text(url)
        except Exception as e:
            return {"verdict": "UNKNOWN", "reasons": [f"could not fetch: {e}"], "notes": []}
    return core.screen(description, company)


@mcp.tool()
def make_cv(job_description: str, slug: str, headline: str = "") -> dict:
    """Build a PDF CV tailored to the job. It only reorders the bullets and skills in cv.json
    by relevance; it never adds or rewrites claims. slug names the output folder (e.g. company-role)."""
    path, matched = core.make_cv(job_description, slug, headline or None)
    return {"pdf": path, "matched_skills": matched}


@mcp.tool()
def prepare_application(company: str, role: str, job_description: str = "", url: str = "", slug: str = "") -> dict:
    """Get everything needed to fill one job application in the browser: the person's details, their
    prepared answers, a tailored CV PDF to upload, a fit check, and the rules for filling.

    Use your own browser tools to fill the form while the person watches. Follow `rules`: use only these
    values, ask the person about anything not covered, and stop before Submit so they click it themselves.
    """
    return core.prepare_application(company, role, job_description, url, slug)


@mcp.tool()
def check_writing(text: str) -> dict:
    """Check a form answer, cover letter or CV text for phrases that make it read as machine-written
    (chatbot leftovers, placeholders, stock openers, buzzwords, heavy dashes). Quotes each one.
    It never rewrites: show the flags to the person and let them fix the wording themselves."""
    return core.check_writing(text)


@mcp.tool()
def log_application(company: str, role: str, location: str = "", source: str = "", url: str = "",
                    cv: str = "", notes: str = "") -> dict:
    """Record a submitted application in applications.csv. Skips exact company+role duplicates."""
    added, total = core.log_application(company, role, location, source, url, cv, notes)
    return {"added": added, "total": total, "file": str(core.HOME / "applications.csv")}


@mcp.tool()
def update_status(company: str, status: str, role: str = "", note: str = "") -> dict:
    """Set the status of applications at a company (optionally only roles containing `role`).
    Status: Applied, Acknowledged, Viewed, Assessment, Interview, Offer, Rejected, Withdrawn, Hired."""
    return {"updated": core.update_status(company, status, role, note)}



@mcp.tool()
def list_applications(status: str = "", company: str = "", last: int = 30) -> list:
    """List tracked applications, newest last, optionally filtered by status or company text."""
    rows = [r for r in core.read_tracker()
            if (not status or r["status"] == status) and (not company or company.lower() in r["company"].lower())]
    return rows[-last:]


@mcp.tool()
def stats(days: int = 0) -> dict:
    """Totals by status, response rate, interviews and the last 7 days' counts. days limits the window."""
    return core.stats(days or None)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
