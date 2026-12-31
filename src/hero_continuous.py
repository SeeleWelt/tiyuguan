"""Continuous camera path from the campus down to the Go2 pass and back."""

import argparse
import json
import zipfile
from math import asin, atan2
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline, PchipInterpolator

import hero as h
import hero_chat as chat
import hero_patrol as dog
from hero import ease, gate

out = Path("首屏巡检长版")
root = dog.root
TOTAL = 1260
ROOF = 612
LOW = 831
TOP = LOW + 303
JOIN = TOTAL - 18
# Give the chat moves a little more time. Match the original camera speed at entry.
clock = CubicSpline(
    [189, 252, 518, ROOF], [6.3, 8.68, 19.75, 23.60], bc_type=((1, 1 / 30), (1, 1 / 30))
)


def tracker(i):
    info = json.loads((root / f"shot{i:03d}.json").read_text())
    look = np.array(info["look"])
    v = np.array(info["camera"]) - look
    distance = np.linalg.norm(v)
    dx, dy, dz = v / distance
    return np.array(
        [
            55 - look[1],
            1.26 + look[2],
            15 - look[0],
            atan2(-dy, -dx),
            asin(dz),
            distance,
            0,
            0.5,
            0.5,
            42 * 16 / (36 * 9),
        ]
    )


def measured(i):
    return np.array(chat.shot(float(clock(i)))[1:11])


def opening(i):
    return h.camera(h.period + (i - TOTAL) / 30)


def move(keys, first, last):
    # Cubic endpoint derivatives match the adjacent shots. Dolly speed is
    # interpolated in log distance to limit the change in apparent size.
    def pack(pose):
        q = np.array(pose, dtype=float)
        q[5] = np.log(q[5])
        return q

    def velocity(fn, i):
        if fn is near:
            step = 1 if i < LOW else -1
            return (pack(fn(i + step)) - pack(fn(i))) / step
        return (pack(fn(i + 1)) - pack(fn(i - 1))) * 0.5

    times = [k[0] for k in keys]
    return CubicSpline(
        times,
        [pack(row[1:]) for row in keys],
        bc_type=((1, velocity(first, times[0])), (1, velocity(last, times[-1]))),
    )


def near(i):
    return tracker(i - LOW)


def camera_paths():
    down = move(
        [
            [ROOF, *measured(ROOF)],
            [634, -73, 53, 14, 1.003, 0.71, 268, -0.012, 0.417, 0.505, 1.45],
            [664, -29, 25, 14, 0.965, 0.878, 268, 0, 0.40, 0.518, 1.47],
            [691, 19, 9, 15, 0.885, 0.995, 220, 0, 0.391, 0.51, 1.49],
            [719, 48, 4, 17, 0.832, 1.108, 140, 0, 0.437, 0.50, 1.64],
            [746, 54.6, 1.64, 19.3, 0.82, 1.164, 65, 0, 0.495, 0.5, 1.94],
            [LOW - 60, *near(LOW - 60)],
        ],
        measured,
        near,
    )
    up = move(
        [
            [TOP, *near(TOP)],
            [TOP + 21, 54.2, 2.5, 10, 1.33, 1.283, 105, 0, 0.5, 0.50, 1.91],
            [TOP + 45, 43, 6, 9, 0.82, 1.092, 285, 0, 0.5, 0.49, 1.65],
            [TOP + 70, 25, 10, 7, 0.31, 0.792, 575, 0, 0.5, 0.49, 1.42],
            [TOP + 91, 20, 9, 7, -0.028, 0.547, 823, 0, 0.5, 0.50, 1.338],
            [JOIN, *opening(JOIN)],
        ],
        near,
        opening,
    )
    return down, up


# Drop the canopy back into the same stadium while the camera is still moving.
phase = PchipInterpolator(
    [612, 623, 645, 666, 693, 741], [chat.shot(23.6)[0], 8.81, 8.12, 7.31, 6.72, 6.4]
)


def scene(i, down, up):
    if i < ROOF:
        return chat.shot(float(clock(i)))
    if i < LOW - 60:
        pose = down(i)
        pose[5] = np.exp(pose[5])
        return (
            float(phase(min(741, i))),
            *pose,
            ease(633, 664, i),
            gate(i, 655, 755, 30),
            0,
            0,
        )
    if i <= TOP:
        return (2.91, *near(i), 0, 0, 0, 0)
    pose = up(i)
    pose[5] = np.exp(pose[5])
    # Let the surface gradually resolve into the original blue particles.
    t = 13.32 + 0.88 * (i - TOP) / (JOIN - TOP)
    return (t, *pose, 0, 0, 0, 0)


