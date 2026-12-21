# PIXERR Lab — next-pass roadmap (L2C and L3)

Updated: 2026-12-21
Status: L1 and L2A/L2B implemented and exercised by the owner. L2C is implemented and verified with the full 24-job mock plan. Live batch evaluation awaits owner approval. L3 remains a proposal.
Keep the Lab an experimental instrument rather than starting Android or
a persistent AI service.

## 1. What we learned from first owner testing (historical, before L2A/L2B)

- The browser workbench is useful on a real phone. The owner used an
  original portrait with a 64×64 target and Sol/medium, with intentionally
  cartoonish art direction. The resulting graphic portrait was promising
  but not a photographic likeness. This is a qualitative observation, not
  a benchmark or reproducible public fixture.
- A newly imported source still defaults to the previous river-bird/M2
  palette. That is the wrong default for arbitrary photographs and can
  hurt both the deterministic baseline and the artist.
- Current area averaging + nearest RGB palette quantization is a useful
  reproducible control, not necessarily a good working underdrawing.
- The current Lab artist receives the framed reference and palette for
  a new draft; it receives an existing grid and previous PNG only for
  refinement of an accepted version. A fresh draft does not see the
  offline baseline as a meaningful editable starting point.
- Important: owner portrait/screenshots and local experiment are private.
  Do not inspect, copy or publish them automatically. Use newly created
  original synthetic images or explicitly approved references for tests.

## 2. L2A — Automatic, live, source-derived palette (implemented)

### Product behavior

1. On loading a new ordinary reference, suggest a deterministic palette
   from the **same normalized/framed source** used by the baseline
   (when crop is later supported, use the new frame). Default to 12
   opaque colours or a remembered chosen count, bounded to the existing
   supported 4–16 plus transparent index 0. Do not silently retain the
   unrelated bird preset. Keep the M2 preset as an explicit choice and
   preserve old experiments as stored.
2. Offer automatic source palette, a visible colour-count control and
   regenerate button. Provide a compact live swatch strip with exact
   colour editing and a source eyedropper: tap/sample the reference
   pixel to add/replace a chosen unlocked swatch before experiment
   creation. Appropriately map scaled/letterboxed display coordinates
   to the actual normalized source. Never sample checkerboard/grid/UI.
3. Allow locking individual swatches while the owner adjusts the count
   or regenerates. Preserve manual locks and deliberate colour picks; an
   explicit reset/unlock is required to discard them. Handle count below
   number locked, duplicates and capacity without accidental removal.
   Make manual vs auto state understandable. Transparent index 0 is fixed.
4. Preview the offline quantized grid live as source, target or palette
   changes in setup, without creating an experiment or calling a model.
   No auto-creation or inference. Keep the last valid preview until the
   new one arrives; coalesce/debounce changes, cancel/ignore stale
   responses, and avoid re-decoding an entire photo for every UI event.
   Reuse already normalized temporary source where practical within
   current auth/size/privacy boundaries.
5. Once an experiment is created, dimensions, palette, reference and
   framing are immutable as before. To change palette, offer explicit
   new experiment / duplicate settings with fresh baseline, no silent
   remap of accepted artwork or history. Remember selection of source,
   count and manually picked swatches in appropriate temporary UI state,
   not across unrelated source images without clear owner intent.

### Algorithm (start simple; proposed not prescriptive)

- Inspect TRACERR's PhotoPalette.kt concept before designing; no need to
  copy code or depend on Android. Reuse the existing trusted decoded
  normalized frame. Count/weight actual source samples by alpha coverage,
  exclude transparent padding and use opaque sRGB output entries only.
- Use a deterministic bounded histogram plus weighted median-cut or
  clustering in a perceptual space (e.g. OKLab or CIELAB) if justified,
  instead of simply picking the most frequent similar background colors.
  Choose representative sampled colours or explicitly documented
  cluster centroids; prefer good coverage/diversity, a useful light/dark
  range, and avoid near duplicates. Keep deterministic tie breaks, stable
  swatch ordering and meaningful counts. Rare accents/contrast may
  matter more than frequent colours; evaluate this rather than overfit.
  Optional sample from selected subject area later. No external model
  calls for palette suggestion.
- Do not hallucinate unsampled colours just to reach the requested count.
  If insufficient distinct opaque colours exist, report it, preserve
  valid locked swatches and let the owner add missing swatches or choose
  fewer (respect the existing minimum of four unless deliberately
  revising format/validator with tests). Empty fully transparent input
  should get honest no-colour feedback, not crash or fake a palette.
