# Project workflow

GUI agent for AndroidWorld. The tasks are `ContactsAddContact`, `MarkorCreateNote` and
`MarkorCreateNoteAndSms`. The package lives in `src/gui_agent/`, and the CLI is
`gui-agent plan | freeze | run | report | doctor`. Read README.md and
[docs/architecture.md](docs/architecture.md) first.

- **Before editing:** check the branch, the status and the instructions that apply. Preserve
  dirty work. One writer owns a file, and only the root agent delegates.
- **Checks:** `python -B -m unittest discover -s tests` (stdlib only, offline), then
  `uvx ruff@0.16.10 check .` and `uvx ruff@0.16.10 format --check .`. Behaviour changes are
  test-first.
- **Live runs:** only on the named disposable AVD, with
  `--emulator-only --allow-task-data-reset`. No physical phones, real recipients or personal
  accounts. The policy never gets hidden task state.
- **Secrets:** never print, commit or trace them. `.env.example` holds key names only.
- **No automatic action:** no service restarts, model downloads or fallback models. Do not
  push, reset, clean or touch homelab services as a side effect of testing.
- **Evidence:** preserve every started attempt and every unverified result. Score, agent claim,
  recording and review stay separate fields. After the freeze, a change to code, model or
  parameters starts a new, separately labelled series.
- **Results:** a result needs a real recorded episode and the official verifier; fixture
  success is not a result. Every outcome number comes from `gui-agent report`; cost and
  latency come from `scripts/episode_pages.py` (`results/usage.md`).
- **Commits:** Conventional Commits, merged into `main` through pull requests. An independent
  read-only review follows editing.
