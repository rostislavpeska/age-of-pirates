"""Shrink tracked UI PNGs using Pillow, NumPy, SciPy, Node and a local sharp installation."""
import argparse
import base64
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, uniform_filter

ROOT = Path(__file__).resolve().parents[2]

# Keep one encoder alive. Raw RGBA bypasses embedded colour profiles.
ENCODER = """
const sharp = require(process.argv[1]);
sharp.concurrency(1);
sharp.cache(false);
(async () => {
  for await (const line of require('readline').createInterface({input: process.stdin})) {
    const [width,height,colours,data] = JSON.parse(line);
    const png = await sharp(Buffer.from(data,'base64'), {raw:{width,height,channels:4}})
      .png({palette:true, colours, effort:4, compressionLevel:9, dither:1}).toBuffer();
    console.log(png.toString('base64'));
  }
})().catch(err => { console.error(err); process.exit(1); });
"""


def exclusion(path, image, stock, pending):
    key = path.lower()
    if key in pending:
        return "pending deletion"
    if key in stock:
        return "stock"
    if re.search(r"_mat[a-z]_|normal|mask", key):
        return "texture"
    if image.mode in ("P", "PA"):
        return "palette"
    if "random_map" not in Path(key).parts and image.convert("RGBA").getextrema()[3][0] != 255:
        return "player colour"


def kind(path, size):
    """The rules a picture follows. A ship portrait is mostly smooth water, where ordered dots show as grain."""
    parts = Path(path.lower()).parts
    if "random_map" in parts:
        return "loading" if size[0] >= 2048 else "maps"
    return "ships" if "naval" in parts and min(size) >= 200 else "icons"


def quiet(rgb):
    """Where the picture is a soft slope, steep or not, without any drawing: the ground and the glow. Rings and dots show there."""
    v = rgb.astype(np.float32)
    rough = np.abs(v - gaussian_filter(v, (1.2, 1.2, 0))).max(-1)
    return uniform_filter((rough <= 1).astype(np.float32), 3) > .99


def glowing(a, group):
    """An opaque portrait with a soft ground: at least a tenth of it is slope that is not one flat colour."""
    if group != "icons" or min(a.shape[:2]) < 200 or a[:, :, 3].min() != 255:
        return False
    still = quiet(a[:, :, :3])
    return still.mean() > .1 and len(np.unique(a[:, :, :3][still], axis=0)) > 16


