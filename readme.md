# Booktacular

- Edit Scribus sla project files.
- Make fillable SVG files such as from character sheet JSON files.
- Automate Scribus.
- Automate PDF utilities to make publishable documents and books:
  - pstill: convert to old PDX X/1-a format required by major print-on-demand publishers.
  - pdftoppm: Update book cover images at website resolution automatically from a high-dpi book cover.


## Examples
- [scripts](scripts) folder
- [booktacular/sheetfiller.py](booktacular/sheetfiller.py)\
  ![Character Sheet Filled](screenshot-sheetfiller.png)
- Hierosoft [e1p-character-sheet-for-pf2](https://github.com/Hierosoft/e1p-character-sheet-for-pf2): Efficient 1-Page Character Sheet for PF2 (Python-fillable form is pre-alpha)



## Prepare CMYK illustrations for print

Install the optional converter from the repository root and use the CMYK
ICC profile supplied by your printer. For example, to prepare two images
before placing them in Scribus, run

```sh
python3 -m pip install '.[cmyk]'
booktacular-cmyk --profile printer.icc --output-dir print cover.jpg map.png
```

This creates `print/cover.tif` and `print/map.tif`. The converter reads each
image's embedded RGB profile, assumes sRGB for untagged images, and embeds
the printer's profile in each CMYK TIFF (8 bits per channel). It applies
EXIF orientation and keeps the image resolution when available.

Use single-frame RGB images. Flatten transparency against the intended
background first. Existing files are never overwritten. If an image fails,
the command reports it, continues with the other images and exits nonzero.
This step leaves the source files and the [PDF workflow](doc/preflight.md)
unchanged.

## Related Projects
- Hierosoft [PrintableTabletopMappingKit](https://github.com/Hierosoft/PrintableTabletopMappingKit): Negative space drawing kit for Tiled Map Editor (3 layers, so you can simply draw the ground through the rock/wall and the grid will be uncovered; simple shapes are available too: symbolic benches, tables, circles for pillars, etc).
- Hierosoft [tabletopManualMiner](https://github.com/Hierosoft/tabletopManualMiner): Convert the SRD 5 rules PDF to metadata.