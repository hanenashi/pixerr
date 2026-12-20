"""Render the original reference, native sprites, and equal 8x previews."""
import base64
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1] / "experiments" / "m2"
LABELS = (("Reference", "Independent illustration"), ("A", "Area quantization"),
          ("B", "Live artist draft"), ("C", "Visual refinement"))


def embedded(path, x, y, size):
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return (f'<image x="{x}" y="{y}" width="{size}" height="{size}" '
            f'href="data:image/png;base64,{encoded}"/>')


def main():
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1168" height="440" '
             'viewBox="0 0 1168 440" xmlns:xlink="http://www.w3.org/1999/xlink">',
             '<rect width="1168" height="440" fill="#ebeae5"/>',
             '<g font-family="DejaVu Sans, sans-serif" fill="#28343b">']
    for i, (label, description) in enumerate(LABELS):
        x = 20 + i * 288
        parts.extend((f'<text x="{x}" y="31" font-size="20" font-weight="bold">{label}</text>',
                      f'<text x="{x}" y="51" font-size="13">{description}</text>',
                      f'<rect x="{x}" y="64" width="256" height="256" fill="#f9f7ef"/>'))
        if i == 0:
            parts.append(embedded(ROOT / "reference.png", x, 64, 256))
            parts.append(f'<text x="{x}" y="345" font-size="13">512 × 512 source</text>')
        else:
            parts.append(embedded(ROOT / label / "preview-8x.png", x, 64, 256))
            parts.append(f'<rect x="{x}" y="333" width="32" height="32" fill="#f9f7ef"/>')
            parts.append(embedded(ROOT / label / "native.png", x, 333, 32))
            parts.append(f'<text x="{x + 40}" y="354" font-size="13">32 × 32 native</text>')
    palette = json.loads((ROOT / "settings.json").read_text())["palette"]
    parts.append('<text x="20" y="405" font-size="14" font-weight="bold">Fixed palette</text>')
    for index, color in enumerate(palette):
        x = 162 + index * 75
        rgb = "".join(f"{channel:02x}" for channel in color[:3])
        fill = "#f9f7ef" if index == 0 else f"#{rgb}"
        parts.append(f'<rect x="{x}" y="380" width="42" height="42" fill="{fill}" stroke="#a9aaa6"/>')
        if index == 0:
            parts.append(f'<path d="M{x} 380 l42 42 M{x+42} 380 l-42 42" stroke="#b9b9b3"/>')
        parts.append(f'<text x="{x+48}" y="405" font-size="13">{"0123456789ABC"[index]}</text>')
    parts.append('</g></svg>')
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "comparison.svg"
        source.write_text("".join(parts).replace('href="data:', 'xlink:href="data:'))
        destination = ROOT / "comparison.png"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(source),
                        "-frames:v", "1", "-pix_fmt", "rgba", str(destination)], check=True)


if __name__ == "__main__":
    main()
