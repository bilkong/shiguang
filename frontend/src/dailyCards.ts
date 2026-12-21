import { backdrop, illustrated, illustratedStyle, palette, type Illustration } from "./illustratedSeries";
import { drawCover } from "./cover";
import { paintSeries } from "./posterSeries";

export const coverStyles = {
  classic: "青绿清单", journal: "手帐批注", ...illustrated,
  ink: "水墨书卷", fox: "童趣绘本", chalk: "黑板课堂",
};
export type CoverStyle = keyof typeof coverStyles;
const palettes: Record<Exclude<CoverStyle, Illustration>, [string, string, string, string]> = {
  classic: ["#183e41", "#c54c30", "#fff9eb", "#e6efdf"],
  journal: ["#53221e", "#be4127", "#fffaf0", "#ffe9d4"],
  ink: ["#103c35", "#b94832", "#f8f5e9", "#e3e9dd"],
  fox: ["#123a61", "#2856a2", "#d8efff", "#fffdf1"],
  chalk: ["#fffdf0", "#ffdc72", "#183d35", "#28574e"],
};

function artColors(style: Illustration, theme: Parameters<typeof palette>[1]) {
  const {ink, accent, paper, panel} = palette(style, theme);
  return [ink, accent, paper, panel];
}

export type Draft = {
  coverStyle: CoverStyle;
  titles: string[];
  selected: number;
  body: string;
  tags: string;
  cards: { heading: string; text: string }[];
  published: boolean;
  views: number | null;
  saves: number | null;
  follows: number | null;
};

// One complete offline example per weekday. These never enter the archive until saved.
const examples: [string[], string[], string[], string[], string][] = [
  [
    ["阅读题只写“很生动”还差什么", "赏析句子，先圈出这个词", "陪孩子读懂一句春雨"],
    ["看一句话", "“雨点敲着铁皮屋顶，弟弟把耳朵贴上了窗。”读到这里，你仿佛听见了什么？"],
    ["把词换掉试试", "把“敲”换成“落在”。雨还在下，可那一下接一下的声响变弱了。这就是“敲”多带来的信息。"],
    ["把感受写具体", "可以这样答。“敲”写出了雨点打在铁皮上的清脆声响，衬出弟弟听雨时的好奇与专注。"],
    "今晚找一句孩子觉得写得好的话。把其中一个动词换掉，再问他，耳朵里或眼前少了什么？",
  ],
  [
    ["一段话怎么概括才不啰嗦", "三步讲清故事里的事", "孩子复述课文总是太长？"],
    ["先读故事", "放学时突然下雨。小满翻遍书包也没找到伞，正发愁，同桌跑回来，把伞往她那边挪了挪。两人一起走回了家。"],
    ["只留主线", "谁遇到了什么困难？小满放学遇雨没带伞。谁做了什么？同桌回来和她共撑一把伞。最后怎样？一起回家。"],
    ["合成一句", "放学遇雨，小满没带伞，同桌折回来和她撑伞回家。试着删掉“折回来”，同桌的哪一点用心不容易被看出来了？"],
    "让孩子把今天发生的一件小事讲给你听。只给一句话的时间，他会留下哪个细节？",
  ],
  [
    ["作文写紧张，先藏起“紧张”", "同一个上台场景，两种写法", "写人物心情，从手上的动作开始"],
    ["先读原句", "“轮到我发言了，我特别紧张。”我们知道了心情，可如果拿起相机，能拍到的画面是什么？"],
    ["给手一个镜头", "“老师叫到我的名字。我把稿纸从左手换到右手，纸角已经被汗浸软了。”动作和纸上的变化都在传递心情。"],
    ["换你写一句", "试写“我很期待”，先别出现“期待”。比如，“门铃还没响，我已经第三次把小板凳搬到门边了。”"],
    "让孩子挑一种心情，只写动作给你猜。你是从哪个词猜出来的？",
  ],
  [
    ["人物分析，今晚只练这一题", "从半块橡皮读懂一个人", "人物特点要从哪里找证据"],
    ["读一小段", "同桌的橡皮用完了。小哲看看自己只剩半块的橡皮，掰成两截，悄悄把大的一截推了过去。"],
    ["先别看答案", "小哲是个怎样的人？请圈一个动作和一个跟大小有关的细节，再试着把两处证据放进一句话。"],
    ["参考说法", "小哲愿意与人分享。他的橡皮只剩半块，却还掰开，把大的一截让给同桌，可见他愿意优先照顾别人的需要。"],
    "如果孩子只写了“善良”，可以追问一句，哪几个字让你这么想？",
  ],
  [
    ["作文开头一定要写天气吗", "写下雨前，先问这一句", "让作文第一句带出故事"],
    ["家长常问", "孩子一写作文就从“阳光明媚”开始，要不要删掉？可以先看天气和后面发生的事有没有关系。"],
    ["看看这一句", "“雨越下越大，我把刚晾好的校服又抱回了屋。明早升旗，我穿什么？”这里的雨让人明白了主人公为什么着急。"],
    ["做个删除实验", "把第一句遮住再读。假如读者仍能看懂人物为什么着急、事情为何发生，就可以试试从动作或对话直接写起。"],
    "读读孩子最近一篇作文的第一句。它给后面的故事留下了什么线索？",
  ],
  [
    ["周末逛菜场，顺手攒一段作文", "写热闹，试试只听十秒", "孩子说没素材，带他听听菜场"],
    ["停下听十秒", "站在不挡路的地方，找两种声音。一种离你近，一种从远处传来。留意哪个声音先出现，哪个把它盖住了。"],
    ["从远处写到眼前", "“卖豆腐的吆喝声还在巷口打转，眼前的塑料袋哗啦一抖，几颗青枣就骨碌碌滚了进去。”"],
    ["回家换个场景", "厨房也可以这样写。“窗外的车铃叮当响了一下，锅里的油跟着噼啪炸开。”挑两种声音，写你家的晚饭时间。"],
    "你家最有辨识度的声音是什么？今晚让孩子写两句，你来猜地点。",
  ],
  [
    ["阅读题写完，花一分钟查这三处", "初中阅读自查小清单", "孩子会读却总漏答？一起看三处"],
    ["看题目问了几件事", "比如“他做了什么，表现出怎样的品质”，就有两项任务。只答“乐于助人”，做了什么还没交代。"],
    ["找一句文中证据", "原文写“他蹲下来，把散落的书一本本捡起来，递给摔倒的同学”。圈出“捡起来”和“递给”，再组织答案。"],
    ["把证据和判断连起来", "参考答案可以写“他帮摔倒的同学捡起散落的书并递还给对方，表现出他乐于助人的品质”。回头核对两项是否都有。"],
    "拿出这周一道错题，看看漏的是任务、证据，还是最后的判断？下次只提醒孩子检查这一处。",
  ],
];

