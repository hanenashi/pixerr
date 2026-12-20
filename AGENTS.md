# PIXERR development

Read [brainstorm.md](brainstorm.md), [development.md](development.md) and
the current [Beechan handoff](docs/beechan-start.md) before making changes.
Follow the [Tokebako workflow](https://github.com/hanenashi/tokebako/blob/main/knowhow.md).
Its historical CLI/model preset is included in .codex; validate it on the
actual machine before relying on delegation. The owner's current instruction
controls milestone scope.

## Product invariants

- PIXERR is a genuine grid-based pixel-art editor, not a smooth image generator
  with a pixelation filter. Native artwork is discrete integer cells with
  palette indices and an explicit transparent index. No antialiasing,
  fractional coordinates/alpha, unauthorized colours, or interpolation.
  Reference images and interface overlays are not the artwork.
- The artist may simplify, exaggerate, omit or reposition reference features
  to improve readability. Faithful resizing is a baseline, not the objective.
- The deterministic engine owns the canonical grid. Treat AI output as
  untrusted proposed data; validate bounds, palette, selection, locks,
  revision and batch size before applying. Reject an entire invalid batch;
  no partial mutation. Keep manual edits reversible, reviewed and protected.
- Do not build an arbitrary shell-execution endpoint or give the runtime
  artist access to the general development workspace, unrelated accounts,
  user files/secrets or network services. Development Codex and the
  embedded artist are different roles and must not share a broad session.
- Do not modify TRACERR or other companion projects as part of PIXERR.
  Read and pin the relevant source revision; check provenance and reuse
  permissions before copying code/assets. Preserve original test fixtures.
- PIXERR is a public repository: never commit private photos, personal
  screenshots, authentication material, local paths/addresses, session IDs,
  raw transcripts, credentials, or unapproved third-party art. Use original
  synthetic fixtures and keep local experiments private by default.

## Orchestration (Tokebako)

- Primary owns scope, integration, acceptance, verification and Git. Prefer
  direct tools for reads, builds, tests and simple changes; only primary
  delegates when an independent task justifies the cost.
- Default historical preset: GPT-5.6 Luna / low, project-local explorer,
  worker and reviewer, at most two open subagent threads, nesting depth 1.
  Close threads after results; no redundant discovery or full transcript
  forks. Give each agent narrow paths, objective, exclusive write scope
  where needed, constraints and acceptance checks. Primary verifies the
  integrated result, never just a worker's reported result.
- Verify CLI/catalog, strict config, trust of the exact worktree and actual
  role discovery, V1 selection and enforced open-thread/depth limits using
  Tokebako's disposable mock procedure. If unsupported/unverified, work
  solo and document the limitation. Do not change global authentication,
  trust settings or model defaults silently or commit them.
- For genuinely difficult math, security, architecture or concurrency,
  hand off a concise problem to a separate solo session with delegation
  disabled; verify current CLI/model first. Historical Tokebako command:

  ```sh
  codex --strict-config -m gpt-6.2-astra -c 'model_reasoning_effort="high"' -c agents.enabled=false
  ```

  Return to the economical baseline when resolved. Artist inference quality
  is a separate research question; do not automatically choose the
  development model as the artist model or enable artist subagents.
- Record actual commands, tests, limitations, model versions, evidence,
  useful delegation, and next step in development.md. Distinguish
  deterministic, mock, live-model and human artistic evaluations.
- No uncontrolled model loops, costs, deployments, credential extraction,
  public listener, APK release, or unrelated feature expansion. Ask before
  expanding the authorized milestone. Preserve owner edits and integrate
  through ordinary non-destructive Git operations.

## Artifact handoff

- The owner requests that completed milestone artifacts be pushed to GitHub
  alongside code and documentation. Include reproducible, public-safe
  synthetic fixtures, validated proposals, native PNGs, integer previews
  and relevant evaluation summaries in ordinary milestone commits.
- Keep private references, unapproved third-party art, credentials and
  raw session data local. Publish only artifacts approved for this public
  repository.