def metrics(a, b, group="icons"):
    if a.shape != b.shape:
        return {"failure": "dimensions"}
    alpha = a[:, :, 3]
    change = np.abs(alpha.astype(np.int16) - b[:, :, 3])
    soft = (alpha > 0) & (alpha < 255)
    errors = change[soft]
    peak = int(change.max())
    rank = -1 - errors.size//100
    p99 = int(np.partition(errors, rank)[rank]) if errors.size else 0
    result = dict(alpha=peak, alpha99=p99)
    if np.any(change[~soft]) or peak > 20 or p99 > 8:
        return dict(result, failure="alpha")

    def blocks(v):
        rows = np.add.reduceat(v, np.arange(0, len(v), 16), axis=0)
        return np.add.reduceat(rows, np.arange(0, v.shape[1], 16), axis=1)

    size = blocks(np.ones(alpha.shape, np.float32))
    worst = np.zeros_like(size)
    mse = np.zeros(3)
    aa = alpha.astype(np.float32)
    ba = b[:, :, 3].astype(np.float32)
    for k, paper in enumerate((205, 180, 140)):
        black = (a[:, :, k] * aa - b[:, :, k] * ba) / 255
        for j, ground in enumerate((0, paper, 255) if peak else (0,)):
            delta = black + (ba-aa) * (ground/255) if ground else black
            mse[j] += np.mean(delta * delta, dtype=np.float64) / 3
            np.maximum(worst, np.abs(blocks(delta)) / size, out=worst)
    psnr = 10 * math.log10(65025 / max(mse)) if max(mse) else None
    high = float(np.partition(worst.ravel(), -1-worst.size//1000)[-1-worst.size//1000])
    y, x = np.unravel_index(worst.argmax(), worst.shape)
    result.update(psnr=psnr, block=float(worst.max()), block999=high, xy=[int(x)*16,int(y)*16])
    if group == "glow":
        still = quiet(a[:, :, :3])
        result["ground"] = int(np.abs(a[:, :, :3].astype(np.int16) - b[:, :, :3])[still].max(initial=0))
        if result["ground"] > 1:
            return dict(result, failure="rings in the ground")
    if psnr is not None and psnr < {"loading":38,"maps":36,"icons":34,"ships":44,"glow":38}[group]:
        result["failure"] = "PSNR"
    elif high > 3 or worst.max() > (3 if group in ("icons","ships","glow") else 6):
        result["failure"] = "block"
    return result


def encode(image, level=6):
    out = io.BytesIO()
    image.save(out, format="PNG", compress_level=level)
    return out.getvalue()


def smooth(rgb, step=4):
    """Nearest colour in steps, without dots: at most half a step off, flat stays flat, black and white stay exact."""
    out = np.minimum(255, (rgb.astype(np.int16) + step//2)//step*step)
    out[rgb==255] = 255
    return out.astype(np.uint8)


def quantize(rgb, count, encoder):
    # Pack each alpha class independently. Pad only the final scanline.
    width = min(len(rgb), 1024)
    data = np.resize(rgb, ((len(rgb)+width-1)//width, width, 3))
    if count == 1:
        return np.zeros(len(rgb), np.uint8), np.rint(rgb.mean(axis=0))[None].astype(np.uint8)
    if len(rgb) < 50000 or encoder is None or count & (count-1):
        image = Image.fromarray(data).quantize(count)
    else:
        raw = base64.b64encode(Image.fromarray(data).convert("RGBA").tobytes()).decode()
        encoder.stdin.write((json.dumps([width,len(data),count,raw])+"\n").encode())
        encoder.stdin.flush()
        image = Image.open(io.BytesIO(base64.b64decode(encoder.stdout.readline())))
    idx = np.asarray(image).ravel()[:len(rgb)]
    return idx, np.array(image.getpalette(), np.uint8).reshape(-1,3)[:int(idx.max())+1]


def split(a, budget, encoder):
    # Reserve separate endpoints. Each soft interval spans at most 16 levels.
    alpha = a[:,:,3].ravel()
    rgb = a[:,:,:3].reshape(-1,3)
    labels = (alpha.astype(np.uint16)+15)//16
    labels[alpha==255] = 17
    counts = np.bincount(labels, minlength=18)
    weights = counts[1:17] ** .65 * np.arange(1,17)
    slots = np.ones(18, int)
    slots[17] = budget
    if weights.sum():
        slots[1:17] += ((239-budget)*weights/weights.sum()).astype(int)
    pixels = np.zeros(len(alpha),np.uint8)
    edge = (alpha>0) & (alpha<255)
    hidden = rgb[edge].mean(axis=0).round().astype(int) if edge.any() else [255]*3
    palette = [[*hidden,0]]
    for label in np.flatnonzero(counts[1:])+1:
        loc = np.flatnonzero(labels==label)
        idx, colours = quantize(rgb[loc], int(slots[label]), encoder)
        pixels[loc] = idx + len(palette)
        opacity = 255
        if label != 17:
            values = alpha[loc]
            low = max(16*(label-1)+1, int(values.max())-8)
            opacity = int(np.clip(round(values.mean()), low, int(values.min())+8))
        palette.extend([*c,opacity] for c in colours)
    image = Image.frombytes("P", (a.shape[1],a.shape[0]), pixels.tobytes())
    image.putpalette(bytes(np.array(palette,np.uint8)[:,:3]))
    image.info["transparency"] = bytes(c[3] for c in palette)
    return encode(image)


def indexed(a, encoder):
    """256 colours by libimagequant (sharp): the first cleanup made its opaque icons and portraits this way."""
    raw = base64.b64encode(a.tobytes()).decode()
    encoder.stdin.write((json.dumps([a.shape[1],a.shape[0],256,raw])+"\n").encode())
    encoder.stdin.flush()
    return base64.b64decode(encoder.stdout.readline())


def candidates(a, group, encoder):
    alpha = a[:,:,3]
    if group == "ships":
        yield "smooth-4", encode(Image.fromarray(smooth(a[:,:,:3])), level=9)
        return
    if group == "glow":
        rgb = a[:,:,:3]
        still = quiet(rgb)[:,:,None]
        yield "lossless", encode(Image.fromarray(rgb), level=9)
        for step in (4, 6):
            yield f"ground-{step}", encode(Image.fromarray(np.where(still, rgb, smooth(rgb, step))), level=9)
        return
    if group == "icons" and encoder is not None and alpha.min() == 255:
        yield "palette-256", indexed(a, encoder)
    if group != "icons":
        for budget in ((192, 128) if np.mean(alpha==255) > .5 else (24, 48)):
            yield f"split-{budget}", split(a, budget, encoder)
    clear = alpha == 0
    rgb = a[:,:,:3].copy()
    if clear.any() and not clear.all():
        nearest = distance_transform_edt(clear, return_distances=False, return_indices=True)
        rgb[clear] = rgb[tuple(nearest[:,clear])]
    def truecolour(colour):
        return encode(Image.fromarray(colour if alpha.min()==255 else np.dstack((colour,alpha))))
    yield "lossless", truecolour(rgb)
    # Centre ordered rounding around zero, with exact black and white.
    tile = np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]])
    noise = np.tile(tile, (len(a)//4+1,a.shape[1]//4+1))[:len(a),:a.shape[1]]
    for step in (8, 5):
        offset = (19 + 6*np.arange(16)[:, None]) * step
        levels = (np.arange(256)[None, :]*128 + offset) // (128*step)
        lut = np.minimum(255, levels*step).astype(np.uint8)
        lut[:,255] = 255
        yield f"round-{step}", truecolour(lut[noise[:,:,None],rgb])


def process(path, stock, pending, encoder, write):
    file = ROOT / path
    source = file.read_bytes()
    image = Image.open(io.BytesIO(source))
    record = dict(path=path, before=len(source), after=len(source), size=image.size,
                  profile="icc_profile" in image.info, gamma="gamma" in image.info)
    reason = exclusion(path, image, stock, pending)
    if reason:
        return dict(record, reason=reason)
    group = kind(path, image.size)
    a = np.asarray(image.convert("RGBA"))
    if glowing(a, group):
        group = "glow"
    best = source
    trials = {}
    record.update(group=group, trials=trials, method="original")
    for name,png in candidates(a,group,encoder):
        stats = metrics(a,np.asarray(Image.open(io.BytesIO(png)).convert("RGBA")),group)
        trials[name] = dict(stats, bytes=len(png))
        if len(png)*10 > len(source)*9:
            trials[name].setdefault("failure","saving")
        if "failure" not in trials[name] and len(png)<len(best):
            record.update(method=name,after=len(png),**stats)
            best = png
    if write and best is not source:
        tmp = file.with_suffix(".png.tmp")
        with tmp.open("xb") as out:
            out.write(best)
        os.replace(tmp,file)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    parser.add_argument("files", nargs="*", help="Only these PNGs: the everyday route for new or changed pictures")
    parser.add_argument("--sharp", required=True, type=Path)
    parser.add_argument("--original", type=Path, help="Stock path list (JSON), whole-mod pass")
    parser.add_argument("--final-list", type=Path, help="Grouped deletion list (JSON), whole-mod pass")
    parser.add_argument("--previous", type=Path, help="Restrict to first-round alpha, block and PSNR refusals")
    parser.add_argument("--group", choices=["maps", "other"])
    args = parser.parse_args()
    if not args.files and not (args.original and args.final_list):
        parser.error("name the pictures, or give --original and --final-list for the whole-mod pass")
    stock, pending = set(), set()
    if args.original:
        stock = {p.lower() for p in json.loads(args.original.read_text(encoding="utf-8-sig"))}
    if args.final_list:
        groups = json.loads(args.final_list.read_text(encoding="utf-8-sig"))["groups"]
        pending = {p.lower() for p in groups["Interface pictures"]}
    previous = None
    if args.previous:
        previous = {r["path"]: r["before"] for r in json.loads(args.previous.read_text(encoding="utf-8-sig"))
                    if r["reason"] in ("alpha", "block", "PSNR")}
    if args.files:
        named = [Path(f).resolve() for f in args.files]
        paths = [(f.relative_to(ROOT) if f.is_relative_to(ROOT) else f).as_posix() for f in named]
    else:
        paths = subprocess.check_output(["git", "ls-files", "-z", "data/wpfg"], cwd=ROOT).decode().split("\0")
    with subprocess.Popen(["node", "-e", ENCODER, str(args.sharp.resolve())],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          env=dict(os.environ, OMP_NUM_THREADS="1")) as encoder:
        for path in paths:
            if not path.lower().endswith(".png"):
                continue
            if previous is not None and previous.get(path) != (ROOT / path).stat().st_size:
                continue
            if args.group and ("random_map" in Path(path.lower()).parts) != (args.group == "maps"):
                continue
            print(json.dumps(process(path, stock, pending, encoder, args.write)), flush=True)


if __name__ == "__main__":
    main()