- User editing is always possible within format rules. Alpha-weighting
  and the transparent slot are distinct from partial-alpha native art,
  which remains forbidden.

Acceptance: use synthetic reference palettes (transparent padding,
monochrome/sparse, gradient, reference with skin-like shades and dark
features, rare accent and dominant background), test determinism,
unique opaque/valid indices, correct source selection, lock behavior,
changing source/count/target, rapid UI races, manual sampling at different
zoom/fits, and live preview exactly matching final created baseline when
parameters are unchanged. Palette quality is evaluated visually, not
claimed solely from entropy/distance metrics. Preserve old fixture
exports, accepted state and privacy. Mobile controls must fit viewport.

## 3. L2B — Seeded AI draft modes (implemented)

Add an explicitly selectable starting strategy for each new draft:

| Strategy | Reference inputs | Expected art direction |
| --- | --- | --- |
| Freehand (existing) | Framed reference and fixed palette, blank grid | Compose own pixel art with current framing guidance |
| Guided | Same reference, exact offline baseline preview, and indexed baseline grid | Preserve recognizable position, pose, proportions and expression; clean colour noise and deliberately refine shapes/details |
| Hybrid | Same reference and baseline inputs | Treat base as underdrawing; redraw or reposition portions, simplify/exaggerate when useful, preserve recognizability |

Default may remain Freehand until owner compares alternatives. Label the
seed source and strategy clearly, separate from later refinement of the
accepted artwork. The same art direction, dimensions, palette, reference,
framing, model and effort can be reused for fair comparisons. The artist
may improve baseline quality even when it must retain geometry; do not
automatically assert identity, pixel similarity, or "art quality" from a
numeric score.

- Reuse immutable deterministic baseline data already in state. Render
  its exact integer-scale PNG, pass row symbols with coordinate and
  palette mapping, and send normalized original + seed preview as
  attachments through the existing restricted adapter. Clearly separate
  input roles; no bird/portrait-specific hardwired text. Include baseline
  digest, prompt/strategy and inputs in private job metadata and export
  evidence, so the experiment is reproducible and distinct from accepted
  revision history.
- The baseline is an **input hypothesis**, not an automatically accepted
  revision: a candidate still starts from the experiment's canonical state
  and expected revision. Model receives seed grid as context but the
  server converts returned complete valid grid to patch relative to
  canonical current state (often blank) using same validator. Do not
  overwrite existing accepted art or incorrectly use seed revision for
  base_revision. Preserve digest-bound preview review, reject semantics,
  stale guards, candidate history and revision order.
- When refining an accepted version, existing path remains a separate
  operation: original reference + exact previous accepted grid and
  preview, optional selected region. Don't silently replace prior art by
  baseline. If future features allow selecting arbitrary old candidates
  as seed, design explicit version/branch semantics separately.
- Provide input attachments, plaintext grid and task strategy on actual
  supported model invocation. Constrain schema and model/effort allowlist
  and tool isolation as before. Update explicit consent copy to list the
  reference and seed image/grid being sent; each Generate/Refine/Repair
  click authorizes exactly one bounded job, with no hidden repairs or
  automatic iterations. Seeded comparison is optional, not an automatic
  second model call.
- Before live use, verify the new artist request through existing
  credential-free preflight / fake model tests with 16/32/64 and varied
  palettes; test actual attachment count, strategy text, correct
  canonical revision, matching seed digest, selected constraints and
  unchanged prior accepted history. Confirm tool restrictions and
  timeouts/cancel/duplicate protections remain. No paid inference during
  development unless owner requests it. UI test portrait view and
  desktop, using public-safe fixture. The owner can choose a real call
  from the finished UI.

Acceptance: create a new experiment from one synthetic source and its
live source palette, preview baseline, generate mock candidates through
all three strategies, compare them at same sizes; accept only exact
preview, reopen/reject/refine safely, confirm seed metadata and private
exports reproduce input. Verify current tests, compileall, M2 verifier,
and new regressions. Deterministic mock output need not claim actual
artistic quality, but should exercise seed handling.

## 4. L2C — Batch Lab: repeatable experiments and comparison (implemented)

### Motivation and scope

The owner exercised live Freehand, Guided, Hybrid and accepted-version
refinement on the same private reference after L2A/L2B. All produced
interesting genuine grid artwork. Small refinement patches changed 23
and 20 cells in two observed runs; this is encouraging for targeted edits,
not a general quality benchmark. Accepting results between drafts made
canonical revision/diff counts incomparable. Source-derived colours
appeared photo-faithful, while an earlier unrelated preset sometimes
looked more expressive. These are qualitative observations; private
reference, screenshots and runs must stay local.

