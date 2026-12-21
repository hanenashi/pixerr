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

## 2026-12-21 — Tokebako orchestration revalidation

The owner authorized exact-worktree trust and controlled orchestration tests.
Added the explicit PIXERR trust entry in Beechan's user-level Codex config.
The real checkout's `codex app-server --strict-config --stdio` config/read
now confirms the project layer loaded, Luna/low, agents enabled, two open
threads maximum, depth 1, default Luna/low and multi_agent_v2=false.
No other user-level configuration was changed.

The cause of the M0 finding was the wire representation. On CLI 0.174.0,
`codex debug models` reports Luna as V1 and Astra as V2, both with
`tool_mode=code_mode_only`. The initial mock inspected the top-level
Responses `tools` array, which is empty. Tool declarations instead appear
in an input item of type `additional_tools`; the `functions.exec` custom
tool exposes nested tools through `ALL_TOOLS`. A scripted exec discovery
call found the V1 spawn tool and all three PIXERR roles with the expected
model/effort. This supersedes the provisional M0 solo-only finding.

Reused the TRACERR/Kiwoun disposable trusted Codex home and scripted
loopback Responses methodology, adapted to code mode. The reproducible
harness is `python3 scripts/validate_orchestration.py`. It uses
`codex exec --strict-config --ephemeral --json --sandbox read-only` with
a minimal credential-free environment and checks actual request routing
and tool results. It emits only summarized pass/fail evidence.

| Check | Actual result |
| --- | --- |
| Role discovery | PIXERR explorer, worker and reviewer selectable |
| Effective routing | Primary and all three roles sent gpt-5.6-luna/low requests |
| Orchestration | V1 spawn, wait and close tools invoked successfully |
| Two open threads | Both explorer and worker completed |
| Third open thread | Rejected with agent thread limit reached |
| Close and reuse | Closed completed explorer, successfully spawned and completed reviewer |
| Depth 1 | Explorer attempted spawn with free slot, tool unavailable; no grandchild request |
| Solo override | Astra/high, agents disabled, spawn unavailable; only primary requests |

All three scripted scenarios passed on the final harness. A first harness
revision mishandled string-form tool outputs; corrected parsing for both
string and structured outputs and reran all scenarios successfully.
The nine existing laboratory tests also passed. No paid inference,
artist evaluation or application changes were required. The original
project preset is verified on this installed CLI/catalog and remains
the default for fresh PIXERR Codex CLI sessions. Use up to two narrowly
scoped subagents when justified, close completed threads and do not nest.
Revalidate after changes to CLI/catalog/config. Live model availability
and behavior in other client runtimes remain outside this mock evidence.
M2 remains pending separate authorization.

## 2026-12-21 — M2 bounded artistic comparison

- Owner authorized one original bird reference, a 32×32 target, fixed
  8–12 opaque colours, one draft and at most two additional requested
  passes. Revalidated Tokebako on the target using
  `python3 ../tokebako/scripts/validate_orchestration.py .`; cap, depth,
  role routing, slot reuse and solo override all passed. Development
  work stayed direct and artist inference used a separate solo session.
- Created original 512×512 SVG/PNG river bird with smooth curves, shaded
  teal plumage, orange breast, cream cheek, eye, tail and feet. No
  target pixel grid was used to construct the reference. Fixed 12 opaque
  sRGB colours plus transparent black before running A, B or C.
  FFmpeg 7.1.5 with librsvg rendered the reference and comparison. No
  package installation or privileged operations were needed.
- CLI 0.174.0 login status confirmed existing ChatGPT authentication.
  The local catalog lists gpt-6.1-terra with text/image input and visual
  understanding. Chose Terra/medium for the artist. Ran each explicit
  job via `scripts/m2_artist.py`, a new temporary non-project directory
  with attached images and a structured output schema. Used
  `codex exec --strict-config --ephemeral --ignore-user-config
  --ignore-rules --skip-git-repo-check --sandbox read-only`, disabled
  agents, code_mode_host, shell_tool, view_image, image_generation,
  hooks, plugins, skill_search, skill_mcp_dependency_install, web search,
  and approval requests. Actual credentials remained in the existing
  CLI auth mechanism. The job had a 180-second timeout and per-job logs
  remained in ignored storage.
- Before inference, a credential-free loopback mock tested the artist
  restrictions and confirmed a scripted nested `functions.exec` call
  returned `code-mode host is disabled`. All three actual live sessions
  emitted the expected fail-closed code-mode diagnostic and completed
  with an agent message and usage event. No tool-execution events were
  observed. This restricted artist path deliberately differs from the
  verified development orchestration preset. No sudo/package installation
  was used. No live provider prices or monetary quota figures were
  available, so report only measured runtime and CLI usage.
- A: area-average 16×16 source blocks in premultiplied sRGB, alpha
  threshold 128, nearest opaque palette entry by squared RGB distance.
  Accepted 308 changed cells; 308 opaque cells, 11 opaque colours used.
