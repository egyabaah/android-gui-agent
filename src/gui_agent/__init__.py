"""GUI agent for AndroidWorld tasks: one validated action per step, verified by the benchmark.

cli.py starts runner.py, which runs each episode in a supervised worker: agent.py (the step loop) asks
policy.py (the model) for an action and executes it through android_env.py (the emulator). report.py
turns the recorded runs into tables. The module map is in README.md, the flow in docs/architecture.md.
"""

__version__ = "0.2.0"
