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

## Create, Refine and Lab (L2D)

- **Create** starts a fresh setup. Import a source or open **Reuse saved
  reference** to copy a saved experiment's frame and settings. Pick a
  profile, adjust size and the editable instructions, then inspect the
  preview. Custom is the neutral default. Version-one profiles are
  Character portrait (32, 12 colours, Freehand, freedom), Faithful portrait
  (32, 12, Guided, match), Sprite/icon (16, 8, Freehand, freedom), Retro
  illustration (32, 12, Hybrid, match), and Landscape/scene (64, 16,
  Hybrid, match). They use existing source-derived palette selection and
  framing, with artistic directions visible and editable. Reset to profile
  explicitly regenerates the suggested palette. Advanced setup exposes
  the existing palette editor, locks, eyedropper, M2 preset and framing.
  Saved experiments retain their own exact settings. Saving a new setup
  does not call an artist.
- **Refine** opens the selected manual experiment, prioritizing the next
  direction and refinement action. Review the selected accepted version,
  its framed reference and the exact resolved settings. Choose an older
  or unaccepted candidate in History and explicitly **Fork & accept
  reviewed candidate** to branch from its verified historical proposal.
  Batch results have the same explicit branch action. Older accepted
  history needed for that proposal is preserved in a manual fork.
  The next draft or refinement requires its own authorization.
- **Lab** opens question-driven batch preparation and saved batches.
  See the batch section below. All three paths share the same existing
  private store and single artist slot. Navigating does not run jobs.

Compact manual and batch artwork views default to 2×. At 1× each
native artwork pixel occupies one CSS layout pixel (physical device
pixel ratio varies). Use larger integer inspection zoom, grid overlays
and pan when needed. Gallery thumbnails remain at 1× or 2×; tap to
inspect at the selected scale, pin another candidate, then **Back to
gallery** to restore the previous position. Light, dark and checkerboard
backdrops affect the display only. Filters and advanced matrix controls
are expandable.

## Manage and clear references

During Create, **Clear reference** removes the selected upload, temporary
framed source, source-derived palette and baseline preview while retaining
the experiment name, profile, size and directions. A replacement can be
chosen immediately. In-flight setup responses cannot restore the cleared
image.

Open **Manage** to search saved experiments and batches. Select individual
records or **Select visible**, then confirm **Delete selected records
forever**. Whole-record deletion removes the saved reference and all
artifacts in that record. Independently saved copies/forks and downloaded
ZIPs remain separate.

Use **Jobs** to inspect numbered thumbnails and select individual job
results. Accepted manual history is protected because later revisions
depend on it; delete the full experiment to remove that history. For
stopped batches, dispatched results can be pruned individually. Pruning
removes artwork, proposals, notes and evaluations while retaining the
frozen plan and minimal dispatch/usage accounting as a pruned entry.
Deleting an entire batch removes its plan and reference. Removing a
remaining-job plan disables replay from its parent. Active records
cannot be deleted. Refresh to update their status after jobs finish.

Permanent deletion requires explicit confirmation. There is no Lab trash
or undo for deletion. Minimal operation IDs are retained for pruned manual
jobs to prevent duplicate dispatch. Any interrupted committed cleanup is
finished on next server startup.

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

Open **Lab** from the header after unlocking the same private Lab.
Create and Refine remain accessible from the header.

1. Select a saved reference experiment and a research question, then
   **Prepare question preset**. Compare strategies, palettes, available
   model/effort pairs, resolutions or owner-entered directions. Each
   starts with one varied axis, four repeats and fixed other settings.
   Missing model alternatives or directions require explicit edits.
   Compare palettes uses the existing M2 palette alongside source colours.
   Custom opens the full editable matrix. **Full starter comparison** or
   the advanced matrix's **24-job starter** loads its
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
9. Select **Export for review (ZIP)** to download the private ZIP with manifest, reports, contact sheet,
   validated grids, proposals, exact native/8× PNGs and ratings. Reference
   inclusion is opt-in. Keep personal exports local.

The [synthetic mock batch demonstration](../experiments/lab-l2c/README.md)
shows the full starter batch and phone/desktop review.

## Review export schema v2

Export for review (ZIP) is available in manual experiments and batches.
It captures all recorded attempts at one snapshot under the private
store lock, regardless of filtering, favourites or blind mode. Full
exports reveal condition labels. Reference inclusion is unchecked by
default; enabling it adds only the normalized metadata-stripped
`source.png` received by the artist, separately from contact sheets.
Omitting it limits likeness evaluation. Review privately before manually
sharing with ChatGPT or another reviewer.

| File | Contents |
|---|---|
| `README.md` | Human-readable question, settings, counts, wall time, usage totals, group summary and map |
| `manifest.json` | Export version 2, snapshot timestamp, original plan or experiment, exact prompts, attempts, provenance, report rows, counts, file SHA-256 hashes |
| `report.csv` | One row per actual attempt; stable order/ID, axes, status, nullable usage, ratings, comments and artifact references |
| `groups.json` | Group sample counts, outcomes, timing spread, usage and rating summaries |
| `contact-sheet.png`, `contact-sheet.svg` | Numbered common-2× overview including baseline controls and all attempts |
| `contact-sheets/page-*.png`, `index.json` | Paginated overview and exact artwork coordinates, scale, labels and IDs |
| `candidates/<id>-{1x,8x}.png`, `-grid.json` | Every successful candidate's exact engine PNGs and indexed grid |
| `baselines/<condition>-{1x,8x}.png`, `-grid.json` | Batch condition controls |
| `baseline-*`, `accepted-*`, `experiment.json` | Manual controls, accepted grid and preserved historical experiment record |
| `source.png` | Opt-in framed reference |

The CSV's old duplicate `palette` column is now `palette_name` for
the condition and `rating_palette` for its evaluation. Other rating
columns use `rating_` prefixes; manual ratings have `manual_rating`.
`palette_id` identifies the named variant, `condition_id` the
size/palette pairing, and `prompt_id` is the zero-based direction index.
`order` matches the displayed revealed candidate number. `manifest_ref`
identifies the corresponding zero-based attempt/job array element.
Provider usage fields are separate numeric nullable columns, with known
and unknown counts in the manifest. Cache/reasoning subfields are not
summed into invented prices. Formula-like free text gets a leading
apostrophe in CSV for spreadsheet use; JSON retains the exact values,
including newlines and quotes. Invalid/failed/interrupted attempts
retain metadata and have blank artwork paths. Prior records without
some provenance or usage retain those missing values.

The contact sheets are review artifacts, rendered locally from exact
2× engine PNGs using the installed FFmpeg SVG decoder. The index maps
each card to native artwork, and sheet labels match revealed gallery
numbers. Full labels are stored in the index even if shortened on a
tile. SHA-256 values cover every archive member except the manifest
itself. The existing 64-job ceilings and 16 MiB record limits remain;
rendering is paginated, with at most 24 entries per detail sheet.
Original binaries, approval nonces, access tokens, authenticated
sessions and raw CLI logs are excluded. Live model outputs are not
guaranteed reproducible.

Offline verification (no Lab connection):
```sh
python3 scripts/verify_review_zip.py path/to/review.zip
```

See [L2D synthetic review bundles](../experiments/lab-l2d/README.md).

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
