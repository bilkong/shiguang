import type { Poster } from "./Workshop";

const colors = {
  blue: ["#d8efff", "#123a61", "#488fdf", "#2856a2", "#ffc854"],
  green: ["#ddf5e5", "#123f42", "#38ac91", "#167069", "#ffbe46"],
  peach: ["#ffead5", "#652f36", "#f38564", "#ad4051", "#ffc250"],
};

export function coverDefaults(name: string) {
  const badge =
    name.match(
      /\d+\s*(?:[~到至–—-]\s*\d+\s*)?岁|[一二三四五六七八九]年级|初[一二三]|高[一二三]/,
    )?.[0] || "";
  const art: Poster["art"] = /幼儿|儿童|启蒙|早教|岁|亲子/.test(name)
    ? "fox"
    : "sunrise";
  return { badge, art };
}

export function drawCover(
  c: CanvasRenderingContext2D,
  p: Poster,
  logo: boolean,
) {
  const [sky, ink, mid, deep, gold] = colors[p.theme];
  const paper = "#fffdf1";
  const path = (s: string, fill: string, stroke = "", w = 0) => {
    const shape = new Path2D(s);
    if (fill) {
      c.fillStyle = fill;
      c.fill(shape);
    }
    if (stroke) {
      c.strokeStyle = stroke;
      c.lineWidth = w;
      c.stroke(shape);
    }
  };
  const oval = (x: number, y: number, w: number, h: number, color: string) => {
    c.beginPath();
    c.ellipse(x, y, w, h, 0, 0, Math.PI * 2);
    c.fillStyle = color;
    c.fill();
  };
  const text = (
    s: string,
    x: number,
    y: number,
    size: number,
    color: string,
    bold = 800,
  ) => {
    c.font = bold + " " + size + "px Microsoft YaHei, sans-serif";
    c.fillStyle = color;
    c.fillText(s, x, y);
  };
  function typeset(
    value: string,
    maxWidth: number,
    height: number,
    top: number,
    limit: number,
    color: string,
    weight: number,
  ) {
    if (!value.trim()) return;
    for (let size = limit; size >= 22; size -= 2) {
      c.font = weight + " " + size + "px Microsoft YaHei, sans-serif";
      const rows: string[] = [];
      for (const line of value.trim().split("\n")) {
        const count = Math.max(
          1,
          Math.ceil(c.measureText(line).width / maxWidth),
        );
        const target = Math.min(
          maxWidth,
          c.measureText(line).width / count + size * 0.55,
        );
        let row = "";
        for (const token of line.match(/[0-9]+|[a-zA-Z]+|./gu) || []) {
          if (row && c.measureText(row + token).width > target) {
            rows.push(row);
            row = "";
          }
          row += token;
        }
        rows.push(row);
      }
      const spacing = size * 1.24;
      if (
        spacing * rows.length > height ||
        rows.some((line) => c.measureText(line).width > maxWidth)
      )
        continue;
      rows.forEach((line, i) =>
        text(
          line,
          548,
          top + height / 2 + (i - (rows.length - 1) / 2) * spacing,
          size,
          color,
          weight,
        ),
      );
      return;
    }
    throw Error("封面文字过长，请精简标题或副标题。");
  }
  c.save();
  c.lineJoin = "round";
  c.lineCap = "round";
  c.textBaseline = "middle";
  const wash = c.createLinearGradient(0, 0, 0, 1100);
  wash.addColorStop(0, sky);
  wash.addColorStop(1, paper);
  c.fillStyle = wash;
  c.fillRect(0, 0, 1080, 1440);
  if (logo) text("拾 光 教 研", 78, 76, 34, ink);
  c.textAlign = "center";
  if (p.badge) {
    c.font = "bold 36px Microsoft YaHei";
    const width = Math.max(160, c.measureText(p.badge).width + 76);
    c.fillStyle = deep;
    c.beginPath();
    c.roundRect(1010 - width, 48, width, 76, 38);
    c.fill();
    text(p.badge, 1010 - width / 2, 86, 36, paper);
  }
  path("M83 153H1010", "", ink + "40", 2);
  typeset(p.title, 930, 318, 170, 159, ink, 900);
  typeset(p.subtitle, 875, 116, 490, 43, deep, 600);
  const fox = p.art === "fox";
  oval(
    fox ? 765 : 540,
    fox ? 784 : 919,
    fox ? 120 : 238,
    fox ? 120 : 238,
    gold,
  );
  for (const [x, y, k] of [
    [85, 808, 1],
    [946, 713, 0.8],
    [330, 693, 0.55],
  ]) {
    c.save();
    c.translate(x, y);
    c.scale(k, k);
    path("M-145 0Q-142-56-80-48C-68-145 66-140 70-59Q153-68 158 0Z", "#ffffff");
    c.restore();
  }
  path(
    "M0 1060 Q142 795 279 894T608 955 Q926 740 1080 920V1440H0Z",
    mid + "63",
  );
  path("M0 912 Q160 900 380 1085T750 1048 Q969 880 1080 891V1440H0Z", mid);
  path("M0 1182Q234 916 606 1175Q833 1290 1080 1047V1440H0Z", deep);
  for (const [x, y, k] of [
    [113, 1092, 1],
    [199, 1117, 0.65],
    [955, 1164, 1.2],
    [886, 1144, 0.7],
  ]) {
    c.save();
    c.translate(x, y);
    c.scale(k, k);
    path("M0 0V-146", "", ink, 9);
    path("M-54-32L0-213 56-32Z", ink);
    path("M0-45V-172", "", paper + "55", 4);
    c.restore();
  }
  if (fox) {
    path(
      "M390 1057Q284 912 338 665Q446 699 497 789Q560 776 609 790Q703 677 770 655Q815 877 718 1057Z",
      "#ef713a",
      ink,
      11,
    );
    path("M364 817L368 719L447 803ZM668 795L740 713L744 831Z", "#94413a");
    path(
      "M305 979Q336 774 547 767Q768 768 792 972Q722 1121 548 1125Q370 1120 305 979Z",
      "#ff873b",
      ink,
      11,
    );
    path(
      "M313 978Q431 906 548 998Q656 902 784 972Q687 1129 548 1119Q388 1115 313 978Z",
      paper,
    );
    for (const x of [448, 650]) {
      oval(x, 920, 15, 23, ink);
      oval(x + 4, 913, 5, 6, paper);
      oval(x + (x < 500 ? -38 : 38), 978, 25, 12, "#ffa68a");
    }
    path("M518 988Q547 972 577 988Q548 1037 518 988", ink);
    path("M517 1028Q548 1057 579 1028", "", ink, 7);
  } else {
    path(
      "M292 766q48-18 86 30q31-58 89-43M632 685q26-8 44 16q26-34 56-19",
      "",
      ink,
      10,
    );
    path(
      "M450 1108Q823 981 566 922Q720 917 715 866Q813 910 668 950Q853 996 716 1113Z",
      paper,
    );
  }
  oval(548, 1320, 393, 31, ink + "60");
  path(
    "M543 1154Q359 1082 173 1113L226 1297Q399 1284 548 1356Q699 1284 872 1297L921 1113Q696 1083 543 1154Z",
    gold,
    ink,
    12,
  );
  path(
    "M548 1132Q399 1036 207 1068L249 1257Q436 1253 548 1333Q669 1250 846 1257L891 1068Q699 1036 548 1132Z",
    paper,
    ink,
    10,
  );
  path("M548 1134V1324", "", ink, 8);
  for (const y of [0, 44, 88]) {
    c.save();
    c.translate(0, y);
    path(
      "M299 1126Q391 1125 484 1169M615 1169Q702 1125 797 1126",
      "",
      mid + "a0",
      9,
    );
    c.restore();
  }
  if (fox) {
    for (const x of [320, 779]) {
      oval(x, 1090, 54, 44, ink);
      oval(x, 1089, 45, 35, "#ff9145");
    }
  }
  for (const [x, y, k] of [
    [195, 682, 0.78],
    [880, 889, 0.83],
    [256, 876, 0.5],
    [908, 1285, 0.5],
    [126, 1242, 0.47],
  ]) {
    c.save();
    c.translate(x, y);
    c.scale(k, k);
    path("M0-58Q4-6 48 0Q4 5 0 58Q-4 5-48 0Q-4-6 0-58", gold);
    c.restore();
  }
  const spine = c.createLinearGradient(0, 0, 48, 0);
  spine.addColorStop(0, "#00000030");
  spine.addColorStop(0.54, "#ffffff40");
  spine.addColorStop(0.76, "#00000018");
  spine.addColorStop(1, "#00000000");
  c.fillStyle = spine;
  c.fillRect(0, 0, 48, 1440);
  c.restore();
}
