# Using PIXERR Lab on Beechan and Teneichan

The Lab is a local Python browser workbench. It runs on Beechan, with
Teneichan accessing its loopback port over the existing authenticated
SSH route. The browser never connects to a Codex service directly.

## Start and stop

From a private Beechan shell:

```sh
cd ~/GIT/pixerr
python3 -m pixerr.lab
```

This starts the mock-only workbench at **http://127.0.0.1:8796/**.
To make the live artist available as an owner-controlled option, start
with `python3 -m pixerr.lab --enable-live`. That option runs the
credential-free loopback preflight against the allowlisted models before
enabling any live button. The UI starts in mock mode in either case.

The server uses Python's standard library HTTP server, the installed
GdkPixbuf Python GI bindings (PNG/JPEG/WebP decoding and EXIF orientation)
and FFmpeg (area averaging and verification). The installed Codex CLI
and supported auth are needed for live inference. No system installation
was required on Beechan.

For a manually managed terminal session that remains open when the SSH
client disconnects:

```sh
tmux new-session -s pixerr-lab -c ~/GIT/pixerr
python3 -m pixerr.lab --enable-live
```

Detach with Ctrl+b, d. Reattach with `tmux attach -t pixerr-lab`.
Stop with Ctrl+C in the server terminal; the server cancels an active
job during graceful shutdown. An interrupted job is marked failed when
reopened. There is no automatic restart or persistent service.
Avoid abruptly killing the server during a live job: a forceful OS kill
can prevent graceful cancellation of its child process.

## Open on Teneichan

1. Keep the server running on Beechan.
2. In a separate Termux session on Teneichan, open the authenticated
   SSH tunnel using the existing Overture `beechan` host alias.

   ```sh
   ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8796:127.0.0.1:8796 beechan
   ```

3. Keep that SSH session open. In another private Termux session,
   retrieve the locally generated Lab access token:

   ```sh
   ssh beechan 'cd ~/GIT/pixerr && python3 -m pixerr.lab --show-token'
   ```

   Paste the token only into the Lab unlock form. It is stored locally
   with mode 0600 and should stay out of chat, URLs, bookmarks and Git.
4. Open **http://127.0.0.1:8796/** in the phone browser. The URL is the
   phone's loopback endpoint, forwarded by SSH to Beechan. Use the same
   port at both ends because the server checks the request Host/Origin.
5. Close the SSH tunnel with Ctrl+C when finished. If the Lab stops,
   start it on Beechan again and unlock the browser.

The actual Teneichan SSH route was tested with a disposable Lab on
port 8797 and the ready-to-test Lab on port 8796, both returning HTTP 200
through the Termux loopback tunnel. The mobile layout itself was verified in a 390px Playwright viewport;
physical-device browser interaction is left for the owner's test.

## Research workflow

- Select an original PNG, JPEG or WebP (8 MiB, up to 4096 pixels per side);
  use the bird example for a public-safe trial. Choose 16, 32 or 64 px.
  The Lab suggests 12 opaque colours (or your remembered count) from
  the normalized frame and updates the offline baseline live. Adjust
  the count from 4–16, edit colours, lock swatches and regenerate.
  Manual colour edits lock automatically. Use the reference eyedropper
  to replace an unlocked swatch or add a locked sample. Select 512 px
  sample zoom and pan for detailed sampling on the phone. The transparent
  entry is fixed. If a sparse source has fewer than four available
  colours, add explicit manual colours until the palette is valid.
  The M2 preset is an explicit choice; unlock swatches first.
- Create an experiment. The server keeps the original privately and
  decodes/orients it into a 512×512 transparent padded frame with metadata
  stripped. Source and target bounds are displayed. Both baseline and
  artist use the same framed source. Settings are fixed for the
  experiment; use New experiment for a different setup, or Duplicate
  settings to reuse the framed source and recorded palette/locks in a
  new experiment. Setup previews never create experiments or model jobs.
- Choose Freehand (reference only), Guided (reference plus exact
  baseline grid and 8× preview, retain recognizable pose and proportions),
  or Hybrid (same baseline input, allow reshaping). Generate a mock draft
  to exercise the chosen strategy without inferred art. The baseline
  is only an input hypothesis; each response is converted to changed-cell
  data against the current canonical revision. The simulator verifies
  handling without artistic quality claims.
  Use the review panel to accept or reject the preview; the digest is
  visible in the review details. Change the zoom to 1× for native size
  or higher integer scales. Grid and selection overlays are UI-only.
- Select the current accepted version in History, add art direction,
  and Refine. Numeric rectangle selection is inclusive, with zero-based
  coordinates. The validator rejects the entire patch if a changed
  cell lies outside the selected region or inside a lock. The immutable
  job selection is included in the review binding. Previous accepted
  versions remain viewable and downloadable in history; refinement
  advances from the current accepted version.
- Choose Live only if the startup preflight passed and the installed
  CLI catalog/auth are available. Choose a supported model/effort,
  read the intended upload warning and explicitly check draft or
  accepted-version refinement consent, as appropriate.
  Each button press starts at most one bounded Codex invocation.
  The application performs no automatic repairs or retries. Codex itself
  may perform protocol retries within that invocation; reported token
  counts are the available CLI evidence. No price or quota estimate is
  supplied. The code-mode host is deliberately disabled for the artist,
  so its fail-closed warning is expected. The development Codex session
  uses its separate validated Tokebako configuration.
