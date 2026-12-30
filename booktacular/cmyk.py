"""Prepare RGB illustrations for print without modifying the sources."""

import argparse
from functools import lru_cache
from io import BytesIO
from math import isfinite
from pathlib import Path
import sys

try:
    from PIL import Image, ImageCms, ImageOps, features
except ImportError:
    ImageCms = None


def _image_dpi(image):
    """Prefer physical JFIF or native resolution over EXIF metadata."""
    if image.format == "JPEG":
        # Without JFIF units, Pillow can report EXIF XResolution for both axes.
        unit = image.info.get("jfif_unit")
        density = image.info.get("jfif_density")
        if unit in (1, 2) and density and min(density) > 0:
            return tuple(d * (2.54 if unit == 2 else 1) for d in density)
    elif image.info.get("dpi"):
        return image.info["dpi"]

    exif = image.getexif()
    unit = exif.get(296)  # ResolutionUnit: inches or centimeters
    if unit in (2, 3):
        try:
            dpi = tuple(float(exif[tag]) * (2.54 if unit == 3 else 1) for tag in (282, 283))
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            return None
        if all(isfinite(d) and d > 0 for d in dpi):
            return dpi


def convert_image(source, output, transform_for, profile_bytes):
    """Convert one opaque image using the printer's CMYK ICC profile."""
    # Use a stream to avoid memory-mapping rotated TIFFs with the display size.
    with source.open("rb") as handle, Image.open(handle) as image:
        if getattr(image, "n_frames", 1) != 1:
            raise ValueError("expected a single image")
        if image.mode not in ("RGB", "RGBA"):
            raise ValueError("expected RGB input, got " + image.mode)
        dpi = _image_dpi(image)
        if dpi and image.getexif().get(274) in (5, 6, 7, 8):
            dpi = dpi[::-1]  # Transposing the image exchanges its axes.
        ImageOps.exif_transpose(image, in_place=True)
        if "transparency" in image.info or (
            image.mode == "RGBA" and image.getchannel("A").getextrema()[0] < 255
        ):
            raise ValueError("flatten transparency against a background first")

        transform = transform_for(image.info.get("icc_profile"))
        rgb = image if image.mode == "RGB" else image.convert("RGB")
        result = ImageCms.applyTransform(rgb, transform)

    # Exclusive creation also protects against two inputs with the same stem.
    stream = output.open("xb")
    try:
        with stream:
            options = {"dpi": dpi} if dpi else {}
            result.save(stream, "TIFF", icc_profile=profile_bytes, **options)
    except Exception:
        output.unlink()
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, type=Path,
                        help="CMYK ICC profile supplied by your printer")
    parser.add_argument("--output-dir", required=True, type=Path,
                        help="directory for new .tif files")
    parser.add_argument("images", type=Path, nargs="+", help="RGB images")
    args = parser.parse_args(argv)
    if ImageCms is None or not features.check_module("littlecms2"):
        parser.error("install booktacular[cmyk] with LittleCMS support")
    try:
        # LittleCMS can re-serialize tags during conversion. Embed the original.
        profile_bytes = args.profile.read_bytes()
        profile = ImageCms.getOpenProfile(BytesIO(profile_bytes))
        if profile.profile.xcolor_space.strip() != "CMYK":
            parser.error("the output profile must be CMYK")
        args.output_dir.mkdir(parents=True, exist_ok=True)
    except (ImageCms.PyCMSError, OSError) as exc:
        parser.error(str(exc))

    # Reuse the transform for illustrations exported with the same RGB profile.
    @lru_cache(maxsize=2)
    def transform_for(embedded):
        if embedded is None:
            origin = ImageCms.createProfile("sRGB")
        else:
            origin = ImageCms.getOpenProfile(BytesIO(embedded))
        return ImageCms.buildTransform(origin, profile, "RGB", "CMYK")

    status = 0
    for source in args.images:
        output = args.output_dir / (source.stem + ".tif")
        try:
            convert_image(source, output, transform_for, profile_bytes)
        except (ImageCms.PyCMSError, Image.DecompressionBombError,
                OSError, ValueError) as exc:
            print("{}: {}".format(source, exc), file=sys.stderr)
            status = 1
        else:
            print(output)
    return status


if __name__ == "__main__":
    sys.exit(main())