- B: initial structured response had 32 rows but row 25 contained 31
  symbols. It was rejected before mutation. Retained the original
  rejected response in the artifact set and counted a correction call
  against the authorized additional-pass budget. Strengthened the
  schema to require exactly 32 rows and a 32-symbol pattern. The second
  call produced a valid composition against blank revision 0 with
  439 changed/opaque cells, using 10 opaque colours.
- C: sent the original and B's exact enlarged 8× preview with B's grid
  for coordinates and requested artistic refinement. The coordinator
  noted the tight right margin, narrow breast and tiny feet. The model
  widened the breast, repositioned the beak and separated toes. The
  candidate changed 44 cells from B, with 447 opaque cells and 10 opaque
  colours. B reached x=31; C ends at x=30. Both have a y=30 lower bound
  and x=1 left bound. One repair and one visual pass consumed the two
  authorized additional calls; no further inference.
- Each candidate was converted to a changed-cell proposal and validated
  by the existing engine. A and B started from separate empty workspaces.
  C applied against B's accepted revision 1, resulting in revision 2.
  All three previews were visually inspected by the development
  coordinator before explicitly passing the corresponding SHA-256
  review digest to `scripts/m2_lab.py approve`. Review records bind the
  canonical workspace, proposal, scale and exact preview bytes; approval
  recomputes all values under the existing workspace lock and rejects
  a changed proposal, state, preview or digest. Acceptance is experimental
  coordinator review; the owner's artistic approval is pending joint
  visual evaluation.

### Live inference evidence

All calls used **gpt-6.1-terra / medium**, exited 0 and completed.
The first output was structurally invalid and was never accepted.

| Job | Elapsed seconds | Input tokens | Cached input | Output tokens | Reasoning output | Result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| B initial draft | 13.22 | 9,609 | 0 | 514 | 57 | Rejected row length |
| B correction | 11.91 | 10,044 | 0 | 453 | 0 | Accepted B |
| C visual refinement | 15.68 | 10,214 | 7,296 | 549 | 96 | Accepted C |
| Total (3 jobs) | 40.81 | 29,867 | 7,296 | 1,516 | 153 | Two accepted live patches |

Cache-write input tokens were zero for every call. Token columns are
as reported by the CLI, with cached input and reasoning output reported
as subsets rather than added to totals.

### Verification and visual findings

- `python3 -m unittest discover -s tests -v`: all 12 tests passed.
  New tests cover malformed row rejection and digest-bound approval
  rejecting changed proposals, changed preview bytes, wrong digest,
  and stale state. `python3 -m compileall -q pixerr scripts tests` passed.
- `python3 scripts/m2_verify.py`: reproduced A, replayed all three
  proposals using the engine, checked B/C response grids and acceptance
  digests, independently decoded six PNGs with FFmpeg and checked every
  RGBA pixel against the expected palette, including transparency and
  exact 8× block uniformity. Source SVG/PNG, palette, accepted proposals,
  previews, native PNGs, comparison, structured responses and usage
  summaries are published under `experiments/m2/`.
- Coordinator visual observation: A does capture the original pose and
  feather shading but its eye is a muddy small cluster. B deliberately
  creates a larger bright eye, graphic contour, cream cheek and simpler
  wing clusters. It reaches the right boundary and the feet are small.
  C makes a restrained improvement in beak margin and foot definition
  and plumps the amber breast. It is visibly close to B, with only 44
  changed cells; it does not establish that repeated feedback would
  consistently improve artistic quality.
- Human 1–5 ratings remain open in the [M2 evaluation sheet](experiments/m2/README.md).
  A single original illustration and one valid refinement demonstrate
  feasibility and structural correctness, not broader model superiority.
  Stop after M2 for joint visual evaluation. No Android, persistent
  inference service, or M3 implementation.

## 2026-12-21 — M2.5 planning: reusable PIXERR Lab

- Owner and ChatGPT agreed that the next step is a small reusable
  browser-based experimental app, before Android or persistent-session
  integration. M2's live grid artist was feasible but the original
  32×32 comparison used only one synthetic reference.
- Added docs/pixerr-lab.md and updated the roadmap. Generalize the existing
  bounded artist and deterministic validators, preserve M2 reproducibility,
  make reference/target/palette/framing/model/instructions configurable,
  compare and review candidates, and retain local experiment evidence.
- Build the local mock/fixture workflow first. Live jobs only on explicit
  owner action; do not automatically run inference or publish user art.
  Default local access and keep M3, public services and Android deferred.
- Planning only; no new application code, live inference, network listener
  or testing performed in this update.

## 2026-12-21 — M2.5 PIXERR Lab L1 implementation

- Fast-forwarded to the owner's approved Lab brief at c7bdde5. Read the
  workflow and existing M2 implementation and verified Tokebako with
  `python3 ../tokebako/scripts/validate_orchestration.py .`: role
  discovery, V1 two-open-thread cap, slot reuse, depth and solo override
  all passed. Development work stayed direct. No live artist inference
  or new model allowance was used for implementation or QA.
