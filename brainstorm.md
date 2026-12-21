# PIXERR — brainstorm and battle plan

Updated: 2026-12-21 (JST)
Status: M0–M2 and Lab L1/L2A–L2C implemented; real owner batch testing underway. L2D usability and complete review exports is next.

## 1. Why PIXERR exists

AI image generators often produce pictures resembling pixel art only at
normal viewing size. Zoom in and the apparent squares may be irregular,
softened, misaligned and interpolated. Reducing the image afterward can lose
recognizability and cannot replace an artist's decisions.

PIXERR flips the process: the original photograph or artwork is a guide;
the AI operates a true low-resolution pixel workspace. It can bend the
subject to the grid, not the grid to the subject. A human can direct,
inspect, edit, accept or reject its work. Genuine pixel integrity is enforced
by software; artistic quality is something to evaluate experimentally.

Example: a small robin sprite. The artist can enlarge a tiny eye, reposition
a beak, choose a coherent staircase for the silhouette, combine feathers
into intentional colour clusters, and omit distracting detail. It is not
required to reproduce every source feature or mechanically sample the photo.

## 2. Product modes (longer-term proposals)

- **Manual:** edit an actual grid with source/reference overlay, pan/zoom,
  pencil, eraser, fill, palette and undo.
- **Assisted:** select a region, request a local improvement, inspect candidate
  pixels, compare and accept/reject. Never silently alter protected cells.
- **Automatic:** provide a reference, dimensions, palette/colour budget and art
  direction; ask the artist to compose the sprite, inspect an enlarged preview
  and revise within bounded effort. Keep the original and every accepted
  revision. User can interrupt, reject or take over at any time.

Potential future functions: palette suggestion and editing, silhouette and
shape analysis, symmetry, spritesheets/animation, optional dithering,
selection and independent layers. Not authorized in the prototype.

## 3. Non-negotiable pixel contract

- Fixed W x H native integer grid; start 32 x 32, allow a small bounded
  16/32/64-cell preset later. A cell contains exactly one palette index.
- Palette entries are opaque 8-bit sRGB colours plus a designated
  transparent entry (index 0, fully transparent). No fractional opacity,
  on-grid gradients composed of intermediate unapproved colours, smooth
  strokes, or antialiased edges. Deliberate pixel dithering is allowed as
  coloured cells, not interpolated colour.
- Coordinate origin top-left (x right, y down), zero-based; grid rows have
  exactly W entries and there are exactly H rows. Reject floats, booleans,
  out-of-bounds indices, unknown fields/operations, malformed JSON and
  oversized input. Define duplicate-cell behavior (prefer reject within a
  patch) and no-op semantics explicitly.
- Reference, grid lines, landmarks, previews and selection indicators are
  distinct from canonical output. The source may be high resolution; the
  artwork cannot be. All native exports exactly W x H; enlarged exports
  are a whole-number nearest-neighbour expansion with uniform blocks.
- All artist changes arrive as a proposal for a known revision and optional
  selection/mask. The engine validates the entire proposal including
  allowed palette, coordinate bounds, protected cells, operation limits
  and fresh revision. Failure leaves grid and history unchanged. MVP:
  one accepted batch = one undoable edit, redo; reject/unchanged proposal
  does not create an edit. Full replacement allowed only when specifically
  authorized on the whole canvas.
- Artist may use planning, computational geometry, shape masks, scripts or
  discrete algorithms on its own candidate data; only the validator and
  renderer can produce/import the canonical artwork. Never accept an
  arbitrary high-resolution file from the model as the finished artwork.
  An engine can prevent invalid pixels, not guarantee intentional art.

## 4. Architecture, intentionally staged

```text
Reference + art direction + constraints
                 |
          artist adapter (optional)
                 | structured proposal
                 v
   deterministic indexed-grid engine
          |                 |
  native PNG / preview      revisions + review
          |                 |
          +--- feedback ----+
```

Development Codex (Tokebako) implements and tests this system. The pixel
artist is a separate, constrained inference job; it does not need a
development agent's codebase, shell privileges or conversation history.

### POC workspace: local Linux (Beechan)

Small Python prototype, standard library for grid/validation/history and
a small justified PNG dependency (e.g. Pillow if already available; do not
install system packages without approval). Suggested layout, not rigid:
`pixerr/` (engine/renderer/CLI), `tests/`, `fixtures/`, `docs/`.
A private per-run workspace contains immutable reference, palette, grid,
selection/protected cells, prompt, validated patches, native PNGs, integer
scale preview and evaluation metadata. Original fixtures never overwritten.
No GUI, server, Android toolchain dependency, database or model SDK needed
to prove the deterministic contract. CLI output is machine-readable.

