"""Local synthetic bleed preparation extracted from Proxy Press."""
import io
from PIL import Image

def with_synthetic_bleed(data: bytes) -> bytes:
    """Pad full-card (no-bleed) artwork outward by exactly 3mm on every edge.

    The unchanged Silhouette Card Maker --crop 3mm trims that artificial ring,
    preserving the source card face and preventing crop-off of the title or text.
    MPCFill images already contain print bleed and must NOT go through here.
    """
    with Image.open(io.BytesIO(data)) as original:
        image = original.convert('RGB')
        w, h = image.size
        pad_x = max(1, round(w * 3 / 63))
        pad_y = max(1, round(h * 3 / 88))
        output = Image.new('RGB', (w + pad_x * 2, h + pad_y * 2))
        output.paste(image, (pad_x, pad_y))
        left = image.crop((0, 0, 1, h)).resize((pad_x, h))
        right = image.crop((w-1, 0, w, h)).resize((pad_x, h))
        top = image.crop((0, 0, w, 1)).resize((w, pad_y))
        bottom = image.crop((0, h-1, w, h)).resize((w, pad_y))
        output.paste(left, (0, pad_y))
        output.paste(right, (pad_x+w, pad_y))
        output.paste(top, (pad_x, 0))
        output.paste(bottom, (pad_x, pad_y+h))
        for corner, px, py in [(image.getpixel((0, 0)), 0, 0),
                               (image.getpixel((w-1, 0)), pad_x+w, 0),
                               (image.getpixel((0, h-1)), 0, pad_y+h),
                               (image.getpixel((w-1, h-1)), pad_x+w, pad_y+h)]:
            output.paste(corner, (px, py, px+pad_x, py+pad_y))
        out = io.BytesIO()
        output.save(out, 'PNG', optimize=True)
        return out.getvalue()
