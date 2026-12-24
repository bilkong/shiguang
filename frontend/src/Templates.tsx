import { useState, useEffect } from "react";
import { Copy, Pencil, Plus, Trash2, ArrowLeft, RotateCcw } from "lucide-react";
import { api, modes, type Result } from "./data";
import type { Store } from "./Rules";
import "./templates.css";

export type Template = {
  id: string;
  name: string;
  subject: string;
  kind: string;
  grade: string;
  enabled: boolean;
  area: string;
  font: string;
  size: number;
  leading: number;
  align: string;
  gap: number;
  paragraphGap: number;
  questionNumbers: boolean;
  sectionNumbers: boolean;
  optionStyle: string;
  columns: number;
  newPage: boolean;
  perPage: number;
  cells: number;
  indent: number;
  paragraphs: string;
  lines: boolean;
  simple: number;
  analysis: number;
  maximum: number;
  spacing: number;
  numbering: string;
};
const areas: Record<string, string> = {
  line: "横线",
  blank: "空白区域",
  dashed: "虚线",
  grid: "方格",
  tian: "田字格",
  mi: "米字格",
  pinyin: "拼音格",
  essay: "作文格",
  english: "英语四线三格",
  axis: "坐标网格",
  vertical: "竖式计算格",
};
const kinds = [
  "全部题型",
  "阅读理解",
  "古诗词",
  "作文",
  "字词练习",
  "计算题",
  "应用题",
  "图形与坐标",
  "单词书写",
  "选择题",
  "填空题",
  "判断题",
  "简答题",
];
const grid = (t: Template) =>
  !["line", "blank", "dashed", "english", "pinyin"].includes(t.area);
const range = (start: number, end: number) =>
  Array.from({ length: end - start + 1 }, (_, i) => start + i);