- Cancel an active job if needed. Only one job can run at once per Lab
  storage root. Reopening or refreshing the browser restores job status
  without launching another job. Failed, cancelled, stale or rejected
  candidates leave accepted pixels unchanged.
- Save candidate ratings and comments in History. Export downloads a ZIP
  of experiment metadata, proposals, review/acceptance records and PNGs.
  The normalized source is included only with the explicit source
  checkbox; the original binary upload, access token, raw CLI logs and
  Codex session identifiers are excluded. Review exports before sharing
  because instructions, notes and artwork can also be personal.

## Batch Lab (L2C)

Open **Batch Lab** from the header after unlocking the same private Lab.
Manual Lab remains accessible from the header.

1. Select a saved reference experiment. **24-job starter** loads its
   12-colour source-derived palette plus the M2 retro palette, 32×32,
   Freehand/Guided/Hybrid, Sol/medium, one direction and four repeats.
   **12-job single palette** uses just the source-derived palette.
   These buttons prepare editable proposals. A reference with fewer than
   12 distinct source colours needs a custom plan or another reference.
2. Edit the axes, named palette entries and locks, directions, repeats,
   per-job timeout and total deadline. Add the saved experiment palette
   for a targeted comparison. The displayed product must fit the server
   ceiling (64 by default; CLI option `--batch-cap`).
3. Choose Mock or Live, then **Preview frozen plan**. Inspect the framed
   source, baselines, exact settings, shuffled dispatch order and digest.
   Live uses the existing one-shot restricted artist adapter. The reference
   and art directions are sent for each invocation. Guided/Hybrid also
   send the exact condition baseline grid and its 8× preview. Returned usage
   may be unavailable; the 45-second-per-job estimate is illustrative.
4. For Live, explicitly check approval and press **Launch frozen batch**.
   One consumed approval covers the exact plan, attempt count and limits.
   Changing settings requires preparing a new plan. An expired approval
   can be refreshed for the same frozen plan and current authenticated
   session. No live request is sent during plan preparation.
5. Results arrive sequentially, even if the browser closes. A batch shares
   the global artist slot with manual jobs. Cancel requests termination
   and ends the remaining queue. Invalid output and timeouts are recorded;
   provider/auth/quota/safety failure halts. Interrupted or consumed
   attempts are never automatically replayed. **Prepare remaining jobs**
   produces a new frozen plan of only unstarted attempts; review and
   approve it separately. Timeout termination includes process cleanup.
6. Filter the gallery by strategy, palette, size, model/effort, direction
   or repeat. Select candidates and pin one for comparison at a common
   integer zoom, with each relevant baseline and the reference. Toggle
   grid lines as desired. Blind ratings use a stable shuffled order and
   hide condition labels until reveal. The browser still has authenticated
   access to the plan; colours and styles can be recognizable.
7. Rate recognizability, readable shapes, palette clusters and appeal
   independently, or leave them unrated. Save/edit comments and favourites.
   Group statistics show sample counts, failures, timing spread, reported
   usage and rating summaries. Unknown usage stays unknown.
8. Reveal a successful candidate and select **Fork & accept reviewed
   candidate** to explicitly create a separate experiment at accepted
   revision one, with the reviewed grid and parent provenance. Subsequent
   refinement uses that exact accepted seed and needs its own live consent.
   Batch completion never automatically accepts artwork.
9. Download the private ZIP with manifest, reports, contact sheet,
   validated grids, proposals, exact native/8× PNGs and ratings. Reference
   inclusion is opt-in. Keep personal exports local.

The [synthetic mock batch demonstration](../experiments/lab-l2c/README.md)
shows the full starter batch and phone/desktop review.

## Storage and boundaries

Default storage is `runs/lab/`, ignored by Git and mode 0700.
Use `--storage PATH` to create a separate private Lab root. One server
holds a process lock for that root. There is a 64-job limit per experiment
and a 16 MiB state-record limit. Start a new experiment for more work.
Batch records are stored separately under the private root in `.batches/`.
All accepted grid and job history changes are atomically recorded under
the server lock. A candidate is immutable for approval purposes: the
server revalidates its revision, scoped constraints and proposal, checks
the canonical review digest and compares exact preview and native bytes.

The local HTTP endpoint checks Host, uses a generated access secret,
an HttpOnly SameSite=Strict session cookie and same-origin plus custom
header checks for mutation. There is no CORS access, remote image fetch,
user path selection, tool endpoint or publicly bound listener. The
private machine account and storage are trusted. This is a personal
research prototype intended for the loopback SSH tunnel, without a
public multi-user security model. Arbitrary rectangular canvas sizes,
crop editing, preprocessing alternatives, freehand drawing, cross-experiment
bundle importing and persistent artist sessions remain future work.

## Verification

```sh
python3 -m unittest discover -s tests -v
python3 scripts/m2_verify.py
python3 -m pixerr.lab_preflight
```

These commands use deterministic or loopback mock inference only. The
public-safe [L2 demonstration](../experiments/lab-l2/README.md) contains
the synthetic reference, palette and strategy screenshots, equal-size
comparison and a reviewed mock export. The original [L1 demonstration](../experiments/lab-demo/README.md) remains available.
