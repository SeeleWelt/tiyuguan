"""Render a silent, closed 14.8 s hero move from the segmented stadium."""

import argparse
import subprocess
from functools import lru_cache
from glob import glob
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import CubicSpline, PchipInterpolator

# t, target XYZ, azimuth, elevation, dolly, roll, principal point, focal / frame height
keys = np.array(
    [
        [0, 9, 18, 22, -69, 19, 286, -6, 0.638, 0.543, 1.19],
        [1.5, 9, 14, 14, -46, 29, 326, -3, 0.636, 0.535, 1.27],
        [3, 11, 10, 12, -26, 39, 367, 1, 0.628, 0.509, 1.36],
        [4.4, 11, 10, 12, -13, 48, 381, 2, 0.625, 0.50, 1.42],
        [6, 11, 10, 12, 3, 57, 423, 0, 0.636, 0.477, 1.48],
        [6.87, 11, 10, 12, 12, 57, 424, -1, 0.636, 0.477, 1.49],
        [7.3, 8, 12, 12, 17, 54, 412, -2, 0.636, 0.481, 1.49],
        [8.45, -60, 48, 14, 41, 38, 306, -4, 0.654, 0.51, 1.48],
        [9.3, -79, 61, 14, 56, 29, 273, -2, 0.657, 0.502, 1.46],
        [10.65, -80, 61, 12, 72, 30, 273, 2, 0.65, 0.50, 1.44],
        [11.35, -80, 61, 12, 82, 29, 276, 3, 0.65, 0.50, 1.43],
        [11.7, -76, 58, 10, 90, 29, 285, 4, 0.64, 0.497, 1.42],
        [12.8, 0, 25, 12, 169, 45, 420, 6, 0.63, 0.51, 1.27],
        [13.7, 10, 15, 15, 245, 32, 360, -2, 0.63, 0.55, 1.22],
        [14.8, 9, 18, 22, 291, 19, 286, -6, 0.638, 0.543, 1.19],
    ],
    float,
)
wide = False
particles = False
background = np.array(
    [
        [0, 9, 16, 16, -70, 18, 244, -5, 0.5, 0.537, 1.19],
        [1.53, 10, 15, 11, -48, 28, 266, -4, 0.5, 0.53, 1.22],
        [2.8, 11, 10, 12, -31, 34, 321, -1, 0.5, 0.497, 1.32],
        [3.63, 14, 8, 9, -22, 40, 410, 1, 0.5, 0.49, 1.36],
        [5.2, 20, 5, 8, -10, 49, 749, 2, 0.5, 0.49, 1.38],
        [6.4, 23, 6, 7, 1, 52, 835, 0, 0.5, 0.511, 1.38],
        [6.93, 20, 6, 9, 7, 51, 766, -1, 0.5, 0.49, 1.39],
        [7.66, -52, 32, 13, 30, 47, 366, -4, 0.5, 0.486, 1.42],
        [8.18, -76, 54, 14, 48, 44, 285, -3, 0.5, 0.491, 1.45],
        [8.88, -78, 59, 14, 59, 39, 254, -2, 0.5, 0.496, 1.45],
        [9.42, -78, 68, 14, 65, 31, 177, -2, 0.5, 0.527, 1.45],
        [10.55, -78, 74, 14, 79, 23, 96, 0, 0.5, 0.545, 1.47],
        [11.56, -78, 70, 14, 96, 12, 78, 2, 0.5, 0.53, 1.47],
        [12.09, -78, 66, 14, 112, 11, 118, 4, 0.5, 0.53, 1.42],
        [12.63, -46, 46, 10, 148, 30, 292, 5, 0.5, 0.5, 1.31],
        [13.46, 6, 16, 12, 218, 42, 418, 2, 0.5, 0.52, 1.22],
        [14.8, 9, 16, 16, 290, 18, 244, -5, 0.5, 0.537, 1.19],
    ],
    float,
)
period = 14.8


