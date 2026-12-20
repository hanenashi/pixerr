# PIXERR

So you think you can tell... pixels from AI hell?

An experimental AI-assisted pixel-art editor, and a sibling project to
[TRACERR](https://github.com/hanenashi/tracerr). The goal is genuine pixel art:
an AI artist must work within a real, fixed pixel grid and a controlled
palette, rather than generate a smooth image that merely looks pixelated.

**Status:** M0/M1 implemented and M2 bounded artist experiment completed.
Next: M2.5 — reusable PIXERR Lab browser-based experiment workspace (design approved; not yet implemented).

- [Brainstorm and battle plan](brainstorm.md): product idea, architecture,
  experiments, milestones and acceptance checks.
- [Development log](development.md): verified results, decisions and next steps.
- [Agent instructions](AGENTS.md): project-specific rules and the
  [Tokebako](https://github.com/hanenashi/tokebako/blob/main/knowhow.md)
  development workflow.
- [PIXERR Lab brief](docs/pixerr-lab.md): next development milestone and acceptance checks.
- [Beechan handoff](docs/beechan-start.md): original CLI task.

The first experiment is a headless pixel-art workspace on Linux, not an
Android build. If the artistic approach proves useful, reuse the relevant
TRACERR native Android components without changing TRACERR itself.

## M2 artist experiment

![M2 side-by-side bird comparison](experiments/m2/comparison.png)

[Reference, palette, proposals, artworks and evaluation](experiments/m2/README.md)

## Offline laboratory

Requires Python 3.10+ on Linux. No external Python packages are needed.
Run from the repository root.

```sh
python3 -m unittest discover -s tests -v
mkdir -p runs/bird
python3 -m pixerr init runs/bird/workspace.json fixtures/bird-settings.json
python3 -m pixerr mock runs/bird/workspace.json > runs/bird/proposal.json
python3 -m pixerr preview runs/bird/workspace.json runs/bird/proposal.json runs/bird/candidate.png --scale 8
python3 -m pixerr reject runs/bird/workspace.json runs/bird/proposal.json
python3 -m pixerr mock runs/bird/workspace.json --invalid > runs/bird/invalid.json
python3 -m pixerr apply runs/bird/workspace.json runs/bird/invalid.json
# Expected exit 1, unchanged workspace.
python3 -m pixerr apply runs/bird/workspace.json runs/bird/proposal.json
python3 -m pixerr export runs/bird/workspace.json runs/bird/native.png
python3 -m pixerr undo runs/bird/workspace.json
python3 -m pixerr redo runs/bird/workspace.json
python3 -m pixerr inspect runs/bird/workspace.json
```

![Original synthetic bird, 8× integer preview](fixtures/bird-8x.png)

[Native 32×32 PNG](fixtures/bird.png) · [Patch format and review workflow](docs/laboratory.md)