- Generalized the shared M2 area averaging, row parser, symbol alphabet,
  cell patch conversion and SHA-256 approval receipt in
  `pixerr/lab_core.py`. The M2 scripts call these shared pieces and
  the restricted command builder in `pixerr/lab_artist.py`. M2
  experiment assets are unchanged, and the existing verifier still
  reproduces A and checks B/C, receipts and all six PNGs exactly.
- Lab uses stdlib Python HTTP, plain HTML/CSS/JS, and the installed
  GdkPixbuf Python GI bindings for bounded raster decode, EXIF orientation,
  fit-to-square with transparent padding and new metadata-stripped
  512×512 source. FFmpeg area averaging uses the same framed input
  and existing renderer/validator for 16/32/64. Twelve-colour M2 preset
  and configurable 4–16 opaque colours. Source dimensions, fit,
  opaque extents and output bounds are recorded. Crop controls and
  palette suggestions are optional follow-ups.
- Implemented private named experiment storage with atomic state,
  a storage instance lock, one active job, queued/running/completed/
  failed/cancelled statuses, explicit one-shot consent, duplicate ID
  handling, cancellation/timeout, interrupted-status recovery, mock
  simulation and supported live adapter. Live mode is opt-in at startup
  and per job. Default UI remains mock. Each job records input instruction,
  settings, model/effort, request and result, runtime/usage if available.
  No automatic repair. A malformed response fails before acceptance.
- Candidate approval binds workspace revision, job-scoped rectangular
  selection/locks, canonical patch and exact preview digest; approval
  verifies both rendered PNGs and advances the existing engine history
  only on explicit Accept. Reject/cancel leave it unchanged. Current
  accepted version can be refined, prior versions are preserved for
  comparison/export. Tests prove outside-region changes fail closed.
  Rating/comments and export are local. Source is opt-in in export.
- Auth: loopback 127.0.0.1 only, generated local mode-0600 access token,
  HttpOnly SameSite=Strict session cookie, strict Host and same-origin
  custom-header mutation check, no CORS or external URL import. Original
  upload and normalized source remain in ignored private storage; bounded
  raster signatures, 8 MiB upload, 4096 px/side and decode deadline.
  Internal generated IDs, no arbitrary paths. No package installation,
  trust expansion, firewall/service changes, or public listener.
- `python3 -m pixerr.lab_preflight` exercised the actual restricted
  CLI command in disposable credential-free loopback jobs for Terra
  low/medium and Sol low/medium, with both reference and prior preview
  image attachments and dynamic row schema including a 64×64/17-entry
  palette case. Each scripted nested tool attempt returned the disabled
  code-mode host diagnostic and the structured result completed with
  no tool-execution events. Live choices are filtered by local catalog,
  supported image input, effort and mock verification; Terra/medium
  is the default if available. Mock preflight status is not a live
  provider/plan guarantee. App launches one bounded invocation per
  authorized job and never launches a follow-up automatically.
- `python3 -m unittest discover -s tests -v`: 19 passed. Workbench
  regression tests independently decode native and 8× PNGs at all three
  sizes, verify fit/framing, JPEG EXIF rotation and WebP import, rejected
  uploads/palette/rows, digest tampering, stale candidate, locked/selected
  cells through existing validator, cancellation and timeout process
  termination, duplicate and overlapping job protection, mocked live
  consent, restart recovery, settings immutability, export defaults,
  auth/Host/Origin. `python3 -m compileall -q pixerr scripts tests` and
  `python3 scripts/m2_verify.py` passed.
- Browser plugin unavailable; reused installed Playwright Chromium via
  an existing local dependency (no install). Verified desktop 1440×1000
  and portrait 390×844: unlock, bird setup, mock generation, reviewed
  Accept, reload/reopen, rectangle refinement, second acceptance,
  candidate rating/comments and ZIP export. Browser title and meaningful
  content verified, no relevant console/page errors, mobile document
  width equals viewport. Compared the rendered screenshots with the
  design concept and corrected frame scale and mobile fit. Public-safe
  desktop/mobile screenshots and an explicit source-inclusive mock
  bundle are in `experiments/lab-demo/`.
- Teneichan's existing `beechan` SSH alias was verified. Actual
  temporary Termux SSH loopback forward to the Lab QA server on port
  8797 returned HTTP 200. See `docs/lab-usage.md` for start/stop and
  port 8796 tunnel/token instructions. Physical Android browser
  interaction is reserved for owner testing. M2.5 stops here, with
  Android, M3 persistent integration and real artistic jobs awaiting
  the owner's own testing and individual consent.

- Handoff instance: started the Lab manually in tmux session
  `pixerr-lab` with `--enable-live` after all four credential-free
  adapter checks. It is listening on 127.0.0.1:8796 only, with the UI
  defaulting to mock. Verified local HTTP 200 and actual Teneichan
  SSH-forwarded HTTP 200 on the handoff port. Stopped the disposable
  QA server. No real artist call was made; the owner can individually
  authorize a job once ready.

## 2026-12-21 — Lab L2 planning after initial owner testing

