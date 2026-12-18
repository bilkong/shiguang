"""Local, print-safe preschool artwork. Model output only selects known motifs."""

from functools import lru_cache
import pymupdf as fitz


def oval(x, y, rx, ry, c):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="#{c}"/>'


def path(d, c, stroke=0):
    if stroke:
        return f'<path d="{d}" fill="none" stroke="#{c}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round"/>'
    return f'<path d="{d}" fill="#{c}"/>'


def group(content, transform):
    return f'<g transform="{transform}">{content}</g>'


ink = "503338"
face = "".join(
    oval(x, 54, 3, 4, ink)
    + oval(x - 1, 53, 1, 1, "ffffff")
    + oval(x + d, 61, 5, 3, "ff998d")
    for x, d in [(37, -5), (63, 5)]
) + path("M46 59Q50 65 54 59", ink, 2.5)
leaf = (
    path("M50 25Q53 16 47 10", "76502a", 5)
    + path("M52 21Q55 3 79 9Q71 27 52 21", "409c54")
    + path("M55 20L69 13", "99d562", 2)
)
shine = path("M25 43Q27 35 35 33", "fff9df", 5)


def friend(animal, fur):
    ear = ""
    for x in [23, 77]:
        if animal == "兔":
            ear += group(
                oval(x, 26, 11, 25, fur) + oval(x, 26, 6, 19, "ffb2a6"),
                f"rotate({-14 if x == 23 else 14} {x} 26)",
            )
        elif animal == "猫":
            ear += group(
                path("M0 45L-4 12Q-3 8 18 29", "ed923d")
                + path("M2 33L0 19L11 28", "ffb396"),
                f"translate({x} 0) scale({1 if x == 23 else -1} 1)",
            )
        else:
            ear += oval(x, 32, 16, 16, fur) + oval(
                x, 32, 10, 10, "995238" if animal == "熊" else "743e2d"
            )
    body = (
        oval(50, 77, 24, 19, "399ba7")
        + path("M29 74Q12 69 11 55M71 74Q85 71 88 59", fur, 12)
        + oval(50, 54, 37, 29, fur)
        + oval(50, 62, 18, 14, "fff3da")
    )
    if animal == "狗":
        body += oval(22, 46, 10, 20, "a65936") + oval(78, 46, 10, 20, "a65936")
    if animal == "猫":
        body += path("M43 27l2 9M51 26v10M59 27l-2 9", "c57532", 3)
    return (
        ear
        + body
        + face
        + oval(50, 56, 3, 2, ink)
        + path("M32 78L50 84L68 78L64 88L51 84L36 88", "ff7258")
    )


ART = {
    "苹果": (
        "apple",
        path("M50 25C8 5 3 61 28 85Q37 94 50 87Q66 95 76 82C98 48 85 9 50 25", "ce3440")
        + path("M50 25C8 5 6 60 27 78Q55 94 75 67Q90 38 70 23Q62 19 50 25", "ff524b")
        + leaf
        + shine
        + face,
    ),
    "香蕉": (
        "banana",
        path("M13 64Q70 78 72 14L82 11Q102 76 45 87Q21 89 10 70Z", "eb9722")
        + path("M13 64Q70 78 72 14L80 13Q86 87 15 72Z", "ffd735")
        + path("M11 66L14 70M74 13L81 11", ink, 6)
        + path("M48 63Q65 58 70 41", "fff49e", 4)
        + group(face, "translate(13 24) scale(.79)"),
    ),
    "橙子": (
        "orange",
        oval(50, 55, 36, 36, "ff9426")
        + oval(46, 51, 31, 30, "ffae26")
        + leaf
        + shine
        + face,
    ),
    "梨": (
        "pear",
        path(
            "M50 19C26 19 38 37 22 53C-7 103 107 103 78 53C62 37 74 19 50 19", "b4d346"
        )
        + leaf
        + face,
    ),
    "草莓": (
        "strawberry",
        path("M50 93Q40 93 18 56Q0 15 50 23Q100 15 82 56Q60 93 50 93", "f44d59")
        + path(
            "M50 24L24 10L31 25L18 34L43 31L50 42L57 31L82 34L69 25L76 10Z", "43ac6d"
        )
        + "".join(
            oval(x, y, 2, 3, "ffdb85")
            for x, y in [
                (26, 42),
                (40, 39),
                (60, 39),
                (74, 42),
                (39, 72),
                (61, 72),
                (50, 81),
            ]
        )
        + face,
    ),
    "小熊": ("bear", friend("熊", "d48a4b")),
    "小兔": ("rabbit", friend("兔", "f8dac4")),
    "小猫": ("cat", friend("猫", "ffb34f")),
    "小狗": ("dog", friend("狗", "f0b06c")),
    "小鱼": (
        "fish",
        path("M65 51L94 24Q86 51 94 78Z", "ffa530")
        + oval(43, 51, 35, 26, "ff7350")
        + path("M50 35Q66 50 50 67", "ffd484", 6)
        + oval(27, 46, 5, 5, ink)
        + path("M19 57Q25 63 31 57", ink, 2),
    ),
    "太阳": (
        "sun",
        "".join(
            group(path("M50 6V13", "ffa536", 6), f"rotate({i * 30} 50 50)")
            for i in range(12)
        )
        + oval(50, 50, 30, 30, "ffcb35")
        + face,
    ),
    "云朵": (
        "cloud",
        oval(29, 59, 23, 20, "8fccef")
        + oval(48, 46, 26, 26, "8fccef")
        + oval(71, 58, 23, 21, "8fccef")
        + oval(51, 65, 29, 15, "8fccef")
        + face,
    ),
    "星星": (
        "star",
        path("M50 5L64 34L96 39L73 61L78 93L50 77L22 93L27 61L4 39L36 34Z", "ffbf29")
        + face,
    ),
    "花朵": (
        "flower",
        path(
            "M50 45V95M50 87Q29 86 26 72Q44 68 50 87M50 80Q69 80 76 65Q57 65 50 80",
            "4aaf74",
            4,
        )
        + "".join(
            group(oval(50, 19, 14, 17, "ff8492"), f"rotate({i * 60} 50 40)")
            for i in range(6)
        )
        + oval(50, 40, 21, 21, "ffda59")
        + group(face, "translate(17 4) scale(.66)"),
    ),
    "皮球": (
        "ball",
        oval(50, 51, 40, 40, "49aeeb")
        + path("M14 34Q51 24 65 14Q89 23 90 51Q53 43 21 78Q3 55 14 34", "ffce46")
        + path("M49 11Q39 42 52 91Q32 91 21 78Q11 38 38 13", "ff7256")
        + shine,
    ),
    "汽车": (
        "car",
        path("M8 73V48L23 44L33 22H65L77 44Q95 45 94 73Z", "f5654b")
        + path("M30 44L37 28H48V44ZM54 44V28H62L71 44Z", "fff7d8")
        + "".join(
            oval(x, 73, 12, 12, ink) + oval(x, 73, 6, 6, "ffcc41") for x in (26, 75)
        ),
    ),
    "圆形": ("circle", oval(50, 51, 38, 38, "fa665a")),
    "三角形": ("triangle", path("M50 8L95 85H5Z", "ffb82d")),
    "正方形": ("square", path("M13 13H87V87H13Z", "429ee0")),
}
for name, en, c in [
    ("红", "red", "ed5951"),
    ("蓝", "blue", "429ee0"),
    ("黄", "yellow", "ffbf29"),
]:
    ART[name + "袜子"] = (
        en + " sock",
        path("M38 11H75V68Q72 85 32 91Q4 91 14 69L38 56Z", c)
        + path("M38 23H75M38 34H75", "ffffff", 5)
        + path("M14 69L25 63L37 90Q4 94 14 69", "ffd69d"),
    )