function Sample({ t }: { t: Template }) {
  const math = t.subject === "数学",
    english = t.subject === "英语",
    read = t.kind === "阅读理解";
  const questions =
    math && t.kind === "应用题"
      ? [
          "每盒有 12 支铅笔，买 3 盒一共有多少支？",
          "两班各有 36 人，平均分成 8 组，每组多少人？",
          "请说明你的解题思路。",
        ]
      : math
        ? ["计算 36 × 12。", "列式计算 450 ÷ 15。", "请写出解题过程。"]
        : english
          ? ["Where is the kite?", "Why did Sam stop?", "What happens next?"]
          : t.kind === "作文"
            ? ["请以“雨后的校园”为题写一篇作文。"]
            : read
              ? [
                  "小禾把伞放在哪里？",
                  "请分析第一段的作用。",
                  "结合全文，谈谈你的理解。",
                ]
              : [
                  "请完成第一题。",
                  "请写出分析过程。",
                  "结合材料，谈谈你的理解。",
                ];
  const [urls, setUrls] = useState<Record<number, string>>({});
  useEffect(() => {
    let active = true;
    const paths: Record<number, string> = {};
    if (!t.lines || !grid(t)) return;
    const timer = setTimeout(async () => {
      try {
        await Promise.all(
          [...new Set([t.simple, t.analysis, t.maximum])].map(async (count) => {
            const res = await api("rules/guide", {
              ...t,
              name: "预览",
              simple: count,
              maximum: Math.max(t.simple, t.analysis, t.maximum),
            });
            const blob = await res.blob();
            if (active) paths[count] = URL.createObjectURL(blob);
          }),
        );
        if (active) setUrls(paths);
      } catch {
        if (active) setUrls({});
      }
    }, 100);
    return () => {
      active = false;
      clearTimeout(timer);
      Object.values(paths).forEach((path) => URL.revokeObjectURL(path));
    };
  }, [
    t.area,
    t.spacing,
    t.cells,
    t.simple,
    t.analysis,
    t.maximum,
    t.columns,
    t.lines,
  ]);
  return (
    <div className="rc-example tpl-example">
      <small>效果示意 · 学生版</small>
      <div
        style={{
          fontFamily: t.font === "默认" ? undefined : t.font,
          fontSize: t.size + "pt",
          lineHeight: t.leading / 100,
          textAlign: t.align as "left",
        }}
      >
        <h4>
          {t.sectionNumbers ? "一、" : ""}
          {read ? (english ? "A windy day" : "雨后的操场") : t.kind}
        </h4>
        {read && (
          <p
            style={{
              textIndent: t.indent + "em",
              marginBottom: t.paragraphGap + "pt",
            }}
          >
            {t.paragraphs === "numbered" ? "①" : ""}
            {english
              ? "Sam stopped at the school gate. His kite was still in the tree."
              : "雨停了，操场边的老槐树还在滴水。小禾把伞靠在门口，转身跑进教室。"}
          </p>
        )}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: `repeat(${t.columns},minmax(0,1fr))`,
            columnGap: 12,
          }}
        >
          {questions.map((q, i) => {
            const count = [t.simple, t.analysis, t.maximum][i];
            return (
              <div key={i} style={{ marginTop: t.gap + "pt" }}>
                {t.questionNumbers ? `${i + 1}. ` : ""}
                {q}
                {t.kind === "选择题" ? (
                  <div>
                    {["甲", "乙", "丙"].map((s, n) => (
                      <span key={n}>
                        {t.optionStyle === "letter"
                          ? "ABC"[n] + "."
                          : t.optionStyle === "pause"
                            ? `${"ABC"[n]}、`
                            : `（${"ABC"[n]}）`}
                        {s}　
                      </span>
                    ))}
                  </div>
                ) : (
                  t.lines &&
                  (grid(t)
                    ? urls[count] && <img alt="格纸示意" src={urls[count]} />
                    : range(1, count).map((n) => (
                        <div
                          key={n}
                          style={{
                            height: t.spacing + "pt",
                            borderBottom:
                              t.area === "blank"
                                ? "none"
                                : `1px ${t.area === "dashed" ? "dashed" : "solid"} #9ba7b7`,
                          }}
                        >
                          {["english", "pinyin"].includes(t.area) && (
                            <div className="tpl-four" />
                          )}
                        </div>
                      )))
                )}
              </div>
            );
          })}
        </div>
      </div>
      <small>
        小问示例　
        {
          (
            {
              full: "（1）（2）",
              half: "(1) (2)",
              circle: "① ②",
              none: "无编号",
            } as Record<string, string>
          )[t.numbering]
        }
        {t.perPage ? ` · 每 ${t.perPage} 个作答区换页` : ""}
      </small>
    </div>
  );
}
export default function Templates({ store }: { store: Store }) {
  const { library, defaults, options } = store.data!;
  const all = [library.layout, ...library.templates],
    builtin = [defaults.layout, ...defaults.templates];
  const [draft, set] = useState<Template>(),
    [subject, filter] = useState("");
  const existing = all.find((t) => t.id === draft?.id),
    base = builtin.find((t) => t.id === draft?.id);
  function create(from?: Template) {
    store.tell("");
    set({
      ...(from ?? {
        ...defaults.layout,
        subject: subject || "数学",
        kind: "应用题",
        indent: 0,
        area: "blank",
      }),
      name: from ? from.name.slice(0, 42) + " · 副本" : "",
      enabled: true,
      id: "tpl_" + crypto.randomUUID(),
    });
  }
  async function save(t: Template, remove = false) {
    const other = library.templates.filter((a) => a.id !== t.id);
    const next =
      t.id === "reading"
        ? { ...library, layout: t }
        : {
            ...library,
            templates: remove
              ? other
              : other.length === library.templates.length
                ? [...other, t]
                : library.templates.map((a) => (a.id === t.id ? t : a)),
          };
    if (
      await store.save(
        next,
        (remove ? "删除" : "保存") + "模板「" + t.name + "」",
      )
    ) {
      set(undefined);
      filter("");
    }
  }
  if (!draft)
    return (
      <section className="panel tpl-list">
        <div className="rc-row">
          <div>
            <h3>排版模板</h3>
            <p>按大题或小节匹配，可在资料预览中逐节指定。</p>
          </div>
          <div className="rc-actions">
            <select
              aria-label="筛选模板学科"
              value={subject}
              onChange={(e) => filter(e.target.value)}
            >
              <option value="">全部学科</option>
              {options.subject.map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
            <button className="primary" onClick={() => create()}>
              <Plus size={16} />
              新建排版模板
            </button>
          </div>
        </div>
        {all
          .filter((t) => !subject || subject === t.subject)
          .map((t) => (
            <div className="tpl-entry" key={t.id}>
              <div>
                <strong>{t.name}</strong>
                <small>
                  {builtin.some((a) => a.id === t.id) ? "内置" : "自定义"}
                </small>
                <p>
                  {t.subject} · {t.grade || "全年级"} · {t.kind}
                </p>
              </div>
              <div>
                {t.lines ? areas[t.area] : "无答题区"} ·{" "}
                {t.columns === 1 ? "单栏" : "双栏"}
              </div>
              <div className="rc-actions">
                <button
                  role="switch"
                  className="rc-switch"
                  aria-checked={t.enabled}
                  aria-label={"启用" + t.name}
                  disabled={store.busy}
                  onClick={() => save({ ...t, enabled: !t.enabled })}
                >
                  <i />
                </button>
                <button
                  onClick={() => {
                    store.tell("");
                    set(t);
                  }}
                >
                  <Pencil size={14} />
                  编辑
                </button>
                <button onClick={() => create(t)}>
                  <Copy size={14} />
                  复制
                </button>
                {!builtin.some((a) => a.id === t.id) && (
                  <button
                    aria-label={"删除" + t.name}
                    disabled={store.busy}
                    onClick={() => {
                      if (
                        confirm(
                          "删除模板？原来指定此模板的小节将恢复自动匹配。",
                        )
                      )
                        save(t, true);
                    }}
                  >
                    <Trash2 size={15} />
                  </button>
                )}
              </div>
            </div>
          ))}
        {!all.some((t) => !subject || subject === t.subject) && (
          <p className="rc-empty">
            该学科还没有模板，可以新建或从其他学科复制。
          </p>
        )}
        <p>
          优先匹配具体题型，再按年级、学段、全年级选择。条件相同时，后创建的模板优先。停用后不再参与排版。
        </p>
      </section>
    );
  const t = draft;
  function update(k: keyof Template, v: string | number | boolean) {
    set({ ...t, [k]: v });
  }
  function select(
    k: keyof Template,
    label: string,
    values: (number | string)[] | Record<string, string>,
    disabled = false,
  ) {
    const items = Array.isArray(values)
      ? values.map((v) => [v, v])
      : Object.entries(values);
    return (
      <label>
        {label}
        <select
          disabled={disabled}
          value={String(t[k])}
          onChange={(e) =>
            update(
              k,
              typeof t[k] === "number" ? +e.target.value : e.target.value,
            )
          }
        >
          {items.map(([v, name]) => (
            <option key={v} value={v}>
              {name}
            </option>
          ))}
        </select>
      </label>
    );
  }
  function toggle(k: keyof Template, label: string) {
    return (
      <button
        className="tpl-toggle"
        role="switch"
        aria-label={label}
        aria-checked={!!t[k]}
        onClick={() => update(k, !t[k])}
      >
        {label}
        <span className="rc-switch" aria-checked={!!t[k]}>
          <i />
        </span>
      </button>
    );
  }
  const warning =
    !t.name.trim() || !t.kind.trim()
      ? "请填写模板名称和题型。"
      : all.some((a) => a.id !== t.id && a.name === t.name.trim())
        ? "请使用不同的模板名称。"
        : t.lines && Math.max(t.simple, t.analysis) > t.maximum
          ? "简答和分析题行数不能超过上限。"
          : "";
  return (
    <>
      <button className="back" onClick={() => set(undefined)}>
        <ArrowLeft size={16} />
        返回模板列表
      </button>
      <section className="rc-layout panel">
        <div>
          <h3>{existing ? "编辑排版模板" : "新建排版模板"}</h3>
          <label>
            模板名称
            <input
              value={t.name}
              maxLength={48}
              placeholder="例如，小学数学应用题"
              onChange={(e) => update("name", e.target.value)}
            />
          </label>
          <div className="rc-fields">
            {select("subject", "适用学科", options.subject, !!base)}
            {select(
              "grade",
              "适用年级",
              Object.fromEntries(
                ["", "小学", "初中", ...options.grade].map((v) => [
                  v,
                  v || "全年级",
                ]),
              ),
            )}
            <label>
              适用题型
              <input
                disabled={!!base}
                list="templateKinds"
                value={t.kind}
                maxLength={40}
                onChange={(e) => update("kind", e.target.value)}
              />
              <datalist id="templateKinds">
                {kinds.map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </datalist>
            </label>
            {toggle("enabled", "启用模板")}
          </div>
          <p>
            {base
              ? "复制内置模板后可以更改学科和题型。"
              : "可输入自定义题型，按小节标题中的关键词匹配。"}
            {t.subject === "语文" && t.kind === "阅读理解"
              ? "段落序号偏好用于新生成的选文。"
              : ""}
          </p>
          <details open>
            <summary>答题区域</summary>
            {toggle("lines", "显示答题区")}
            {t.lines && (
              <>
                <div className="rc-fields">
                  {select("area", "书写样式", areas)}
                  {select("spacing", "行间距 / 格高（磅）", range(16, 40))}
                  {grid(t) && select("cells", "每行格数", range(4, 32))}
                </div>
                <div className="rc-fields rc-three">
                  {select("simple", "简答题行数", range(1, 24))}
                  {select("analysis", "分析题行数", range(1, 24))}
                  {select("maximum", "综合题及上限", range(1, 24))}
                </div>
                <p>统一留空时将三个行数设为相同值。格纸会按可用宽度缩放。</p>
              </>
            )}
          </details>
          <details open>
            <summary>正文与编号</summary>
            <div className="rc-fields">
              {select("indent", "首行缩进（字符）", range(0, 4))}
              {t.subject === "语文" &&
                t.kind === "阅读理解" &&
                select("paragraphs", "段落序号", {
                  auto: "按需使用",
                  none: "不添加",
                  numbered: "标注段号",
                })}
              {select("numbering", "小问编号", {
                full: "（1）（2）",
                half: "(1) (2)",
                circle: "① ②",
                none: "无编号",
              })}
              {select("optionStyle", "选项编号", {
                letter: "A. B.",
                bracket: "（A）（B）",
                pause: "A、B、",
              })}
              {toggle("questionNumbers", "题目编号")}
              {toggle("sectionNumbers", "试卷大题编号")}
            </div>
          </details>
          <details>
            <summary>字体与间距</summary>
            <div className="rc-fields">
              {select("font", "字体", [
                "默认",
                "宋体",
                "黑体",
                "楷体",
                "Arial",
                "Times New Roman",
              ])}
              {select("size", "字号（磅）", range(9, 20))}
              {select(
                "leading",
                "行距（%）",
                range(22, 50).map((n) => n * 5),
              )}
              {select("align", "对齐方式", {
                left: "左对齐",
                center: "居中",
                right: "右对齐",
                justify: "两端对齐",
              })}
              {select("gap", "题前间距（磅）", range(0, 40))}
              {select("paragraphGap", "段后间距（磅）", range(0, 36))}
            </div>
          </details>
          <details>
            <summary>分栏与分页</summary>
            <div className="rc-fields">
              {select("columns", "作答区分栏", { 1: "单栏", 2: "双栏" })}
              {select(
                "perPage",
                "每页作答区上限",
                Object.fromEntries(
                  range(0, 60).map((n) => [n, n ? String(n) : "自动"]),
                ),
              )}
              {toggle("newPage", "本节另起一页")}
            </div>
            <p>按独立作答区计数，双栏纸张按每个纸栏计算。</p>
          </details>
          {warning && <p role="alert">{warning}</p>}
          {store.error && <p role="alert">{store.error}</p>}
          <div className="rc-row tpl-save">
            {base ? (
              <button onClick={() => set(base)}>
                <RotateCcw size={14} />
                恢复默认值
              </button>
            ) : (
              <button onClick={() => set(undefined)}>取消</button>
            )}
            <button
              className="primary"
              disabled={!!warning || store.busy}
              onClick={() =>
                save({
                  ...t,
                  name: t.name.trim(),
                  kind: t.kind.trim(),
                  maximum: Math.max(t.maximum, t.simple, t.analysis),
                })
              }
            >
              保存模板
            </button>
          </div>
        </div>
        <Sample t={t} />
      </section>
    </>
  );
}

export type Assignments = Record<string, string>;
export function TemplatePicker({
  standardLayout, refresh,
  material,
  id,
  value,
  change,
}: {
  material: Result["material"];
  id: number;
  standardLayout: boolean;
  refresh: number;
  value: Assignments;
  change: (next: Assignments) => void;
}) {
  const [state, set] = useState<{
      choices: { id: string; name: string }[];
      automatic: Assignments;
    }>(),
    [error, fail] = useState("");
  const key = JSON.stringify(material);
  useEffect(() => {
    let live = true;
    fail("");
    api("rules/match", { material, mode: modes[id], standardLayout })
      .then((r) => r.json())
      .then((data) => {
        if (live) set(data);
      })
      .catch((e) => {
        if (live) fail(e.message);
      });
    return () => {
      live = false;
    };
  }, [key, id, standardLayout, refresh]);
  return (
    <details className="tpl-picker">
      <summary>分节排版模板{standardLayout && state && !error && ` · 自动匹配 ${Object.keys(state.automatic).length} 节`}</summary>
      {error && <small>{error}</small>}
      {state &&
        (
          material.sections as {
            columns?: string[];
            pictures?: string[];
            heading: string;
          }[]
        ).map((s, i) => {
          if (s.columns?.length || s.pictures?.length) return null;
          const k = String(i + 1),
            auto = state.choices.find((t) => t.id === state.automatic[k]);
          return (
            <label key={k}>
              {k}. {s.heading}
              <select
                value={value[k] || ""}
                onChange={(e) => {
                  const next = { ...value };
                  if (e.target.value) next[k] = e.target.value;
                  else delete next[k];
                  change(next);
                }}
              >
                <option value="">自动 · {auto?.name || "默认格式"}</option>
                <option value="off">不使用模板</option>
                {state.choices.map((t) => (
                  <option value={t.id} key={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </label>
          );
        })}
      <button type="button" onClick={() => change({})}>
        全部恢复自动
      </button>
    </details>
  );
}