- Owner reported successful first real portrait draft via the running
  Lab. Screenshot shows Sol/medium, 64×64, approximately 41.87 s and
  intentionally cartoonish instructions. The portrait is private; this
  is a qualitative owner-provided observation, not a public artifact
  or independently reproduced run.
- Existing Lab code uses M2 bird palette by default; owner wants live
  reference-derived palette. Existing fresh draft attaches the source
  but no baseline seed, whereas refinement uses accepted art. Plan L2A
  source palette/locks/eyedropper/live deterministic preview and L2B
  Freehand/Guided/Hybrid baseline-seeded draft modes in docs/lab-roadmap.md.
- Preserve old experiment settings, art, exact approval receipts and
  data privacy; do not auto-accept the baseline. Proposed L3 smarter
  preprocessing/starting-grid work is separate from the authorized L2.
- Planning only; no implementation, live inference, new tests, server
  changes or copying of the owner's reference performed.

## 2026-12-21 — Lab L2A source palettes and live setup preview

- Read the L2 roadmap and advanced from a2bab73. Revalidated Tokebako
  through the credential-free harness; Luna/low V1 roles, cap, depth,
  slot reuse and solo override passed. Read TRACERR's pinned
  `PhotoPalette.kt` at a6d2c3da (bounded RGB buckets, alpha weighting,
  representative colours and diversity scoring). Implemented an
  independent Python palette algorithm; no TRACERR code or assets copied.
- Automatic suggestions use all nonzero-alpha pixels in the exact
  normalized 512×512 frame. A source with up to 4096 exact RGB colours
  keeps its exact weighted histogram; larger sources use actual sampled
  representatives nearest the weighted mean of 4-bit RGB buckets.
  Selection balances OKLab distance and fourth-root frequency weight,
  with deterministic tie breaks and a lightness-ordered unlocked strip.
  Locked/manual colours survive regeneration; no invented padding
  colours when the source has too few distinct samples.
- A private temporary cache holds at most four normalized draft sources
  per Lab instance, their histogram and per-target premultiplied area
  samples. Setup generation, palette suggestions, source-coordinate
  eyedropper and live quantized preview use this cache without creating
  an experiment or invoking a model. Source uploads and previews are
  behind the existing authenticated same-origin HTTP routes. Final
  creation copies the same frame and uses the same cached baseline;
  saved palette locks and setup duplication are explicit. Old
  experiments and M2 artefacts were left untouched.
- Browser setup defaults to 12 or remembered opaque colours, provides
  4–16 count, source regeneration, explicit M2 preset, unique exact
  colour editing, manual and source-picked locked colours, unlock,
  transparent index zero and a separate normalized reference for
  sampling. Mobile mini-preview and full comparison use integer pixel
  display sizes. Debounced coalesced preview requests and versioned
  source/palette results discard stale responses. A source replacement
  with locked swatches requests explicit confirmation.
- Added original synthetic portrait SVG/PNG with gradients, skin-like
  tones, dark details, transparent margins and a rare red accent;
  no private owner reference used. Six L2A tests cover sparse/empty
  sources, alpha weighting, deterministic distinct representative
  colours, rare accents, locked colours, source sampling and
  16/32/64 preview-to-saved-byte equality, duplicate settings and
  temporary cache isolation. Existing 19 tests continued to pass and
  the M2 verifier reproduced all six images.
- Playwright desktop and 390px portrait mock setup exercised automatic
  12-colour generation, rapidly changing requests with delayed stale
  responses, locks, exact normalized eyedropper samples, live target
  changes, saved baseline equality and duplicate settings. No browser
  errors or horizontal overflow. Used a disposable separate QA root
  and port; no live artist inference. Palette quality remains for
  visual evaluation, especially when dominant background colours
  compete with subtle features. Proceed to L2B before handoff.

## 2026-12-21 — Lab L2B Freehand, Guided and Hybrid

- Freehand receives the framed source and fixed palette, and composes
  independently of the baseline. Guided receives the same source plus
  the exact indexed baseline row symbols and 8× baseline PNG, with
  direction to preserve recognizable position, pose, proportions and
  expression while cleaning contours and colour clusters. Hybrid
  uses that same immutable seed as an underdrawing, with permission
  to reshape or reposition. Accepted-version refinement remains
  separate, taking the exact current accepted grid and preview and
  optional immutable selected region.
- A seeded draft is still diffed against the canonical current
  workspace and its expected revision, including when another
  applicant has already been accepted. Baseline never enters accepted
  history automatically. Job records/export carry explicit strategy,
  reference SHA-256, image attachment roles, plaintext grid role,
  seed kind/grid SHA-256/preview SHA-256, accepted revision where
  relevant and the exact constructed prompt. Legacy jobs retain their
  original metadata and display the existing draft/refinement
  behavior. Existing approval receipt, grid validation, selection,
  palette, cancellation, duplicate and stale guards remain intact.
