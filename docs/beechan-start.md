# First handoff — Beechan

Start a fresh Codex session in the PIXERR repository after safely updating
the local checkout. Review the exact-worktree trust and strict config
before relying on the roles. Suggested prompt for the owner to send:

> Read AGENTS.md, brainstorm.md, development.md and the Tokebako
> knowhow.md linked there. We are starting PIXERR as a sibling of TRACERR:
> an AI-assisted *genuine* pixel art editor where the artist may bend
> reference shapes to fit an actual grid but can only submit valid,
> palette-indexed pixel operations. Implement only M0 and M1.
>
> First inspect Git state, existing tooling, local Codex version/catalog,
> Python/PNG tooling and pinned TRACERR code. Validate this project's
> Tokebako config, roles, V1 cap/depth and solo path using a disposable
> mock harness if available; if enforcement isn't verified use solo and
> report why. No live-model calls for orchestration testing. Don't change
> TRACERR, user-level configuration, secrets or unrelated projects.
>
> Then design and build the smallest headless Python indexed-grid
> workspace/validator/renderer/CLI for 32x32 (with an extensible small
> bounded format), using synthetic fixtures and mock artist proposals.
> Native PNG must contain only palette colours/transparency; integer
> nearest-neighbour enlarged preview must have uniform pixel blocks
> with no smoothing. Validate all edits atomically against coordinates,
> allowed palette, revision, protected/selected cells and size limits.
> Preview before accept/reject; accepted edits undo/redo exactly.
>
> Write deterministic tests including invalid mixed batches, stale
> proposals, malformed/oversized input, region/lock checks, undo/redo,
> transparent colour values, exact exported pixel and preview checks.
> Demonstrate a synthetic candidate and describe the observed result.
> Prefer the standard library and existing PNG tooling; ask before
> system changes. Keep local/private references, logs and credentials
> out of this public repo. Do not treat AI commands as arbitrary shell.
>
> Use Tokebako's economical direct workflow and narrow delegation only
> if it earns the cost. Document commands, actual evidence, limitations,
> files and next steps in development.md. Commit/push in normal small
> non-destructive commits if authorized by me. Stop once M0+M1 are
> verified or report the blocker. Do not start live inference (M2),
> an Android port, MCP server, remote service or GUI yet. Propose the
> exact first bounded artistic comparison and ask me before spending
> model allowance on it.

The main research question is whether the AI can deliberately compose an
image with real cells and improve it through visual feedback. The first
milestone creates the measurement instrument; it must not claim that
artistic question is answered until the actual experiment.
