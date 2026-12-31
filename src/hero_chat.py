"""30-second cut. Join a new camera move to the particle master at two frame boundaries."""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.interpolate import CubicSpline, PchipInterpolator

import hero as h
from hero import ease, font, fps, gate

h.wide = h.particles = True
folder = Path("首屏对话")
cache = Path("build/chat.rgb")
start, stop, extra = 189, 732, 456
begin, end = start / fps, stop / fps
frames = h.frames + extra


# Keep both camera velocity and framing continuous at the edits.
def original(t):
    return h.camera(t if t < begin + 1 else t - extra / fps)


def speed(t):
    return (original(t + 0.001) - original(t - 0.001)) / 0.002


def key(t, x, y, z, yaw, pitch, distance, roll, u, v, focal):
    return [
        t,
        x,
        y,
        z,
        np.radians(yaw),
        np.radians(pitch),
        distance,
        np.radians(roll),
        u,
        v,
        focal,
    ]


keys = np.array(
    [
        [begin, *original(begin)],
        key(7.4, -10, 9, 8, 8, 38, 815, 0, 0.448, 0.533, 1.34),
        key(9.1, -83, 8, 10, 11, 47, 619, 0, 0.36, 0.518, 1.35),
        key(11.6, -86, 7, 9, 14, 54, 558, 0, 0.35, 0.515, 1.37),
        key(12.7, -58, 10, 7, 16, 53, 546, 0, 0.35, 0.514, 1.38),
        key(14.4, 4, 15, 8, 20, 46, 493, 0, 0.355, 0.53, 1.39),
        key(16.8, 10, 17, 10, 27, 37, 462, 0, 0.36, 0.541, 1.40),
        key(18.3, -6, 19, 11, 31, 34, 447, 0, 0.36, 0.548, 1.40),
        key(19.85, -69, 33, 14, 36, 41, 375, -0.7, 0.35, 0.52, 1.42),
        key(21.4, -78, 55, 14, 44, 45, 311, -1, 0.344, 0.495, 1.45),
        key(23.05, -78, 59, 14, 52, 42, 286, -1, 0.35, 0.49, 1.45),
        key(23.72, -78, 60, 14, 56, 39, 266, -1, 0.403, 0.501, 1.45),
        [end, *original(end)],
    ]
)
path = CubicSpline(
    keys[:, 0], keys[:, 1:], bc_type=((1, speed(begin)), (1, speed(end)))
)
dolly = PchipInterpolator(keys[:, 0], keys[:, 6])
clock = PchipInterpolator(
    [begin, 7.2, 8.1, 17.95, 19.1, 20.65, 21.55, 23.45, end],
    [begin, 6.62, 6.67, 6.79, 6.95, 7.72, 8.14, 8.63, 9.2],
)


def shot(t):
    pose = path(t)
    pose[5] = dolly(t)
    return (
        float(clock(t)),
        *pose,
        gate(t, 6.72, 22.15, 0.86),
        gate(t, 8.44, 12.53, 0.58),
        gate(t, 13.42, 18.91, 0.53),
        gate(t, 18.25, 22.04, 0.58),
    )


def plates():
    times = [i / fps for i in range(start, stop)]
    with cache.open("wb") as out:
        for i, im in enumerate(h.render(times, 1920, 1080, 25682138, shot)):
            out.write(im.tobytes())
            if i % 30 == 0:
                print(i, len(times), flush=True)


# Source records ground the three scripted exchanges. X follows the viewer's map.
blue = (70, 220, 255)
amber = (255, 186, 72)
accents = {16: blue, 12: amber, 2: blue, 4: amber}
anchors = {x[0]: x[1] for x in h.features}
selections = [
    (16, anchors[16], "训练场跑道", (-58, -115), 8.73, 12.26),
    (12, anchors[12], "主场跑道", (77, 113), 8.88, 12.26),
    (2, anchors[2], "西侧挑棚", (-103, -146), 13.81, 20.66),
    (4, anchors[4], "东侧挑棚", (72, -122), 13.95, 18.49),
]