- The mock Freehand generates an independent geometric shape, Guided
  changes the baseline colour indices and Hybrid simulates a one-cell
  reshape plus colour changes. These are test simulations only. The
  browser shows strategy and seed source, explains the sent inputs,
  and separates one-draft vs accepted-refinement consent. Changing
  strategy, model/effort, art direction or relevant selected inputs
  clears consent. No model work happens until the separate explicit
  job action.
- Expanded the credential-free CLI preflight to 16 scripted jobs
  (Terra low/medium and Sol low/medium against all four strategies),
  spanning 16/32/64 and the 17-entry palette. Verified the actual
  Responses request plaintext prompt and exact image bytes by SHA-256:
  Freehand one image, Guided/Hybrid two with baseline as the second,
  refinement two with accepted preview as the second. Canonical
  revision 3 and distinct seed, selected constraints, structured
  output and fail-closed tool host all passed. No live model allowance
  spent in development. Startup with --enable-live reruns this mock
  verification and the default UI still begins in mock mode.
- `python3 -m unittest discover -s tests -v`: all 28 tests passed.
  The three new strategy tests exercise all draft modes over
  16/32/64, unchanged canonical state before acceptance, exact
  seed digests and mock adapter arguments, stale proposal rejection,
  a seeded draft against an already accepted revision, selected
  accepted refinement, export replay evidence and mismatched preview
  rejection before invocation. Added setup auth/Origin and private
  source-route checks to the existing HTTP regression test.
  `python3 scripts/m2_verify.py`, `python3 -m compileall -q pixerr scripts tests`
  and `node --check pixerr/lab_web/app.js` passed. M2 assets byte-identical.
- Browser plugin unavailable; reused installed Playwright Chromium in
  an isolated QA instance at port 8797. Verified desktop 1440×1000
  and portrait 390×844, no horizontal overflow or relevant browser
  errors. Delayed an older source upload and palette response and
  changed target during a delayed preview, observed latest inputs
  win. Sampled actual normalized frame pixels at desktop fit and
  mobile 512px zoom/pan and checked exact displayed RGB against
  decoded frame, regenerated 12 colours preserving locked swatches,
  verified saved preview byte equality and duplicate settings. Ran
  mock Freehand, Guided and Hybrid on that same experiment at revision
  zero, tested live consent controls without submitting live jobs,
  selected and accepted Guided's reviewed digest, rejected stale
  Hybrid, region-refined the accepted version, exported and reloaded
  revision two. The source-inclusive export is explicitly public-safe
  synthetic art. All four job records have matching source/seed
  provenance. Screenshots and comparable mock previews in
  `experiments/lab-l2/`.
- Normal owner handoff: confirmed zero active artist jobs using status
  counts only. Gracefully stopped and restarted the existing
  `pixerr-lab` tmux session after successful QA. All five existing
  saved experiment state records were byte-identical across restart;
  no private references or screenshots were examined or copied. Lab
  is listening on 127.0.0.1:8796 only, HTTP 200, live preflight passed,
  and the Teneichan Termux helper verified the private tunnel ready.
  Stopped the disposable QA instance. Restart invalidates the previous
  browser session; the existing access token can be copied from
  Beechan App. No new service, listener, inference, Android work
  or L3 preprocessing. Stop for owner testing and visual comparisons.

## 2026-12-21 — Lab L2C planning after owner comparison

- Owner's live 32×32 comparisons exercised Freehand, Guided, Hybrid and
  accepted-version refinements with source-derived colours. Two small
  refinement proposals reported 23 and 20 changed cells. These are private,
  qualitative observations from the owner, not controlled public tests;
  accepted revisions changed between some drafts.
- Owner requested an optional larger bounded automated batch workflow
  alongside continued manual testing, and approved adding L2C ahead of
  L3. Updated docs/lab-roadmap.md and brainstorm.md with an exact-plan
  one-time approval, sequential durable worker with finite attempt/time
  limits, independent repeats, cancellation/restart semantics, comparison
  gallery, blind ratings, private reports and explicit candidate forks.
  Suggested initial comparison: 24 independent jobs, three strategies,
  two palette variants and four repeats, holding target/model/prompt fixed.
- Planning only. No live batch authorized or launched here; no private
  source, screenshots, code, tests or deployment changed. Next: implement
  L2C1/L2C2 with mock/synthetic QA, then let the owner approve a specific
  live plan in the Lab. L3/M3/Android remain deferred.

## 2026-12-21 — L2C1 bounded Batch Lab

- Updated main to the owner-approved roadmap at b5d8456. Read the
  project instructions and validated the actual local orchestration
  configuration using `python3 ../tokebako/scripts/validate_orchestration.py .`
  (Codex CLI 0.174.0). Disposable Tokebako checks passed role discovery,
  V1 selection, the two-thread ceiling, nesting restriction and solo
  mode. Primary worked directly on integration without subagents.