# Interpolate the residual angle so position, velocity and acceleration match at the join.
def path(track, turns=1):
    q = track.copy()
    q[:, 4] -= q[:, 0] * 360 * turns / period
    q[-1, 1:] = q[0, 1:]
    return CubicSpline(q[:, 0], q[:, 1:], bc_type="periodic")


spline = path(keys)
clean = path(background)
# Keep both fields and domes in view during the particle reveal.
opening = np.array(
    [
        [0, 22, 9, 7, -18, 24, 947, 0, 0.5, 0.539, 1.34],
        [0.94, 22, 9, 7, -14, 25, 941, 0, 0.5, 0.543, 1.34],
        [2.48, 22, 9, 7, -8, 27, 930, 0, 0.5, 0.553, 1.34],
        [4.0, 22, 9, 7, -3, 29, 919, 0, 0.5, 0.557, 1.34],
        [5.4, 22, 9, 7, 1, 32, 911, 0, 0.5, 0.552, 1.34],
        [6.20, 22, 9, 7, 4, 34, 904, 0, 0.5, 0.538, 1.34],
        [6.53, 21, 9, 7, 5.4, 35, 896, 0, 0.5, 0.532, 1.34],
        [6.96, 11, 12, 9, 10, 39, 787, -0.4, 0.5, 0.51, 1.35],
        [7.66, -50, 32, 13, 33, 46, 380, -1.5, 0.5, 0.482, 1.42],
        [8.18, -76, 54, 14, 47, 44, 286, -1.5, 0.5, 0.49, 1.45],
        [8.88, -78, 59, 14, 57, 39, 258, -1, 0.5, 0.49, 1.45],
        [9.42, -78, 68, 14, 62, 31, 187, -1, 0.5, 0.52, 1.45],
        [10.55, -78, 74, 14, 73, 23, 99, 0, 0.5, 0.545, 1.47],
        [11.56, -78, 70, 14, 81, 12, 82, 1, 0.5, 0.53, 1.47],
        [12.09, -78, 66, 14, 78, 13, 128, 1, 0.5, 0.53, 1.42],
        [12.72, -35, 39, 13, 56, 30, 351, 1, 0.5, 0.51, 1.31],
        [13.54, 13, 13, 9, 12, 34, 714, 0, 0.5, 0.453, 1.26],
        [14.27, 21, 9, 7, -14, 24, 932, 0, 0.5, 0.539, 1.34],
        [14.8, 22, 9, 7, -18, 24, 947, 0, 0.5, 0.539, 1.34],
    ],
    float,
)
particle_path = path(opening, 0)
# Monotone dolly through the establishing arc and into the close-up.
travel = PchipInterpolator(opening[:, 0], opening[:, 6])


def camera(t):
    q = particle_path(t) if particles else clean(t) if wide else spline(t)
    if particles:
        q[5] = travel(t)
    if not particles:
        q[3] += 360 * t / period
    q[[3, 4, 6]] *= pi / 180
    return q


def project(t, point, pose=None):
    x, y, z, a, b, dist, r, u, v, f = camera(t) if pose is None else pose
    d = np.array(point) - [x, y, z]
    right = d @ [cos(a), 0, -sin(a)]
    down = d @ [sin(a) * sin(b), -cos(b), cos(a) * sin(b)]
    k = f * 1080 / (dist - d @ [sin(a) * cos(b), sin(b), cos(a) * cos(b)])
    return (
        u * 1920 + k * (right * cos(r) - down * sin(r)),
        v * 1080 + k * (down * cos(r) + right * sin(r)),
    )