The owner wants to continue manual experimentation **and** explicitly
authorize larger unattended comparisons (e.g. 20–30 or more bounded
calls). Implement an optional Batch Lab alongside the unchanged one-shot
workflow. Authorization to build this feature is not authorization to
launch any particular live batch during development.

### L2C1 — Batch specification, approval and durable sequential runner

- A batch is a frozen matrix of inputs: one selected private reference
  and its exact frame/framing, target size(s) from existing presets,
  explicit named palette variants (exact entries, locks and provenance),
  Freehand/Guided/Hybrid strategies, supported model/effort pairs,
  one or more explicitly entered art directions, repeat count, and
  independent run IDs. Default to one model/effort and one prompt. Make
  expanding each axis deliberate, show the Cartesian product and actual
  total before approval. Allow a smaller targeted matrix/explicit subset.
  Never silently add a model, prompt, palette, strategy or refinement.
- Useful starting preset: 32×32, three strategies, two 12-opaque-colour
  palettes (source-derived and an explicitly chosen custom/retro palette),
  Sol/medium, identical art direction, four independent repeats per
  combination = 24 jobs. Also offer a single-palette 3×4=12 baseline
  strategy comparison. Presets are editable proposals, never auto-run.
  Repetitions are independent fresh artist invocations, not refinement
  chains, not identical deterministic seeds, and not claimed reproducible
  outputs; record any provider-supported seed only if actually exposed.
  Freeze/interleave or deterministically shuffle execution order and
  retain run order so timing/provider drift can be evaluated.
- Construct/preview the job plan offline, validate every combination
  before launch, snapshot exact source/frame, baseline grid and preview
  per palette/size where applicable, prompt/version and artist constraints.
  Each comparison creates independent candidates from the same blank
  canonical starting state within its settings; Guided and Hybrid receive
  their own immutable baseline seed plus the original. Do not mutate
  existing experiments or chain candidates. Use explicit isolated batch
  experiment(s) or equivalent immutable snapshot-backed jobs; differing
  settings must not silently remap a prior experiment or its palette.
- Before live launch show exact attempt count, selected models/efforts,
  which source and seed payloads leave Beechan, estimated elapsed time
  (label estimate; no invented prices/token quotas), and enforceable
  limits. One distinct owner approval covers exactly that plan and
  maximum attempt count. Bind approval to a server-side immutable plan
  digest/nonce and authenticated session; consume once, reject changed,
  stale, replayed or duplicated submissions. Mock preview/run requires no
  live invocation and never falls through to live on error.
- Provide an explicit finite live-attempt cap, with a configurable
  server-side safety ceiling (suggest 64 attempts initially, subject to
  validation), per-job timeout and total batch deadline chosen/shown
  before consent. Optional usage ceiling only if enforceable; explain
  that returned token totals can be unavailable and spending estimates
  are not guaranteed. Count every started live attempt (including errors,
  invalid output, cancellation or unknown completion). Never exceed the
  approved count; no automatic fixes/retries, alternate models, judges,
  follow-up jobs or refinement loops. A retry is a new separately
  approved plan or one-shot action. Stop on authentication/provider
  quota/safety failure; ordinary per-run validation failure is recorded
  and may continue only within the already approved plan.
- Start with one sequential worker and a single global live-artist slot
  shared with manual jobs. Reuse the existing restricted one-shot Codex
  artist adapter, tool isolation and strict validator. No persistent
  model chat/session, embedded agents, broad shell or new listener.
  Existing live-enabled startup checks and default mock behavior remain.
  Queue execution is server-side, so closing or refreshing the browser
  does not lose a running batch. No batch begins at service startup.
- Persist plan and per-attempt states atomically in the private store:
  planned/queued, running, succeeded, failed, cancelled, interrupted
  (or equivalent), timestamps, attempt IDs and known usage/errors.
  Record dispatch durably before executing to avoid duplicate or
  unaccounted calls. Show progress, completed/remaining/failed counts,
  current settings and elapsed time; allow cancel remaining and request
  termination of the active bounded process using existing cancellation.
  Preserve completed candidates. On service restart, mark ambiguous
  in-flight work interrupted and do not automatically resume or replay
  paid jobs. Offer explicit reapproval for a frozen remaining-job plan,
  clearly showing already consumed attempts and any unknown outcome.
  Handle simultaneous requests, reconnect, stale consent and rapid
  cancel/start safely. Avoid exposing raw private payloads in logs.

