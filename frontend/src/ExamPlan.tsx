import { ArrowUp, ArrowDown, Trash2, Plus, RotateCcw } from "lucide-react";
export type Part = { heading: string; count: number; points: number };
type Template = [string, number, number][];
const choices = [
  "选择题",
  "情景交际",
  "文言文阅读",
  "现代文阅读",
  "填空题",
  "判断题",
  "看拼音写词语",
  "词句运用",
  "古诗文默写",
  "阅读理解",
  "习作",
  "看图写话",
  "计算题",
  "操作题",
  "解决问题",
  "解答题",
  "完形填空",
  "词汇运用",
  "书面表达",
  "实验探究题",
  "材料分析题",
  "简答题",
  "综合题",
];
function template(subject: string, grade: string, kind: string): Template {
  const low = ["一年级", "二年级"].includes(grade),
    junior = ["七年级", "八年级", "九年级"].includes(grade);
  if (kind === "随堂练习")
    return [
      ["选择题", 4, 40],
      ["填空题", 3, 30],
      [subject === "数学" ? "解决问题" : "简答题", 2, 30],
    ];
  if (subject === "语文") {
    if (low)
      return [
        ["选择题", 5, 20],
        ["看拼音写词语", 5, 20],
        ["填空题", 5, 20],
        ["阅读理解", 4, 20],
        ["看图写话", 1, 20],
      ];
    if (junior)
      return [
        ["选择题", 5, 10],
        ["古诗文默写", 5, 10],
        ["词句运用", 2, 6],
        ["文言文阅读", 4, 12],
        ["现代文阅读", 6, 22],
        ["习作", 1, 40],
      ];
    return [
      ["选择题", 6, 12],
      ["看拼音写词语", 4, 8],
      ["填空题", 4, 12],
      ["词句运用", 4, 8],
      ["阅读理解", 6, 30],
      ["习作", 1, 30],
    ];
  }
  if (subject === "数学")
    return junior
      ? [
          ["选择题", 10, 30],
          ["填空题", 5, 15],
          ["计算题", 3, 15],
          ["解答题", 5, 40],
        ]
      : [
          ["选择题", 5, 10],
          ["填空题", 10, 20],
          ["判断题", 5, 5],
          ["计算题", 6, 30],
          ["操作题", 2, 10],
          ["解决问题", 5, 25],
        ];
  if (subject === "英语")
    return [
      ["选择题", 10, 20],
      ["词汇运用", 5, 10],
      [junior ? "完形填空" : "情景交际", 5, 15],
      ["阅读理解", 10, 40],
      ["书面表达", 1, 15],
    ];
  if (["物理", "化学", "科学", "生物"].includes(subject))
    return [
      ["选择题", 10, 30],
      ["填空题", 5, 20],
      ["实验探究题", 3, 30],
      ["综合题", 2, 20],
    ];
  return [
    ["选择题", 10, 30],
    ["填空题", 5, 20],
    ["简答题", 3, 30],
    ["材料分析题", 2, 20],
  ];
}
export function recommended(
  subject: string,
  grade: string,
  kind: string,
  score: number,
): Part[] {
  const rows = template(subject, grade, kind),
    total = Math.max(1, Math.floor(score) || 1);
  let cumulative = 0,
    assigned = 0;
  return rows.flatMap(([heading, n, weight]) => {
    cumulative += weight;
    const points = Math.round((total * cumulative) / 100) - assigned;
    assigned += points;
    return points ? [{ heading, count: Math.min(n, points), points }] : [];
  });
}
export function planError(parts: Part[], score: number) {
  const delta = score - parts.reduce((sum, p) => sum + p.points, 0);
  if (
    parts.some(
      (p) =>
        !p.heading.trim() ||
        !Number.isInteger(p.count) ||
        !Number.isInteger(p.points) ||
        p.count < 1 ||
        p.count > 80 ||
        p.points < p.count,
    )
  )
    return "请填写题型，每大题设 1–80 小题，每小题至少 1 分。";
  if (delta)
    return delta > 0
      ? `还差 ${delta} 分，请调整大题分值。`
      : `已超出 ${-delta} 分，请调整大题分值。`;
  return "";
}
const numbers = "一二三四五六七八九十".split("").concat(["十一", "十二"]);
export function ExamPlan({
  parts,
  score,
  update,
}: {
  parts: Part[];
  score: number;
  update: (p: Part[] | null) => void;
}) {
  const points = parts.reduce((s, p) => s + p.points, 0),
    count = parts.reduce((s, p) => s + p.count, 0),
    issue = planError(parts, score);
  function edit(i: number, part: Partial<Part>) {
    update(parts.map((p, k) => (i === k ? { ...p, ...part } : p)));
  }
  function move(i: number, d: number) {
    const copy = [...parts];
    [copy[i], copy[i + d]] = [copy[i + d], copy[i]];
    update(copy);
  }
  return (
    <section className="examplan">
      <h3 className="between">
        试卷结构
        <button type="button" onClick={() => update(null)}>
          <RotateCcw size={14} />
          恢复推荐
        </button>
      </h3>
      <p>可选题型或自定义。切换年级、科目或试卷类型后将恢复推荐结构。</p>
      <div className="planrow planhead">
        <span>题型</span>
        <span>小题数</span>
        <span>总分</span>
        <span>顺序</span>
      </div>
      {parts.map((p, i) => {
        const name = `第${numbers[i]}大题`,
          base = Math.floor(p.points / p.count),
          remainder = p.points % p.count;
        return (
          <div className="planrow" key={i}>
            <div>
              <strong>{numbers[i]}</strong>
              <select
                aria-label={name + "题型"}
                value={choices.includes(p.heading) ? p.heading : ""}
                onChange={(e) => edit(i, { heading: e.target.value })}
              >
                {choices.map((c) => (
                  <option key={c}>{c}</option>
                ))}
                <option value="">自定义题型</option>
              </select>
            </div>
            <input
              type="number"
              aria-label={name + "小题数"}
              min={1}
              max={80}
              required
              value={p.count || ""}
              onChange={(e) => edit(i, { count: +e.target.value })}
            />
            <input
              type="number"
              aria-label={name + "总分"}
              min={p.count || 1}
              max={500}
              required
              value={p.points || ""}
              onChange={(e) => edit(i, { points: +e.target.value })}
            />
            <div>
              {[
                [-1, "上移"],
                [1, "下移"],
              ].map(([d, label]) => (
                <button
                  type="button"
                  key={label}
                  aria-label={label + name}
                  disabled={!parts[i + Number(d)]}
                  onClick={() => move(i, Number(d))}
                >
                  {d === -1 ? <ArrowUp /> : <ArrowDown />}
                </button>
              ))}
              <button
                type="button"
                aria-label={"删除" + name}
                disabled={parts.length === 1}
                onClick={() => update(parts.filter((_, k) => k !== i))}
              >
                <Trash2 />
              </button>
            </div>
            {!choices.includes(p.heading) && (
              <input
                className="customPart"
                aria-label={name + "自定义名称"}
                maxLength={32}
                required
                placeholder="输入自定义题型"
                value={p.heading}
                onChange={(e) => edit(i, { heading: e.target.value })}
              />
            )}
            {p.count > 0 && p.points >= p.count && (
              <small>
                {remainder
                  ? `前 ${p.count - remainder} 题各 ${base} 分，后 ${remainder} 题各 ${base + 1} 分`
                  : `每题 ${base} 分`}
              </small>
            )}
          </div>
        );
      })}
      <div className="between planfoot">
        <button
          type="button"
          disabled={parts.length >= 12}
          onClick={() =>
            update([
              ...parts,
              { heading: "", count: 1, points: Math.max(1, score - points) },
            ])
          }
        >
          <Plus size={16} />
          添加大题
        </button>
        <span>
          {parts.length} 大题 · {count} 小题 · {points} / {score} 分
        </span>
      </div>
      {issue && (
        <p className="error" role="alert">
          {issue}
        </p>
      )}
    </section>
  );
}
