"""Independently decode the published M2 PNGs and replay their approvals."""
from pathlib import Path
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pixerr.engine import apply, candidate, canonical, new_workspace, read_json, require
from pixerr.render import png
from scripts.m2_lab import baseline, digest, model_grid, receipt

ROOT = Path(__file__).resolve().parents[1] / "experiments" / "m2"


def main():
    settings = read_json(ROOT / "settings.json")
    palette = settings["palette"]
    artist = new_workspace(**settings)
    for label in ("A", "B", "C"):
        folder = ROOT / label
        state = new_workspace(**settings) if label == "A" else artist
        proposal = read_json(folder / "proposal.json")
        grid = candidate(state, proposal)
        if label == "A":
            require(grid == baseline(ROOT / "reference.png", palette), "baseline differs")
        else:
            require(grid == model_grid(read_json(folder / "artist-response.json"), state),
                    f"{label} response differs from validated cells")
        review = receipt(state, proposal, png(state, grid, 8))
        require(read_json(folder / "review.json") == review, f"{label} review differs")
        accepted = read_json(folder / "acceptance.json")
        require(accepted["review_sha256"] == digest(canonical(review).encode()),
                f"{label} approval differs")
        require(apply(state, proposal), f"{label} unchanged proposal")
        require(accepted["accepted_revision"] == state["revision"], f"{label} revision differs")
        for filename, scale in (("native.png", 1), ("preview-8x.png", 8)):
            path = folder / filename
            require(struct.unpack(">II", path.read_bytes()[16:24]) == (32 * scale, 32 * scale),
                    f"{label} {filename} dimensions differ")
            raw = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path),
                                  "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                                 capture_output=True, check=True).stdout
            expected = bytes(value for y in range(32 * scale) for x in range(32 * scale)
                             for value in palette[grid[y // scale][x // scale]])
            require(raw == expected, f"{label} {filename} decoded pixels differ")
        require(accepted["native_sha256"] == digest((folder / "native.png").read_bytes()),
                f"{label} native digest differs")
        require(review["preview_sha256"] == digest((folder / "preview-8x.png").read_bytes()),
                f"{label} preview digest differs")
        opaque = sum(index != 0 for row in grid for index in row)
        print(f"{label}: {len(proposal['cells'])} changed cells, {opaque} opaque pixels, exact native and 8x")
    print("All six artwork PNGs, proposals and review/acceptance records verified.")


if __name__ == "__main__":
    main()
