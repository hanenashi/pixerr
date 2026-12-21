# PIXERR Lab — next-pass roadmap (L2 and L3)

Updated: 2026-12-21
Status: L1 and L2A/L2B implemented; owner testing pending. L3 remains a proposal.
Keep the Lab an experimental instrument rather than starting Android or
a persistent AI service.

## 1. What we learned from first owner testing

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

## 2. L2A — Automatic, live, source-derived palette (first priority)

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

## 3. L2B — Seeded AI draft modes (second priority)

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

## 4. L3 — Better starting grid / preprocessing research (proposal only)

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
manual pixel touchups, compare specific candidate pairs / seed versions,
artist-proposed palette changes as a separate explicit new experiment,
multi-resolution planning (coarse silhouette then details), compact
delta outputs for targeted refinement, optional masks/semantic hints,
persistent artist session (M3) and Android (M4).

## 5. Scope, integration and stopping point

First implement **L2A and L2B** in two small reviewable steps; stop if
scope grows and document unresolved issues. L3 preprocessing research is
recorded for later product discussion, not part of the first task.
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
Hand over for owner phone testing and optional one-shot live experiments.

## 6. Copyable CLI handoff

> Read AGENTS.md, brainstorm.md, development.md, docs/pixerr-lab.md
> and docs/lab-roadmap.md. Proceed with L2A and L2B only using verified
> Tokebako workflow. Add automatic source-derived palette suggestions,
> editable colour count, lockable/manual swatches, source eyedropper
> and live deterministic baseline preview in setup. Preserve the fixed
> palette of existing saved experiments. Then add Freehand, Guided and
> Hybrid draft strategies, with immutable baseline grid + exact preview
> supplied as a seed for Guided/Hybrid alongside the original reference.
> Keep seed distinct from canonical accepted state, retain exact pixel
> validation, revision/digest-bound explicit accept/reject, separate
> accepted-version refinement and per-job live consent. Record seed
> provenance and input settings. Use mocks/synthetic fixtures to test all
> modes and 16/32/64 sizes; verify actual request constraints, all prior
> tests/M2 artifacts, mobile UI, private data isolation and race handling.
> Do not submit live artist calls without my request, publish personal
> inputs, change deployed services, or mutate old experiments. Develop
> using isolated QA storage, then coordinate normal local Lab handoff.
> Document actual results/limitations and commit/push public-safe work.
> Stop before L3 preprocessing, M3 or Android; leave further algorithms
> for visual experimentation with me.
