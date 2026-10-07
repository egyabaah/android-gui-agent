"""Ejecuta 18 episodios sintéticos: comprueba el programa, no mide capacidad AI."""
import json
from pathlib import Path
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from project_io import guardar_csv, guardar_json
from core import GuiAgent, evaluate_episode
from demo_env import DemoEnvironment, FixturePolicy, TASKS


def main():
    root = Path(__file__).resolve().parent / "resultados_demo" / uuid.uuid4().hex[:12]
    rows = []
    for variant, improved in [("base", False), ("memoria_calculo", True)]:
        for task in TASKS:
            for trial in range(1, 4):
                seed = 100 + trial
                env = DemoEnvironment(task, seed)
                run_dir = root / variant / task / f"run_{trial}"
                agent = GuiAgent(env, FixturePolicy(), run_dir, memory_math=improved, max_steps=30)
                result = evaluate_episode(agent, env.goal)
                row = {"mode": "SYNTHETIC_FIXTURE_NOT_ANDROIDWORLD", "variant": variant, "task": task,
                       "trial": trial, "seed": seed, **result,
                       "failure_class": "lost_value" if not result["success"] else None,
                       "model": "scripted_fixture_NOT_LLM", "recording": None,
                       "screenshots": "SVG synthetic interface", "trace": str(run_dir.relative_to(root)/"trace.jsonl")}
                guardar_json(run_dir / "result.json", row)
                rows.append(row)
    guardar_json(root / "results.json", {"warning": "Program test with deliberately injected failures; never report as AndroidWorld or LLM performance.", "rows": rows})
    guardar_csv(root / "results.csv", rows)
    print("18 pruebas de la MAQUETA; llamadas a modelos reales: 0.")
    print("Fallo de pérdida de números inyectado deliberadamente en base.")
    print("Logs y pantallas:", root)
    return root, rows


if __name__ == "__main__":
    main()
