"""App skills: short notes on how an app works, added to the system prompt when the goal names that app.

A skill is app knowledge, never task knowledge: it says how the app's screens and buttons behave, not
which values a task wants, so the policy still gets no task parameters, app databases or verifier state.
Both variants get it, so it changes what a run measures for that app: a run with a skill is labelled as
such and is not comparable with one without. The notes live in this .py module, not in a separate text
file, because runner.source_hash covers the .py files: a changed skill must change the run's source hash.

OsmAnd's note is distilled from the first OsmAndTrack pass (baseline, run 4, 13 Oct 2026,
docs/osmand-exploration.md); none of the course apps has one, so the three course tasks are unchanged.
"""

import re

SKILLS = {
    "OsmAnd": """\
- Search only lists places near the map's centre, and the map may start far away. When a search
  finds nothing, tap INCREASE SEARCH RADIUS again and again; it can take 4 or 5 taps, past 50 mi.
- Search results mix places, labelled with a type such as Village or Town, with streets,
  buildings and public transport stops of the same name. Scroll the results to find the place
  itself by its type.
- To make a route through several places in order: on the map tap Route (Directions). The start
  shows My Position: tap it and search the first place. Tap Set destination and search the last
  one, then add each place in between with Add (an intermediate destination), in order. A search
  result may need its SELECT <name> button. Edit lists the destinations, where one can be deleted.
- To save the route as a track: tap Details on the route screen, then the "Save as new track file"
  icon, then Save. Tapping Navigation on a place's card starts a new route from your position, and
  Exit in Plan a route discards points not yet saved. A speed-camera dialog is dismissed with Keep
  active (not Uninstall), the app-profiles dialog with Close.""",
}


def app_skills(goal):
    """The skills of the apps the goal names (by their full name, any case), as one prompt section."""
    named = [app for app in SKILLS if re.search(rf"\b{re.escape(app)}\b", goal, re.I)]
    if not named:
        return ""
    notes = "\n".join(f"{app}:\n{SKILLS[app]}" for app in named)
    return "\nApp notes (how these apps work, not what this task needs):\n" + notes
