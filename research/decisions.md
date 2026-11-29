# Decisions

## D-001 — Hybrid design at $0 (owner's choice)

**Decision.**
- The tournament strategies are code.
- Natural language enters through two routes:
  - a mapping from code-level moves to text;
  - a small, labeled set of demo transcripts written by in-session agents.
- No paid APIs, and no LLM calls inside simulations.

**Reason.** The owner chose the hybrid approach and set the budget to $0.