def dialogue():
    scene = json.loads(Path("web/data/objects.json").read_text())["objects"]
    by_id = {obj["id"]: obj for obj in scene}
    tracks = [o for o in scene if "跑道" in o["name"]]
    roofs = [o for o in scene if "挑棚" in o["name"]]
    if {o["id"] for o in tracks} != {12, 16} or {o["id"] for o in roofs} != {2, 4}:
        raise ValueError("This move requires the stadium track and roof labels")
    if by_id[16]["hi"][0] >= by_id[12]["lo"][0]:
        raise ValueError("Check the training ground orientation")
    for roof, stand in [(2, 3), (4, 5)]:
        r, s = by_id[roof], by_id[stand]
        center = np.mean([s["lo"], s["hi"]], axis=0)
        if (
            not all(r["lo"][k] < center[k] < r["hi"][k] for k in (0, 2))
            or r["hi"][1] <= s["hi"][1]
        ):
            raise ValueError("Check canopy placement")
    span, width = [np.linalg.norm(np.subtract(a, b)) for a, b, *_ in h.spans]
    return [
        (
            7.18,
            12.05,
            8.55,
            "园区里有几条环形跑道？",
            [f"共 {len(tracks)} 条，主场和训练场各有一条。", "训练场在主场西侧。"],
            ["训练场跑道", "主场跑道"],
        ),
        (
            12.05,
            17.78,
            13.57,
            "主场哪些看台上方有挑棚？",
            [f"主场有 {len(roofs)} 座挑棚，分别位于", "西看台和东看台上方。"],
            ["西侧挑棚", "东侧挑棚"],
        ),
        (
            17.78,
            23.99,
            19.54,
            "查一下西侧挑棚的材质和尺寸。",
            [
                f"档案标注的材质是{by_id[2]['material']}。",
                f"跨度约为宽度的 {span / width:.2f} 倍。",
            ],
            [f"跨度  {span:.2f}", f"宽度  {width:.2f}"],
        ),
    ]


def panel(im, t, turns, steps=3):
    # A single quiet chat window remains in place as the selected geometry changes.
    opacity = gate(t, 7.02, 24.06, 0.49)
    if not opacity:
        return im
    w, hgt = 520, 398
    x, y = 1320 + round(34 * (1 - opacity)), 337
    base = im.crop((x, y, x + w, y + hgt)).filter(ImageFilter.GaussianBlur(20))
    base = Image.blend(base, Image.new("RGB", base.size, (9, 23, 39)), 0.88).convert(
        "RGBA"
    )
    draw = ImageDraw.Draw(base)

    def text(at, s, size, fill=h.white, face="medium", anchor="lm"):
        draw.text(at, s, font=font(face, size), fill=fill, anchor=anchor)

    def star(cx, cy, r):
        points = []
        for j in range(65):
            a = j * np.pi / 32
            points.append((cx + r * np.cos(a) ** 3, cy + r * np.sin(a) ** 3))
        draw.polygon(points, fill=blue)

    star(45, 46, 21)
    star(61, 30, 8)
    text((85, 45), "AI Chat", 30, face="bold")
    text((216, 46), "场景分析", 23, (181, 207, 223))
    draw.line((30, 87, w - 30, 87), fill=(69, 89, 106), width=1)
    idx = max([j for j, q in enumerate(turns) if t >= q[0]] or [0])
    for j in range(steps):
        left = 493 - 29 * (steps - j)
        draw.rounded_rectangle(
            (left, 43, left + 22, 47), 2, fill=blue if j == idx else (86, 112, 132)
        )
    startq, endq, reply, q, lines, chips = turns[idx]
    clean = base.copy()
    visibility = gate(t, startq, endq, 0.28)

    def typing(s, when, rate):
        length = max(0, min(len(s), int((t - when) * rate)))
        return s[:length] + ("▏" if 0 < length < len(s) else "")

    f = font("medium", 28)
    left = w - 30 - round(f.getlength(q)) - 42
    draw.rounded_rectangle((left, 115, w - 30, 177), 18, fill=(31, 102, 173))
    text((left + 20, 145), typing(q, startq, 13), 28)
    if t < reply:
        if t > startq + 0.75:
            for j in range(3):
                a = 41 + j * 19
                b = 234 - round(4 * np.sin(9 * t - j))
                draw.ellipse((a - 5, b - 5, a + 5, b + 5), fill=blue)
    else:
        for j, line in enumerate(lines):
            text((33, 228 + j * 44), typing(line, reply + j * 0.68, 22), 28)
    for j, label in enumerate(chips):
        when = reply + 0.84 + 0.18 * j if idx != 2 else [21, 21.83][j]
        reveal = ease(when, when + 0.32, t)
        if not reveal:
            continue
        prev = base.copy()
        left = 32 + 234 * j
        top = 319 + int(7 * (1 - reveal))
        color = blue if j == 0 or idx == 2 else amber
        draw.rounded_rectangle((left, top, left + 221, top + 49), 11, fill=(36, 56, 75))
        if idx == 2:
            text((left + 110, top + 24), label, 24, color, anchor="mm")
        else:
            draw.ellipse((left + 22, top + 18, left + 35, top + 31), fill=color)
            text((left + 49, top + 24), label, 24)
        base = Image.blend(prev, base, reveal)
        draw = ImageDraw.Draw(base)
    base = Image.blend(clean, base, visibility)
    mask = Image.new("L", base.size)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, w - 1, hgt - 1), 26, fill=round(255 * opacity)
    )
    ImageDraw.Draw(base).rounded_rectangle(
        (0, 0, w - 1, hgt - 1), 26, outline=(120, 151, 176), width=2
    )
    im.paste(base, (x, y), mask)
    return im


