"""Offline preparation only. No upload, payment, or source modification."""
import hashlib
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def prepare(source, output):
    source = Path(source).resolve()
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError("Use a new output directory")
    raw = source.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    with Image.open(source) as im:
        im.load()
        original_size = im.size
        icc = im.info.get("icc_profile")
        preview = im.convert("RGB")
        preview.thumbnail((700, 700), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", preview.size)
    draw = ImageDraw.Draw(overlay)
    font = ImageFont.load_default(size=max(18, preview.width // 8))
    draw.text((preview.width // 2, preview.height // 2), "SPÉCIMEN",
              font=font, anchor="mm", fill=(255,255,255,210),
              stroke_width=2, stroke_fill=(0,0,0,180))
    result = Image.alpha_composite(preview.convert("RGBA"), overlay).convert("RGB")
    output.mkdir(parents=True, exist_ok=False)
    dest = output / "constitution-specimen.png"
    result.save(dest, **({"icc_profile":icc} if icc else {}))
    assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
    manifest = {"sku":"constitution-poster-digital","master_sha256":digest,
                "master_bytes":len(raw),"master_dimensions":original_size,
                "specimen_sha256":hashlib.sha256(dest.read_bytes()).hexdigest(),
                "specimen_dimensions":result.size,"publication":False,
                "master_storage":"pending_private_storage"}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python prepare-specimen.py SOURCE NEW_OUTPUT_DIR")
    print(json.dumps(prepare(sys.argv[1], sys.argv[2]), indent=2))
