"""Retest acotado: tres BrowserMultiply mejorados por modelo, con fases explícitas.

UI simulada y modelo real. No ejecuta AndroidWorld. Sin --execute no hay llamadas.
Dos cambios frente al primer piloto: visibilidad de la UI y protocolo de fases.
Por ello este seguimiento no aísla el efecto causal de la memoria.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import uuid

from cliente_local import LocalClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "06_proyecto_gui"))
from core import GuiAgent, evaluate_episode
from demo_env import DemoEnvironment
import ollama_policy
from tutor_utils import guardar_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--provider", choices=["all", "ollama", "hyperqwen"], default="all")
    args = parser.parse_args()
    if not args.execute:
        print("Plan: 3 semillas por modelo, solo BrowserMultiply con fases; UI simulada. Sin llamadas.")
        return 0
    catalog = json.loads((ROOT / "pruebas_modelos/catalogos.json").read_text(encoding="utf-8"))
    providers = ["ollama", "hyperqwen"] if args.provider == "all" else [args.provider]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
    out = ROOT / "pruebas_modelos/browser_corregido" / stamp
    sources = out / "sources_used"
    sources.mkdir(parents=True)
    hashes = {}
    for rel in ["06_proyecto_gui/core.py", "06_proyecto_gui/demo_env.py", "06_proyecto_gui/ollama_policy.py",
                "tutor_utils.py", "pruebas_modelos/cliente_local.py", "pruebas_modelos/validar_browser.py"]:
        source = ROOT / rel
        destination = sources / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        hashes[rel] = hashlib.sha256(source.read_bytes()).hexdigest()
    guardar_json(out / "manifest.json", {"utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "providers": providers, "source_sha256": hashes,
        "catalog_snapshot": catalog, "catalog_sha256": hashlib.sha256((ROOT / "pruebas_modelos/catalogos.json").read_bytes()).hexdigest(),
        "mode": "REAL_LLM_SIMULATED_UI_TEXT_ONLY_NOT_ANDROIDWORLD", "seeds": [101, 102, 103],
        "changes": ["visible elements follow task phases", "code maintains read/store/advance phases"],
        "isolated_causal_comparison": False})
    print("Results:", out, flush=True)
    rows = []
    for provider in providers:
        entry = next(r for r in catalog["records"] if r["service"] == provider)
        model = "qwen3.5:4b-q8_0" if provider == "ollama" else "qwen3.8-27b"
        if not any(m.get("name", m.get("id")) == model for m in entry.get("models", [])):
            raise ValueError("Modelo ausente del catálogo guardado; no se descarga.")
        endpoint = entry["url"].split("/api/")[0].split("/v1/")[0]
        client = LocalClient(provider, endpoint, model, out / provider / "transport")
        client.configure()
        ollama_policy.ollama_chat = client.chat
        for trial in range(1, 4):
            print(provider, "START", trial, flush=True)
            env = DemoEnvironment("BrowserMultiply", 100 + trial)
            directory = out / provider / f"run_{trial}"
            policy = ollama_policy.OllamaPolicy(model, seed=100+trial, images=False, task_name="BrowserMultiply")
            agent = GuiAgent(env, policy, directory, memory_math=True, max_steps=24)
            result = evaluate_episode(agent, env.goal)
            row = {"provider": provider, "model": model, "trial": trial, "seed": 100+trial,
                   "model_catalog_entry": next(m for m in entry["models"] if m.get("name", m.get("id")) == model),
                   "variant": "memoria_calculo_fases", "observed_memory": dict(agent.scratch), **result}
            guardar_json(directory / "result.json", row)
            rows.append(row)
            guardar_json(out / "results.json", {"rows": rows, "androidworld_evaluated": False})
            print(provider, "END", trial, result["success"], result["stop_reason"], result["steps"], flush=True)
    guardar_json(ROOT / "pruebas_modelos/latest_browser.json", {"path": str(out), "providers": providers})
    return 0 if all(row["success"] for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
