# Accepted option B

Felix accepted this choice on 7 October 2026: ContactsAddContact (warm-up), MarkorCreateNote (real work), and MarkorCreateNoteAndSms (multi-app), following D1-Intro.pdf pp.6–7. Brief the other four group members before presenting it as a shared decision.

The set reuses Markor creation/editing and adds Simple SMS Messenger. Course step estimates are 5 + 8 + 9; these are not measured latency, success or savings. The original group proposal (Contacts + Calendar + ExpenseFromMarkor) is valid but requires more date/time and noisy-source extraction work before Friday. The accepted set is a deadline-based engineering choice, not a proven optimum.

AndroidWorld's composite combines note and SMS validators. Preserve a partial score such as 0.5; only exactly 1.0 is full verified success. Use the generated goal and official initialization each time. Reuse code, never one episode's contact/note/SMS as another's starting data. The policy gets the goal and visible UI, never the params object, app DB or verifier state.

The installed pinned revision must provide the task IDs and app names checked by `agent/task_registry.py`: contacts; markor; markor + simple sms messenger. App preparation and the actual SMS path still require a live manual check/pilot. Do not claim the old Contacts/Markor/Browser setup smoke covers SMS.

Model choice is still open. Start development with an accessible API candidate or the compatible HyperQwen endpoint if reachable from the execution host; collect a bounded matched comparison before fixing the final model. Existing handoff provider intentions do not override that open decision.

The former task menu, provider notes and handoff are preserved in [historical task selection](historical/2026-10-07-before-option-b-TASK_SELECTION.md).

Sources: [official task catalogue](https://google-research.github.io/android_world/task_list.html), [composite implementation](https://github.com/google-research/android_world/blob/main/android_world/task_evals/composite/markor_sms.py). Current upstream was reviewed; installed revision compatibility is a preflight requirement.
