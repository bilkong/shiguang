import { earlySample, formats } from "./Early";
import { recommendation, shenzhen } from "./editions";
export const modes = ["智能出卷", "备课资料", "复习资料", "幼儿早教"];
export const descriptions = [
  "按教材范围、难度和分值组卷，配套参考答案与详细解析。",
  "梳理教学目标与重难点，设计课堂活动、板书和课后练习。",
  "精选核心考点和易错点，按复习范围灵活分节。单元复习简明讲解，期中、期末和全册复习约 2 万字。",
  "用场景插画和认知图卡，设计亲子游戏、互动故事和一周计划。",
];
export const kinds = [
  ["单元测试", "随堂练习", "月考试卷", "期中考试", "期末考试", "模拟考试"],
  ["1 课时", "2 课时", "3 课时", "单元整体教学"],
  ["单元复习", "期中复习", "期末复习", "专项突破", "中考复习"],
  Object.keys(formats),
];
export const initial = {
  grade: "五年级",
  subject: "数学",
  edition: recommendation("五年级", "数学"),
  region: shenzhen,
  customEdition: "",
  volume: "下册",
  scope: "",
  score: 100,
  difficulty: "适中",
  extra: "",
  online: true,
};
export const grades = Array.from("一二三四五六七八九", (g) => g + "年级");
export const subjects = (grade: string) => {
  const n = grades.indexOf(grade) + 1;
  return [
    "语文",
    "数学",
    "英语",
    "道德与法治",
    "科学",
    ...(n >= 7 ? ["历史", "地理", "生物"] : []),
    ...(n >= 8 ? ["物理"] : []),
    ...(n >= 9 ? ["化学"] : []),
    "音乐",
    "美术",
    "体育",
    "信息科技",
  ];
};
export type Result = {
  reduced?: boolean;
  reviewLayout?: import("./ReviewLayout").Layout;
  initialPdf?: Blob;
  material: { title: string; sections: unknown[] };
  sources: { url: string; title: string }[];
};
export const chineseReview: Result = {
  sources: [],
  material: {
    title: "八年级语文上册 · 文言文阅读复习",
    sections: [
      {
        heading: "一、怎样读懂山水小品",
        items: [
          { text: "先圈出景物，再找描写它的动词。读《三峡》时，把“沿溯阻绝”和“素湍绿潭”放在一起想一想：同一条江，为什么有时船不能通行，有时却能看清倒影？" },
          { text: "答题时先点明季节，再引用原文说出水的特点。写到情感时，联系作者的处境，避免只写“热爱自然”。" },
        ],
      },
      {
        heading: "二、山水小品精读",
        caption: "四篇文言文的字词、翻译与情感",
        columns: ["篇目与作者", "重点字词", "原句与翻译", "主旨情感"],
        items: [
          { text: "《三峡》\n郦道元（北魏）", cells: [
            "自非：如果不是。\n奔：飞奔的马。\n疾：快。",
            "虽乘奔御风，不以疾也。\n**即使骑着飞奔的马，驾着风，也不如它快。**",
            "以夸张和对比突出夏水之急，表现三峡的壮美。",
          ] },
          { text: "《答谢中书书》\n陶弘景（南朝梁）", cells: [
            "四时：四季。\n歇：消散。\n与：参与，这里指欣赏。",
            "晓雾将歇，猿鸟乱鸣。\n**清晨的薄雾将要消散，猿和鸟此起彼伏地鸣叫。**",
            "以声音写清晨山林的生机，表达沉醉山水的愉悦。",
          ] },
          { text: "《记承天寺夜游》\n苏轼（北宋）", cells: [
            "念：考虑，想到。\n相与：共同，一起。\n但：只是。",
            "但少闲人如吾两人者耳。\n**只是缺少像我们两个这样清闲的人罢了。**",
            "“闲”既有贬谪的感慨，也有赏月的闲适与旷达。",
          ] },
          { text: "《与朱元思书》\n吴均（南朝梁）", cells: [
            "俱：全，都。\n许：表示约数。\n息心：平息追名逐利的心。",
            "急湍甚箭，猛浪若奔。\n**湍急的水流比箭还快，汹涌的浪像飞奔的马。**",
            "以比喻写水势，寄托对自然的喜爱和对名利的淡泊。",
          ] },
        ],
      },
      {
        heading: "三、文言现象辨析",
        caption: "通假字与一词多义",
        columns: ["类型", "例句", "说明"],
        items: [
          { text: "通假字", cells: ["略无阙处", "“阙”同“缺”，空隙、缺口。"] },
          { text: "通假字", cells: ["蝉则千转不穷", "“转”同“啭”，这里指蝉鸣。"] },
          { text: "一词多义", cells: ["自三峡七百里中／自非亭午夜分", "自：**在**／**如果**。"] },
          { text: "一词多义", cells: ["沿溯阻绝／绝巘多生怪柏／哀转久绝", "绝：断绝／极高的／消失。"] },
        ],
      },
      {
        heading: "四、迁移练习",
        items: [{
          text: "“虽乘奔御风，不以疾也”和“急湍甚箭，猛浪若奔”都写水流湍急。两句中的“奔”意思相同吗？写法有何不同？",
          answer: "都指飞奔的马。前句用骑马驾风的速度反衬江水之快，后句把猛浪比作奔马，写出水势之猛。",
        }],
      },
    ],
  },
};
export const samples: Result[] = [
  {
    material: {
      title: "八年级数学 · 综合练习",
      sections: [
        {
          heading: "基础计算",
          items: [
            {
              text: "计算 $\\frac{3}{4}+\\frac{5}{6}$，结果化为最简分数。",
              answer: "$\\frac{19}{12}$",
              explanation:
                "将两个分数通分，分母为 12，分子之和为 9 + 10 = 19。",
              score: 20,
            },
          ],
        },
        {
          heading: "图形与函数",
          items: [
            {
              text: "如图，已知 $AB=4$，$BC=3$，$\\angle ABC=90^\\circ$，求斜边 AC 的长度。",
              figure: {
                type: "polygon",
                points: [
                  [0, 0],
                  [4, 0],
                  [4, 3],
                ],
              },
              score: 40,
              answer: "5",
              explanation: "由勾股定理，$AC=\\sqrt{4^2+3^2}=5$。",
            },
            {
              text: "下图是一次函数 $y=2x-1$ 的图像。求图像与两条坐标轴的交点坐标。",
              figure: { type: "function", coefficients: [0, 2, -1] },
              score: 40,
              answer: "$(0,-1)$ 与 $(\\frac{1}{2},0)$",
              explanation: "令 x 为零求纵截距，令 y 为零求横截距。",
            },
          ],
        },
      ],
    },
    sources: [],
  },
  {
    material: {
      title: "五年级数学 · 长方体的体积",
      sections: [
        {
          heading: "教学目标与难点",
          items: [
            {
              text: "用小正方体搭建长方体，解释长、宽、高与单位体积数量之间的关系。重点区分一层的个数和总层数。",
            },
          ],
        },
        {
          heading: "课堂活动 · 40 分钟",
          items: [
            {
              text: "导入（5 分钟）　展示两个不同形状的纸盒。提问，哪个盒子能装下更多相同的小方块？怎样验证？",
            },
            {
              text: "操作（15 分钟）　每组领取 24 个棱长 1 厘米的正方体。分别摆成每排 4 个、每层 3 排、共 2 层，以及每排 6 个、每层 2 排、共 2 层的长方体，记录观察结果。",
            },
            {
              text: "归纳（10 分钟）　请两组分享不同的摆法。引导学生说出每排个数 × 排数 × 层数，板书 $V=a\\times b\\times h$。",
            },
            {
              text: "迁移（10 分钟）　一个长 8 厘米、宽 3 厘米、高 2 厘米的长方体，体积是多少？",
              answer: "48 立方厘米。",
            },
          ],
        },
        {
          heading: "课后任务与反思",
          items: [
            {
              text: "测量一本书的长、宽、厚，估算它的体积。回看课堂记录，哪些同学仍会把平方厘米与立方厘米混淆？",
            },
          ],
        },
      ],
    },
    sources: [],
  },
  {
    material: {
      title: "五年级数学 · 异分母分数加减法",
      sections: [
        {
          heading: "核心知识",
          items: [
            {
              text: "分母不同，表示的分数单位也不同。先通分，把分数转化为相同单位，再把分子相加或相减。",
            },
          ],
        },
        {
          heading: "易错辨析",
          caption: "异分母加减法常见误区",
          columns: ["易错点", "错误做法", "正确思路"],
          items: [
            {
              text: "分母相加",
              cells: ["$\\frac{1}{2}+\\frac{1}{3}=\\frac{2}{5}$", "**先通分**，再算 $\\frac{3}{6}+\\frac{2}{6}=\\frac{5}{6}$。"],
            },
            {
              text: "只改分母",
              cells: ["$\\frac{1}{3}=\\frac{1}{6}$", "分子分母**同时乘 2**，得到 $\\frac{2}{6}$。"],
            },
          ],
        },
        {
          heading: "典型例题",
          items: [
            {
              text: "一根彩带长 1 米，第一次用去 $\\frac{1}{4}$ 米，第二次用去 $\\frac{1}{3}$ 米。还剩多少米？",
              answer: "$\\frac{5}{12}$ 米。",
              explanation:
                "把 1 米分成 12 等份，两次分别用去 3 份与 4 份，剩下 5 份。",
            },
          ],
        },
        {
          heading: "巩固练习",
          items: [
            {
              text: "计算 $\\frac{7}{8}-\\frac{1}{6}$。",
              answer: "$\\frac{17}{24}$。",
            },
          ],
        },
      ],
    },
    sources: [],
  },
  earlySample,
];
export async function api(path: string, body?: unknown, signal?: AbortSignal) {
  const res = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          signal,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : { signal },
  );
  if (!res.ok) {
    const d = await res.json().catch(() => ({}));
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : "请求失败，请检查输入内容和后端服务",
    );
  }
  return res;
}
