# M1 laboratory

The workspace is an application-owned JSON file. Create it using settings
with width and height (1–64), a palette of 2–256 unique RGBA entries,
selection (null for unrestricted or a list of integer [x,y] cells), and
locked (a list of integer [x,y] cells). Index zero is [0,0,0,0]; all others
are opaque. Settings stay fixed for the workspace lifetime in M1.

A proposal has exactly three fields, for example:

```json
{"version":1,"base_revision":0,"cells":[[12,8,3],[13,8,3]]}
```

Each cell is [x,y,palette_index]. The batch can contain at most W×H unique
cells. JSON is bounded to 128 KiB, workspace reads to 2 MiB. Unknown fields,
duplicate JSON keys, nonfinite values, nonintegers (including booleans),
invalid coordinates, palette violations, locks, selection boundaries and
stale revisions fail the whole batch. Even writes of the existing colour
must respect lock and selection constraints.

`preview` validates the patch and writes a candidate PNG without changing
the workspace. Review the PNG and use `apply` to accept the same proposal
or `reject` to discard it. Rejection and cancellation are stateless:
discard the proposal file, or retain it as an audit artifact. A reject
command acknowledges a parseable proposal without applying it. Empty and
unchanged valid patches leave history and revision intact. A manual edit
uses the same patch format.

Each accepted change, undo or redo advances the revision monotonically;
returning to identical pixels never revives a stale proposal. A new edit
clears redo. History retains up to 32 grid snapshots per stack. Local
CLI operations on the same workspace serialize using a companion lock
file and atomic file replacement. Keep the lock file alongside the
workspace. The workspace is trusted local state; do not edit its history
by hand or allow external artists to modify it.

An explicit stale proposal and recovery example, after initializing a
fresh workspace using the README settings:

```sh
python3 -m pixerr mock runs/bird/workspace.json > runs/bird/stale.json
printf '%s\n' '{"version":1,"base_revision":0,"cells":[[0,0,1]]}' > runs/bird/manual.json
python3 -m pixerr apply runs/bird/workspace.json runs/bird/manual.json
python3 -m pixerr apply runs/bird/workspace.json runs/bird/stale.json
# Expected exit 1: stale revision.
python3 -m pixerr undo runs/bird/workspace.json
python3 -m pixerr mock runs/bird/workspace.json > runs/bird/refreshed.json
python3 -m pixerr apply runs/bird/workspace.json runs/bird/refreshed.json
```

PNG exports use 8-bit RGBA with exact palette values, including transparent
black, at native size or integer scale 1–16. No resampling library is
needed. Output files must be new. The CLI reports JSON on stdout and
validation errors as JSON on stderr with exit 1 (argument errors use
argparse). Run new experiments in ignored `runs/`, `local/` or `scratch/`.

The original mock bird is a deterministic ASCII cell pattern defined in
`pixerr/mock.py`. It intentionally exercises a compact silhouette, eye,
beak and colour clusters. Its fixture previews are synthetic examples,
with no reference photograph or model-generated input. M2 will evaluate
a separate reference and artist adapter after owner authorization.
