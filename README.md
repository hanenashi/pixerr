# PIXERR

So you think you can tell... pixels from AI hell?

An experimental AI-assisted pixel-art editor, and a sibling project to
[TRACERR](https://github.com/hanenashi/tracerr). The goal is genuine pixel art:
an AI artist must work within a real, fixed pixel grid and a controlled
palette, rather than generate a smooth image that merely looks pixelated.

**Status:** design and initial proof-of-concept planning. No application or
AI integration is implemented yet.

- [Brainstorm and battle plan](brainstorm.md): product idea, architecture,
  experiments, milestones and acceptance checks.
- [Development log](development.md): verified results, decisions and next steps.
- [Agent instructions](AGENTS.md): project-specific rules and the
  [Tokebako](https://github.com/hanenashi/tokebako/blob/main/knowhow.md)
  development workflow.
- [Beechan handoff](docs/beechan-start.md): first actionable CLI task.

The first experiment is a headless pixel-art workspace on Linux, not an
Android build. If the artistic approach proves useful, reuse the relevant
TRACERR native Android components without changing TRACERR itself.