### Runtime artist interfaces (later)

Three candidates, verify support from the installed toolchain:
1. `codex exec` with structured response, image attachment/inspection and
   a bounded job: easiest real experiment.
2. Official Codex SDK for programmatic sessions.
3. Codex App Server for persistent product-side conversations/events,
   cancellation and approvals plus application-owned MCP tools.
   App Server is not itself an MCP server. The artist tools would be an
   application-owned constrained API/MCP server, with a separate session.
   Inspect current official docs, installed version, authentication,
   model capabilities, plan/usage eligibility, approval and sandbox controls:
   [Codex as a platform](https://developers.openai.com/blog/codex-as-a-platform).

Proposed future tools (batch-oriented, avoid one model call per pixel):
get_reference (opt-in source), get_canvas (grid + revision + selection),
get_palette, propose_patch (batched spans/cells), render_preview,
get_validation_result. Later add trusted deterministic line/fill/shape
operations if valuable; keep preview separate from accept/undo. Expose
coordinates/grid overlay and a native-size view plus enlarged unfiltered
preview for visual self-review. The model needs to understand which cells
it sees; measure this rather than assume visual accuracy.

First POC need not use MCP: an explicit JSON input/output adapter is enough.
Do not scrape the TUI, paste into an unrelated tmux session, reuse developer
session transcripts/tokens or invent unsupported interfaces. Authenticate only
via supported mechanisms with the user's own authorized identity; no secrets
in Android or Git. Check actual limits/cost before invoking live models.
A local alternative or API model adapter may later be useful.

### Android spin-off (later, after evidence)

TRACERR v0.6.0-rc.2 (reference commit
[a6d2c3da](https://github.com/hanenashi/tracerr/commit/a6d2c3da57b20333652fd5ed014ced95f5987130))
is a native Kotlin app. Inspect local copy at a pinned revision for actual
reuse: RasterLayer and hard pixel footprint; DrawingDocument/layer model;
Viewport, FingerShortcut, TracingView's gesture arbitration and grid;
EditHistory; bucket region calculation; ColourPanel/RecentColours and
EyedropperLoupe; project I/O. Its current photo-first layer defaults and
activity are not a clean generic engine. PIXERR needs a blank indexed
document factory, enforced palette, immutable reference role, AI patch
transaction, candidate review and a distinct project format/package/icon.
Do not blindly fork MainActivity, carry all tracing UI or assume Android
Bitmap can enforce palette safety by itself. Verify license/provenance
before sharing reused code or artwork; don't alter TRACERR. Prefer extracting
shared code only once real duplicated needs justify it.

Likely future personal workflow: Android editor stays fully usable offline;
optional authenticated gateway on the existing private network hands
selected art jobs to Linux, with per-project sessions, streaming statuses,
cancellation and candidate patches. Do not expose app-server or an arbitrary
shell publicly. Bind local services narrowly, enforce access control and
job isolation. The remote model still processes inputs over internet; make
source upload consent explicit. Keep private references and model runs
local, never make cloud sharing automatic. ChatGPT can review authorized
previews and develop plans through shared docs; it does not currently have
automatic live access to private local services. Do not promise otherwise.

## 5. Battle plan and milestone gates

### M0 — Preflight and Tokebako (first task)

1. Confirm Git state, branch/trust of exact worktree; preserve edits.
2. Read project docs, Tokebako and TRACERR's implementation/validation notes.
   Check actual Python/PNG tooling, Codex version, catalog and supported
   CLI/app-server interfaces using local help/official docs where needed.
3. Validate .codex config and named agents using Tokebako disposable
   no-credentials mock procedure; record role discovery, actual model/effort,
   V1/depth/thread cap, solo override and limitations. If unavailable,
   use a solo development workflow; do not silently widen caps.
4. Find appropriate clean POC environment, document dependency/artifact
   policy, authentication state (redacted), and TRACERR reuse/provenance
   observations. No real inference or service deployment in M0.

### M1 — Deterministic minimal artist workspace (first build)

- Implement grid, explicit palette, canonical JSON, validation, atomic
  revisioned patch proposals and accepted-edit history; minimal inspect,
  apply/reject, undo/redo and PNG/native/integer-preview CLI. Use only test
  fixtures created by this project or approved by owner.
- Propose a compact versioned interchange, e.g. an object with
  `base_revision`, and `cells` such as [[12,8,3],[13,8,3]].
  Palette entries and canvas dimensions are declared in the workspace,
  not controlled by untrusted patches. Keep schema minimal and stable.
- Implement a synthetic/mock artist that submits valid and deliberately
  invalid patches. Demonstrate preview, review/accept/reject, stale
  proposal after a manual edit and recovery. No model dependency for tests.
- Native art transparency/colour and preview tests must validate decoded
  pixel values, dimensions, uniform expansion, and exact round trips.
- Test malformed/oversized requests, unknown colours, out-of-bounds,
  non-integer types (including booleans), duplicate cells, locked cells,
  selected-region boundary, stale revision, no-op, atomic invalid mixed
  batch, cancel and undo/redo. Use synthetic fixtures.
- Provide reproducible commands and one small synthetic candidate sprite,
  native PNG and 8x preview. Keep private artifacts untracked. Record
  tests and remaining tradeoffs in development.md.

### M2 — Can the AI actually make art? (after M1; bounded experiment)

First choose a simple original reference (e.g. synthetic coloured stylized
bird), a 32 x 32 target and a fixed 8–12 opaque colour palette plus
transparency. Test at least one source created independently of the target
grid; do not evaluate only by reconstructing a hidden known sprite.

- Baseline A: deterministic downsample/quantization into the same palette.
  Save it separately; it is not our artist.
- Candidate B: ask an available vision-capable model in a bounded Codex
  job to make an intended full composition using only validated grid
  data or cell/span patches. Human selects/accepts the first candidate.
- Candidate C (if authorized): show B's native/enlarged grid preview and
  reference, identify concrete aesthetic changes, request one or two
  bounded revisions reusing existing palette and respecting selections.
  Allow silhouette/exaggeration changes, not only recolouring.
- Start with one live draft and at most two additional requested revisions
  on one fixture, stop after each if the owner wants to inspect. Record
  elapsed time, model and effort, number of calls/patches, actual usage
  if provided, errors, human feedback and privacy/cost limits. No hidden
  retries, indefinite loops, autonomous subagents or arbitrary model
  code execution. If authentication/availability or safe containment is
  unverified, ask rather than weakening the sandbox. Use supported image
  input and approved references only.
- Compare the same source, same dimensions, same palette: native-sized
  results and equal integer-scale previews side-by-side. Structural hard
  gate: 100% grid validity and no unauthorized colours/alpha/edits.
  Human judges recognizability, silhouette readability, deliberate
  exaggeration, colour clusters, noise/stray pixels, staircase quality
  and appeal; record 1–5 per criterion with short comments. Pixel similarity
  is at most diagnostic, not a target. A visually poor but technically
  valid image is not a success.
- Decision: if structured pixel drawing cannot outperform simple sampling
  in artistic usefulness, investigate better representations (row runs,
  masks, polygons rasterized to a binary grid, semantic landmarks,
  multiple candidates) before Android UI. If useful, test more references
  and 16/64 targets under a separately approved budget.

### M2.5 — PIXERR Lab (implemented, owner testing pending)

See [PIXERR Lab brief](docs/pixerr-lab.md). M2 demonstrated genuine
AI-composed grid artwork. Instead of preparing each subsequent experiment
by hand, build a small reusable local browser application over the existing
laboratory and bounded one-shot artist adapter. The Lab is a research
instrument, not the final Android app or a persistent Codex runtime.

Start with reference import, a 16/32/64 target, palette, framing,
art direction, supported model/effort, comparison, reviewed
revision and local experiment history. Provide manual explicit live-job
authorization, a mock path, cancellation, immutable preview-bound approval,
and a reproducible public-safe artifact export. Include a simple selected-region
refinement workflow after the core is stable. Default to loopback and use
the existing authorized private access/tunnel workflow; do not create a
public listener. No automatic live calls, background model loops,
unrestricted tools, APK, or M3 work.

Record exact framing alongside quality comparisons; M2's AI sprites used
more canvas area than its baseline. Treat artistic freedom and comparable
framing as separately selectable experimental conditions rather than
silently advantaging one method.

### M2.6 — PIXERR Lab L2, palette and seeded artist (implemented)

See [Lab improvement roadmap](docs/lab-roadmap.md). Real owner testing
showed that the existing source-independent palette can impair arbitrary
portraits and the blank-canvas artist may reimagine rather than retain
features. L2A: automatically derive an editable live reference palette
with locks, sampling and offline setup preview. L2B: expose Freehand,
Guided and Hybrid draft modes with the baseline as an optional immutable
seed, without automatically accepting it or changing revision semantics.
Preserve shared framing, palette integrity, per-job consent and exact
approval. Test the new controls with mock/synthetic inputs before
owner-authorized live jobs.

### M2.7 — PIXERR Lab L2C, bounded batch experimentation (implemented)

See [L2C roadmap and current handoff](docs/lab-roadmap.md#4-l2c--batch-lab-repeatable-experiments-and-comparison-implemented).
The owner wants to keep the manual playground and add explicit approval
of larger unattended comparisons. Freeze a matrix of strategies, palettes,
targets, model/effort pairs, prompts and independent repeats; preview the
exact count and time bounds. A starter plan has 24 independent jobs
(3 strategies × 2 palettes × 4 repeats, 32×32 and the same model/prompt).
One digest-bound approval covers that finite plan only. Run sequentially,
persist progress and failures, allow cancellation, enforce the attempt
cap, no hidden retries, automatic resume or acceptance. Provide an
equal-scale results gallery, blind human ratings, filtering/grouped
statistics, private exports and explicit candidate forks for individually
authorized refinement. Keep the existing manual route, strict pixel
contract and private data protection. Develop with mock tests only; the
owner approves each actual live batch from the finished UI.

### M2.8 — PIXERR Lab L2D, usability and complete review exports (next)

See [L2D roadmap](docs/lab-roadmap.md#5-l2d--usability-first-lab-and-complete-review-exports-next).
Owner will keep gathering real batches before deciding on new artist
strategies. Present existing capabilities through simple Create, Refine
and Lab paths, versioned editable artwork profiles, question-driven batch
presets, advanced settings, honest resolved inputs and compact native-size
gallery with tap-to-inspect. Retain all controls, strict consent, existing
history and complete statistical/visual evidence. Make a single full
review ZIP easy for the owner to share manually with ChatGPT: compact
grouped PNG contact sheets, stable candidate numbers, summary, complete
manifest, unique CSV column names, exact native/preview/seed/palette/
prompt/usage/ratings and failure evidence; framed reference remains an
explicit opt-in. No direct upload or artist algorithm changes. Develop
with mocks only and keep private data local.

Later L2E (proposal) adds rectangular canvases and source framing.
L3 compares smarter deterministic starting grids or different artist
strategies after more controlled real comparisons. Larger tiled artwork,
reference overlay and manual pixel editing are discussion items only.
Do not begin those while implementing L2D.

### M3 — Controlled persistent session (proposal, not yet approved)

Validate SDK/app-server options and a narrow artist tool interface with
mock tool calls first. Expose only this workspace, not general shell or
filesystem. Use dedicated local service identity and scratch scope,
explicit auth, user-approved source inputs, revisioned candidate writes,
interrupt/timeout and audit. Prototype using a local test client first,
then private remote client. Verify stale/concurrent edit cases, lost
connection, restart/resume and cancellation. No open ports or broad tokens.

### M4 — Android MVP (proposal)

Reassess reuse from pinned TRACERR, architecture, format and package ID.
Blank/manual document, reference overlay, grid and palette, select region,
preview/accept/reject AI edit and native PNG export. Start with no AI
gateway required for manual mode. Prove parity of shared grid rules with
cross-language fixtures before automatic synchronization. Real-device
testing required. Decide on local vs shared engine only after M1–M3.

### M5 — Further art tools (ideas only)

Better palette planning, sprite assets, animation frames, symmetry,
region masks, image-to-pixel guided composition and reusable constraints.
Do not dilute the initial discovery question with feature checklists.

## 6. Current stopping point

M0–M2 are implemented; one reference demonstrates technical feasibility,
not generalized quality or artistic superiority. M2.5 (PIXERR Lab) now provides the mock/fixture workflow, explicit per-run
inference consent and reviewed acceptance. See [Lab usage](docs/lab-usage.md).
L2A–L2C are implemented and actual owner testing is underway. L2D is
next; L2E and L3 remain proposals.
M3, Android development and autonomous iterations are still separate.

Development and runtime artist budgets are distinct. Use Tokebako for
implementation; choose an artist model only after checking what is
available and comparing actual quality. Do not assume more agents,
higher reasoning or more calls automatically improve pixel art.