- The batch planner freezes one explicitly selected saved reference,
  its normalized frame and framing, explicit named palettes and locks,
  size, strategy, model/effort, directions, repeats, condition-specific
  deterministic baseline grids and previews, exact input prompts and
  independent run IDs. A deterministic shuffle interleaves conditions.
  The 24-job starter uses three strategies, two 12-opaque-colour
  palettes, four repeats, 32×32 and Sol/medium. The single-palette
  variant has 12 jobs; editable axes allow smaller targeted plans.
- The immutable plan digest and expiring nonce are bound to the current
  authenticated Lab session and consumed durably before launch. Live
  requires explicit consent to the frozen mode/count/time limits. The
  default safety ceiling is 64 attempts (`--batch-cap`), 180 seconds
  maximum per invocation, plus an overall selected deadline. A shared
  sequential slot owns both manual and batch jobs. Each dispatch is
  persisted before calling the existing restricted artist adapter.
  Every dispatched attempt counts, including invalid, cancelled, failed
  and uncertain outcomes. No replay, automatic repair, model escalation
  or follow-up invocation. Provider/auth/quota/safety failures halt;
  ordinary validation failures and timeouts can continue within budget.
  The deadline is conservative to whole seconds, and termination can
  include the existing process cleanup grace period.
- Private frozen plans and attempts are atomically stored in `.batches/`
  under the existing private Lab root. Restart marks in-flight and
  queued jobs interrupted. An explicit remaining plan selects only
  never-dispatched jobs, preserves conditions and relative order, and
  needs fresh approval. Simultaneous or repeated resume requests
  return the same child plan. Existing private manual experiments
  remain separate and their canonical artwork cannot be modified by
  batch execution. First implementation commit a9e3c19.

## 2026-12-21 — L2C2 results laboratory and mock acceptance

- The mobile-friendly Batch Lab view sits beside the existing manual
  workbench. Review every attempt including failed/no-result states,
  filter the gallery across the frozen axes, pin a candidate to compare
  with another at one integer zoom, view the source and each applicable
  baseline, and toggle grid overlays. Blind rating uses a stored shuffled
  order with condition labels and plan details hidden until reveal.
  This is an interface aid; recognizable palettes and authenticated
  access to the underlying plan remain. Four independently editable
  1–5 ratings (or unrated), comments and favourites are separate from
  acceptance. Group statistics include sample, success, invalid/failure
  counts, median/min/max duration, reported usage and unrated counts.
  Unknown usage is preserved; elapsed wall time is recorded per dispatch.
- Explicit digest-bound candidate forks revalidate the proposal and
  exact native/8× preview bytes before applying into an isolated new
  workspace at revision one, with source, baseline, palette, prompt,
  reviewed grid and parent provenance. A repeated fork request ID
  returns the same workspace; a new explicit fork can branch again.
  Manual refinement still uses the chosen accepted revision and
  separately consented one-shot adapter. Batch success and ratings
  never cause automatic acceptance.
- Private ZIP exports include the manifest, CSV report, grouped JSON
  statistics, candidate grids, exact PNGs, condition baselines and
  labeled common-4× SVG contact sheet. The export omits approval/session
  data and original binary uploads. Framed reference inclusion is
  explicit opt-in. Public-safe synthetic screenshots and a verified
  ZIP are available in `experiments/lab-l2c/`; the source is the existing
  original L2 synthetic portrait.
- `python3 -m unittest discover -s tests`: all 34 tests passed. Six batch
  tests cover a full 24-attempt mock run with exact native and enlarged
  PNG comparisons, independent blank revision-zero starts, frozen
  baseline seed identity, source state byte equality and no automatic
  acceptance. Injected invalid output, timeout, provider failure and
  cancellation; duplicate launch, concurrent manual start, tampered
  baseline, altered/stale approval, expired session refresh, cap and
  deadline, interrupted persisted dispatch, repeated resume and no
  implicit retry. Verified ratings, unknown usage, digest-bound fork,
  idempotent request/rebranch, and both source inclusion choices in ZIP.
  `python3 scripts/m2_verify.py`, `python3 -m compileall -q pixerr scripts tests`,
  and `node --check` for both browser scripts passed. M2 assets unchanged.
- Credential-free startup preflight ran via the actual CLI, including
  16 loopback mock jobs across the existing four model/effort pairs
  and four strategies. Playwright Chromium used disposable isolated
  Lab storage and port 8797, with desktop 1440×1000 and portrait
  390×844. Ran the full 24-job starter from the browser, reloaded
  results, filtered Guided (eight candidates), pinned and compared,
  enabled blind ratings, saved/editable synthetic ratings and favourite,
  revealed, exported, forked a reviewed candidate, and manually mock
  refined/accepted it to revision two. Verified no page errors and
  no horizontal document overflow at phone viewport. Prepared a
  separate 24-job live plan with zero dispatches; checked that consent
  enables launch and unchecking disables it. No live launch submitted.
  Browser QA was Chromium viewport simulation; physical Teneichan
  interaction is reserved for owner testing.