### L2C2 — Results laboratory and safe follow-up

- Mobile-first gallery/contact sheet of every candidate, including honest
  failure/no-result cards, grouped/filterable by strategy, palette, target,
  model/effort, prompt and repeat. Browse results as they finish. Compare
  candidates side-by-side against original and each relevant baseline,
  with native size and common integer-scale zoom/grid controls. Never
  smooth pixels or silently compare misleading relative magnification.
- Provide optional blind rating with stable randomized candidate order
  and condition labels/metadata hidden until reveal (not a claim that
  palettes/styles cannot be recognized). Capture independent 1–5 ratings
  or skipped/unrated state for recognizability, expressive/readable
  shapes, palette/cluster quality and overall appeal; comments and
  favourites. Keep ratings editable and distinct from accept/reject.
  No model-based taste score or hidden judge call. Show groups' sample
  counts, success/invalid/failure counts, median/spread of timings and
  reported usage, plus rating summaries with unrated counts. Missing
  usage is unknown, not zero. Small samples are exploratory; do not
  equate pixel similarity, lower cost or technical validity with merit.
- Store every candidate's native PNG, exact grid, validation result,
  palette, source/seed digests, exact request settings, job status,
  elapsed time and available token usage. Canonical accepted artwork
  stays separate. For any candidate, permit individual digest-bound
  acceptance into its own suitable experiment/revision, or an explicit
  fork into a new isolated workspace preserving parent candidate/grid/
  source/settings provenance. Never bypass stale-revision validation.
  To refine from an older/unaccepted candidate, fork with explicit
  reviewed seed choice; refinement uses that candidate's exact grid,
  preview and original, not the most recently accepted unrelated image.
  Each live refinement has separate one-shot consent unless included in
  a future explicitly approved batch plan; no automatic refinement in
  this milestone. Keep existing manual acceptance semantics intact.
- Export private ZIP with candidate grids/native PNGs, integer previews,
  contact sheet, machine-readable manifest, CSV/JSON report, ratings,
  status/usage metadata, seed/prompt provenance and reproducibility
  limitations. Original/reference inclusion remains opt-in. Use current
  auth, size limits and local storage policies. Keep all private runs
  out of public GitHub, and never automatically share or publish export.

### Acceptance and handoff

Deliver L2C1 and L2C2 as small reviewable implementation steps. No live
model inference during development without approval of a specific plan.
Use original synthetic fixtures, disposable QA root/port and credential-
free adapter tests. Test at least a full 24-attempt mock batch over the
three strategies, two palettes and four repeats; validate expected
parameters, baseline identity and independent starts, exact output
pixels, attempt accounting and no mutation/automatic acceptance. Inject
invalid output, timeout, provider failure, duplicate launch, concurrent
manual job, cancellation, interrupted/restarted process, stale or altered
plan approval and repeated resume; prove no excess invocation or implicit
live retry. Check persistence/reload, blind ratings, filtering/comparison,
explicit candidate fork/review, existing manual workflows, private export
and missing-usage treatment. Browser QA on desktop and portrait phone;
record actual tested counts and limitations. Existing engine tests, M2
verifier, compileall and JS checks must pass.

After tests, coordinate the normal local Beechan Lab handoff without
touching old private experiments, and give the owner a clear way to
preview and authorize the first actual 24-job plan. No public listener,
automatic deployment elsewhere, M3 or Android. Do not claim mock results
demonstrate artist quality.

### Follow-on experiments (not additional implementation scope)

Once real batches are available, compare freehand vs seeded composition
across multiple authorized references (portrait, bird, bug, illustration),
compare different prompt styles and model/effort pairs, and evaluate
photographic vs artistic/custom palettes. An artistic palette generator
(with deliberate contrast and colour ramps), reference overlay beneath
the grid and better deterministic preprocessing are promising follow-ons;
do not introduce them as confounding changes in this milestone. The Lab
should let the evidence guide those decisions.

## 5. L3 — Better starting grid / preprocessing research (proposal only)

Do not conflate a source palette with the difficult problem of semantic
shape simplification. We need to measure whether a smart underdrawing
gives a better basis for the artist than simple downsampling. Keep the
existing area-average + nearest-RGB method as a named immutable control,
ensuring A/B comparisons remain reproducible.

Possible experimental pipeline:
1. Frame/crop/reposition the subject, keeping original reference view and
   common framing/margins for comparisons. Cropping/background selection
   changes must create new settings rather than rewrite saved runs.
