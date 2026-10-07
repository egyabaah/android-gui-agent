# Project workflow

The accepted live tasks are ContactsAddContact, MarkorCreateNote and MarkorCreateNoteAndSms. Historical simulator evidence is immutable context, not AndroidWorld performance.

- Inspect branch, status and applicable instructions before editing. Preserve dirty work. One writer owns a file; only the root delegates. Do not push, reset, clean or touch homelab services as a side effect of testing.
- Offline check: `python3 -B -m unittest discover -s tests -v`. Plan-only check: `python3 -B agent/evaluar_androidworld.py --plan --tasks ContactsAddContact --trials 1 --variants baseline`.
- Live runs require explicit named disposable AVD and reset acknowledgement, as in docs/SETUP.md. No physical phones, real recipients, personal accounts or hidden task-state access by the policy.
- Never print secrets, commit credentials or copy them into traces. `.env.example` contains names/empty values only. No automatic service restart, model download or fallback.
- Preserve every started attempt and unverified result. Score, agent claim, media availability and playback review are separate. Change code/model/params only before freeze or start a separately labelled series.
- Run relevant behavior tests and inspect the final diff. Independent read-only review follows editing. A live result requires an actual recorded episode and official verifier; fixture success is insufficient.
