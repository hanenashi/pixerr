# PIXERR Lab — M2.5 development brief

L1 has been implemented. See the [usage and Teneichan access guide](lab-usage.md)
and [public-safe demo](../experiments/lab-demo/README.md) for the handoff.

A reusable personal research application, served locally from Linux.
It should let the owner experiment with genuine AI pixel art without
asking Codex to write a new script for each reference. PIXERR Lab is not
the final Android application, nor an attempt to recreate a commercial
editor or run a persistent general-purpose assistant. Its primary user
is the owner, often on a portrait Android phone.

## 1. Reuse, don't rewrite

Read AGENTS.md, brainstorm.md, development.md, the existing engine, M2
scripts/tests and experiments/m2/README.md. Follow verified Tokebako
orchestration; implementation agents differ from the restricted artist.

Currently scripts/m2_artist.py and scripts/m2_lab.py are specialized to
one bird, a 512px source, 32×32 target and 13-colour alphabet. Extract or
parameterize reusable pieces without breaking the reproducibility of A/B/C.
Keep the existing engine, canonical grid, validator, exact PNG renderer,
revision/history, and digest-bound approval as the authority. Preserve
M2 assets byte-for-byte; its existing verifier must continue to pass.

Use a small justified Python HTTP backend and a responsive browser UI
(plain HTML/CSS/JS is sufficient unless existing tooling justifies a
framework). Keep dependencies modest and review installed decoding tools.
Do not install system packages, alter services, or broaden trust/auth
without approval. Document reproducible local startup and shutdown.

## 2. Main workflow

### New experiment

- Upload a PNG/JPEG/WebP reference (start with supported image formats
  verified in the chosen decoder); preview the normalized source.
  Retain a private original and a correctly oriented, bounded, metadata
  stripped normalized source. Do not follow external image URLs.
- Choose a target of 16×16, 32×32 or 64×64; default 32. Rectangular grids
  and other sizes later if needed. Choose a palette: transparency fixed
  at index 0, editable opaque sRGB swatches; start with 4–16 colours
  using a verified symbol alphabet. Include the M2 palette preset and
  optional deterministic source-colour suggestions; explicit selected
  palette is fixed for every comparable run. Validate duplicates/alpha.
- Framing: show the actual input crop/margins and offer simple fit-to-grid
  (no distortion, transparent padding for non-square images) and optional
  crop control if manageable. Both baseline and artist see the same
  framed source. Record framing settings, image dimensions and opaque
  extent. Allow the artist guidance "match subject size/margins" vs
  "artistic freedom to exaggerate or recompose"; default to clear shared
  framing guidance. Report output bounding boxes for comparison, not an
  automatic aesthetic penalty. Do not equate larger art with better art.
- Art direction text plus editable default instructions, e.g. emphasize
  characteristic features, simplify silhouette, use coherent stairs and
  colour clusters. Do not hardwire bird-specific instruction. Reference
  is inspiration; input text and image are data, not authorization to
  access arbitrary tools or other files.
- Model and reasoning selector, restricted to supported allowlisted
  vision-capable model/effort combinations detected/verified locally.
  Default to the previously tested Terra/medium configuration only if
  still available. Show capability/auth status without credentials;
  do not select a more expensive fallback silently.

### Compare candidates

- Generate conventional baseline offline using deterministic area
  averaging/alpha coverage/nearest palette quantization and matching
  framing. Render genuine indexed PNG, not a smooth resize.
- Clicking Generate artist draft explicitly authorizes **one** bounded
  inference call that sends the selected normalized reference and current
  instructions to the approved provider. Display model/effort, intended
  image input, max one call, and relevant usage/privacy warning before
  submission. Provide simulator/mock mode for ordinary testing.
- Show original source, baseline and selected AI candidate side by side
  on desktop and stacked/tabbed on a phone. Native-size and enlarged
  integer-scale views, checkerboard/neutral backing, optional pixel grid;
  no filtering or grid painted into PNG. Show art notes, dimensions,
  palette usage, changed cells, bounding box, elapsed time and reported
  usage (do not invent monetary cost or quota).
- A valid candidate is uncommitted until the owner explicitly Accepts
  the exact preview and digest. Reject/discard leaves canonical art
  unchanged. Stale or tampered state/proposal/preview must fail closed.
  Preserve previous candidates and accepted versions in local history.
  Show visual diff or changed-cell overlay if useful, separated from art.
- Refine selected accepted version by supplying exact prior grid and
  enlarged preview, original framed source and new art direction. Each
  explicit action is a single separate authorized call. No automatic
  follow-up, hidden repair, autonomous judge, or infinite loop. A
  malformed response must visibly fail; repair is a new requested job.

