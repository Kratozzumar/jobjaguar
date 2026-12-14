# JobJaguar 🐆

An MCP server that helps you run a job search from Claude (or any MCP client).
It finds jobs, checks whether each one fits you, builds a CV for that job, and keeps a tracker of what you applied to.

You still apply yourself. The server never submits anything and never writes claims you didn't put in your CV.

## What it can do

**Find jobs**
- Scans company job boards on Greenhouse, Lever, Ashby, SmartRecruiters and Workable, plus the Arbeitnow (Europe) and Remotive (remote) job boards, all at once.
- Filters by job title, excluded titles, allowed and blocked locations, and posting age. Newest jobs come first.
- Removes duplicate listings (the same job posted in several cities).
- Marks jobs at companies you already applied to.
- If one board is down, the rest of the scan still runs and the error is reported.

**Screen each job**
- Skips jobs that need a skill you've listed as missing (say, Selenium or Java).
- Catches "fluent German required" or "Dutch speaking is a must", but not "German market experience is a plus".
- Spots nationals-only, security-clearance, "no visa sponsorship" and "must already have the right to work" rules.
- Flags jobs asking for more years than you set.
- Notes useful words such as relocation, hybrid or contract without skipping the job.
- Works on pasted job text or fetches a job URL for you.

**Tailor your CV**
- Builds a clean, ATS-friendly A4 PDF for each job.
- Puts the bullets and skills that match the job first, using only what's already in your CV. It never adds or rewrites a claim.
- Lists the skills that matched, so you know what to mention.

**Prepare applications**
- Hands Claude one pack per job: your details, your saved answers to common questions, the tailored CV, a fit check and the filling rules.
- Claude fills the form in its own browser while you watch. It asks you when a required question isn't covered and stops before Submit, so you click it.
- Never types passwords, creates accounts or solves CAPTCHAs.

**Keep your writing human**
- `check_writing` flags text that reads as machine-written: chatbot leftovers, `[Company Name]` placeholders, stock openers ("I am thrilled to apply"), buzzwords ("leverage", "seamless"), "not just X but Y" phrasing, heavy dashes, bold markdown and emoji.
- Quotes each problem phrase and gives a verdict: reads natural, possibly AI-assisted, or likely AI. It never rewrites anything.
- Checks your saved answers and CV summary automatically whenever an application is prepared.

**Track everything**
- One CSV of every application: date, company, role, location, source, link, CV used, status and notes.
- Blocks duplicate company + role entries.
- Status updates with dated notes (Applied → Interview → Offer, and so on).
- Stats: totals by status, response rate, interviews and applications per day for the last week.

**Private by design**
- No API keys, accounts or logins. Every job source is a public feed.
- Your profile, CV and tracker are plain files on your own computer.

## Tools

| Tool | What it does |
|---|---|
| `setup` | Creates `~/.jobjaguar/` with an example `profile.json` and `cv.json` to edit |
| `search_jobs` | Scans every board in your profile and returns matching jobs, newest first |
| `screen_job` | Fit check for one job: skip reasons and notes |
| `make_cv` | Tailored PDF CV for one job |
| `prepare_application` | Details, answers, tailored CV, fit check, writing warnings and filling rules for one application |
| `check_writing` | Flags phrases that make text read as machine-written |
| `log_application` | Adds an application to the tracker |
| `update_status` | Changes an application's status, with a note |
| `list_applications` | Lists tracked applications, filtered by status or company |
| `stats` | Totals, response rate, interviews, last 7 days |

## Install

Needs Python 3.10+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Kratozzumar/jobjaguar.git
```

```bash
cd jobjaguar && uv venv && uv pip install -e ".[pdf]" && .venv/bin/playwright install chromium
```

Skip `[pdf]` and the Playwright step if you don't need PDF CVs.

### Add it to Claude Code

```bash
claude mcp add jobjaguar -- /full/path/to/jobjaguar/.venv/bin/jobjaguar
```

### Add it to Claude Desktop

In `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "jobjaguar": { "command": "/full/path/to/jobjaguar/.venv/bin/jobjaguar" }
  }
}
```

Set `JOBJAGUAR_HOME` in `env` to keep your data somewhere other than `~/.jobjaguar`.

## Set up your profile

Ask Claude to run `setup`, then edit the two files it creates.

**`cv.json`** is your CV: name, contact, summary, skills by group, jobs with bullets, education, languages. Write it once, honestly. Tailoring only changes the order.

**`profile.json`** controls the search:

- `search.titles`: a job matches if its title contains any of these.
- `search.exclude_titles`: drop titles containing these.
- `search.locations`: keep jobs whose location mentions one of these. Leave it empty to allow any.
- `search.blocked_locations`: always drop these.
- `search.max_age_days`: ignore older postings.
- `screen.blocked_skills`: skills a job can require that you don't have.
- `screen.languages_i_lack`: languages that disqualify you if required.
- `screen.max_years`: skip roles asking for more years than this.
- `screen.flag_terms`: words worth noticing (shown as notes, not a skip).
- `companies`: company boards to scan. `ats` is one of `greenhouse`, `lever`, `ashby`, `smartrecruiters`, `workable`; `slug` is the company's name in the board URL (for `boards.greenhouse.io/gitlab` it's `gitlab`).
- `applicant`: the details forms ask for (name, email, phone, notice period, salary, sponsorship). `answers` holds your own short answers to common questions, matched by question text.
- `boards`: `arbeitnow` (Europe) and/or `remotive` (remote).

## Typical use

> Search for QA jobs from the last 7 days.
> Screen the Ramp one.
> Check my saved answers for anything that sounds machine-written.
> Prepare the application and fill it in the browser.
> (you check the form and click Submit)
> Log it.
> Mark Ramp as Interview, call on Friday.
> Show my stats for the last 30 days.

## Filling forms

`prepare_application` doesn't control a browser itself. It gives Claude what it needs, and Claude uses its own browser tools (Claude in Chrome or the browser in the Claude desktop app). Claude fills fields using only your files, asks you when a required question isn't covered, and stops before Submit. Passwords, account sign-ups and CAPTCHAs stay with you.

Don't use it on LinkedIn Easy Apply or other sites whose terms forbid automated use.

## Good practice

- Apply to jobs that fit. Screening is there to cut the ones that don't.
- Read each posting yourself before applying; the screen is keyword-based and can miss things.
- Keep `cv.json` true. The tool will never add skills you don't have, and neither should you.

## Data

Everything is stored as plain files in `~/.jobjaguar/`: `profile.json`, `cv.json`, `applications.csv`, `cvs/<job>/`. Nothing is sent anywhere except the requests to the public job boards you list.

## License

MIT
