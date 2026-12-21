# PIXERR

So you think you can tell... pixels from AI hell?

An experimental AI-assisted pixel-art editor, and a sibling project to
[TRACERR](https://github.com/hanenashi/tracerr). The goal is genuine pixel art:
an AI artist must work within a real, fixed pixel grid and a controlled
palette, rather than generate a smooth image that merely looks pixelated.

**Status:** M0/M1 implemented and M2 bounded artist experiment completed.
PIXERR Lab L2A–L2D are implemented, including Batch Lab, mobile workflows and analysis-ready review exports. Rectangular canvases (L2E) and L3 artist research remain proposals.

- [Brainstorm and battle plan](brainstorm.md): product idea, architecture,
  experiments, milestones and acceptance checks.
- [Development log](development.md): verified results, decisions and next steps.
- [Agent instructions](AGENTS.md): project-specific rules and the
  [Tokebako](https://github.com/hanenashi/tokebako/blob/main/knowhow.md)
  development workflow.
- [PIXERR Lab brief](docs/pixerr-lab.md): requirements and acceptance checks.
- [Lab improvement roadmap](docs/lab-roadmap.md): L2 source palettes, seeded artists and Batch Lab; future L3 preprocessing research.
- [Beechan handoff](docs/beechan-start.md): original CLI task.

The first experiment is a headless pixel-art workspace on Linux, not an
Android build. If the artistic approach proves useful, reuse the relevant
TRACERR native Android components without changing TRACERR itself.

## PIXERR Lab

![L2 synthetic source and mock strategy comparison](experiments/lab-l2/comparison.png)

[Source-palette and seeded-strategy demonstration](experiments/lab-l2/README.md).
[Batch Lab 24-job synthetic mock demonstration](experiments/lab-l2c/README.md).
[Mobile workflow and analysis-ready review bundle demonstration](experiments/lab-l2d/README.md).

Start on Beechan with `python3 -m pixerr.lab`. The server binds to loopback
port 8796 and starts in mock mode. See the [Lab usage and Teneichan access guide](docs/lab-usage.md)
for token access, the authenticated SSH tunnel, explicitly enabled live
jobs and exports. See [public-safe demonstration artifacts](experiments/lab-demo/README.md).

## M2 artist experiment

![M2 side-by-side bird comparison](experiments/m2/comparison.png)

[Reference, palette, proposals, artworks and evaluation](experiments/m2/README.md)

## Offline laboratory

The offline M1 engine requires Python 3.10+ on Linux. The full Lab tests also use GdkPixbuf GI and FFmpeg as described in the Lab guide.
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
