"""Build the 30 s patrol variant from the two stadium passes and a Go2 Cycles pass."""

import argparse
import json
import zipfile
from math import asin, atan2
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import hero as h
import hero_chat as chat
from hero import ease, font, gate

root = Path("build/go2")
folder = Path("首屏巡检")
start = 600
length = 234
end = start + length
meta = [json.loads((root / f"shot{i:03d}.json").read_text()) for i in range(length)]


def background(i):
    data = meta[i]
    cam = np.array(data["camera"])
    look = np.array(data["look"])
    # Blender X points along the east straight, Y toward the infield and Z up.
    dx, dy, dz = (cam - look) / np.linalg.norm(cam - look)
    x, y, z = look
    return (
        2.91,
        55 - y,
        1.26 + z,
        15 - x,
        atan2(-dy, -dx),
        asin(dz),
        np.linalg.norm(cam - look),
        0,
        0.5,
        0.5,
        42 * 16 / (36 * 9),
        0,
        0,
        0,
        0,
    )


def stadium():
    ids = list(range(100, 226))
    for i, frame in enumerate(h.render(ids, 960, 540, 12800000, background), 100):
        frame.save(root / f"view{i:03d}.jpg", quality=95)


# Cut from the isolated canopy back to a descending view of the east straight.
def approach(i):
    u = i / 100
    yaw = 0.39 + 0.34 * u
    return (
        2.91,
        18 + 37 * ease(-0.17, 0.95, u),
        3,
        14,
        yaw,
        0.68 + 0.46 * u,
        315 - 271 * u,
        0,
        0.36 + 0.14 * ease(0.67, 1, u),
        0.52,
        1.44,
        1,
        1 - ease(0.56, 0.97, u),
        0,
        0,
    )


def outro():
    # Use fractional time for each frame of the rising particle shot.
    times = [(387 + j * (33 / 50)) / 30 for j in range(50)]
    with (root / "outro.rgb").open("wb") as file:
        for frame in h.render(times, 1920, 1080, 25682138):
            file.write(frame.tobytes())


def descent():
    with (root / "approach.rgb").open("wb") as file:
        for frame in h.render(range(100), 1920, 1080, 12800000, approach):
            file.write(frame.tobytes())


# The material editor lists density, static friction and kinetic friction in that order.
track = next(
    o
    for o in json.loads(Path("web/data/objects.json").read_text())["objects"]
    if o["id"] == 12
)
mu = float(
    next(
        row
        for row in Path("web/physics.js").read_text().splitlines()
        if row.strip().startswith(track["material"] + ":")
    ).split(",")[1]
)


def tag(im, point, at, lines, a, color=chat.blue):
    if a <= 0:
        return
    x, y = map(round, point[:2])
    left, top = map(round, at)
    width = max(round(font("medium", 28).getlength(line)) for line in lines) + 44
    height = 24 + len(lines) * 39
    assert 15 < left and left + width < 1905 and 15 < top and top + height < 1065
    ink = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(ink)

    def tint(c, amt=1):
        return (*c, round(255 * amt * a))

    side = left if x < left else left + width
    mid = top + height // 2
    line = [(x, y), (side + (-30 if x < left else 30), mid), (side, mid)]
    d.line(line, fill=tint((11, 26, 45), 0.5), width=4)
    d.line(line, fill=tint(h.white), width=2)
    d.ellipse(
        (x - 7, y - 7, x + 7, y + 7),
        fill=tint(color),
        outline=tint((12, 28, 41)),
        width=2,
    )
    d.rounded_rectangle(
        (left, top, left + width, top + height),
        12,
        fill=tint((7, 22, 38), 0.88),
        outline=tint((183, 213, 231), 0.8),
    )
    for j, line in enumerate(lines):
        d.text(
            (left + 22, top + 31 + 39 * j),
            line,
            font=font("medium", 28),
            fill=tint(color if j else h.white),
            anchor="lm",
        )
    im.paste(ink, (0, 0), ink)