def compose(i, source, insert, turns, bounds=None):
    if not start <= i < stop:
        k = i if i < start else i - extra
        return h.annotate(
            h.measure(Image.fromarray(source[k]), k / fps), k / fps, bounds
        )
    t = i / fps
    s = shot(t)
    pose = s[1:11]
    phase = s[0]
    im = Image.fromarray(insert[i - start])
    if t < 6.97:
        # Remove the overview labels together before the first question.
        overview = [(*obj[:5], min(obj[-1], 6.93)) for obj in h.features]
        im = h.annotate(im, t, bounds, pose, overview)
    else:
        im = h.measure(im, phase, pose)
        im = h.annotate(im, phase, bounds, pose, selections, t, accents)
    return panel(im, t, turns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--titles-only",
        action="store_true",
        help="Use existing particle and dialogue plates",
    )
    parser.add_argument(
        "--preview", action="store_true", help="Check shot composition and chat timing"
    )
    args = parser.parse_args()
    turns = dialogue()
    if not args.titles_only:
        subprocess.run(
            [
                "clang++",
                "-std=c++17",
                "-O3",
                "-ffast-math",
                "src/hero.cpp",
                "-o",
                "build/hero",
            ],
            check=True,
        )
        if not Path("build/particles.rgb").exists():
            h.plates()
        plates()
    source = h.readframes()
    insert = np.memmap(
        cache, dtype="uint8", mode="r", shape=(stop - start, 1080, 1920, 3)
    )
    if args.preview:
        board = Image.new("RGB", (1440, 405 * 5))
        for j, t in enumerate(
            [6.64, 8.1, 10.7, 13.2, 15.75, 18.96, 20.65, 22.7, 23.89, 25.9]
        ):
            frame = compose(round(fps * t), source, insert, turns)
            board.paste(frame.resize((720, 405)), (720 * (j % 2), 405 * (j // 2)))
            frame.save(f"build/chat{j}.jpg", quality=94)
        board.save("build/chat-preview.jpg", quality=94)
    else:
        sequence = (compose(i, source, insert, turns) for i in range(frames))
        h.write_video(
            folder,
            "体育馆-AI对话-高清.mp4",
            sequence,
            [0, 87, 172, 321, 474, 675, 778, 849],
        )


if __name__ == "__main__":
    main()
