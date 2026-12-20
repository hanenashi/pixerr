# PIXERR development log

## 2026-12-21 — Project bootstrap

- Repository created with original tagline. Added product brief, staged
  battle plan, first Linux/Beechan handoff and project-specific Tokebako
  role/config templates.
- Inspected Tokebako's knowhow.md (historical CLI 0.174.0 reference) and
  TRACERR's repository/config and v0.6.0-rc.2 source architecture to
  identify probable reusable components. Treat exact-worktree trust,
  model/effort routing and orchestration limits as unverified on PIXERR.
- Initial target is a headless deterministic indexed-grid editor/renderer
  and mock artist. Real model performance, integration/authentication,
  costs, visual interpretation and Android reuse all remain untested.
- No implementation, live model job, remote service, Android build or
  deployment performed. No third-party/source project code copied.
- Next: run M0 and M1 as specified in docs/beechan-start.md, document actual
  evidence and stop before live inference without explicit authorization.

Use this log for dated milestone results, decisions, actual test commands
and counts, examples, limitations, model versions, privacy/security
preflight, next step and useful delegation. Never report proposed or mock
results as successful live-model / handset validation.

## 2026-12-21 — M0 preflight

- Cloned PIXERR at `e382093`, clean main tracking origin/main, one
  worktree. Read the project handoff, Tokebako knowhow and pinned TRACERR
  development/implementation notes. TRACERR source at
  `a6d2c3da57b20333652fd5ed014ced95f5987130` has Android Bitmap raster
  strokes, photo-first document/layer transforms and bounded undo history.
  These are relevant future concepts. Bitmap, fractional source alpha and
  transforms need a separate indexed-art contract. No LICENSE file found
  in the pinned tree; copied no code or assets and left TRACERR untouched.
- `codex --version` returned 0.174.0. `codex login status` reported
  ChatGPT login; no credential values inspected. Local help confirms
  exec image input, strict config, sandbox options and app-server stdio,
  configuration/schema interfaces. No provider availability or artist
  usage/authorization claims were tested.
- Exact PIXERR worktree has no persistent explicit trust entry. Used a
  disposable trusted Codex home with a minimal environment, no credentials
  and a loopback scripted Responses endpoint. App-server initialize,
  config/read and model/list succeeded. Effective config loaded project
  layer, Luna/low, agents enabled, two concurrent threads, depth 1,
  default subagent Luna/low and multi_agent_v2=false. Local catalog
  contains gpt-5.6-luna (low through max) and gpt-6.2-astra (low through
  ultra). No user configuration changed.
- Adapted a local disposable mock from prior project methodology:
  `codex exec --strict-config --ephemeral --json` against loopback,
  then the same with `-m gpt-6.2-astra -c 'model_reasoning_effort="high"'
  -c agents.enabled=false`. Both exited 0 and completed; actual request
  model/effort matched Luna/low and Astra/high respectively. Neither
  request exposed delegation tools. All three project role TOMLs exist,
  but actual role selection, V1 routing, third-thread rejection, nesting
  rejection, slot reuse and solo spawn rejection remain unverified.
  Followed Tokebako's solo fallback; no delegation or live-model calls.
- Python 3.13.5, no Pillow installed. Standard-library implementation
  avoids package installation. Use ignored local run directories; commit
  only original synthetic fixtures. No service or Android toolchain.

## 2026-12-21 — M1 deterministic laboratory

- Implemented indexed workspace, strict patch validation, atomic accept,
  stateless preview/reject, monotonic revisions and bounded undo/redo.
  Python CLI uses Linux file locking and atomic replacement. Standard-library
  RGBA PNG encoder produces exact palette pixels and integer expansion.
  Dimensions bounded to 64×64, default fixture 32×32. No artist access to
  filesystem or shell is implemented; the mock produces only patch data.
- Added original synthetic bird, settings, valid and invalid patches,
  32×32 native PNG and 256×256 preview. Visually inspected the preview;
  the bird has a stepped outline, discrete eye and beak, and flat wing
  and breast clusters. No artistic quality comparison with a reference.
- `python3 -m unittest discover -s tests -v`: 9 tests passed, including
  invalid mixed batches, malformed/oversized JSON, type/region/palette
  checks, stale and no-op proposals, cancellation, history round trips,
  CLI integration, concurrent accepts, committed fixture reproducibility,
  PNG CRC/decoded RGBA, and every 8× pixel block.
  `python3 -m compileall -q pixerr tests` passed. `file fixtures/*.png`
  confirmed RGBA dimensions. README and laboratory guide provide
  repeatable CLI commands.
- Tradeoffs: settings fixed after init, full-grid snapshots (32 per stack),
  local trusted workspace and cooperative file locking. No persistent
  candidate queue, reference handling, PNG import, GUI or runtime model
  adapter yet. Preview/reject leave the canonical state unchanged.
- Next proposed M2: separately make one original stylized bird reference,
  use a 32×32 target with a fixed 8–12 opaque colour palette plus
  transparency, compare deterministic quantization against one validated
  live-model draft and request up to two revisions only with owner
  authorization. Record native and 8× images, structural checks,
  elapsed/usage data and human quality ratings. Stop here before M2.

## Artifact handoff preference

- Owner requested ongoing GitHub publication of produced artifacts with
  milestone commits. M1 settings, valid/invalid proposals, native PNG and
  8× preview are already tracked on origin/main. Future public-safe
  milestone artifacts will accompany the code and documentation.
