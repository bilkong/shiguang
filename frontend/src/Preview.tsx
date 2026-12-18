/// <reference types="vite/client" />
import { useEffect, useState, useRef } from "react";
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
} from "lucide-react";
import { api, modes, type Result } from "./data";
import { printDocument } from "./print";
GlobalWorkerOptions.workerSrc = worker;
export default function Preview({
  kind,
  result,
  id,
  demo,
  back,
}: {
  kind: string;
  result: Result;
  id: number;
  demo: boolean;
  back: () => void;
}) {
  const [teacher, version] = useState(false),
    [color, theme] = useState(id !== 0),
    [page, go] = useState(1),
    [zoom, scale] = useState(100);
  const [doc, setDoc] = useState<PDFDocumentProxy>(),
    [busy, setBusy] = useState(""),
    [error, fail] = useState("");
  const canvas = useRef<HTMLCanvasElement>(null),
    pdf = useRef<Blob | null>(null),
    printFrame = useRef<HTMLIFrameElement | null>(null);
  useEffect(() => () => printFrame.current?.remove(), []);
  const [paper, setPaper] = useState(
    id === 0 && kind !== "随堂练习" ? "A3" : "A4",
  );
  const [seal, setSeal] = useState(false),
    [binding, setBinding] = useState(false),
    [numbering, setNumbering] = useState(true),
    [space, setSpace] = useState("normal");
  const initialPdf = useRef(result.initialPdf);
  const params = {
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
    go(1);
    pdf.current = null;
    const pending = initialPdf.current
      ? Promise.resolve(initialPdf.current)
      : api("render", { ...params, output: "pdf" }).then((r) => r.blob());
    initialPdf.current = undefined;
    pending
      .then(async (b) => {
        if (!live) return;
        pdf.current = b;
        loaded = await getDocument({ data: await b.arrayBuffer() }).promise;
        if (live) setDoc(loaded);
        else loaded.destroy();
      })
      .catch((e) => {
        if (live) fail(e.message);
      });
    return () => {
      live = false;
      loaded?.destroy();
    };
  }, [teacher, color, result, paper, seal, binding, numbering, space]);
  useEffect(() => {
    if (!doc) return;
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
  }, [doc, page]);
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
      a.download =
        result.material.title.replace(/[\\/:*?"<>|]/g, "_").slice(0, 80) +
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
  return (
    <>
      <button className="back" onClick={back}>
        <ArrowLeft size={17} />
        返回设置
      </button>
      <div className="workspace">
        <div className="viewer">
          <div className="tools">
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
              disabled={!doc || !!busy}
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
        <aside className="panel">
          <small>{demo ? "本地样例 · 非 AI 生成" : "资料预览"}</small>
          <h2>{result.material.title}</h2>
          <fieldset disabled={!!busy}>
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
        </aside>
      </div>
    </>
  );
}
