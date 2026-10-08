# Notes for AI coding agents

The human rules in [CONTRIBUTING.md](CONTRIBUTING.md) apply to agents too. Read README.md and
[docs/architecture.md](docs/architecture.md) first. On top of them:

- **Before editing:** check the branch and `git status`, and preserve uncommitted work. One
  writer owns a file; only the root agent delegates.
- **No side effects:** push, open or merge a pull request only when the maintainer asks. Never
  reset or clean a working tree, restart services, download models or switch to a fallback model.
- **Live runs cost money:** ask before each one. Use only the named disposable AVD, with
  `--emulator-only --allow-task-data-reset`; no physical phones, real recipients or personal
  accounts.
- **Secrets:** never open `.env`, and never print, commit or trace a key.
- **Evidence:** never edit `results/` or `data/` by hand; regenerate them with `gui-agent report`
  and `scripts/episode_pages.py`. Keep every started attempt and every unverified result.
  Score, agent claim, recording and review stay separate fields. Fixture success is not a
  result: a result needs a recorded episode and the official verifier.
- **Hidden state:** the policy never gets task parameters, app databases or verifier state.
- **Review:** an independent read-only review follows every edit.