def scene(names, sky):
    # The hills, flowers and cast are layered independently so any cast fits.
    art = path("M0 0H600V150H0Z", sky) + oval(535, 32, 21, 21, "ffd057")
    for x, y in [(68, 29), (435, 23), (198, 17)]:
        art += oval(x, y, 26, 7, "ffffff") + oval(x - 5, y - 6, 12, 10, "ffffff")
    art += path("M0 84Q85 20 247 105Q418 32 600 73V150H0Z", "9edba6") + path(
        "M0 108Q162 63 357 111Q490 70 600 99V150H0Z", "d1e994"
    )
    for x in (35, 565):
        art += (
            path(f"M{x} 118v-46", "a26b43", 8)
            + oval(x, 67, 27, 40, "4eaf7d")
            + oval(x - 7, 54, 19, 25, "69c78a")
        )
    for x, y in [(18, 132), (70, 119), (538, 130), (583, 109), (103, 140), (495, 143)]:
        art += group(ART["花朵"][1], f"translate({x - 10} {y - 12}) scale(.21)")
    for i, name in enumerate(names):
        x = 300 + (i - (len(names) - 1) / 2) * min(145, 440 / len(names))
        size = min(1.28, 4.4 / len(names))
        art += oval(x, 130, 39 * size, 6, "a6d078") + group(
            ART[name][1], f"translate({x - 50 * size} {134 - 94 * size}) scale({size})"
        )
    return art


def cards(names, english):
    art = ""
    step = min(192, 600 / len(names))
    size = min(1.12, (step - 10) / 100)
    for i, name in enumerate(names):
        x = 300 + (i - (len(names) - 1) / 2) * step
        art += f'<rect x="{x - step / 2 + 4}" y="3" width="{step - 8}" height="144" rx="15" fill="#fff9ec" stroke="#dfa85a" stroke-width="2" stroke-dasharray="6 5"/>'
        art += group(
            ART[name][1],
            f"translate({x - 50 * size} {(112 if english else 133) / 2 - 48 * size + 6}) scale({size})",
        )
        if english:
            label = ART[name][0]
            width = fitz.get_text_length(label, fontname="hebo", fontsize=18)
            art += f'<text x="{x - width / 2}" y="134" font-family="Helvetica" font-weight="bold" font-size="18" fill="#394660">{label}</text>'
    return art


@lru_cache(maxsize=32)
def picture_png(names, landscape, english, color):
    art = scene(names, "ccf1fb") if landscape else cards(names, english)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="600" height="150" viewBox="0 0 600 150">{art}</svg>'
    with fitz.open(stream=svg.encode(), filetype="svg") as drawing:
        return (
            drawing[0]
            .get_pixmap(
                matrix=fitz.Matrix(2.5, 2.5),
                colorspace=fitz.csRGB if color else fitz.csGRAY,
            )
            .tobytes()
        )
