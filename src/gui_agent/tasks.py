"""The project's three AndroidWorld tasks (one per course difficulty row) and the paired run plan."""

from dataclasses import dataclass

from .providers.presets import PROJECT_MODEL, PROJECT_PROVIDER


@dataclass(frozen=True)
class TaskSpec:
    name: str
    course_row: str
    apps: tuple[str, ...]


TASK_SPECS = (
    TaskSpec("ContactsAddContact", "warm_up", ("contacts",)),
    TaskSpec("MarkorCreateNote", "real_work", ("markor",)),
    TaskSpec("MarkorCreateNoteAndSms", "multi_app", ("markor", "simple sms messenger")),
)
TASKS = tuple(spec.name for spec in TASK_SPECS)
VARIANTS = ("baseline", "evidence_state")


def parse_selection(value, allowed, label):
    items = list(allowed) if value is None else (value.split(",") if isinstance(value, str) else list(value))
    items = [item.strip() if isinstance(item, str) else item for item in items]
    if not items or len(set(items)) != len(items) or any(item not in allowed for item in items):
        raise ValueError(f"Invalid {label}; choose unique values from {list(allowed)}.")
    return items


def make_plan(
    model=PROJECT_MODEL, *, tasks=None, trials=None, variants=None, phase="final", provider=PROJECT_PROVIDER
):
    if phase not in {"development", "final"}:
        raise ValueError("Phase must be development or final.")
    tasks = parse_selection(tasks, TASKS, "tasks")
    variants = parse_selection(variants, VARIANTS, "variants")
    if isinstance(trials, str):
        try:
            trials = [int(value.strip()) for value in trials.split(",")]
        except ValueError:
            raise ValueError("Trials must be comma-separated integers 1,2,3.") from None
    trials = parse_selection(trials, (1, 2, 3), "trials")
    if any(type(trial) is not int for trial in trials):
        raise ValueError("Trials must be integers, not booleans.")
    rows = []
    for task in tasks:
        for trial in trials:
            # Alternate over tasks as well as trials, so neither variant runs first in most
            # pairs; the canonical task index keeps each task's order selection-independent.
            order = list(variants) if (TASKS.index(task) + trial) % 2 else list(reversed(variants))
            seed = (100 if phase == "development" else 200) + trial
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
    names = parse_selection(names, TASKS, "tasks")
    specs = {spec.name: spec for spec in TASK_SPECS}
    selected = {}
    for name in names:
        if name not in installed_registry:
            raise ValueError(f"Installed AndroidWorld does not contain {name}.")
        task_type = installed_registry[name]
        actual = getattr(task_type, "app_names", ())
        if not isinstance(actual, (tuple, list)):
            raise ValueError(f"Unsupported app_names contract for {name}.")
        if set(str(app).casefold() for app in actual) != set(specs[name].apps):
            raise ValueError(f"Installed task app mapping differs from the reviewed contract: {name}.")
        selected[name] = task_type
    return selected