def support(im, i):
    # Foot lights are taken from the IK stance schedule, never inferred from pixels.
    a = gate(i, 116, 220, 12)
    if not a:
        return
    box = Image.new("RGBA", (325, 191))
    d = ImageDraw.Draw(box)
    d.rounded_rectangle(
        (0, 0, 324, 190), 17, fill=(7, 22, 38, 224), outline=(180, 212, 241, 184)
    )
    d.text((24, 20), "足端接触", font=font("medium", 27), fill=h.white)
    for k, (uv, stance, xyz) in enumerate(meta[i]["feet"]):
        x = 38 + (k % 2) * 136
        y = 82 + (k // 2) * 40
        d.ellipse(
            (x - 10, y - 10, x + 10, y + 10),
            outline=chat.blue,
            width=2,
            fill=chat.blue if stance else None,
        )
        d.text(
            (x + 22, y),
            ["左前", "右前", "左后", "右后"][k],
            font=font("medium", 23),
            anchor="lm",
            fill=h.white if stance else (162, 180, 198),
        )
    d.text(
        (24, 160),
        "实心为支撑足",
        font=font("reg", 20),
        anchor="lm",
        fill=(184, 209, 225),
    )
    im.paste(box, (1490, 128), box.getchannel("A").point(lambda x: x * a))


def patrol(i):
    info = meta[i]
    fg = Image.open(root / f"shot{i:03d}.png")
    if 100 <= i <= 225:
        im = (
            Image.open(root / f"view{i:03d}.jpg")
            .filter(ImageFilter.GaussianBlur(4.5))
            .resize(fg.size)
        )
        im.paste(fg, (0, 0), fg)
    else:
        im = fg.convert("RGB")
    tag(
        im, info["body"], (240, 226), ["Go2 四足机器人", "对角步态"], gate(i, 6, 92, 10)
    )
    tag(
        im,
        info["ground"],
        (1430, 720),
        ["塑胶跑道", f"静摩擦系数  {mu:.2f}"],
        gate(i, 11, 92, 10),
    )
    cx, cy = info["cone"][:2]
    tag(
        im,
        (cx, cy),
        (cx - 333, cy - 42),
        ["路锥  ·  右侧绕行"],
        gate(i, 48, 101, 8),
        chat.amber,
    )
    support(im, i)
    # Planar point-mass approximation, constant longitudinal velocity. |F| / N = |a| / g.
    x, y = info["x"], info["y"]
    acc = abs(y * (4 * x * x / 1.06**4 - 2 / 1.06**2) * 0.76**2)
    tag(
        im,
        (info["body"][0] - 128, info["body"][1] - 20),
        (115, 65),
        [
            f"横向加速度  {acc:.2f} m/s²",
            f"所需摩擦系数  {acc / 9.81:.2f}",
            f"地面静摩擦系数  {mu:.2f}",
        ],
        gate(i, 102, 175, 9),
    )
    tag(
        im,
        (info["body"][0] + 125, info["body"][1]),
        (1450, 556),
        ["巡检路线", "已绕过路锥"],
        gate(i, 173, 222, 9),
    )
    return im


def build_frames():
    original = h.readframes()
    returning = np.memmap(root / "outro.rgb", np.uint8, "r", shape=(50, 1080, 1920, 3))
    inserts = np.memmap(
        chat.cache, np.uint8, "r", shape=(chat.stop - chat.start, 1080, 1920, 3)
    )
    dive = np.memmap(root / "approach.rgb", np.uint8, "r", shape=(100, 1080, 1920, 3))
    turns = chat.dialogue()
    task = turns + [
        (
            19.05,
            23.91,
            20.52,
            "让机器狗沿主场跑道巡检。",
            ["前方有路锥，沿右侧绕行。", "检查足端接触和地面摩擦。"],
            ["主场跑道", "绕行路线"],
        )
    ]

    def frame(i):
        if i < 500:
            # Only the discussion is tightened. Keep the original opening and loop at 30 fps.
            k = i if i < 189 else 189 + (i - 189) * (722 - 189) / (500 - 189)
            a = int(k)
            u = k - a
            if i < 189:
                return chat.compose(a, original, inserts, turns)
            t = k / 30
            s = chat.shot(t)
            pose = s[1:11]
            phase = s[0]
            im = Image.blend(
                Image.fromarray(inserts[a - 189]), Image.fromarray(inserts[a - 188]), u
            )
            if t < 6.97:
                im = h.annotate(
                    im,
                    t,
                    None,
                    pose,
                    [(*obj[:5], min(obj[-1], 6.93)) for obj in h.features],
                )
            else:
                im = h.measure(im, phase, pose)
                im = h.annotate(im, phase, None, pose, chat.selections, t, chat.accents)
            return chat.panel(im, t, turns, 4)
        if i < start:
            j = i - 500
            im = Image.fromarray(dive[j])
            t = 19.05 + j * 0.053
            return chat.panel(im, t, task, 4)
        if i < end:
            j = i - start
            im = patrol(j)
            if j >= 218:
                k = 379 + j - 218
                im = Image.blend(
                    im,
                    Image.fromarray(original[k] if k < 387 else returning[k - 387]),
                    ease(218, 234, j),
                )
            return im
        return Image.fromarray(returning[i - 826] if i < 876 else original[i - 456])

    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--titles-only", action="store_true")
    args = parser.parse_args()
    if not args.titles_only:
        stadium()
        descent()
        outro()
    frame = build_frames()
    if args.preview:
        board = Image.new("RGB", (1440, 6 * 405))
        for j, i in enumerate(
            [478, 562, 615, 659, 683, 715, 737, 756, 782, 806, 825, 842]
        ):
            im = frame(i)
            im.save(root / f"check{i}.jpg", quality=93)
            board.paste(im.resize((720, 405)), (j % 2 * 720, j // 2 * 405))
        board.save(root / "preview.jpg", quality=94)
        return
    h.write_video(
        folder,
        "体育馆-机器狗巡检-高清.mp4",
        (frame(i) for i in range(900)),
        [0, 162, 263, 478, 562, 670, 786, 866],
    )
    with zipfile.ZipFile(
        "体育馆机器狗巡检首屏网页.zip", "w", zipfile.ZIP_DEFLATED
    ) as z:
        for name in ["index.html", "hero.mp4", "poster.jpg"]:
            z.write(folder / name, name)
        z.write("../数据/assets/robots/UNITREE-LICENSE.txt", "UNITREE-LICENSE.txt")


if __name__ == "__main__":
    main()
