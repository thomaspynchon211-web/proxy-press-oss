"""Print Sheet Studio manifest and optional PDF page validation.

All page references address the ORIGINAL untouched Silhouette Card Maker PDF.
No page extraction, media transformation, bleed alterations, or scaling.
"""
from __future__ import annotations

import io
import json
import math
import os
from pathlib import Path
from PIL import Image

CARD_WIDTH_MM = 63
CARD_HEIGHT_MM = 88
BLEED_MM = 3
CARDS_PER_SHEET = 8
MANIFEST_VERSION = 1


def source_dimensions(data: bytes):
    # Pillow decodes just the header; no huge full-resolution raster allocation.
    with Image.open(io.BytesIO(data)) as picture:
        return picture.size


def source_dpi(width: int, height: int, has_bleed: bool) -> int:
    """Conservative effective source sampling density for a finished card.

    For full-bleed files, all original pixels cover 69 x 94 mm before 3mm crop.
    For unbleeded art, synthetic bleed adds no photographic detail, so use
    the original 63 x 88 mm face as the denominator.
    """
    w_mm = CARD_WIDTH_MM + (2 * BLEED_MM if has_bleed else 0)
    h_mm = CARD_HEIGHT_MM + (2 * BLEED_MM if has_bleed else 0)
    return int(round(min(width / (w_mm / 25.4), height / (h_mm / 25.4))))


def _file_stamp(pdf: Path):
    stat = pdf.stat()
    return {'bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns}


def count_pdf_pages_if_available(pdf: Path):
    """Optional independent verification; no additional dependency needed.

    The user's SCM environment may not have pypdf/PyMuPDF installed.
    In that case the engine's proven eight-up page count is recorded as an
    inference, never misrepresented as an independently checked fact.
    """
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(pdf)).pages)
    except ImportError:
        pass
    try:
        import fitz
        with fitz.open(str(pdf)) as document:
            return len(document)
    except ImportError:
        return None


def build_manifest(pdf: Path, cards: list[dict], artworks: dict, directory: Path):
    """Build only AFTER the SCM engine has completed its untouched PDF.

    `cards` is the validated, expanded printing sequence from server.validate_cards.
    `artworks` is either a cache keyed by (provider, ID, side), or a callable
    resolving one card at a time so large decks do not retain duplicate bytes.
    """
    if not pdf.is_file() or pdf.stat().st_size < 1000:
        raise ValueError('Cannot record a manifest for an absent or invalid PDF.')
    if not isinstance(cards, list) or not cards:
        raise ValueError('Cannot make a manifest for an empty deck.')
    page_cards = []
    sizes = {}
    for row in cards:
        key = (row['provider'], row['identifier'], row['side'])
        if key not in sizes:
            content, _ = artworks(row) if callable(artworks) else artworks[key]
            sizes[key] = source_dimensions(content)
            del content  # don't retain a second 100-card full-image cache
        width, height = sizes[key]
        has_bleed = row['provider'] == 'mpcfill' or bool(row['has_bleed'])
        dpi = source_dpi(width, height, has_bleed)
        for _ in range(row['quantity']):
            i = len(page_cards)
            page_cards.append({
                'position': i + 1, 'sheet': i // CARDS_PER_SHEET + 1,
                'slot': i % CARDS_PER_SHEET + 1,
                'name': row['name'], 'provider': row['provider'],
                'identifier': row['identifier'], 'side': row['side'],
                'source_width': width, 'source_height': height,
                'effective_dpi': dpi,
                'quality': 'low' if dpi < 300 else ('fair' if dpi < 600 else 'good'),
                'bleed_basis': 'original full bleed' if has_bleed else 'original unbleeded face',
            })
    sheet_count = (len(page_cards) + CARDS_PER_SHEET - 1) // CARDS_PER_SHEET
    pdf_pages = count_pdf_pages_if_available(pdf)
    if pdf_pages is not None and pdf_pages != sheet_count:
        raise ValueError(f'PDF page count mismatch: expected {sheet_count}, found {pdf_pages}. '
                         'No page-specific reprints will be enabled.')
    warnings = []
    for item in page_cards:
        if item['quality'] == 'low':
            warnings.append({'position': item['position'], 'sheet': item['sheet'],
                'name': item['name'], 'dpi': item['effective_dpi'], 'severity': 'low'})
        elif item['quality'] == 'fair':
            warnings.append({'position': item['position'], 'sheet': item['sheet'],
                'name': item['name'], 'dpi': item['effective_dpi'], 'severity': 'fair'})
    manifest = {
        'manifest_version': MANIFEST_VERSION, 'output': pdf.name,
        'source_pdf': _file_stamp(pdf), 'total_cards': len(page_cards),
        'total_sheets': sheet_count, 'page_count_verified': pdf_pages is not None,
        'cards': page_cards, 'warnings': warnings,
        'note': 'DPI measures input pixels, including AI-upscaled files; it cannot prove original image detail.'
    }
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (pdf.name + '.json')
    temp = directory / (pdf.name + '.tmp')
    try:
        temp.write_text(json.dumps(manifest, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return manifest


def read_manifest(pdf: Path, directory: Path):
    path = directory / (pdf.name + '.json')
    try:
        manifest = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError('No valid sheet map was saved for this PDF. Generate it again.') from exc
    if not isinstance(manifest, dict) or manifest.get('manifest_version') != MANIFEST_VERSION:
        raise ValueError('Incompatible sheet map; generate the PDF again.')
    if manifest.get('output') != pdf.name or manifest.get('source_pdf') != _file_stamp(pdf):
        raise ValueError('PDF changed since its sheet map was created. Generate it again.')
    if not isinstance(manifest.get('total_sheets'), int) or not (1 <= manifest['total_sheets'] <= 63):
        raise ValueError('Invalid sheet map.')
    if (not isinstance(manifest.get('cards'), list) or
        len(manifest['cards']) != manifest.get('total_cards') or
        (len(manifest['cards']) + 7) // 8 != manifest['total_sheets']):
        raise ValueError('Sheet map does not match its card sequence.')
    return manifest


def validate_sheet_number(page, page_count):
    if isinstance(page, bool) or not isinstance(page, int) or not 1 <= page <= page_count:
        raise ValueError(f'Choose a sheet number from 1 to {page_count}.')
    return page
