# JobJaguar 🐆

**Job hunting is a jungle. Bring a jaguar.**

An MCP server that hunts jobs for you inside Claude. You still do the pouncing.

## What it does

- 🔍 **Hunts**: sniffs out jobs on Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Arbeitnow and Remotive.
- 🚫 **Skips the bad prey**: wrong skills, "fluent German required", nationals only, no visa, 10+ years.
- 📄 **Grooms your CV**: one tailored PDF per job. Reorders your real stuff, never invents.
- ✍️ **Stalks the form**: Claude fills it in while you watch. You hit Submit.
- 🤖 **Smells robots**: flags answers that sound like ChatGPT wrote them.
- 📊 **Counts the catch**: every application, status and reply rate.
- 🔒 **Keeps it in the den**: no logins, no keys. Your data stays on your machine.

## Release the jaguar

```bash
git clone https://github.com/Kratozzumar/jobjaguar.git && cd jobjaguar && uv venv && uv pip install -e ".[pdf]" && .venv/bin/playwright install chromium
```

```bash
claude mcp add jobjaguar -- "$(pwd)/.venv/bin/jobjaguar"
```

Ask Claude to run `setup`, then fill in `~/.jobjaguar/profile.json` and `cv.json`.

## Talk to it

> Find QA jobs from this week.
> Is the Ramp one a fit? Prep the application.
> Done, log it.
> How's the hunt going?

## Jungle rules

🐾 You click Submit, never the jaguar.
🐾 No LinkedIn Easy Apply or sites that ban bots.
🐾 Apply to jobs that fit. Quality beats spam.

MIT · Happy hunting 🐆