export function sample(index: number, coverStyle: CoverStyle = "classic"): Draft {
  const [titles, a, b, c, end] = examples[index];
  const cards = [a, b, c].map(([heading, text]) => ({ heading, text }));
  const area = [2, 4, 5].includes(index) ? "作文素材" : "阅读理解";
  return {
    titles, selected: 0, cards, coverStyle,
    body: [...cards.map((card, i) => (i + 1) + " · " + card.heading + "\n" + card.text), end].join("\n\n"),
    tags: "#初中语文 #八年级语文 #" + area + " #家庭教育",
    published: false, views: null, saves: null, follows: null,
  };
}

export function paint(canvas: HTMLCanvasElement, draft: Draft, page: number, scale = 1) {
  canvas.width = 1080 * scale;
  canvas.height = 1440 * scale;
  const ctx = canvas.getContext("2d")!;
  ctx.scale(scale, scale);
  const style = draft.coverStyle ?? "classic";
  const theme = style === "journal" || style === "folio" ? "peach" : style === "ink" ? "green" : "blue";
  const [ink, red, paper, panel] = illustratedStyle(style)
    ? artColors(style,theme) : palettes[style];
  const title = draft.titles[draft.selected];
  const split = title.match(/^(.{4,10}?[，？！])(.{4,10})$/u);
  const displayTitle = split ? split[1] + "\n" + split[2] : title;
  const length = Array.from(title).length;
  const columns = split ? Math.max(Array.from(split[1]).length, Array.from(split[2]).length)
    : Math.ceil(length / (length <= 18 ? 2 : 3));
  const titleSize = Math.min(122, Math.floor(904 / Math.max(1, columns)));
  if (!page && style !== "classic" && style !== "chalk") {
    const headings = draft.cards.map(c => c.heading);
    const all = headings.join("  ·  ");
    const subtitle = all.length <= 30 ? all : headings[0];
    const poster = { title:displayTitle, subtitle, badge:"学习笔记", takes:[], watermark:false };
    if (style === "fox") {
      drawCover(ctx, { ...poster, theme:"blue", art:"fox" }, true);
    } else {
      paintSeries(ctx, { ...poster, badge:"01 / 04", style,
        theme },
        false, [], true, "每 日 学 习 笔 记");
    }
    return;
  }
  const font = (size: number, bold = false) => {
    const face = style === "chalk" ? 'KaiTi, "Kaiti SC", cursive' :
      style === "ink" || style === "folio" ? 'SimSun, "Songti SC", serif' : '"Microsoft YaHei", "PingFang SC", sans-serif';
    ctx.font = (bold ? "bold " : "") + size + "px " + face;
  };
  function block(text: string, x: number, y: number, width: number, height: number, size: number, bold = false) {
    for (let s = size; s >= 30; s -= 2) {
      font(s, bold);
      const lines = [""];
      for (const ch of text.trim()) {
        const last = lines.length - 1;
        if (ch === "\n") lines.push("");
        else if (ctx.measureText(lines[last] + ch).width > width) {
          const chars = Array.from(lines[last]);
          const carry = /[，。？！、；：）”》]/.test(ch) || /[（“《]$/.test(lines[last]) ? chars.pop() : "";
          lines[last] = chars.join("");
          lines.push((carry || "") + ch);
        }
        else lines[last] += ch;
      }
      const step = s * (bold ? 1.23 : 1.57);
      if (lines.length * step <= height) {
        const top = bold ? y + (height - lines.length * step) / 2 : y;
        lines.forEach((line, i) => ctx.fillText(line, x, top + step * i));
        return;
      }
    }
    throw Error("第 " + (page + 1) + " 张文字或换行太多，请精简后再导出。");
  }
  ctx.textBaseline = "top";
  ctx.fillStyle = paper;
  ctx.fillRect(0, 0, 1080, 1440);
  if (illustratedStyle(style)) backdrop(ctx, style, theme, false);
  if (style === "chalk") {
    ctx.strokeStyle = "#ebbc83";
    ctx.lineWidth = 42;
    ctx.strokeRect(0, 0, 1080, 1440);
    ctx.strokeStyle = "#bee4cb1a";
    ctx.lineWidth = 2;
    for (let i = 51; i < 1440; i += 52) {
      ctx.beginPath();
      ctx.moveTo(22, i); ctx.lineTo(1058, i);
      if (i < 1058) { ctx.moveTo(i, 22); ctx.lineTo(i, 1418); }
      ctx.stroke();
    }
    ctx.fillStyle = "#fffdf0";
    ctx.fillRect(813, 1390, 123, 24);
    ctx.fillStyle = "#ffb7a8";
    ctx.fillRect(715, 1390, 78, 24);
  }
  ctx.fillStyle = ink;
  if (!illustratedStyle(style) && style !== "chalk") ctx.fillRect(0, 0, 1080, 24);
  font(36, true);
  ctx.fillText(style === "chalk" ? "今 日 小 课 堂" : "每 日 学 习 笔 记", 86, 91);
  ctx.fillText("0" + (page + 1) + " / 04", 841, 91);
  ctx.fillRect(86, 171, 908, 3);
  if (!page) {
    if (style === "chalk") {
      ctx.fillStyle = red;
      block(displayTitle, 86, 220, 908, 452, titleSize, true);
      ctx.strokeStyle = "#ffada4";
      ctx.lineWidth = 10;
      ctx.lineCap = "round";
      ctx.stroke(new Path2D("M90 700 Q395 671 931 690 M325 721 Q605 693 982 704"));
      draft.cards.forEach(({ heading }, i) => {
        const y = 820 + i * 170;
        ctx.strokeStyle = "#f9f8da";
        ctx.lineWidth = 5;
        ctx.strokeRect(100, y + 25, 60, 60);
        ctx.strokeStyle = "#95eace";
        ctx.lineWidth = 10;
        ctx.beginPath();
        ctx.moveTo(111, y + 46); ctx.lineTo(138, y + 70); ctx.lineTo(180, y + 9); ctx.stroke();
        ctx.fillStyle = ink;
        block(heading, 219, y, 770, 120, 62, true);
      });
      return;
    }
    ctx.fillStyle = "#ffe192";
    ctx.fillRect(86, 700, 616, 40);
    ctx.fillStyle = ink;
    block(displayTitle, 86, 226, 904, 470, titleSize, true);
    ctx.fillRect(0, 822, 1080, 618);
    draft.cards.forEach(({ heading }, i) => {
      const y = 916 + i * 156;
      ctx.fillStyle = "#ffdb80";
      font(47, true);
      ctx.fillText("0" + (i + 1), 86, y + 28);
      ctx.fillStyle = paper;
      block(heading, 205, y, 783, 120, 56, true);
    });
  } else {
    const card = draft.cards[page - 1];
    ctx.fillStyle = red;
    font(55, true);
    ctx.fillText("0" + page, 86, 244);
    ctx.fillStyle = ink;
    block(card.heading, 86, 350, 908, 240, 88, true);
    ctx.fillStyle = panel;
    if (style === "folio") ctx.fillStyle=paper;
    ctx.beginPath();ctx.roundRect(66,610,948,716,style === "meadow" ? 54 : 0);ctx.fill();
    if (style === "editorial") {
      ctx.fillStyle="#ffce56";
      ctx.save();ctx.translate(806,613);ctx.rotate(-.06);ctx.fillRect(-100,-24,200,48);ctx.restore();
    }
    ctx.fillStyle = ink;
    block(card.text, 114, 675, 852, 602, 60);
    ctx.fillStyle = red;
    ctx.fillRect(114, 608, 126, 9);
  }
}
