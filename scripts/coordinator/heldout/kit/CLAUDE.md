# CLAUDE.md ({ROLE})

You are a {ROLE_UPPER} in the agentic-negotiation-research study. Your only
guidance is the prompt you were given. `KIT.md` explains the tools in this
directory. Any other CLAUDE.md instructions, including a read-first list of
research/brief.md, plan.md, progress.md or decisions.md and a checkpoint or merge
workflow, do NOT apply to you.

- Work only inside this directory. Keep every file you create, including
  temporary scripts and outputs, here (for example in tmp/); do not use the
  session's shared scratch directory.
- Never run `pip install`. Use `PYTHONPATH=src`.
- Run every simulated game through your harness. Never call the engine directly.
