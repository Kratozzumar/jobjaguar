# jobhunt-mcp

An MCP server that helps you run a job search from Claude (or any MCP client).
It finds jobs, checks whether each one fits you, builds a CV for that job, and keeps a tracker of what you applied to.

You still apply yourself. The server never submits anything and never writes claims you didn't put in your CV.

## Tools

| Tool | What it does |
|---|---|
| `setup` | Creates `~/.jobhunt/` with an example `profile.json` and `cv.json` to edit |
| `search_jobs` | Reads public job boards (Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Arbeitnow, Remotive) and filters by title, location and posting age |
| `screen_job` | Flags blocked skills, languages you don't speak, nationals-only or clearance rules, too many years asked, and companies you already applied to |
| `make_cv` | Makes a PDF CV for one job by reordering your own bullets and skills by relevance |
| `log_application` | Adds an application to `applications.csv` |
| `update_status` | Marks applications as Acknowledged, Interview, Rejected, and so on |
| `list_applications` | Lists what's in the tracker |
| `stats` | Totals by status, response rate, interviews, last 7 days |

No API keys, logins or scraping behind sign-in walls. Every source is a public job feed.

## Install

Needs Python 3.10+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Kratozzumar/jobhunt-mcp.git
```

```bash
cd jobhunt-mcp && uv venv && uv pip install -e ".[pdf]" && .venv/bin/playwright install chromium
```

Skip `[pdf]` and the Playwright step if you don't need PDF CVs.

### Add it to Claude Code

```bash
claude mcp add jobhunt -- /full/path/to/jobhunt-mcp/.venv/bin/jobhunt-mcp
```

### Add it to Claude Desktop

In `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "jobhunt": { "command": "/full/path/to/jobhunt-mcp/.venv/bin/jobhunt-mcp" }
  }
}
```

Set `JOBHUNT_HOME` in `env` to keep your data somewhere other than `~/.jobhunt`.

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
- `boards`: `arbeitnow` (Europe) and/or `remotive` (remote).

## Typical use

> Search for QA jobs from the last 7 days.
> Screen the Ramp one.
> Make a CV for it.
> I applied, log it.
> Mark Ramp as Interview, call on Friday.
> Show my stats for the last 30 days.

## Good practice

- Apply to jobs that fit. Screening is there to cut the ones that don't.
- Read each posting yourself before applying; the screen is keyword-based and can miss things.
- Keep `cv.json` true. The tool will never add skills you don't have, and neither should you.

## Data

Everything is stored as plain files in `~/.jobhunt/`: `profile.json`, `cv.json`, `applications.csv`, `cvs/<job>/`. Nothing is sent anywhere except the requests to the public job boards you list.

## License

MIT
