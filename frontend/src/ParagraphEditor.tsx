import { useEffect, useRef, useState } from "react";
import { AlignCenter, AlignLeft, AlignRight, ArrowLeft, Bold, Check, Eye, Redo2, RotateCcw, Trash2, Undo2 } from "lucide-react";
import "./paragraphEditor.css";

type Alignment = "left" | "center" | "right";
type Edit = {text?: string | null; align?: Alignment | null; bold?: boolean | null; deleted?: boolean};
export type Edits = Record<string, Edit>;
export type Paragraph = {
  key: string;
  kind: "title" | "heading" | "passage-title" | "passage" | "prose" | "question" | "solution" | "table";
  text: string;
  align: Alignment | "justify";
  bold: boolean;
  indent: number;
  parent?: string;
  prefix?: string;
  options?: string[];
  cells?: string[];
  figure?: boolean;
};
const names = { title:"文档标题", heading:"小节标题", "passage-title":"篇名", passage:"段落",
  prose:"正文", question:"题目或条目", solution:"答案或解析", table:"表格" };
const alignments = [["left", "左对齐", AlignLeft], ["center", "居中", AlignCenter], ["right", "右对齐", AlignRight]] as const;
type Snapshot = { edits: Edits; focus: string };

export function ParagraphEditor({paragraphs, initial, color, zoom, cancel, commit}: {
  paragraphs: Paragraph[]; initial: Edits; color: boolean; zoom: number;
  cancel: () => void; commit: (edits: Edits, save: boolean) => Promise<void>;
}) {
  const original = useRef(initial);
  const [edits, setEdits] = useState(original.current);
  const [focus, select] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const undo = useRef<Snapshot[]>([]), redo = useRef<Snapshot[]>([]);
  const typing = useRef("");
  const sheet = useRef<HTMLDivElement>(null);
  const selected = paragraphs.find(p => p.key === focus);
  const current = edits[focus];
  const visible = paragraphs.filter(p => !edits[p.key]?.deleted && !(p.parent && edits[p.parent]?.deleted));
  const changes = Object.keys(edits).length;
  const dirty = edits !== original.current;
  const deleted = paragraphs.filter(p => edits[p.key]?.deleted);
  useEffect(() => {
    if (!dirty) return;
    function warn(event: BeforeUnloadEvent) { event.preventDefault(); event.returnValue = true; }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  function update(next: Edits, input = "") {
    if (!input || typing.current !== input) {
      undo.current.push({edits, focus});
      if (undo.current.length > 100) undo.current.shift();
    }
    typing.current = input;
    redo.current = [];
    setError("");
    setEdits(next);
  }
  function patch(key: string, change: Edit) {
    update({...edits, [key]: {...edits[key], ...change}}, change.text !== undefined ? key : "");
    if (change.deleted) select("");
  }
  function restore(key: string) {
    const next = {...edits};
    delete next[key];
    update(next);
  }
  function history(back: boolean) {
    const previous = (back ? undo : redo).current.pop();
    if (!previous) return;
    (back ? redo : undo).current.push({edits, focus});
    typing.current = "";
    setEdits(previous.edits);
    select(previous.focus);
    setError("");
  }
  function close() {
    if (!dirty || confirm("放弃本次手动编辑？")) cancel();
  }
  async function finish(save: boolean) {
    if (busy) return;
    const blank = visible.find(p => p.kind !== "table" && !((edits[p.key]?.text ?? p.text).trim()) && p.text.trim());
    if (blank) {
      setError("这段文字已清空。请填写内容，或点击“删除”移除整段。");
      sheet.current?.querySelector<HTMLTextAreaElement>(`[data-key="${blank.key}"]`)?.focus();
      return;
    }
    if (!visible.some(p => p.text.trim())) return setError("请至少保留一段内容。");
    setBusy(true);
    try {
      await commit(edits, save);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }
  return <>
    <button className="back" disabled={busy} onClick={close}><ArrowLeft size={17}/>返回成品预览</button>
    <div className="preview-workspace chat-collapsed manual-workspace" onKeyDown={e => {
      if (e.nativeEvent.isComposing || busy || !(e.ctrlKey || e.metaKey)) return;
      const key = e.key.toLowerCase();
      if (key === "z" || key === "y") { e.preventDefault(); history(key === "z" && !e.shiftKey); }
      if (key === "s") { e.preventDefault(); if (dirty) finish(true); }
      if (key === "b" && selected) { e.preventDefault(); patch(focus, {bold: !(current?.bold ?? selected.bold)}); }
    }}>
      <div className="viewer">
        <fieldset className="manual-toolbar" disabled={busy} aria-label="段落格式"
          onMouseDown={e => e.preventDefault()}>
          <button title="撤销 (Ctrl+Z)" aria-label="撤销" disabled={!undo.current.length} onClick={() => history(true)}><Undo2/></button>
          <button title="重做 (Ctrl+Y)" aria-label="重做" disabled={!redo.current.length} onClick={() => history(false)}><Redo2/></button>
          <i/>
          {alignments.map(([align,label,Icon]) =>
            <button key={align} disabled={!selected} aria-pressed={(current?.align ?? selected?.align) === align}
              onClick={() => patch(focus,{align})}><Icon/>{label}</button>)}
          <i/>
          <button title="整段加粗 (Ctrl+B)" disabled={!selected} aria-pressed={current?.bold ?? selected?.bold ?? false}
            onClick={() => patch(focus,{bold: !(current?.bold ?? selected?.bold)})}><Bold/>加粗</button>
          <button className="manual-delete" disabled={!selected} onClick={() => patch(focus,{deleted:true})}><Trash2/>删除</button>
        </fieldset>
        <div className="pages">
          <div ref={sheet} className={"manual-paper" + (color ? " in-color" : "")}
            style={{width: zoom + "%"}}>
            {visible.map(p => {
              if (p.kind === "table") return <div className="manual-table" key={p.key}>{p.text} · 表格保留原样</div>;
              const edit = edits[p.key];
              const text = edit?.text ?? p.text;
              return <div key={p.key} className={`manual-row ${p.kind}${focus === p.key ? " selected" : ""}`}
                style={{textAlign: edit?.align ?? p.align, fontWeight:(edit?.bold ?? p.bold) ? 700 : 400}}>
                <div className="manual-line">
                  {p.prefix && <span className="manual-prefix">{p.prefix}</span>}
                  <div className="manual-field" data-text={text} style={{textIndent:(edit?.align ? 0 : p.indent) + "em"}}>
                    <textarea aria-label={names[p.kind]} data-key={p.key} rows={1} disabled={busy}
                      value={text} spellCheck={false} maxLength={10000}
                      onFocus={() => select(p.key)} onBlur={() => {typing.current = "";}}
                      onChange={e => patch(p.key, {text:e.target.value})}/>
                  </div>
                </div>
                {p.options?.length ? <div>{p.options.map((s,i) => String.fromCharCode(65+i)+". "+s).join("　　")}</div> : null}
                {p.cells?.length ? <div>{p.cells.join("　")}</div> : null}
                {p.figure && <small>配图保留在预览中</small>}
              </div>;
            })}
          </div>
        </div>
      </div>
      <aside className="panel finished-panel preview-panel manual-panel">
        <div className="panel-heading"><h3>手动编辑</h3></div>
        <strong>{selected ? "正在编辑" + names[selected.kind] : "点击纸张上的文字开始编辑"}</strong>
        <small>直接输入改字，用上方工具调整整段格式。删除题目时，当前成品中对应的配图、答案和解析也会移除。</small>
        <small>修改仅用于这份成品，不改变原稿和关联文件。替换原稿后手动修改会重置。分页、题号和答题区以预览为准。</small>
        <div className="manual-summary" role="status">调整 {changes - deleted.length} 处 · 删除 {deleted.length} 处</div>
        {selected && current && <button disabled={busy} onClick={() => restore(focus)}>还原当前段落</button>}
        {!!deleted.length && <details className="manual-removed">
          <summary>恢复已删除的内容（{deleted.length}）</summary>
          {deleted.map(p => <button key={p.key} disabled={busy} onClick={() => restore(p.key)}>
            <RotateCcw size={14}/><span>{p.text || "空行"}</span>
          </button>)}
        </details>}
        {error && <div role="alert" className="error">{error}</div>}
        <button className="primary full" disabled={busy || !dirty} onClick={() => finish(true)}><Check size={17}/>{busy ? "正在处理…" : "保存修改"}</button>
        <button className="outline full" disabled={busy} onClick={() => dirty ? finish(false) : cancel()}><Eye size={17}/>预览效果</button>
        <button disabled={busy || !changes} onClick={() => update({})}><RotateCcw size={15}/>清除手动修改</button>
        <button disabled={busy} onClick={close}>取消编辑</button>
      </aside>
    </div>
  </>;
}
