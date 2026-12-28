from __future__ import annotations
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image
from .bleed import with_synthetic_bleed
from .sheet_studio import build_manifest, count_pdf_pages_if_available

def main(argv=None):
    parser = argparse.ArgumentParser(description="Prepare local card artwork and an eight-up A4 PDF with Silhouette Card Maker.")
    parser.add_argument("--engine", required=True, type=Path, help="Path to a local Silhouette Card Maker checkout")
    parser.add_argument("--python", default=sys.executable, help="Python interpreter with the engine dependencies installed")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--has-bleed", action="store_true", help="All inputs include an existing 3 mm bleed")
    parser.add_argument("images", type=Path, nargs="+", help="Images in exact desired print order")
    args = parser.parse_args(argv)
    engine = args.engine.resolve()
    output = args.output.resolve()
    manifest_path = output.with_name(output.name + ".json")
    if not (engine / "create_pdf.py").is_file():
        parser.error("Engine directory must contain create_pdf.py")
    if output.suffix.lower() != ".pdf":
        parser.error("Output must be a PDF")
    if output.exists() or manifest_path.exists():
        parser.error("Output or manifest already exists; choose a different name")
    if len(args.images) > 504:
        parser.error("Maximum 504 cards")
    output.parent.mkdir(parents=True, exist_ok=True)
    rows, source_paths = [], {}
    with tempfile.TemporaryDirectory(prefix="proxy-press-") as tmp:
        root = Path(tmp)
        fronts, empty = root / "front", root / "empty"
        fronts.mkdir()
        empty.mkdir()
        for i, path in enumerate(args.images):
            data = path.read_bytes()
            if len(data) > 25 * 1024 * 1024:
                parser.error("A source image exceeds 25 MB")
            with Image.open(path) as im:
                if im.format not in {"PNG", "JPEG", "WEBP"}:
                    parser.error("Only PNG, JPEG and WebP are accepted")
                if args.has_bleed:
                    im.convert("RGB").save(fronts / f"{i+1:04d}.png")
            if not args.has_bleed:
                (fronts / f"{i+1:04d}.png").write_bytes(with_synthetic_bleed(data))
            key = ("local", str(i + 1), "front")
            rows.append(dict(provider=key[0], identifier=key[1], side=key[2],
                             name=path.stem, quantity=1, has_bleed=args.has_bleed))
            source_paths[key] = path.resolve()
        def artworks(row):
            key = (row["provider"], row["identifier"], row["side"])
            path = source_paths[key]
            return path.read_bytes(), path.suffix
        pdf = root / output.name
        subprocess.run([args.python, str(engine / "create_pdf.py"),
                        "--front_dir_path", str(fronts), "--double_sided_dir_path", str(empty),
                        "--back_dir_path", str(empty), "--paper_size", "a4",
                        "--registration", "3", "--only_fronts", "--crop", "3mm",
                        "--output_path", str(pdf)], cwd=engine, check=True, timeout=900)
        pages = count_pdf_pages_if_available(pdf)
        if pages is None:
            raise RuntimeError("Install pypdf to verify the output page count.")
        build_manifest(pdf, rows, artworks, root)
        # Build manifest after copying so the file stamp references the exact delivered PDF.
        # Exclusive creation prevents accidental overwrite.
        with output.open("xb") as target, pdf.open("rb") as source:
            shutil.copyfileobj(source, target)
        try:
            build_manifest(output, rows, artworks, output.parent)
        except Exception:
            output.unlink()
            raise
    print(f"Created {output.name}: {pages} sheet(s); quality and slot map: {manifest_path.name}")

if __name__ == "__main__":
    main()
