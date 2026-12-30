"""Use BOOKTACULAR_CMYK_PROFILE to test with a local print profile."""

import os
from pathlib import Path

import pytest

from booktacular.cmyk import main

pytest.importorskip("PIL", minversion="10.1")
pytest.importorskip("PIL._imagingcms")
Image = pytest.importorskip("PIL.Image")
ImageCms = pytest.importorskip("PIL.ImageCms")


@pytest.fixture
def profile():
    path = Path(os.environ.get(
        "BOOKTACULAR_CMYK_PROFILE",
        "/usr/share/color/icc/ghostscript/default_cmyk.icc",
    ))
    if not path.is_file():
        pytest.skip("set BOOKTACULAR_CMYK_PROFILE to a CMYK ICC file")
    return path


def test_convert_print_copy(tmp_path, profile):
    source = tmp_path / "page.1.jpg"
    image = Image.new("RGB", (12, 8), "red")
    exif = Image.Exif()
    exif[274] = 6  # 90 degrees clockwise
    image.save(source, dpi=(300, 150), exif=exif)
    original = source.read_bytes()
    dest = tmp_path / "print"
    args = ["--profile", str(profile), "--output-dir", str(dest), str(source)]
    assert main(args) == 0
    with Image.open(dest / "page.1.tif") as result:
        assert result.mode == "CMYK"
        assert result.size == (8, 12)
        assert result.info["dpi"] == pytest.approx((150, 300))
        assert result.info["icc_profile"] == profile.read_bytes()
        cyan, magenta, yellow, _ = result.getpixel((0, 0))
        assert magenta > cyan and yellow > cyan
    assert source.read_bytes() == original


def test_rotated_opaque_rgba_tiff(tmp_path, profile):
    source = tmp_path / "spread.tif"
    image = Image.new("RGBA", (30, 20), "white")
    image.paste("black", (0, 0, 9, 13))
    image.save(source, dpi=(120, 300), tiffinfo={274: 6})
    dest = tmp_path / "print"
    assert main(["--profile", str(profile), "--output-dir", str(dest),
                 str(source)]) == 0
    with Image.open(dest / source.name) as result:
        assert result.size == (20, 30)
        assert result.info["dpi"] == pytest.approx((300, 120))
        assert sum(result.getpixel((19, 0))) > sum(result.getpixel((0, 0)))


@pytest.mark.parametrize("suffix, unit, native_dpi, expected", [
    ("jpg", 2, None, (150, 300)),
    ("png", 3, None, (381, 762)),
    ("jpg", 2, (200, 100), (100, 200)),
])
def test_rotated_resolution(tmp_path, profile, suffix, unit, native_dpi, expected):
    source = tmp_path / ("page." + suffix)
    exif = Image.Exif()
    exif[274] = 6
    exif[282], exif[283], exif[296] = 300, 150, unit
    options = {"dpi": native_dpi} if native_dpi else {}
    Image.new("RGB", (12, 8)).save(source, exif=exif, **options)
    assert main(["--profile", str(profile), "--output-dir", str(tmp_path),
                 str(source)]) == 0
    with Image.open(tmp_path / "page.tif") as result:
        assert result.size == (8, 12)
        assert result.info["dpi"] == pytest.approx(expected)


def test_batch_skips_existing_and_transparent_files(tmp_path, profile, capsys):
    taken = tmp_path / "cover.tif"
    taken.write_bytes(b"existing")
    Image.new("RGB", (2, 1)).save(tmp_path / "cover.png")
    Image.new("RGBA", (2, 1), (1, 2, 3, 128)).save(tmp_path / "alpha.png")
    Image.new("RGB", (2, 1)).save(tmp_path / "map.png")
    inputs = [str(tmp_path / name)
              for name in ("cover.png", "alpha.png", "map.png")]
    args = ["--profile", str(profile), "--output-dir", str(tmp_path)]
    assert main(args + inputs) == 1
    errors = capsys.readouterr().err
    assert "cover.png" in errors and "alpha.png" in errors
    assert taken.read_bytes() == b"existing"
    assert not (tmp_path / "alpha.tif").exists()
    assert (tmp_path / "map.tif").is_file()


def test_reject_rgb_destination(tmp_path, capsys):
    profile = tmp_path / "rgb.icc"
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
    profile.write_bytes(srgb.tobytes())
    with pytest.raises(SystemExit) as exc:
        main(["--profile", str(profile), "--output-dir", str(tmp_path), "a.jpg"])
    assert exc.value.code == 2
    assert "CMYK" in capsys.readouterr().err
