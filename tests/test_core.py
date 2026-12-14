"""Offline checks for the logic that can silently go wrong. Run: python tests/test_core.py"""
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

os.environ["JOBJAGUAR_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from jobjaguar import core  # noqa: E402

core.init_home()
prof = core.load("profile.json")
S, R = prof["search"], prof["screen"]
today = dt.date(2026, 12, 14)
J = lambda t, loc="Remote", posted="2026-12-10": {"title": t, "location": loc, "posted": posted}

# search filter
assert core.keep(J("QA Engineer"), S, today) is None
assert core.keep(J("Senior Backend Engineer"), S, today) == "title"
assert core.keep(J("Head of QA Analyst Team"), S, today) == "excluded title"
assert core.keep(J("QA Engineer", "Austin, United States"), S, today) == "blocked location"
assert core.keep(J("QA Engineer", "Tokyo, Japan"), S, today) == "location"
assert core.keep(J("QA Engineer", "Dubai, UAE"), S, today) is None
assert core.keep(J("QA Engineer", posted="2026-11-01"), S, today) == "old"
assert core.keep(J("Software Tester", ""), S, today) is None  # unknown location is kept

# screening
ok = core.screen("Manual and API testing with Postman. 3+ years experience. Fluent English.", rules=R)
assert ok["verdict"] == "OK", ok
for text, want in [("Strong Selenium and Java skills required.", "needs Selenium"),
                   ("Fluent German is required for this role.", "language"),
                   ("Dutch speaking is a must.", "language"),
                   ("This role is open to Saudi nationals only.", "eligibility"),
                   ("We are unable to offer visa sponsorship.", "eligibility"),
                   ("You have 10+ years of QA experience.", "asks 10+ years")]:
    v = core.screen(text, rules=R)
    assert v["verdict"] == "SKIP" and any(r.startswith(want) for r in v["reasons"]), (text, v)
assert core.screen("German market experience is a plus.", rules=R)["verdict"] == "OK"  # mention != requirement
assert core.screen("", rules=R)["verdict"] == "UNKNOWN"

# tailoring only reorders, never adds or edits
cv = core.load("cv.json")
t = core.tailor(cv, "We need API testing with Postman for a fintech app.")
assert sorted(b for j in t["jobs"] for b in j["bullets"]) == sorted(b for j in cv["jobs"] for b in j["bullets"])
assert t["jobs"][0]["bullets"][0].startswith("Checked REST APIs with Postman")
assert "API Testing (Postman)" in t["_matched"]
assert "<h1>Alex Example</h1>" in core.cv_html(t)

# tracker
assert core.log_application("Acme", "QA Engineer", "Remote", "greenhouse") == (True, 1)
assert core.log_application("acme", "qa engineer")[0] is False  # duplicate
assert core.screen("Postman testing", company="ACME", rules=R)["reasons"] == ["already applied to this company"]
assert core.update_status("Acme", "Interview", note="call Friday") == 1
row = core.read_tracker()[0]
assert row["status"] == "Interview" and "call Friday" in row["notes"]
try:
    core.update_status("Acme", "Maybe")
    raise AssertionError("bad status accepted")
except ValueError:
    pass
s = core.stats()
assert s["total"] == 1 and s["interviews"] == 1 and s["response_rate"] == 1.0
print("ok")

# application pack (no PDF so it runs offline)
pk = core.prepare_application("Globex", "QA Analyst", "Manual testing with Postman.", pdf=False)
assert pk["applicant"]["email"] == "alex@example.com" and "answers" not in pk["applicant"]
assert "How did you hear about us?" in pk["answers"] and pk["screen"]["verdict"] == "OK"
assert any("Stop before the final Submit" in r for r in pk["rules"])
assert core.prepare_application("Acme", "QA", "Postman", pdf=False)["screen"]["verdict"] == "SKIP"  # already applied
print("ok pack")

# writing check
human = ("I've tested mobile banking apps for four years. Most of my work is regression and API checks in Postman. "
         "I can start in 30 days.")
assert core.check_writing(human)["verdict"] == "reads natural", core.check_writing(human)
bot = ("I am thrilled to apply for the role at [Company Name]. With a proven track record, I leverage cutting-edge tools "
       "to deliver seamless quality — not just testing, but driving excellence. I hope this helps!")
b = core.check_writing(bot)
assert b["verdict"] == "likely AI" and any(s.startswith("placeholder") for s in b["strong"]), b
mild = "I am excited to apply. I am a team player with a passion for quality."
assert core.check_writing(mild)["verdict"] == "possibly AI-assisted", core.check_writing(mild)
assert "writing_warnings" not in pk  # example answers are plain
print("ok writing")
