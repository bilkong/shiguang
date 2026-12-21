/// <reference types="vite/client" />
import { useEffect, useMemo, useState, useRef } from "react";
import { TemplatePicker, type Assignments } from "./Templates";
import { PreviewRules } from "./Rules";
import { RevisionChat, type Conversation } from "./RevisionChat";
import {
  getDocument,
  GlobalWorkerOptions,
  type PDFDocumentProxy,
} from "pdfjs-dist";
import worker from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import {
  ChevronLeft,
  ChevronRight,
  Minus,
  Plus,
  Download,
  ArrowLeft,
  LoaderCircle,
  Printer,
  MessageSquareText,
  SlidersHorizontal,
  LayoutTemplate,
  PanelLeftClose,
  Pencil,
} from "lucide-react";
import { api, modes, type Result } from "./data";
import { ReviewLayout, type Layout } from "./ReviewLayout";
import { printDocument } from "./print";
import { useNavigate } from "react-router-dom";
import { PackagePlus } from "lucide-react";
import { ParagraphEditor, type Edits, type Paragraph } from "./ParagraphEditor";
GlobalWorkerOptions.workerSrc = worker;
export type FinishedLayout = {
  edits?: Edits;
  templateIds?:Assignments|null;
  standardLayout?: boolean;
  mode: Layout | "ai" | "source";
  tables: { section: number; labels: string[] }[];
};

type LayoutOptions = {
  path: string;
  version: number;
  saved: FinishedLayout | null;
  ai: boolean;
  pending?: boolean;
  save: (layout: FinishedLayout | null) => Promise<void>;
};

function sameLayout(a: FinishedLayout | null, b: FinishedLayout | null) {
  const key = (layout: FinishedLayout | null) => layout && JSON.stringify([
    layout.mode, layout.tables, layout.templateIds ?? null, !!layout.standardLayout,
    Object.entries(layout.edits ?? {}).map(([k,e]) => [k, e.text, e.align, e.bold, !!e.deleted]),
  ]);
  return key(a) === key(b);
}