def render(times, w, h, n, shot=None, bridge=False):
    with open("build/hero-frames", "w") as f:
        for t in times:
            print(*(shot(t) if shot else (t, *camera(t))), file=f)
    with (
        open("build/hero-frames") as f,
        subprocess.Popen(
            ["build/hero", str(w), str(h), str(n)]
            + (["wide"] if wide else [])
            + (["particles"] if particles else [])
            + (["chat"] if shot else [])
            + (["bridge"] if bridge else []),
            stdin=f,
            stdout=subprocess.PIPE,
        ) as proc,
    ):
        for t in times:
            buf = proc.stdout.read(w * h * 3)
            if len(buf) != w * h * 3:
                raise RuntimeError("Missing frame")
            yield Image.frombytes("RGB", (w, h), buf)
        if proc.wait():
            raise RuntimeError("Render failed")


def preview():
    times = [
        0,
        0.8,
        1.55,
        2.15,
        3.35,
        4.75,
        5.55,
        6.3,
        7.2,
        7.97,
        8.6,
        9.2,
        10.7,
        11.78,
        12.45,
        13.05,
        13.65,
        14.4,
    ]
    if wide:
        times = [
            0,
            1.55,
            2.9,
            4.8,
            6.42,
            7.15,
            7.56,
            7.85,
            8.18,
            8.55,
            8.93,
            9.3,
            9.7,
            10.64,
            11.63,
            12.23,
            13.25,
            14.33,
        ]
    if particles:
        times = [
            0,
            0.5,
            1.05,
            1.43,
            1.78,
            2.18,
            2.63,
            3.7,
            4.8,
            6.23,
            7.6,
            8.6,
            10.52,
            11.6,
            12.5,
            13.2,
            13.8,
            14.5,
        ]
    board = Image.new("RGB", (3 * 640, 6 * 360))
    for i, im in enumerate(render(times, 960, 540, 9200000)):
        if wide:
            im = measure(im, times[i])
        if particles:
            im = annotate(im.resize((1920, 1080)), times[i]).resize((960, 540))
        # Save individual frames for shot review.
        im.save(f"build/pass{i}.png")
        board.paste(im.resize((640, 360)), (i % 3 * 640, i // 3 * 360))
    board.save("build/hero-test.jpg", quality=93)


fps = 30
frames = round(period * fps)


def plates():
    # Integrate a short shutter when the camera is moving fastest.
    times = []
    samples = []
    for i in range(frames):
        t = i / fps
        if (
            (not particles and t < 2.3)
            or (particles and 0 <= t < 3.29)
            or t > 11.65
            or 7.33 < t < 8.65
            or (wide and (3.7 < t < 5.1 or 7 < t < 7.34 or 9.7 < t < 10.34))
        ):
            times.extend([(t - 0.126 / fps) % period, t + 0.126 / fps])
            samples.append(2)
        else:
            times.append(t)
            samples.append(1)
    layers = render(times, 1920, 1080, 25682138)
    with open(
        "build/particles.rgb"
        if particles
        else "build/background.rgb"
        if wide
        else "build/hero.rgb",
        "wb",
    ) as out:
        for i, num in enumerate(samples):
            im = next(layers)
            if num == 2:
                im = Image.blend(im, next(layers), 0.5)
            out.write(im.tobytes())
            if i % 15 == 0:
                print(i, flush=True)
        assert next(layers, None) is None


# Compositing coordinates are in the final 1920 x 1080 picture.
cyan = (97, 216, 255)
gold = (255, 188, 92)
white = (246, 250, 255)
silver = (193, 212, 229)


@lru_cache(None)
def chinese_font():
    return glob(
        "/System/Library/AssetsV2/com_apple_MobileAsset_Font*/**/PingFang.ttc",
        recursive=True,
    )[0]


latin = "/System/Library/Fonts/HelveticaNeue.ttc"
mono = "/System/Library/Fonts/SFNSMono.ttf"


@lru_cache(None)
def font(face, size):
    cn = chinese_font()
    path, i = {
        "bold": (cn, 11),
        "reg": (cn, 3),
        "medium": (cn, 7),
        "mono": (mono, 0),
        "number": (latin, 10),
        "logo": (latin, 1),
    }[face]
    return ImageFont.truetype(path, size, index=i)


def ease(a, b, t):
    u = max(0, min(1, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def gate(t, a, b, ramp=0.31):
    return ease(a, a + ramp, t) * ease(b, b - ramp, t)


# Four anchors are original Gaussian centres, in aligned model coordinates.
# The camera and the exploded view move while dimension anchors stay on the roof.
spans = [
    ((-67.02673, 23.0206, 98.99304), (-66.876205, 22.856918, -71.07216), 7.31, 1),
    ((-108.864815, 40.040604, 14.096157), (-56.193707, 43.835083, 13.966715), 7.78, -1),
]


def measure(im, t, pose=None):
    if not 7.31 < t < 9.23:
        return im
    scale = 2
    layer = Image.new("RGBA", (1920 * scale, 1080 * scale))
    draw = ImageDraw.Draw(layer)
    lift = 27 * ease(7.12, 8.48, t)

    def point(a):
        return np.array(project(t, (a[0], a[1] + lift, a[2]), pose))

    def xy(a):
        return tuple(np.round(a * scale).astype(int))

    def line(a, b, width, color):
        draw.line([xy(a), xy(b)], fill=color, width=round(width * scale))

    def disc(a, r, color, stroke=0):
        box = (*xy(a - r), *xy(a + r))
        if stroke:
            draw.ellipse(box, outline=color, width=round(stroke * scale))
        else:
            draw.ellipse(box, fill=color)

    for a, b, start, sign in spans:
        alpha = gate(t, start, 9.15 if sign == 1 else 9.23, 0.22)
        if alpha <= 0:
            continue
        ink = (3, 18, 32, round(205 * alpha))
        white = (247, 254, 255, round(255 * alpha))
        blue = (69, 228, 255, round(255 * alpha))
        A = point(a)
        B = point(b)
        u = (B - A) / np.linalg.norm(B - A)
        v = np.array([-u[1], u[0]]) * sign
        offset = 100 if sign == 1 else 0
        X = A + v * offset
        Y = B + v * offset
        progress = ease(start + 0.08, start + 0.64, t)
        head = X + (Y - X) * progress
        if offset:
            for anchor in (A, B):
                tip = anchor + v * (offset + 22) * ease(start, start + 0.32, t)
                line(anchor, tip, 4, ink)
                line(anchor, tip, 1.75, blue)
        if progress > 0:
            line(X, head, 6, ink)
            line(X, head, 3, white)
            # Tick intervals use model distance and get reprojected on every frame.
            length = np.linalg.norm(np.subtract(a, b))
            for mark in range(5, int(length), 5):
                pos = point(np.add(a, np.subtract(b, a) * (mark / length))) + v * offset
                if (pos - head) @ u > 0:
                    break
                tip = pos + v * (21 if mark % 25 == 0 else 10)
                line(pos, tip, 4, ink)
                line(pos, tip, 2, white)
            size = min(1.0, np.linalg.norm(head - X) / 86)
            for end, direction in ((X, 1), (head, -1)):
                tip = end + u * direction * (0 if offset else 16 * size)
                tail = tip + u * direction * 24 * size
                draw.polygon(
                    [xy(tip), xy(tail + v * 8 * size), xy(tail - v * 8 * size)],
                    fill=blue,
                    outline=ink,
                    width=2,
                )
            disc(head, 6, white)
        for anchor in (A, B):
            disc(anchor, 13, ink)
            disc(anchor, 12, blue, 3)
            disc(anchor, 5, white)
            pulse = ease(start, start + 0.55, t)
            disc(anchor, 15 + 22 * pulse, (*blue[:3], int(blue[3] * (1 - pulse))), 2)
    return Image.alpha_composite(
        im.convert("RGBA"), layer.resize(im.size, Image.Resampling.LANCZOS)
    ).convert("RGB")


# Label locations belong to the source model. Leader endpoints are screen-space
# offsets so the annotation stays legible during the push toward the canopy.
features = [
    (36, (-303.875, 113.637, -241.089), "西北塔楼", (-99, -75), 3.45, 6.86),
    (39, (-317.407, 69.71, -149.510), "阶梯楼", (-118, 18), 3.54, 6.83),
    (16, (-232.949, 2.132, 14.117), "训练跑道", (-144, 47), 3.69, 6.90),
    (15, (-187.945, 1.867, 12.064), "训练场草坪", (-75, -107), 3.74, 7.08),
    (59, (-198.032, 0.670, 180.987), "篮球场", (-89, 107), 3.83, 6.89),
    (44, (-68.927, 8.464, 205.251), "训练馆", (-55, 119), 4.07, 6.88),
    (2, (-85.775, 40.016, 7.367), "西侧挑棚", (-62, -155), 3.92, 7.56),
    (6, (14.095, 10.459, -99.17), "北弧形看台", (-38, -199), 3.98, 7.13),
    (33, (139.151, 18.513, -240.709), "北侧场馆", (-10, -148), 4.10, 6.81),
    (10, (-0.187, 0.961, 12.832), "主场内场", (-139, 77), 4.18, 7.09),
    (12, (54.917, 1.29, 23.817), "环形跑道", (61, 81), 4.25, 7.09),
    (9, (11.662, 21.332, 127.126), "显示屏", (-28, 83), 4.27, 6.91),
    (4, (103.013, 39.463, 12.366), "东侧挑棚", (35, -51), 4.25, 7.05),
    (25, (239.614, 30.77, -150.957), "东北圆馆", (114, -103), 4.38, 6.92),
    (85, (177.939, 11.149, -2.251), "广场棕榈", (63, -21), 4.42, 6.85),
    (72, (145.223, -0.973, 178.903), "室外泳池", (61, 113), 4.51, 6.82),
    (30, (230.49, 19.181, 114.337), "东南圆馆", (115, 44), 4.68, 6.86),
    (119, (358.061, 0.524, 1.861), "东入口广场", (60, -75), 4.69, 6.76),
]


def semantic_color(i):
    return tuple(round(255 * (0.56 + 0.36 * cos(i * 2.4 + x))) for x in [0, 2.1, 4.2])


def annotate(im, t, bounds=None, pose=None, objects=None, tag_time=None, accents=None):
    if objects is None and not 3.4 < t < 12.3:
        return im
    canvas = Image.new("RGBA", im.size)
    draw = ImageDraw.Draw(canvas)

    def tag(point, offset, title, accent, alpha, rows=()):
        if alpha <= 0:
            return
        x, y = point
        dx, dy = offset
        endx, endy = x + dx, y + dy
        direction = 1 if dx >= 0 else -1

        def tint(c, k=1):
            return (*c, round(255 * alpha * k))

        def ring(r, c, width=0):
            box = (x - r, y - r, x + r, y + r)
            if width:
                draw.ellipse(box, outline=c, width=width)
            else:
                draw.ellipse(box, fill=c)

        font1 = font("medium", 25 if not rows else 27)
        font2 = font("reg", 24)
        w = round(
            max(
                [font1.getlength(title) + 32]
                + [font2.getlength(row) + 32 for row in rows]
            )
        )
        h = 44 + len(rows) * 34
        a = round(endx if direction > 0 else endx - w)
        b = round(endy - h / 2)
        if bounds is not None:
            bounds.append((title, a, b, a + w, b + h))
        line = [(x, y), (endx - direction * 22, endy), (endx, endy)]
        draw.line(line, fill=tint((6, 13, 22), 0.52), width=3)
        draw.line(line, fill=tint((245, 252, 255)), width=1)
        ring(7, tint((8, 18, 29)))
        ring(5, tint(white))
        ring(3, tint(accent))
        draw.rounded_rectangle(
            (a, b, a + w, b + h),
            6,
            fill=tint((10, 23, 33), 0.84),
            outline=tint(white, 0.36),
            width=1,
        )
        draw.text((a + 16, b + 21), title, font=font1, anchor="lm", fill=tint(white))
        for j, row in enumerate(rows):
            draw.text(
                (a + 16, b + 57 + j * 34),
                row,
                font=font2,
                anchor="lm",
                fill=tint((214, 233, 246)),
            )

    lift = 27 * ease(7.12, 8.48, t) * ease(13.28, 12.12, t)
    for i, (x, y, z), name, offset, start, end in (
        features if objects is None else objects
    ):
        tag(
            project(t, (x, y + lift if i == 2 else y, z), pose),
            offset,
            name,
            accents[i] if accents else semantic_color(i),
            gate(t if tag_time is None else tag_time, start, end, 0.24),
        )
    for a, b, start, sign in spans:
        along = sign == 1
        k = gate(t, start + 0.35, 9.15 if along else 9.23, 0.2)
        if k <= 0:
            continue
        anchor = np.array(
            project(t, np.add(np.mean([a, b], axis=0), [0, lift, 0]), pose)
        )
        if along:
            ax, ay = np.subtract(
                project(t, np.add(b, [0, lift, 0]), pose),
                project(t, np.add(a, [0, lift, 0]), pose),
            )
            anchor += 100 * np.array([-ay, ax]) / np.hypot(ax, ay)
        length = np.linalg.norm(np.subtract(a, b))
        name = "跨度" if along else "宽度"
        tag(
            anchor,
            (101, 82) if along else (-140, -174),
            f"{name}  {length:.2f}",
            cyan,
            k,
        )
    # Display the contact animation's coefficient separately from material inputs.
    if t > 9.2:
        tag(
            project(t, [-84.38, 39.14 + lift, 32.952]),
            (-130, -249),
            "钢材",
            gold,
            gate(t, 9.24, 12.17),
            ("密度  7,850 kg/m³", "杨氏模量  210 GPa"),
        )
        age = t - 10.13
        duration = 0.96
        if age < 0:
            alt = 62 * (0.64 - max(0, 0.8 + age) ** 2)
        else:
            while age > duration > 0.18:
                age -= duration
                duration *= 0.6
            alt = 62 * age * max(0, duration - age)
        pos = project(t, [-78, 42.43 + lift + 4.25 + alt, 14])
        tag(
            pos,
            (202, 307 - pos[1]),
            "金属球",
            cyan,
            gate(t, 9.48, 12.16),
            ("恢复系数  0.60",),
        )
    return Image.alpha_composite(im.convert("RGBA"), canvas).convert("RGB")


def compose(im, t):
    overlay = Image.new("RGBA", im.size)
    draw = ImageDraw.Draw(overlay)

    def rgba(col, k):
        return (*col, round(min(1, max(0, k)) * 255))

    def label(x, y, s, sz, col=white, k=1, face="medium", spacing=0, anchor="lm"):
        if k <= 0:
            return
        f = font(face, sz)
        for piece in list(s) if spacing else [s]:
            draw.text(
                (round(x), round(y)), piece, font=f, fill=rgba(col, k), anchor=anchor
            )
            x += f.getlength(piece) + spacing

    def line(points, col, k, w=2):
        draw.line(points, fill=rgba(col, k), width=w, joint="curve")

    def circle(x, y, r, col, k, width=0):
        box = (x - r, y - r, x + r, y + r)
        if width:
            draw.ellipse(box, outline=rgba(col, k), width=width)
        else:
            draw.ellipse(box, fill=rgba(col, k))

    def call(point, text, offset, color, k):
        if k <= 0:
            return
        x, y = project(t, point)
        dx, dy = offset
        ex = x + dx
        ey = y + dy
        d = 1 if dx > 0 else -1
        width = 32 * len(text) + 50
        path = [(x, y), (x + d * abs(dy) * 0.80, ey), (ex, ey)]
        line(path, (6, 13, 24), 0.75 * k, 5)
        line(path, white, 0.95 * k, 2)
        circle(x, y, 12, (5, 11, 22), 0.85 * k)
        circle(x, y, 10, white, k, 2)
        circle(x, y, 5, color, k)
        lo = ex if d > 0 else ex - width
        draw.rounded_rectangle(
            (lo, ey - 31, lo + width, ey + 31),
            radius=9,
            fill=rgba((4, 13, 25), 0.91 * k),
            outline=rgba(color, 0.65 * k),
            width=2,
        )
        circle(lo + 23, ey, 6, color, k)
        label(lo + 40, ey - 1, text, 31, white, k)

    def heading(start, end, no, cap, main, sub, y, col=cyan):
        k = gate(t, start, end, 0.25)
        if not k:
            return
        offset = 27 * (1 - ease(start, start + 0.51, t)) - 16 * ease(end - 0.25, end, t)
        top = y + offset
        line([(117, top), (162, top)], col, k, 3)
        label(181, top, no + "   " + cap, 22, col, k, "mono", 1.75)
        label(110, top + 97, main, 92, white, k, "bold", 2)
        label(
            115,
            top + 196,
            sub,
            34,
            silver,
            gate(t, start + 0.1, end, 0.23),
            "medium",
            1,
        )

    label(116, 992, "原型演示", 22, silver, 0.74, "reg", 3)
    # Let the message bridge both ends of the film without a cut to black.
    join = t if t < 2 else t - period
    k = gate(join, -2.6, 0.91, 0.32)
    if k:
        y = 373 + (1 - ease(-2.6, -2.05, join)) * 32 - ease(0.59, 0.91, join) * 16
        label(116, y, "YuanQee.AI", 39, cyan, k, "logo")
        label(110, y + 117, "让 AI 读懂", 98, white, k, "bold")
        label(110, y + 235, "物理世界", 103, white, k, "bold", 4)
    heading(
        0.91, 4.13, "01", "RECONSTRUCTION", "实景重建", "粒子汇聚，还原场馆全貌", 405
    )
    heading(4.13, 7.93, "02", "SEGMENTATION", "语义分割", "识别场馆构件，逐一分色", 405)
    heading(7.93, 12.2, "03", "PHYSICS", "物理属性", "钢材参数  ·  仿真初值", 292, gold)
    call([14, 12, -99], "北侧看台", (135, -88), (181, 141, 255), gate(t, 4.92, 7.69))
    call([55, 1, 24], "环形跑道", (169, 119), (255, 99, 99), gate(t, 5.32, 7.63))
    lift = 27 * ease(7.28, 8.83, t) * (1 - ease(11.77, 13.22, t))
    call([-86, 40 + lift, 8], "西侧挑棚", (-133, -125), gold, gate(t, 4.62, 7.88))
    # A projected cage indicates the same local bounds used by the physics editor.
    cage = gate(t, 8.43, 12.09, 0.43)
    if cage:
        corners = [
            project(t, [x, y + lift, z])
            for x in (-109.214, -54.282)
            for y in (16.633, 44.338)
            for z in (-74.246, 102.39)
        ]
        for i, p in enumerate(corners):
            for bit in [1, 2, 4]:
                q = corners[i ^ bit]
                if not i & bit:
                    line([p, q], gold, 0.32 * cage, 2)
                v = np.subtract(q, p)
                d = np.linalg.norm(v)
                if d > 1:
                    line(
                        [p, tuple(np.add(p, v * min(0.25, 23 / d)))],
                        gold,
                        0.9 * cage,
                        3,
                    )
    call([-82, 40 + lift, 17], "西侧挑棚与桁架", (169, -198), gold, gate(t, 8.32, 12.1))
    for i, (name, num, measure) in enumerate(
        [
            ("密度", "7,850", "kg/m³"),
            ("杨氏模量", "210", "GPa"),
            ("静摩擦系数", "0.55", ""),
        ]
    ):
        k = gate(t, 8.28 + i * 0.14, 12.12, 0.38)
        if k:
            y = 589 + i * 88 + 16 * (1 - k)
            line([(117, y - 43), (565, y - 43)], silver, 0.32 * k, 1)
            label(116, y, name, 30, silver, k)
            label(459 if measure else 562, y, num, 44, white, k, "number", anchor="rm")
            label(562, y + 4, measure, 26, silver, k, "number", anchor="rm")
    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def readframes():
    return np.memmap(
        "build/particles.rgb"
        if particles
        else "build/background.rgb"
        if wide
        else "build/hero.rgb",
        dtype="uint8",
        mode="r",
        shape=(frames, 1080, 1920, 3),
    )


def board():
    x = readframes()
    canvas = Image.new("RGB", (1440, 4 * 405))
    for j, i in enumerate([0, 48, 103, 150, 193, 253, 298, 405]):
        out = (measure if wide else compose)(Image.fromarray(x[i]), i / fps)
        out.save(f"build/title{i}.jpg", quality=94)
        canvas.paste(out.resize((720, 405)), (j % 2 * 720, j // 2 * 405))
    canvas.save("build/titles.jpg", quality=94)


def write_video(dest, master_name, sequence, stills):
    dest.mkdir(exist_ok=True)

    def h264(crf, scale, *extra):
        return [
            "-vf",
            f"scale={scale}:flags=lanczos:out_color_matrix=bt709,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            str(crf),
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-movflags",
            "+faststart",
            *extra,
        ]

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1920x1080",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        *h264(15, "1920:1080"),
        str(dest / master_name),
        *h264(21, "1600:900", "-maxrate", "6800k", "-bufsize", "9200k"),
        str(dest / "hero.mp4"),
    ]
    tiles = Image.new("RGB", (1440, 405 * (len(stills) // 2)))
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for i, frame in enumerate(sequence):
            if i == 0:
                frame.save(dest / "poster.jpg", quality=93)
            if i in stills:
                j = stills.index(i)
                tiles.paste(
                    frame.resize((720, 405), Image.Resampling.LANCZOS),
                    (j % 2 * 720, j // 2 * 405),
                )
            encoder.stdin.write(frame.tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("Encoding failed")
    tiles.save(dest / "分镜.jpg", quality=95)


def encode():
    dest = Path("首屏粒子" if particles else "首屏背景" if wide else "首屏")
    master_name = (
        "体育馆粒子-高清.mp4"
        if particles
        else "体育馆无字背景-高清.mp4"
        if wide
        else "体育馆首屏-高清.mp4"
    )
    stills = (
        [0, 42, 87, 172, 260, 318]
        if particles
        else [48, 188, 260, 318]
        if wide
        else [46, 102, 194, 308]
    )

    def sequence():
        for i, raw in enumerate(readframes()):
            frame = (
                measure(Image.fromarray(raw), i / fps)
                if wide
                else compose(Image.fromarray(raw), i / fps)
            )
            yield annotate(frame, i / fps) if particles else frame

    write_video(dest, master_name, sequence(), stills)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preview", action="store_true", help="Only render a contact sheet"
    )
    parser.add_argument(
        "--titles-only", action="store_true", help="Reuse the existing RGB plates"
    )
    parser.add_argument(
        "--background",
        action="store_true",
        help="Uncaptioned full campus and detail move",
    )
    parser.add_argument(
        "--particles",
        action="store_true",
        help="Start with a full particle campus and resolve it into the original model",
    )
    args = parser.parse_args()
    particles = args.particles
    wide = args.background or particles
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
    if args.preview:
        preview()
    else:
        if not args.titles_only:
            plates()
        encode()
