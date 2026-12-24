"""Offline stretch experiment. Run with python -m scripts.compare_ghs LINEAR AUTO MANUAL OUTPUT."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import tifffile

from aaaa_common.imgops import read_fits, write_fits, sky_mask_auto, mask_pixels


from aaaa_common.ghs import curve, stretch


def metrics(rgb, sky):
    a = rgb[:, ::5, ::5][:, sky[::5, ::5]]
    lum = a.mean(0)
    sat = np.ptp(a, axis=0) / np.maximum(a.max(0), 1e-8)
    noise = np.diff(rgb.mean(0)[::8], axis=1)
    valid = sky[::8, 1:] & sky[::8, :-1]
    return dict(sky_percentiles=np.percentile(lum, [10, 50, 90]).tolist(),
                saturation=float(np.median(sat[lum > .01])),
                bright_saturation=float(np.median(sat[lum >= np.percentile(lum, 99)])),
                neighbor_difference=float(np.median(abs(noise[valid]))),
                black=int((rgb <= 0).sum()), white=int((rgb >= 1).sum()))


def compare(linear, auto, manual, output):
    output.mkdir(parents=True, exist_ok=False)
    rgb, header = read_fits(linear)
    if rgb.ndim != 3 or rgb.shape[0] != 3:
        raise ValueError("RGB FITS required")
    sky = mask_pixels(sky_mask_auto(rgb), *rgb.shape[1:])
    report = dict(sky_fraction=float(sky.mean()), linear=metrics(rgb, sky))
    board = Image.new("RGB", (1920, 1360), "#15191e")
    draw = ImageDraw.Draw(board)

    def add(i, name, data):
        if data.shape != rgb.shape:
            raise ValueError("Image dimensions differ")
        stats = report[name] = metrics(data, sky)
        x, y = 960*(i % 2), 680*(i // 2)
        pixels = np.moveaxis(data[:, ::-1], 0, -1)
        preview = Image.fromarray((pixels.clip(0, 1)*255+.5).astype('uint8'))
        preview.thumbnail((960, 640), Image.Resampling.LANCZOS)
        board.paste(preview, (x, y+40))
        draw.text((x+12, y+9), name, fill="white", font_size=20)
        return stats

    baseline = tifffile.imread(auto)
    add(0, "Siril AutoStretch", np.moveaxis(baseline[::-1], -1, 0).astype('f') / 65535)
    del baseline
    for i, name in enumerate(["GHS RGB", "GHS Luminance"], 1):
        data, models = stretch(rgb, sky, i == 2)
        stats = add(i, name, data)
        stats["stages"] = models
        stats["new_clipped_channels"] = int((((data <= 0) | (data >= 1)) &
                                             (rgb > 0) & (rgb < 1)).sum())
        write_fits(output / ("rgb.fit" if i == 1 else "luminance.fit"), data, header.copy())
        del data
    add(3, "Manual reference (starless)", read_fits(manual)[0])
    board.save(output / "comparison.png")
    (output / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("linear", "auto", "manual", "output"):
        parser.add_argument(key, type=Path)
    compare(**vars(parser.parse_args()))