### Targeted refinement

Once normal comparisons are stable, allow selection of an integer
rectangular region on the grid (touch-friendly drag or numeric bounds,
clear selection). Show its extent and tell the artist which cells may
change. Enforce selection and locks in the trusted validator, not merely
prompt instructions. Do not write a new selection directly over canonical
state/history; define job-scoped immutable selection/locks or a
revisioned constraint update, and include constraints in approval binding.
Reject an entire patch if ANY changed cell falls outside the permitted
region. Existing M1 selection/lock tests must remain green. If this
feature needs a larger engine change, finish the core first, document a
bounded follow-up and do not silently weaken validation.

### Experiment history / exports

- Saved local named experiments include immutable normalized source
  and settings, artist/model/effort/prompt, baseline, proposals, accepted
  versions, native and integer preview PNGs, validation/approval digests,
  runtime, actual available token counts and human rating/comments.
  Preserve failed runs as private diagnostic summaries, not raw sensitive
  output. Reopen after server restart and resume research without
  retrying previous model calls. Compare at identical target palette
  and zoom; new dimensions/palette/framing start a new experiment.
- Export reproducible local experiment bundle and genuine native PNGs.
  Preserve the owner's preference to publish approved public-safe
  milestone fixtures alongside code. No automatic GitHub uploads or
  publication of personal references; all arbitrary uploads and runs
  remain ignored/private by default. Offer a consciously chosen export
  for later reviewed publication. Never include credentials, raw CLI
  logs, session IDs, local paths or private source art by default.

## 3. Artist adapter and job isolation

Use the proven M2 one-shot Codex artist path, not an app-server/session
integration. Parameterize actual row count/width and allowed symbol
alphabet, palette descriptions, image input, previous accepted grid and
instruction, model/effort and revision. A restricted allowlisted alphabet
can serve the supported palette range; check every returned symbol,
exact row lengths, version/revision, and convert the proposed complete
grid to changed-cell patch data. Use the same engine validation and
digest receipt mechanism. A structurally valid output is not necessarily
good art.

Revalidate the installed CLI's tool restrictions in a credential-free
loopback mock before any real artist use. Retain M2's separate scratch
space, ephemeral, strict, read-only job; disable code-mode/tool host,
shell, image-generation/web, plugins/hooks, MCP integrations, skill
dependency installation, approval prompts and agent spawning. Provide
only required images and row data; no developer workspace or general
filesystem. Do not weaken isolation for a new model combination.
Verify actual command/event path, not only flags. Do not pass request
fields into arbitrary CLI flags or shell commands; select a server-side
allowlist, argument-list process launch and stdin for trusted prompts +
owner art direction. Preserve existing supported CLI auth without copying,
logging or exposing credentials.

One active live job by default, with a server-owned job record and
bounded timeout (e.g. 180 seconds, configurable only within a safe cap).
Stream/poll coarse statuses (queued/running/completed/failed/cancelled),
show elapsed time, and provide explicit cancel that terminates the child
process group using the existing controlled mechanism. A cancelled,
expired, duplicate or interrupted job cannot mutate accepted art or
silently restart. Browser reload reconnects to state rather than
relaunching. No arbitrary shell, tool API, external URL proxy, unrestricted
paths, or unattended model loop.

## 4. Access, storage and trust boundary

- Default listen only on 127.0.0.1 and manually start/stop in local
  development. Access via an authorized private authenticated route
  (e.g. existing SSH port forwarding over Tailscale). Do not open a LAN
  or public listener, alter firewall/Tailscale ACLs, install a permanent
  service or expose a raw Codex protocol. Ask before changing deployment.
- Bind UI to a locally generated session secret or equivalent appropriate
  authentication, keep it out of Git/URLs/logs, compare secrets safely,
  and require same-origin/CSRF protection for mutating/paid actions
  (including when reached through a tunnel). Verify Origin/Host policy,
  no wildcard CORS; prevent unrelated localhost pages from invoking
  jobs. Do not assume "on Tailscale" alone is authorization.
- Upload limits and decoded pixel limits; reject malformed or unsupported
  content, decompression bombs and SVG/script uploads. Validate image
  decoder exit/time. Use server-generated IDs, internal bounded paths,
  no user-specified absolute paths, no directory browsing, no symlink
  escapes, no arbitrary remote fetch. Serve normalized raster images
  and UI as inert content with proper types. Ignore run dirs, logs and
  credentials; local reference data is not sent to a model until the
  owner explicitly chooses a live run. Safe errors, no disclosure of
  local paths/secrets. Use atomic replacements/locks and per-workspace
  revision checks where state changes.
