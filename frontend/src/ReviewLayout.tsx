const layouts = { smart: "智能排版", table: "表格优先", text: "纯文本" };
export type Layout = keyof typeof layouts;

export function ReviewLayout({ value, change }: {
  value: Layout | undefined;
  change: (layout: Layout) => void;
}) {
  return (
    <div>
      <b>内容排版</b>
      <div className="seg review-layout" role="group" aria-label="内容排版">
        {(Object.keys(layouts) as Layout[]).map(layout => (
          <button key={layout} type="button" aria-pressed={value === layout}
            className={value === layout ? "active" : ""}
            onClick={() => change(layout)}>
            {layouts[layout]}
          </button>
        ))}
      </div>
      {value === "smart" && <small>正文分段讲解，重点知识用表格对照。</small>}
    </div>
  );
}