export default function Preview({
  kind,
  result: original,
  defaultLayout,
  conversation,
  remember,
  id,
  demo,
  saved,
  commit,
  finished,
  back,
}: {
  kind: string;
  result: Result;
  defaultLayout: Layout;
  conversation?: Conversation;
  remember: (chat: Conversation) => void;
  id: number;
  demo: boolean;
  saved?: {standardLayout?:boolean;templateIds?:Assignments;teacher:boolean;color:boolean;paper:string;seal:boolean;binding:boolean;numbering:boolean;space:string};
  finished?: { layout?: LayoutOptions; path: string; actions: React.ReactNode };
  commit?: (params: object)=>Promise<void>;
  back: () => void;
}) {
  const navigate = useNavigate();
  const [targets,setTargets]=useState<{id:number;title:string}[]>([]);
  const picker=useRef<HTMLDialogElement>(null);
  const [target,selectTarget]=useState("");
  const [filename,setFilename]=useState("");
  const [format,setFormat]=useState("pdf");
  const [chat, setChat] = useState<Conversation>(conversation ?? { turns: [], cursor: 0 });
  const [pending, setPending] = useState("");
  const [titleDraft, setTitleDraft] = useState<string | null>(null);
  const editingTitle = titleDraft !== null;
  const [collapsed, setCollapsed] = useState(false);
  const lastEdit = chat.turns.slice(0, chat.cursor).reverse().find(t => t.material);
  const revised = lastEdit?.material;
  const result = useMemo(() => revised
    ? { ...original, material: revised, initialPdf: undefined }
    : original, [original, revised]);
  const [teacher, version] = useState(saved?.teacher ?? false),
    [color, theme] = useState(saved?.color ?? id !== 0),
    [page, go] = useState(1),
    [zoom, scale] = useState(75);
  const [doc, setDoc] = useState<PDFDocumentProxy>(),
    [busy, setBusy] = useState(""),
    [error, fail] = useState("");
  const canvas = useRef<HTMLCanvasElement>(null),
    pdf = useRef<Blob | null>(null),
    printFrame = useRef<HTMLIFrameElement | null>(null);
  useEffect(() => () => printFrame.current?.remove(), []);
  const [paper, setPaper] = useState(
    saved?.paper ?? (id === 0 && kind !== "随堂练习" ? "A3" : "A4"),
  );
  const [seal, setSeal] = useState(saved?.seal ?? false),
    [binding, setBinding] = useState(saved?.binding ?? false),
    [numbering, setNumbering] = useState(saved?.numbering ?? true),
    [space, setSpace] = useState(saved?.space ?? "normal");
  const [reviewLayout, setReviewLayout] = useState(conversation?.layout ?? defaultLayout);
  function updateChat(next: Conversation, layout = reviewLayout) {
    setReviewLayout(layout);
    setChat(next);
    remember({ ...next, layout });
  }
  function saveTitle() {
    const title = titleDraft?.trim();
    if (!title) return;
    setTitleDraft(null);
    if (title === result.material.title) return;
    const turns = chat.turns.slice(0, chat.cursor);
    turns.push({ manualTitle: true, material: { ...result.material, title } });
    updateChat({ turns, cursor: turns.length });
  }
  const options = finished?.layout;
  const [templateIds, setTemplates] = useState<Assignments>(saved?.templateIds ?? {});
  const [draft, setDraft] = useState(options?.saved ?? null);
  const [editing, setEditing] = useState<{ paragraphs: Paragraph[]; version: number }>();
  async function openEditor() {
    if (!options || busy) return;
    setBusy("editing");
    fail("");
    try {
      const response = await api(options.path + "/paragraphs", {version: options.version, layout: draft});
      setEditing({paragraphs: await response.json(), version: options.version});
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  const [standard, setStandard] = useState(saved?.standardLayout ?? false);
  const [refresh, setRefresh] = useState(0);
  const [before, setBefore] = useState<{draft: FinishedLayout | null; standard: boolean; ids: Assignments}>();
  const standardLayout = !!(standard || draft?.standardLayout);
  const dirty = !sameLayout(draft, options?.saved ?? null);
  const unsavedEdits = dirty && !!(Object.keys(draft?.edits ?? {}).length || Object.keys(options?.saved?.edits ?? {}).length);
  useEffect(() => {
    if (!unsavedEdits) return;
    function warn(event: BeforeUnloadEvent) { event.preventDefault(); event.returnValue = true; }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [unsavedEdits]);
  function reflow(undo = false) {
    setBefore(undo ? undefined : before ?? {draft, standard, ids: templateIds});
    if (options) {
      setDraft(undo && before ? before.draft : {
        ...draft, mode: draft?.mode ?? "source", tables: draft?.tables ?? [],
        templateIds: {}, standardLayout: true,
      });
    } else {
      setStandard(undo && before ? before.standard : true);
      setTemplates(undo && before ? before.ids : {});
    }
    setDoc(undefined);
    go(1);
    setRefresh(n => n + 1);
  }
  const standardButton = <>
    <button type="button" className="outline full" disabled={!!pending} onClick={() => reflow()}>
      <LayoutTemplate size={17}/>按规范排版
    </button>
    <small role="status">{before && doc ? "已按当前规范排版。" : "重新匹配各节模板，清理留行提示。"}不调用 AI，不改写原稿。</small>
    {before && <button type="button" onClick={() => reflow(true)}>撤销规范排版</button>}
  </>;
  const finishedPath = options?.path ?? finished?.path;
  const layoutVersion = options?.version;
  function chooseLayout(next: FinishedLayout | null) {
    setBefore(undefined);
    if (JSON.stringify(next) === JSON.stringify(draft)) return;
    setDoc(undefined);
    go(1);
    setDraft(next);
  }
  async function handleLayout(action: "ai" | "save") {
    if (!options || busy) return;
    setBusy(action);
    fail("");
    try {
      if (action === "save") { await options.save(draft); setBefore(undefined); }
      else {
        const response = await api(options.path + "/suggest", { version: options.version });
        chooseLayout({...await response.json(),edits:draft?.edits,templateIds:draft?.templateIds,standardLayout:draft?.standardLayout});
      }
    } catch (e) {
      fail(e instanceof Error ? e.message : "排版失败，请重试");
    } finally {
      setBusy("");
    }
  }
  const initialPdf = useRef(reviewLayout === defaultLayout ? result.initialPdf : undefined);
  const params = {
    standardLayout,
    templateIds,
    reviewLayout: id === 2 ? reviewLayout : undefined,
    material: result.material,
    mode: modes[id],
    teacher,
    color,
    paper,
    seal,
    binding,
    numbering,
    space,
  };
  useEffect(() => {
    let live = true,
      loaded: PDFDocumentProxy | undefined;
    fail("");
    setDoc(undefined);
    pdf.current = null;
    const controller = new AbortController();
    const pending = finishedPath && layoutVersion !== undefined
      ? api(finishedPath + "/preview", { version: layoutVersion, layout: draft }, controller.signal).then(r => r.blob())
      : finishedPath
      ? api(finishedPath, undefined, controller.signal).then(r => r.blob())
      : initialPdf.current
      ? Promise.resolve(initialPdf.current)
      : api("render", { ...params, output: "pdf" }, controller.signal).then((r) => r.blob());
    initialPdf.current = undefined;
    pending
      .then(async (b) => {
        if (!live) return;
        pdf.current = b;
        loaded = await getDocument({ data: await b.arrayBuffer() }).promise;
        if (live) {
          const count = loaded.numPages;
          go(current => Math.min(current, count));
          setDoc(loaded);
        }
        else loaded.destroy();
      })
      .catch((e) => {
        if (live) fail(e.message);
      });
    return () => {
      live = false;
      controller.abort();
      loaded?.destroy();
    };
  }, [finishedPath, layoutVersion, draft, teacher, color, finishedPath ? null : result, paper, seal, binding, numbering, space, reviewLayout, templateIds, standardLayout, refresh]);
  useEffect(() => {
    if (!doc || editing) return;
    let stop = false,
      cancel = () => {};
    doc
      .getPage(page)
      .then((p) => {
        if (stop || !canvas.current) return;
        const el = canvas.current,
          viewport = p.getViewport({ scale: 2.5 });
        el.width = viewport.width;
        el.height = viewport.height;
        const task = p.render({ canvas: el, viewport });
        cancel = () => task.cancel();
        return task.promise;
      })
      .catch((e) => {
        if (!stop) fail(e.message);
      });
    return () => {
      stop = true;
      cancel();
    };
  }, [doc, page, editing]);
  async function print() {
    if (!doc || busy) return;
    setBusy("print");
    fail("");
    printFrame.current?.remove();
    const frame = document.createElement("iframe");
    frame.className = "print-frame";
    frame.title = "资料打印";
    frame.setAttribute("aria-hidden", "true");
    document.body.append(frame);
    printFrame.current = frame;
    try {
      await printDocument(doc, result.material.title, frame);
    } catch {
      frame.remove();
      fail("打印准备失败，请重试，或下载 PDF 后打印。");
    } finally {
      setBusy("");
    }
  }
  async function saveProduct(append=false) {
    setBusy("product");
    fail("");
    try {
      const source={ ...params, output: "pdf" };
      if(commit) return await commit(source);
      if(append){
        await api("workshop/"+target+"/append",{source,name:filename.trim(),format});
        navigate("/products?id="+target+"&tab=files");
        return;
      }
      const saved = await (await api("delivery", {
        title: result.material.title.trim().slice(0, 120) || "未命名资料",
        source: { ...params, output: "pdf" },
      })).json();
      navigate("/products?id=" + saved.id);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  async function download(output: string) {
    setBusy(output);
    fail("");
    try {
      const blob =
        output === "pdf" && pdf.current
          ? pdf.current
          : await (await api("render", { ...params, output, page })).blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      const safeTitle = result.material.title.replace(/[\\/:*?"<>|]/g, "_");
      a.download = finished
        ? safeTitle.replace(/\.pdf$/i, "") + ".pdf"
        : safeTitle.slice(0, 80) +
        (id === 0 ? (teacher ? "_教师版" : "_学生版") : "") +
        "_" +
        paper +
        (output === "png" ? `_第${page}页` : "") +
        "." +
        output;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  if (editing && options) return (
    <ParagraphEditor paragraphs={editing.paragraphs} initial={draft?.edits ?? {}}
      color={color} zoom={zoom} cancel={() => setEditing(undefined)}
      commit={async (edits, save) => {
        if (editing.version !== options.version) throw Error("文件已更新，请复制需要保留的文字后刷新页面。");
        const next: FinishedLayout = {mode:"source", tables:[], ...draft, edits};
        if (save) await options.save(next);
        chooseLayout(next);
        setEditing(undefined);
      }} />
  );
  return (
    <>
      <button className="back" onClick={() => {
        if (!unsavedEdits || confirm("还有未保存的手动修改，确认离开？")) back();
      }}>
        <ArrowLeft size={17} />
        {finished ? "返回资料制作" : commit ? "返回商品" : "返回设置"}
      </button>
      <PreviewRules sections={result.material.sections} scene={modes[id]}/>
      <dialog ref={picker}>
        <strong>添加到已有商品</strong>
        {targets.length ? <>
          <label>选择商品<select value={target} onChange={e=>selectTarget(e.target.value)}>
            {targets.map(t=><option key={t.id} value={t.id}>SG{String(t.id).padStart(4,"0")} · {t.title}</option>)}
          </select></label>
          <label>文件名称<input value={filename} maxLength={120} onChange={e=>setFilename(e.target.value)}/></label>
          <label>交付格式<select value={format} onChange={e=>setFormat(e.target.value)}>
            <option value="pdf">PDF</option><option value="docx">Word</option><option value="both">PDF + Word</option>
          </select></label>
          <button className="primary full" disabled={!filename.trim()} onClick={()=>{picker.current?.close();saveProduct(true)}}>确认添加</button>
        </>:<p>还没有商品，请先保存为新商品。</p>}
        <button className="outline full" onClick={()=>picker.current?.close()}>取消</button>
      </dialog>
      <div className={"preview-workspace" + (finished || collapsed ? " chat-collapsed" : "")}>
        {!finished && <aside className="panel chat-panel">
          <div className="between panel-heading">
            <h3><MessageSquareText size={18} />AI 修改</h3>
            <button className="collapse-chat" aria-label="收起 AI 修改"
              title="收起 AI 修改" onClick={() => setCollapsed(true)}>
              <PanelLeftClose size={18} />
            </button>
          </div>
          <RevisionChat id={id} material={result.material} chat={chat}
            reviewLayout={params.reviewLayout}
            pending={pending} setPending={setPending}
            locked={!!busy || editingTitle} update={updateChat} />
        </aside>}
        <div className="viewer">
          <div className="tools">
            {options && <button className="manual-start" disabled={!!busy || !doc}
              onClick={openEditor}><Pencil size={16}/>{busy === "editing" ? "正在打开…" : "手动编辑"}</button>}
            {!finished && collapsed && (
              <button className="expand-chat" onClick={() => setCollapsed(false)}>
                <MessageSquareText size={18} />AI 修改
              </button>
            )}
            <div className="page-controls">
            <button
              aria-label="上一页"
              disabled={page <= 1}
              onClick={() => go(page - 1)}
            >
              <ChevronLeft />
            </button>
            {page} / {doc?.numPages || "–"}
            <button
              aria-label="下一页"
              disabled={!doc || page >= doc.numPages}
              onClick={() => go(page + 1)}
            >
              <ChevronRight />
            </button>
            <i />
            <button
              aria-label="缩小"
              disabled={zoom <= 50}
              onClick={() => scale(zoom - 25)}
            >
              <Minus />
            </button>
            {zoom}%
            <button
              aria-label="放大"
              disabled={zoom >= 200}
              onClick={() => scale(zoom + 25)}
            >
              <Plus />
            </button>
            </div>
            <button
              className="print-icon"
              aria-label="打印"
              title={busy === "print" ? "正在准备打印…" : "打印"}
              disabled={!doc || !!busy || editingTitle}
              onClick={print}
            >
              {busy === "print" ? (
                <LoaderCircle className="spin" />
              ) : (
                <Printer />
              )}
            </button>
          </div>
          <div className="pages">
            {doc ? (
              <canvas style={{ width: zoom + "%" }} ref={canvas} />
            ) : (
              <p>{error || "正在排版，请稍候…"}</p>
            )}
          </div>
        </div>
        {finished ? (
          <aside className="panel preview-panel finished-panel">
            <div className="panel-heading"><h3>成品预览</h3></div>
            <h2>{result.material.title}</h2>
            {options && <fieldset className="finished-layout" disabled={!!busy}>
              {standardButton}
              {id === 2 && <ReviewLayout value={draft?.mode === "ai" || draft?.mode === "source" ? undefined : draft?.mode}
                change={mode => chooseLayout({ ...draft, mode, tables: [] })} />}
              <div className="between">
                <button aria-pressed={!draft} onClick={() => {
                  if (!Object.keys(draft?.edits ?? {}).length || confirm("恢复原版会清除这份成品的手动修改。继续吗？")) chooseLayout(null);
                }}>原版</button>
                {options.ai && <button aria-pressed={draft?.mode === "ai"} onClick={() => handleLayout("ai")}>
                  {busy === "ai" ? "分析中…" : "AI 智能排版"}
                </button>}
              </div>
              <TemplatePicker standardLayout={standardLayout} refresh={refresh} material={result.material} id={id} value={draft?.templateIds ?? saved?.templateIds ?? {}}
                change={next=>chooseLayout({...draft,mode:draft?.mode??"source",tables:draft?.tables??[],templateIds:next})}/>
              {id === 2 && <small>{options.ai ? "仅点击 AI 智能排版时发送讲义摘录，可能产生费用。" : "智能排版在本机完成，AI 制表仅用于讲义。"}</small>}
              <small role="status">
                {draft?.mode === "ai" && `AI 选中 ${draft.tables.length} 节制表，`}
                {dirty ? "当前为临时预览，保存后同步到导出并需重新审核。" : draft ? "已保存排版" : "当前为原稿排版"}
              </small>
              {options.pending && <small>这份原稿还在制作队列中，完成后可保存排版。</small>}
              <button className="outline full" disabled={!doc || !dirty || options.pending} onClick={() => handleLayout("save")}>
                {busy === "save" ? "保存中…" : dirty && (draft?.edits || options.saved?.edits) ? "保存修改" : "保存排版"}
              </button>
              {dirty && <button onClick={() => chooseLayout(options.saved)}>放弃本次调整</button>}
            </fieldset>}
            {unsavedEdits ? <small>请先保存或放弃修改，再切换文件或编辑原稿。</small> : finished.actions}
            <button className="outline full" disabled={!doc || !!busy} onClick={() => download("pdf")}>
              <Download size={17} />下载 PDF
            </button>
            {error && doc && <p role="alert" className="error">{error}</p>}
          </aside>
        ) : <aside className="panel preview-panel">
          <div className="panel-heading">
            <h3><SlidersHorizontal size={18} />排版导出</h3>
          </div>
          <small>{lastEdit ? ("manualTitle" in lastEdit ? "已修改标题" : "AI 修改版")
            : demo ? "本地样例 · 非 AI 生成" : "资料预览"}</small>
          {editingTitle ? (
            <div className="title-editor">
              <textarea autoFocus rows={2} aria-label="资料标题" value={titleDraft}
                onChange={e => setTitleDraft(e.target.value.replace(/[\r\n]+/g, " "))}
                onKeyDown={e => {
                  if (e.nativeEvent.isComposing) return;
                  if (e.key === "Enter") {
                    e.preventDefault();
                    saveTitle();
                  } else if (e.key === "Escape") setTitleDraft(null);
                }} />
              {!titleDraft.trim() && <small role="alert" className="error">标题不能为空</small>}
              <div className="actions">
                <button className="outline" onClick={() => setTitleDraft(null)}>取消</button>
                <button className="primary" disabled={!titleDraft.trim()} onClick={saveTitle}>保存</button>
              </div>
            </div>
          ) : (
            <h2 aria-label={result.material.title}>
              <button className="edit-title" aria-label="编辑标题" title="编辑标题"
                disabled={!!busy || !!pending} onClick={() => setTitleDraft(result.material.title)}>
                <span>{result.material.title}</span>
                <Pencil size={16} />
              </button>
            </h2>
          )}
          {id === 2 && result.reduced && (
            <p role="status">生成提前结束，已保留完整条目。需要补充的考点，可在 AI 修改中指定。</p>
          )}
          <fieldset disabled={!!busy || editingTitle}>
            {id === 0 && (
              <>
                <b>试卷版本</b>
                <div className="seg">
                  <button
                    className={!teacher ? "active" : ""}
                    onClick={() => version(false)}
                  >
                    学生版
                  </button>
                  <button
                    className={teacher ? "active" : ""}
                    onClick={() => version(true)}
                  >
                    教师版
                  </button>
                </div>
              </>
            )}
            {id === 2 && <ReviewLayout value={reviewLayout} change={(layout) => {
              setReviewLayout(layout);
              remember({ ...chat, layout });
            }} />}
            {id !== 3 && standardButton}
            {id!==3&&<TemplatePicker standardLayout={standardLayout} refresh={refresh} material={result.material} id={id} value={templateIds} change={next=>{go(1);setTemplates(next)}}/>}
            <b>排版风格</b>
            <div className="seg">
              <button
                className={!color ? "active" : ""}
                onClick={() => theme(false)}
              >
                黑白打印
              </button>
              <button
                className={color ? "active" : ""}
                onClick={() => theme(true)}
              >
                精美彩色
              </button>
            </div>
            <label>
              纸张与布局
              <select value={paper} onChange={(e) => setPaper(e.target.value)}>
                <option value="A4">A4 · 纵向单栏</option>
                <option value="A3">A3 · 横向双栏</option>
                <option value="8K">8K · 横向双栏</option>
              </select>
            </label>
            <small>
              {{ A4: "210 × 297", A3: "420 × 297", "8K": "390 × 270" }[paper]}{" "}
              mm
            </small>
            <div className="marks">
              {id === 0 && (
                <label>
                  <input
                    type="checkbox"
                    checked={seal}
                    onChange={(e) => setSeal(e.target.checked)}
                  />
                  密封线
                </label>
              )}
              <label>
                <input
                  type="checkbox"
                  checked={binding}
                  onChange={(e) => setBinding(e.target.checked)}
                />
                装订线
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={numbering}
                  onChange={(e) => setNumbering(e.target.checked)}
                />
                页码
              </label>
            </div>
            {id === 0 && !teacher && (
              <label>
                解答题留白
                <select
                  value={space}
                  onChange={(e) => setSpace(e.target.value)}
                >
                  <option value="none">不额外留白</option>
                  <option value="normal">标准 · 12 mm</option>
                  <option value="large">加大 · 28 mm</option>
                </select>
              </label>
            )}
            <b>导出资料</b>
            <button className="full primary" disabled={!!busy || !doc || editingTitle || !!pending} onClick={()=>saveProduct()}>
              <PackagePlus size={17} />{busy === "product" ? "保存中…" : commit?"保存文件修改":"保存为商品"}
            </button>
            {!commit && <button className="outline full" disabled={!doc||!!pending} onClick={async()=>{
              try {
                const products=await (await api("delivery")).json();
                setTargets(products);selectTarget(String(products[0]?.id||""));
                setFilename(result.material.title.slice(0,120));picker.current?.showModal();
              } catch(e){fail((e as Error).message)}
            }}>添加到已有商品</button>}
            {[
              ["pdf", "PDF 文档"],
              ["docx", "Word 文档"],
              ["png", "当前页 PNG"],
              ["zip", "全部图片 ZIP"],
            ].map(([key, label]) => (
              <button
                key={key}
                disabled={!doc && key !== "docx"}
                className="full outline"
                onClick={() => download(key)}
              >
                {busy === key ? (
                  <LoaderCircle className="spin" />
                ) : (
                  <Download size={17} />
                )}
                {label}
              </button>
            ))}
          </fieldset>
          {error && <p className="error">{error}</p>}
          {result.sources.length > 0 && (
            <details>
              <summary>参考来源（{result.sources.length}）</summary>
              {result.sources.map((s, i) => (
                <a key={i} href={s.url} target="_blank" rel="noreferrer">
                  {s.title}
                </a>
              ))}
            </details>
          )}
          <p>请核对教学内容和素材来源。Word 的分页可能随本机字体变化。</p>
        </aside>}
      </div>
    </>
  );
}