- Published ZIP verification: 24 success records, 24 exact grids,
  48 candidate PNGs, six groups of four trials, all usage unknown,
  reference inclusion off and no approval material. All results are
  mock simulation, including repeated images and test ratings. They
  establish pipeline correctness, not artistic quality or live cost.
  Zero live model inference allowance was used. The actual 24-job
  live batch awaits explicit owner approval in Batch Lab.
- Owner handoff complete. Confirmed zero active private manual jobs
  before the normal graceful managed Lab restart. All six existing
  private experiment state records and the existing access token were
  byte-identical across restart; no private references or personal
  screenshots were viewed, copied or published. The managed Lab returned
  HTTP 200 with Batch Lab present, listening only on 127.0.0.1:8796.
  Live mock preflight passed and the Teneichan private tunnel helper
  reported ready. Stopped the disposable QA server. The restart renews
  the browser session; unlock using the existing token through Beechan
  App if prompted. Owner can select a saved reference, prepare the
  24-job starter, choose Live, review and approve the frozen plan.
  Stop here for physical phone testing and owner-controlled live batch
  evaluation. L3, persistent artist integration and Android remain deferred.

## 2026-12-21 — L2D planning after owner live batch review

- Owner shared a real 24-attempt export privately for analysis. All 24
  succeeded in about 9m20s, all grids were distinct, and independent
  inspection decoded all native PNGs and confirmed exact indexed-grid/
  palette agreement and exact 8× block replication. In this batch only,
  all Guided/Hybrid candidates retained the same baseline transparency
  mask while Freehand candidates changed it. Owner liked Freehand
  silhouette separation and character; further subject comparisons
  remain necessary. No private archive contents, image, IDs or prompt
  data were committed.
- Owner noted that tiny pixel art is best viewed at native sizes, that
  settings are becoming overwhelming, and that tall/wide references
  deserve non-square canvases later. Agreed to prioritize L2D: easy
  Create/Refine/Lab paths, editable profile and experiment-question
  presets, compact integer-zoom gallery, full analysis-ready review ZIP
  preserving raw evidence alongside readable summaries/contact sheets.
  Found duplicate CSV `palette` headers; specified unambiguous distinct
  names and regression tests. Keep reference opt-in, all experiments
  private, and no direct upload or new automatic inference.
- Updated roadmap and battle plan; L2E rectangular canvases and L3
  research remain separately deferred. Planning only; no app code,
  tests, model calls or running private Lab changed in this step.

## 2026-12-21 — L2D mobile workflow and analysis-ready export

- Fast-forwarded main to 30f0cd0, read the updated L2D-only brief and
  project instructions. Revalidated Tokebako with
  `python3 ../tokebako/scripts/validate_orchestration.py .` on Codex CLI
  0.174.0. Actual role discovery, two-thread cap, depth and solo checks
  passed (Luna/low; Astra/high solo validation). Primary implemented
  and integrated directly. No artist inference was authorized for dev.
- Create, Refine and Lab are visible destinations in the same browser
  workbench. Added version-one editable character, faithful portrait,
  sprite/icon, retro illustration, landscape/scene and neutral Custom
  profiles. These resolve to existing square sizes, source-derived
  palette budgets, strategies, framing and visible editable instructions.
  Advanced palette/eyedropper/lock and model/effort controls remain.
  Reuse a saved reference/settings without reupload; reset a profile
  explicitly regenerates its palette. New setup provenance records
  profile ID/version, initial strategy and palette source; actual
  palette, grid, prompts and job settings remain authoritative.
  Existing saved settings remain unchanged. Refine prioritizes the
  selected version and next direction; historical manual candidates can
  explicitly fork and accept after exact digest, proposal and pixel
  verification against reconstructed historical accepted revisions.
  The existing batch fork also remains available. No automatic job
  or acceptance occurs during navigation, setup or preset selection.
- Research-question presets expose strategy, palette, available
  model/effort, resolution, direction and full starter comparison.
  Four repeats by default; fixed axes are visible/editable in the full
  matrix. Missing valid alternatives block preview until supplied.
  The full starter retains three strategies, two explicit palettes,
  one direction, 32×32 and Sol/medium. The frozen plan adds question
  provenance and source profile where present. Existing stored plan
  digests remain untouched. All live caps, approval, stop/resume and
  dispatch rules still use the L2C runner.
- Default 2× compact pixel views, native 1× CSS layout pixels, integer
  inspection zoom/grid and light/dark/checkerboard display backdrops.
  Dense gallery has stable revealed attempt numbers, collapsible filters,
  tap-to-inspect/pin and return to previous scroll position. Blind
  review retains shuffled labels until revealed. Existing manual and
  batch history, ratings, control baselines and failed states remain.
- Unified review ZIP version 2 preserves the existing evidence and
  adds README, full manifest, grouped summaries, one uniquely named
  CSV row per attempt, nullable reported usage subfields, artifact
  hashes, grids and numbered common-2× PNG/SVG contact sheets with
  paginated index. Formula-like CSV free text is neutralized, with
  exact unmodified text in JSON. Native and 8× PNGs remain exact.
  Normalized reference inclusion is opt-in, supplied separately from
  sheets; original binary, private approval material and raw transcripts
  are excluded. Snapshot exports include all attempts even when partial,
  filtered or blind. Legacy missing values remain missing. The local
  installed FFmpeg librsvg decoder produced raster sheets, with no
  system installation. The review ZIP is manually shared by the owner.