def plates(indices, path):
    down, up = camera_paths()

    def exposure(i):
        # Integrate a short shutter in 3D before compositing the sharp annotations.
        spans = [(196, 278), (332, 400), (464, 539), (640, 771), (TOP, JOIN)]
        return 0.145 * max(gate(i, a, b, 9) for a, b in spans)

    times = []
    for i in indices:
        dt = exposure(i)
        times.extend([i - dt, i + dt] if dt else [i])
    stream = h.render(
        times, 1920, 1080, 25682138, lambda i: scene(i, down, up), bridge=True
    )
    with path.open("wb") as f:
        for i in indices:
            im = next(stream)
            if exposure(i):
                im = Image.blend(im, next(stream), 0.5)
            f.write(im.tobytes())
            if i % 30 == 0:
                print(i, flush=True)
        assert next(stream, None) is None
    if path.stat().st_size != len(indices) * 1920 * 1080 * 3:
        raise RuntimeError("Short camera render")


indices = list(range(189, LOW - 33)) + list(range(LOW + 256, JOIN))
cache = root / "continuous.rgb"


def compose():
    campus = h.readframes()
    data = np.memmap(cache, np.uint8, "r", shape=(len(indices), 1080, 1920, 3))
    index = {i: j for j, i in enumerate(indices)}
    turns = chat.dialogue()
    task = turns + [
        (
            19.05,
            23.91,
            20.42,
            "让机器狗沿主场跑道巡检。",
            ["前方有路锥，沿右侧绕行。", "检查足端接触和地面摩擦。"],
            ["主场跑道", "绕行路线"],
        )
    ]
    down, up = camera_paths()

    def frame(i):
        if i < 189 or i >= JOIN:
            j = i if i < 189 else i - TOTAL + h.frames
            return h.annotate(Image.fromarray(campus[j]), j / 30)
        if LOW <= i < LOW + 234:
            return dog.patrol(i - LOW)
        im = Image.fromarray(data[index[i]]) if i in index else None
        if LOW - 60 <= i <= TOP:
            j = i - LOW
            with Image.open(root / f"shot{j:03d}.png") as fg:
                if im is None:
                    assert fg.getchannel("A").getextrema() == (255, 255)
                    return fg.convert("RGB")
                blend = gate(j, -60, 303, 21)
                im.paste(fg, (0, 0), fg.getchannel("A").point(lambda x: x * blend))
                return im
        if i >= TOP:
            return im
        t = float(clock(i)) if i < ROOF else 23.6 + (i - ROOF) / 30
        if t < 24.06:
            s = scene(i, down, up)
            pose = s[1:11]
            stage = s[0]
            if t < 6.97:
                im = h.annotate(
                    im,
                    t,
                    None,
                    pose,
                    [(*obj[:5], min(obj[-1], 6.93)) for obj in h.features],
                )
            else:
                labels = h.annotate(
                    h.measure(im, stage, pose),
                    stage,
                    None,
                    pose,
                    chat.selections,
                    t,
                    chat.accents,
                )
                im = Image.blend(im, labels, ease(24.05, 23.62, t))
            return chat.panel(im, t, turns, 4)
        if 636 < i < 758:
            # Keep the fourth exchange on its own clock, fading in without replaying the third.
            t = 19.05 + (i - 636) * 0.041
            return Image.blend(im, chat.panel(im.copy(), t, task, 4), ease(636, 648, i))
        return im

    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--titles-only", action="store_true")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if not args.titles_only:
        plates(indices, cache)
    frame = compose()
    if args.preview:
        board = Image.new("RGB", (1600, 8 * 225))
        for j, i in enumerate(
            [
                589,
                614,
                633,
                647,
                657,
                665,
                681,
                693,
                709,
                729,
                746,
                767,
                771,
                778,
                783,
                790,
                797,
                813,
                829,
                960,
                1065,
                1093,
                1109,
                1119,
                1127,
                1134,
                1147,
                1164,
                1181,
                1201,
                1220,
                1242,
            ]
        ):
            board.paste(frame(i).resize((400, 225)), (400 * (j % 4), 225 * (j // 4)))
        board.save(root / "transitions.jpg", quality=95)
        return
    h.write_video(
        out,
        "体育馆-连续巡检-高清.mp4",
        (frame(i) for i in range(TOTAL)),
        [0, 87, 163, 308, 587, 698, 903, 982, 1022, 1222],
    )
    with zipfile.ZipFile(
        "体育馆连续巡检首屏网页.zip", "w", zipfile.ZIP_DEFLATED
    ) as bundle:
        for name in ["index.html", "hero.mp4", "poster.jpg"]:
            bundle.write(out / name, name)
        bundle.write("../数据/assets/robots/UNITREE-LICENSE.txt", "UNITREE-LICENSE.txt")


if __name__ == "__main__":
    main()
