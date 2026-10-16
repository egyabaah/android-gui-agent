"""The project's three AndroidWorld tasks (one per course difficulty row), the opt-in exploration tasks
and the paired run plan.

cli.py builds the plan with make_plan (plan, freeze, run); runner.py checks the installed AndroidWorld
against TASK_SPECS with resolve_tasks; report.py and doctor.py reuse the constants.
"""

from dataclasses import dataclass

from .providers.presets import PROJECT_MODEL, PROJECT_PROVIDER


@dataclass(frozen=True)
class TaskSpec:
    """A project task: its AndroidWorld class name, the course difficulty row and the apps it must use.

    `apps` (lowercase) is what resolve_tasks compares with the installed task's app_names, so a different
    AndroidWorld version cannot silently change which apps a task touches.
    """

    name: str
    course_row: str
    apps: tuple[str, ...]


TASK_SPECS = (
    TaskSpec("ContactsAddContact", "warm_up", ("contacts",)),
    TaskSpec("MarkorCreateNote", "real_work", ("markor",)),
    TaskSpec("MarkorCreateNoteAndSms", "multi_app", ("markor", "simple sms messenger")),
)
TASKS = tuple(spec.name for spec in TASK_SPECS)
# Exploration only, never in the default plan or a published series: selectable by name with --tasks.
# ExpenseAddMultipleFromMarkor was the group's first choice for the multi-app row: find the 2
# reimbursable rows among 102 in a Markor note and log them in Pro Expense.
# OsmAndTrack (complexity 12): save a track through 2-4 Liechtenstein towns, in order, in the OsmAnd maps
# app; the verifier wants a track point within 0.001 degrees of each town, so the points must sit on them.
EXPLORATION_TASK_SPECS = (
    TaskSpec("ExpenseAddMultipleFromMarkor", "multi_app", ("pro expense", "markor")),
    TaskSpec("OsmAndTrack", "real_work", ("osmand",)),
)
ALL_TASKS = TASKS + tuple(spec.name for spec in EXPLORATION_TASK_SPECS)
VARIANTS = ("baseline", "evidence_state")


def parse_selection(value, allowed, label):
    """The selected subset of `allowed`, always in `allowed`'s order.

    The canonical order keeps the plan (and each pair's counterbalance) independent of how the
    selection was typed. A bool is rejected explicitly because True == 1 would pass as trial 1.
    """
    items = list(allowed) if value is None else (value.split(",") if isinstance(value, str) else list(value))
    items = [item.strip() if isinstance(item, str) else item for item in items]
    if (
        not items
        or len(set(items)) != len(items)
        or any(isinstance(item, bool) or item not in allowed for item in items)
    ):
        raise ValueError(f"Invalid {label}; choose unique values from {list(allowed)}.")
    return [item for item in allowed if item in items]


# Seeds per phase: development is for debugging; final is frozen and was not used while developing;
# confirmation is frozen and held out (the only seeds the docs call held out).
# Confirmation (301-303) was added after the v1.0.0 failure analysis, so no fix was tuned on it.
PHASE_SEEDS = {"development": 100, "final": 200, "confirmation": 300}
# Development may also run any trial 1-99 (seeds 101-199), so fixes made on seeds 101-103 can be checked on
# seeds nobody looked at, drawn beforehand. Final and confirmation keep their three frozen trials.
DEVELOPMENT_TRIALS = tuple(range(1, 100))


def make_plan(
    model=PROJECT_MODEL, *, tasks=None, trials=None, variants=None, phase="final", provider=PROJECT_PROVIDER
):
    """The planned rows of an experiment: one per (task, trial, variant), all with status "pending".

    A row holds its identity (case_id, phase, variant, task, trial, seed, pair_order, provider,
    requested_model) and empty result fields (params, verifier_score, ..., real_model_calls) that the
    runner fills in. The two variants of one case (a task with a seed) form a pair: they share `case_id`
    and `seed`, so both get the same generated task parameters. seed = PHASE_SEEDS[phase] + trial.
    `pair_order` is the variant's place in its pair (1 runs first); the order alternates with the task
    index and the trial, so neither variant is first in most pairs. A bad selection raises ValueError.
    """
    if phase not in PHASE_SEEDS:
        raise ValueError(f"Phase must be one of {sorted(PHASE_SEEDS)}.")
    tasks = parse_selection(tasks, TASKS if tasks is None else ALL_TASKS, "tasks")
    variants = parse_selection(variants, VARIANTS, "variants")
    if isinstance(trials, str):
        try:
            trials = [int(value.strip()) for value in trials.split(",")]
        except ValueError:
            raise ValueError("Trials must be comma-separated integers 1,2,3.") from None
    allowed = DEVELOPMENT_TRIALS if phase == "development" else (1, 2, 3)
    trials = parse_selection(trials, (1, 2, 3) if trials is None else allowed, "trials")
    rows = []
    for task in tasks:
        for trial in trials:
            # Alternate over tasks as well as trials, so neither variant runs first in most
            # pairs; the canonical task index keeps each task's order selection-independent.
            order = list(variants) if (ALL_TASKS.index(task) + trial) % 2 else list(reversed(variants))
            seed = PHASE_SEEDS[phase] + trial
            for pair_order, variant in enumerate(order, 1):
                rows.append(
                    {
                        "case_id": f"{phase}-{task}-{seed}",
                        "phase": phase,
                        "variant": variant,
                        "task": task,
                        "trial": trial,
                        "seed": seed,
                        "pair_order": pair_order,
                        "provider": provider,
                        "requested_model": model,
                        "status": "pending",
                        "params": None,
                        "verifier_score": None,
                        "verifier_success": None,
                        "agent_claimed_complete": None,
                        "success": None,
                        "failure_class": None,
                        "recording": None,
                        "steps": None,
                        "real_model_calls": None,
                    }
                )
    return rows


def resolve_tasks(installed_registry, names):
    """The installed AndroidWorld task classes for `names`, as {name: class} in canonical order.

    Raises ValueError if a task is missing from the registry or its app_names differ from TaskSpec.apps.
    """
    names = parse_selection(names, TASKS if names is None else ALL_TASKS, "tasks")
    specs = {spec.name: spec for spec in TASK_SPECS + EXPLORATION_TASK_SPECS}
    selected = {}
    for name in names:
        if name not in installed_registry:
            raise ValueError(f"Installed AndroidWorld does not contain {name}.")
        task_type = installed_registry[name]
        actual = getattr(task_type, "app_names", ())
        if not isinstance(actual, (tuple, list)):
            raise ValueError(f"Unsupported app_names contract for {name}.")
        if set(str(app).casefold() for app in actual) != set(specs[name].apps):
            raise ValueError(
                f"Installed task app mapping differs from the reviewed contract: {name}. Install the pinned"
                " AndroidWorld commit with scripts/setup_androidworld.sh."
            )
        selected[name] = task_type
    return selected