- Offline `python3 scripts/verify_review_zip.py` verifies archive
  integrity, CSV uniqueness and exact row mapping, source inclusion,
  plan/seed/review hashes, native and 8× engine pixels, SVG embedded
  integer images and every 2× opaque/transparent raster block at
  indexed positions. Full mock batch export passed 24 attempts, 26
  artwork controls/candidates and three PNG sheets; manual export
  passed two attempts, four artworks and two sheets. Verified source
  inclusion choices, spreadsheet formula/quote/newline handling, old
  plan export without rewriting it, partial running/interrupted and
  injected failure exports. Historical manual branch test checks stale
  or rejected candidate pixels and original experiment byte equality.
- `python3 -m unittest discover -s tests`: all 34 passed, including
  expanded export and branch regressions. M2 verifier, compileall,
  and both JS syntax checks passed. Existing M2 artifacts unchanged.
  Playwright Chromium used disposable root and port 8797. Exercised
  phone 390×844 and narrow 320px layout plus desktop 1440×1000.
  Created Faithful portrait with synthetic reference, verified resolved
  Guided strategy, generated/accepted then refined/accepted revision
  two, checked 1× actual CSS width and dark backdrop, reused saved
  settings. Prepared strategies (12), palettes (8), resolutions (12),
  available model/effort pairs (16), two directions (8), and the full
  starter (24), then ran 24/24 mock successes. Verified tap/inspect/back,
  1×/2× widths, rating/favourite and multiline comment, no horizontal
  document overflow at 320px and no browser errors. Live manual consent
  was invalidated by changed direction. An additional live 24-job plan
  was prepared, consent checked/un-checked, and zero jobs dispatched.
  Actual CLI startup preflight performed only credential-free loopback
  mock calls. Zero live inference allowance used. Screenshots and both
  verified synthetic review ZIPs in `experiments/lab-l2d/`.
- Owner handoff complete after the successful tests and push. Counted
  15 existing private manual experiment records and two private batch
  records, with zero active jobs. Used the normal managed Lab graceful
  stop/start. All 17 record files and the existing access token were
  byte-identical across restart; no private reference or screenshot was
  viewed, copied or published. The Lab returned HTTP 200 on loopback
  8796 with the profile UI present, and the live-enabled credential-free
  preflight passed. Teneichan's private tunnel helper reported ready.
  Stopped the disposable QA listener. Unlock the refreshed browser with
  the existing token in Beechan App if prompted. Physical phone testing
  and further live experiments remain owner-driven. Stop before L2E,
  L3, rectangular/tiling work, new artistic algorithms, M3 or Android.

## 2026-12-21 — Clear reference and private experiment manager

- Added Clear reference in Create. It discards the temporary source,
  upload input, palette/locks and preview without resetting the selected
  profile, canvas size, name or direction. Setup version guards reject
  stale upload/preview responses after clearing.
- Added a searchable Manage destination with selectable experiment and
  batch records, numbered job thumbnails, bulk visibility selection,
  open/refresh actions and explicit confirmation for permanent deletion.
  Whole-record deletion removes the stored directory. Manual prune
  removes selected unaccepted job data and PNGs while retaining accepted
  history and minimal request IDs to prevent replay. Batch prune removes
  selected stopped/dispatched result data and PNGs, retaining the frozen
  plan, original outcome, timing/usage and dispatch accounting as a
  pruned state. Whole-batch deletion removes the plan and reference.
  Active records and accepted manual revisions are protected.
  Deleting a remaining-plan child permanently closes its parent's
  resume path. Deletion precedes artifact cleanup durably; startup
  finishes interrupted committed cleanup. Existing copies/forks remain
  independent.
- Actual Tokebako validation passed on CLI 0.174.0 (cap, depth, solo).
  All 37 tests passed, including selective prune, accepted/active
  protection, duplicate request replay prevention, pruned batch export,
  parent resume protection and interrupted cleanup. M2 verifier,
  compileall and all three browser JS syntax checks passed.
- Disposable mock QA on port 8797 exercised clearing a source with
  profile/name retained, confirmation cancellation, successful job and
  whole-record deletion, accepted-history protection, 320/390/desktop
  layout, batch result pruning and whole-batch deletion, dispatch counts
  and reopening the Lab after deletion. Published synthetic manager
  screenshots. No private deletion and no live inference occurred
  during development.
- Normal private handoff completed after confirming zero active jobs.
  All 16 existing manual experiment records, two batch records and
  the access token remained byte-identical across graceful restart.
  The Lab is available on loopback 8796 with Manage present and
  live-enabled mock preflight passed. Teneichan's private tunnel
  reported ready. Stopped the disposable QA listener. No owner records
  were deleted; owner controls deletion in the manager.