2. Optional mild noise suppression or texture flattening before resize
   (median/bilateral/other edge-preserving filter alternatives). Preserve
   characteristic thin/high-contrast features, such as glasses, eyes,
   animal legs and antennae. Beware erasing them by averaging.
3. Optional tonal/contrast adjustment and a deterministic colour
   simplification/region consolidation stage. Try perceptual nearest
   palette match vs current RGB baseline, compare light/dark and hue
   fidelity. Test explicitly how handling premultiplied alpha and
   resizing in an appropriate colour space affects edge coverage.
4. Compare area averaging with edge-aware/representative cell voting or
   explicit contour-aware methods. Optional local postfilter for stray
   isolated pixels; preserve meaningful single pixels such as eye glints.
   Threshold/dithering only as separately documented decisions, not a
   default that injects texture/noise. All outputs must remain genuine
   fixed-grid palette cells.
5. Live, bounded preview of controls (noise reduction, contrast, edge
   preservation, simplification, optional crop) with named presets
   (Default/Illustration/Portrait perhaps), reset and reproducible config.
   Keep original source available to judge and deliver to AI along with
   processed seed. Do not let a preprocessing artifact become the only
   source of semantic information. Avoid overwhelming phone UI; build
   one or two proven controls before a large panel.
6. Evaluate multiple independently created references: detailed bug,
   portrait-like original art/photo with authorized source, and flat
   illustration; 16,32,64 as useful. Assess recognizability, thin-feature
   retention, silhouette, noise, cluster organization and owner appeal
   at native and matching integer scales. Control source frame, palette,
   target, model/effort and prompt for comparisons, report bounding
   boxes/coverage. Include standard baseline and artist freehand plus
   seeded when independently authorized. Quality and token/latency
   differences are hypotheses, not promises. Choose defaults after
   visual evidence, not by maximizing pixel similarity only.

Potential later L4 ideas (not authorized): better region selection,
manual pixel touchups, reference overlays and advanced branch editing,
artist-proposed palette changes as a separate explicit new experiment,
multi-resolution planning (coarse silhouette then details), compact
delta outputs for targeted refinement, optional masks/semantic hints,
persistent artist session (M3) and Android (M4).

## 6. Scope, integration and stopping point

L2A, L2B and L2C are complete. L2C includes the bounded batch runner,
comparative results and explicit candidate branching. L3
preprocessing research remains a proposal until real batch findings are
available. Preserve the manual one-shot workflow and its consent.

No M3, Android, generic editing engine, new public listener, auto
publication, broad tool permissions, unbounded model activity or
automatic changes to existing experiments. Preserve the user's active
private Lab data and current server; use disposable separate QA port and
temporary store, and coordinate restart/reload after successful checks
using the documented local workflow when authorized. Use Tokebako
as verified on Beechan; tests and safe default mock before any new
model run. Revalidate actual CLI if config changes.

Write dated implementation log, test evidence, relevant public-safe
screenshots, instructions and limitations, commit/push as authorized.
Hand over for owner phone testing and explicit live batch approval.

## 7. Copyable CLI handoff (L2C)

> Read AGENTS.md, brainstorm.md, development.md, docs/pixerr-lab.md
> and docs/lab-roadmap.md after safely updating main. Implement L2C only:
> first the bounded Batch Lab plan/consent/sequential runner, then the
> comparative results laboratory with blind ratings, export and explicit
> candidate forks for separately authorized refinement. Keep manual
> one-shot experimentation working unchanged. Support matrix selection
> (strategy, fixed palette, target, model/effort, prompt, repeats), with
> a 24-job starter preset (3 strategies × 2 explicit palettes × 4 repeats,
> 32×32, same model/effort/prompt). Freeze the input plan; one explicit
> owner approval authorizes exactly its counted attempts and finite
> deadlines. Reuse restricted artist adapter, strict pixel validation,
> immutable seed/candidate metadata and digest-bound human review.
> Run sequentially, persist progress and accounting before dispatch,
> allow cancellation, never silently retry/resume/add jobs or auto-accept.
> Keep independent comparison starts, preserve every outcome, show a
> mobile-friendly gallery and matching integer-zoom comparisons, grouped
> statistics and private export. Follow L2C acceptance criteria using
> synthetic fixtures and disposable QA, including a complete 24-job mock
> suite, interruption, replay, concurrency and consent tests. Use verified
> Tokebako workflow; no live model use during development unless I approve
> a specific frozen batch. Preserve existing experiments and privacy.
> Record evidence and limitations, commit/push public-safe changes and
> coordinate normal local Lab handoff; stop before L3/M3/Android.
