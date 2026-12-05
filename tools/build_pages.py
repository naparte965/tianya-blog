"""Build a lossless GitHub Pages bundle without changing source book files.

Only the deployment bundle is optimized: byte-identical images are deduplicated,
book/search data is converted to gzip JSON, and the reader decompresses it on demand.
Run: python3 tools/build_pages.py --output /path/to/empty-directory
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import shutil
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
CATALOG_PREFIX = "window.TianyaCatalog = ("
LIMIT = 950_000_000  # Leave headroom under the published-site limit.


def read_catalog():
    text = (SITE / "assets/catalog.js").read_text(encoding="utf-8").strip()
    if not text.startswith(CATALOG_PREFIX) or not text.endswith(");"):
        raise ValueError("Unexpected catalog format")
    return json.loads(text[len(CATALOG_PREFIX):-2])


def read_payload(path, prefix):
    text = path.read_text(encoding="utf-8").strip()
    if not text.startswith(prefix) or not text.endswith(");"):
        raise ValueError(f"Unexpected data wrapper: {path}")
    return json.loads(text[len(prefix):-2])


def remap_images(value, mapping):
    if isinstance(value, list):
        for item in value:
            remap_images(item, mapping)
    elif isinstance(value, dict):
        if value.get("src", "").startswith("assets/media/"):
            value["src"] = mapping[value["src"]]
        for item in value.values():
            if isinstance(item, (list, dict)):
                remap_images(item, mapping)


def write_gzip(path, value):
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))


def build(output):
    output = output.resolve()
    if output == SITE or SITE in output.parents:
        raise ValueError("Output must be outside the source site directory")
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Output directory must be empty; existing files are never removed")
    books = read_catalog()
    assets = output / "assets"
    assets.mkdir()
    for name in ("reader.css", "reader.js"):
        shutil.copy2(SITE / "assets" / name, assets / name)
    html = (SITE / "index.html").read_text(encoding="utf-8")
    html = html.replace('  <script defer src="assets/reader.js"></script>',
                        '  <script>window.TianyaDeployment = {compressed: true};</script>\n'
                        '  <script defer src="assets/reader.js"></script>')
    if "window.TianyaDeployment" not in html:
        raise ValueError("Reader script marker is missing")
    (output / "index.html").write_text(html, encoding="utf-8")
    (output / ".nojekyll").write_text("\n", encoding="utf-8")

    mapping = {}
    hashes = set()
    image_bytes = 0
    for source in sorted((SITE / "assets/media").rglob("*")):
        if not source.is_file() or source.name.startswith("."):
            continue
        data = source.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        target = f"assets/media/shared/{digest}{source.suffix.lower()}"
        mapping[source.relative_to(SITE).as_posix()] = target
        if target not in hashes:
            dest = output / target
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            image_bytes += len(data)
            hashes.add(target)

    chunks = 0
    indexes = 0
    for book in books:
        ident = book["id"]
        quoted = json.dumps(ident, ensure_ascii=False)
        for n in range(book["chunkCount"]):
            source = SITE / f"assets/books/{ident}/{n}.js"
            payload = read_payload(source, f"window.Tianya.chunk({quoted},{n},")
            remap_images(payload, mapping)
            write_gzip(output / f"assets/books/{ident}/{n}.json.gz", payload)
            chunks += 1
        if book.get("searchIndex"):
            source = SITE / book["searchIndex"]
            payload = read_payload(source, f"window.Tianya.searchIndex({quoted},")
            target = book["searchIndex"].removesuffix(".js") + ".json.gz"
            write_gzip(output / target, payload)
            book["searchIndex"] = target
            indexes += 1
    catalog = json.dumps(books, ensure_ascii=False, separators=(",", ":"))
    (assets / "catalog.js").write_text(CATALOG_PREFIX + catalog + ");\n", encoding="utf-8")
    size = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
    if size > LIMIT:
        raise ValueError(f"Deployment bundle is {size:,} bytes, above safety limit {LIMIT:,}")
    print(json.dumps({"versions": len(books), "chunks": chunks, "search_indexes": indexes,
                      "unique_images": len(hashes), "image_bytes": image_bytes,
                      "site_bytes": size, "site_MiB": round(size / 1048576, 1)}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.output)
