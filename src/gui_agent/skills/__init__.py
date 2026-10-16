"""App skills: short notes on how an app works, added to the system prompt when the goal names that app.

Each skill is a folder `skills/<name>/SKILL.md`, in the Agent Skills layout: front matter with `name`
(the folder's name), `description` and `app` (the app name a goal must contain), then the notes. A skill
is app knowledge, never task knowledge: it says how the app's screens and buttons behave, not which
values a task wants, so the policy still gets no task parameters, app databases or verifier state. Both
variants get it, so it changes what a run measures for that app: a run with a skill is labelled as such
and is not comparable with one without. runner.source_hash covers the SKILL.md files, so a changed
skill changes the run's source hash.

The OsmAnd skill is distilled from the first OsmAndTrack pass (baseline, run 4, 13 Oct 2026,
docs/osmand-exploration.md). The Pro Expense skill is distilled from the passing Expense episodes of
16 Oct 2026, where the agent reached a later category by scrolling the category row to the right, and
from the fresh-seed failures (docs/refusals-and-evidence-checks.md). No course app has one, so the
three course tasks' prompts are unchanged.
"""

import re
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parent


def parse_skill(text):
    """(front matter as a dict, notes) of one SKILL.md; ValueError when either is missing or malformed.

    Line endings are normalised first, so a file saved with CRLF reads like an LF one.
    """
    text = text.replace("\r\n", "\n")
    match = re.match(r"---\n(.*?)\n---(?:\n(.*))?\Z", text, re.S)
    if not match:
        raise ValueError("A SKILL.md must start with front matter between --- lines.")
    notes = (match.group(2) or "").strip("\n")
    if not notes.strip():
        raise ValueError("A SKILL.md needs notes after its front matter.")
    fields = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if not sep or not key.strip():
            raise ValueError(f"Front matter line is not 'key: value': {line!r}")
        fields[key.strip()] = value.strip()
    return fields, notes


def load_skills(directory=SKILLS_DIR):
    """{app: notes} from every `<name>/SKILL.md` under `directory`, in folder-name order."""
    skills = {}
    for path in sorted(directory.glob("*/SKILL.md")):
        fields, notes = parse_skill(path.read_text(encoding="utf-8"))
        missing = {"name", "description", "app"} - set(fields)
        if missing:
            raise ValueError(f"{path}: front matter lacks {', '.join(sorted(missing))}.")
        if fields["name"] != path.parent.name:
            raise ValueError(f"{path}: name {fields['name']!r} must equal its folder's name.")
        skills[fields["app"]] = notes
    return skills


SKILLS = load_skills()


def app_skills(goal):
    """The skills of the apps the goal names (by their full name, any case), as one prompt section."""
    named = [app for app in SKILLS if re.search(rf"\b{re.escape(app)}\b", goal, re.I)]
    if not named:
        return ""
    notes = "\n".join(f"{app}:\n{SKILLS[app]}" for app in named)
    return "\nApp notes (how these apps work, not what this task needs):\n" + notes