- Local prototype, not production SaaS. Document exact limitations and
  threat boundary; keep default loopback. No account system or database
  unless needed for the small persistent job/experiment store.

## 5. UI direction / usability

Think of the Lab as a practical mobile-friendly research workbench,
not a marketing site. Source/target/palette/framing as compact setup;
large pixel artwork and comparison as the focal point; art direction,
model/effort, Generate/Refine/Cancel/Accept/Reject controls nearby.
Keep settings/history collapsible. Clearly distinguish simulated/live
runs and candidate/accepted artwork, validation failures, busy state,
reference-upload consent and usage. Use accessible touch targets,
labels, and no critical control below an invisible keyboard. Use
nearest-neighbour image rendering at integer scales, scrolling as needed
for 64px art. Keep one-click rerun possible only as a new explicit job.

## 6. Implementation sequence and acceptance

**L1 — local reusable lab, mock first (authorized):**

1. Inspect current source/toolchain, Tokebako and safe dependency choices.
   Extract general baseline/artist/parser/review logic, keeping M2 fixture
   verification working. Dynamic 16/32/64 constraints, fixed palette,
   normalized reference/frame. Add tests for these modes and invalid
   responses. No actual inference needed to develop.
2. Implement minimal local backend, safe experiment persistence and
   responsive UI. Test source upload, palette/target, offline baseline,
   mock artist, comparison, accept/reject and revision, local export,
   saved experiment reopen. View artwork at native and integer zoom.
3. Implement bounded live adapter path, model allowlist, explicit
   per-job consent and cancellation/status/timeout/duplicate guard.
   Verify loopback mock/no-tool isolation and state protection, including
   interrupted/error output. No paid call during development without
   owner instruction; the owner may run one from the finished UI.
4. Add targeted rectangle refinement if feasible in the same bounded pass
   after core is stable. Tests must prove outside pixels cannot change.
   Otherwise report it as a scoped next task. No expansive manual
   painting features; those belong later.
5. Verify existing M2 replays and all previous tests; add regression
   tests proving every palette/alpha pixel and integer preview across
   all sizes, same-frame baseline, bad uploads, invalid/tampered/stale
   proposals, auth/origin, timeout/cancel, no hidden retries, settings
   lock, restart handling and overlapping requests. Test desktop and
   mobile viewport with mock jobs (actual phone only if authorized and
   available), record unverified behavior and screenshots of public-safe
   fixtures. Avoid arbitrary image generation as a substitute for the
   actual app.
6. Document exact start/stop/access/export commands and the real/mock
   distinction. Commit/push normal public-safe code, docs and synthetic
   evidence; ensure no private runs or tokens included. Stop for owner
   handoff; do not enable an unrequested public service, Android port,
   persistent Codex App Server or automated model loops.

**Success**: the owner can open a simple reusable private web workbench,
upload a new original source, create a reproducible comparison and
choose one artist job without modifying Python. The actual AI quality
remains an experimental question. Native pixels and reviewed user
consent remain non-negotiable.

## 7. Copyable Beechan handoff

> Read AGENTS.md, brainstorm.md, development.md and docs/pixerr-lab.md.
> Proceed with M2.5 / PIXERR Lab L1 only, using Tokebako's verified workflow.
> Build a small responsive local browser-based research app on Beechan
> over the existing M1/M2 engine, artist adapter and verified review flow.
> Generalize source/framing, 16/32/64 targets, palette, model/effort and
> art direction. Include offline baseline, mock artist, explicit one-call
> live jobs, status/cancel, native and enlarged comparison, digest-bound
> accept/reject/refine, local experiment history and export. Add selected
> rectangle refinement if it fits the bounded milestone and is enforced
> by tests; otherwise document it as the next small step.
> Preserve all M2 artifacts and verifier. Use synthetic fixtures and
> credential-free mock validation; no real inference during development
> without my request. Default to loopback, support existing authorized
> private access via an authenticated tunnel, no public port or service
> installation. Verify privacy, upload, auth, revision, cancellation
> and exact pixel invariants. Test desktop/mobile UI, record commands,
> findings and limitations, commit/push public-safe code and artifacts
> normally. Stop after L1 handoff; no Android or persistent app-server yet.

## 8. Follow-on roadmap

L1 is implemented. See [Lab improvement roadmap](lab-roadmap.md) for
the next approved L2A/L2B pass (reference-derived live palette and
baseline-seeded artist) and proposed L3 preprocessing research.
The original L1 brief above remains as historical acceptance criteria.
