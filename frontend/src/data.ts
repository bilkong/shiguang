import { earlySample, formats } from "./Early";
import { recommendation, shenzhen } from "./editions";
export const modes = ["智能出卷", "备课资料", "复习资料", "幼儿早教"];
export const descriptions = [
  "按教材范围、难度和分值组卷，配套参考答案与详细解析。",
  "梳理教学目标与重难点，设计课堂活动、板书和课后练习。",
  "归纳核心考点与常见易错点，搭配典型例题和巩固练习。",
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
  initialPdf?: Blob;
  material: { title: string; sections: unknown[] };
  sources: { url: string; title: string }[];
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
          items: [
            {
              text: "判断 $\\frac{1}{2}+\\frac{1}{3}=\\frac{2}{5}$ 是否正确。",
              answer: "错误。",
              explanation:
                "不能把两个分母相加。以六分之一为共同单位，得到 $\\frac{3}{6}+\\frac{2}{6}=\\frac{5}{6}$。",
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
