import {
  lazy,
  Suspense,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useSearchParams } from "react-router-dom";
import {
  Sparkles,
  Plus,
  ArrowUp,
  ArrowDown,
  Trash2,
  Download,
  FileText,
  Check,
  LoaderCircle,
} from "lucide-react";
import { api, modes, type Result } from "./data";
import type { Product } from "./Products";
import { Promotion } from "./Promotion";
import type { FinishedLayout } from "./Preview";
import type { Layout } from "./ReviewLayout";
import { produce } from "./workshopStream";
import "./workshop.css";

const Preview = lazy(() => import("./Preview"));
type Source = {
  material: Result["material"];
  mode: string;
  reviewLayout: Layout;
  teacher: boolean;
  color: boolean;
  paper: string;
  binding: boolean;
  seal: boolean;
  numbering: boolean;
  space: string;
};
const kinds = {
  document: "讲解 / 指南",
  exercise: "练习原稿",
  mono: "黑白版",
  answers: "参考答案",
  tracker: "打卡表",
  award: "荣誉证书",
};
type Doc = {
  id: string;
  name: string;
  kind: keyof typeof kinds;
  instruction: string;
  parent: string;
  format: string;
  source: Source | null;
  finishedLayout?: FinishedLayout | null;
  approved: boolean;
  error: string;
  previous: Source | null;
  lengthMode?: "auto" | "short" | "chapters";
  chapters?: {title:string; focus:string}[];
  partial?: { heading: string }[];
  imported?: string;
  content?: string;
};
type Marketing = {
  headline: string;
  description: string;
  price: string;
  notes: { angle: string; title: string; body: string; tags: string }[];
};
export type Poster = {
  style?: "classic" | "journal" | "editorial" | "ink";
  catalog?: boolean;
  title: string;
  badge?: string | null;
  art?: "fox" | "sunrise" | null;
  subtitle: string;
  theme: "blue" | "peach" | "green";
  takes: { file: string; page: number }[];
  watermark: boolean;
};
export type Space = {
  version: number;
  showLogo: boolean;
  brief: {
    minFiles?: number | null;
    maxFiles?: number | null;
    audience: string;
    goal: string;
    extra: string;
    scale: string;
    style: string;
  };
  files: Doc[];
  posters: Poster[];
  marketing: Marketing;
};
const tabs = {
  plan: "商品策划",
  files: "资料制作",
  images: "宣传图",
  copy: "推广与上架",
  delivery: "商品交付",
};
export const available = (space: Space, f: Doc) => {
  const src = space.files.find((d) => d.id === f.parent)?.source;
  if (f.kind === "answers")
    return !!src?.material.sections.some((section) =>
      (section as { items: { answer?: string }[] }).items.some((i) =>
        i.answer?.trim(),
      ),
    );
  return !!(f.imported || f.source || src);
};
const build = (name: string): Doc => ({
  id: crypto.randomUUID(),
  name,
  kind: "document",
  instruction: "",
  format: "pdf",
  parent: "",
  approved: false,
  error: "",
  source: null,
  previous: null,
});
export function download(blob: Blob, name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name.replace(/[\\/:*?"<>|]/g, "_");
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

export function Workshop({
  item,
  busy,
  wait,
  delivery,
  refresh,
}: {
  item: Product;
  busy: boolean;
  wait: (b: boolean) => void;
  delivery: (b: boolean, ok: boolean) => ReactNode;
  refresh: () => Promise<void>;
}) {
  const [query, nav] = useSearchParams();
  const tab = query.get("tab") || "delivery",
    edit = query.get("edit");
  const lastViewed = useRef<string | null>(null);
  const [data, set] = useState<Space>();
  const [progress, status] = useState(""),
    [error, fail] = useState("");
  const importer = useRef<HTMLInputElement>(null);
  const [draft, change] = useState<Doc>();
  const draftRef = useRef<HTMLFieldSetElement>(null);
  type Proposal = {
    files: Doc[];
    audience: string;
    goal: string;
  };
  const [proposal, offer] = useState<Proposal>();
  const [planning, setPlanning] = useState<AbortController>();
  useEffect(() => () => planning?.abort(), [planning]);
  const [expanded, expand] = useState(false);
  const [message, compose] = useState("");
  const [history, remember] = useState<{before: Proposal; request: string; reply: string}[]>([]);
  const stop = useRef(false);
  const [liveFiles, setLiveFiles] = useState<Record<string, string>>({});
  const [parallel, setParallel] = useState(2);
  const [batchDays, setBatchDays] = useState(2);
  const base = "workshop/" + item.id;
  useEffect(() => {
    let live = true;
    stop.current = false;
    api(base)
      .then((r) => r.json())
      .then((d) => {
        if (live) set(d);
      })
      .catch((e) => fail(e.message));
    return () => {
      live = false;
      stop.current = true;
    };
  }, [base]);
  useEffect(() => {
    if (edit) {
      lastViewed.current = edit;
      document.querySelector("main")?.scrollTo(0, 0);
    } else if (tab === "files" && lastViewed.current) {
      document.getElementById(`file-${lastViewed.current}`)?.scrollIntoView({ block: "center" });
      lastViewed.current = null;
    }
  }, [edit, tab]);
  if (!data)
    return <section className="panel">{error || "读取商品中…"}</section>;
  const s = data;
  const low = s.brief.minFiles ?? 1, high = s.brief.maxFiles ?? 40;
  const rangeError = ![low, high].every(n => Number.isInteger(n) && n >= 1 && n <= 40)
    ? "文件数量请填写 1 到 40 之间的整数"
    : low > high ? "最少文件数不能超过最多文件数" : "";
  const outsideRange = proposal && (proposal.files.length < low || proposal.files.length > high);
  const files = s.files;
  const done = files.filter((f) => available(s, f)).length;
  const complete = !!done && done === files.length;
  const go = (page: string, fid?: string) =>
    nav({ id: String(item.id), tab: page, ...(fid ? { edit: fid } : {}) });
  async function run(fn: () => Promise<void>) {
    wait(true);
    fail("");
    status("");
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
      status("");
    } finally {
      setLiveFiles({});
      wait(false);
    }
  }
  async function save(value: Space) {
    const updated: Space = await (await api(base, value)).json();
    set(updated);
    await refresh();
    return updated;
  }
  async function task(action: string, space: Space, file = "", signal?: AbortSignal) {
    return (
      await api("workshop/task", {
        key: item.id,
        version: space.version,
        action,
        file,
      }, signal)
    ).json();
  }
  function adjust() {
    const request = message.trim();
    if (!proposal || !request || busy || rangeError) return;
    const before = proposal;
    return run(async () => {
      status("AI 正在调整方案…");
      const draft = {
        ...before,
        files: before.files.map(({name, kind, instruction, format, parent}) => ({
          name, kind, instruction, format,
          parent: before.files.find(f => f.id === parent)?.name || "",
        })),
      };
      const next: Proposal = await (await api("workshop/task", {
        key: item.id, version: s.version, action: "plan", draft, brief: s.brief,
        changes: [...history.slice(-19).map(h => h.request), request],
      })).json();
      const added = next.files.filter(f => !before.files.some(d => d.name === f.name));
      const removed = before.files.filter(f => !next.files.some(d => d.name === f.name));
      const reply = [
        added.length && "新增 " + added.map(f => f.name).join("、"),
        removed.length && "移除 " + removed.map(f => f.name).join("、"),
      ].filter(Boolean).join("；") || "已返回方案，请核对下方大纲和文件要求。";
      remember([...history, {before, request, reply}]);
      offer(next);
      compose("");
      status("");
    });
  }
  function withFiles(space: Space, next: Doc[]) {
    return {
      ...space,
      files: next,
      posters: space.posters.map((p) => ({
        ...p,
        takes: p.takes.filter((t) => next.some((f) => f.id === t.file)),
      })),
    };
  }
  function replace(space: Space, f: Doc) {
    return withFiles(
      space,
      space.files.map((d) =>
        d.id === f.id ? f : d.parent === f.id ? { ...d, approved: false } : d,
      ),
    );
  }
  async function batch(one?: Doc) {
    if (
      one?.source &&
      !one.partial?.length && !one.chapters?.length &&
      !confirm("重新制作这份文件？成功后可恢复上一次原稿。")
    )
      return;
    stop.current = false;
    let state = s;
    let failures = 0;
    const todo = one
      ? [one]
      : files.filter(
          (d) => !d.parent && (!d.source || d.partial?.length || d.chapters?.length) && !d.imported,
        );
    const total = todo.length;
    let finished = 0;
    while (todo.length && !stop.current) {
      const group = todo.splice(0, parallel);
      status(`已处理 ${finished}/${total} 份 · 本批 ${group.length} 份`);
      setLiveFiles(Object.fromEntries(group.map(f => [f.id, "准备中…"])));
      const result = await produce({
        key: item.id,
        version: state.version,
        file: group[0].id,
        additional: group.slice(1).map(f => f.id),
        days: batchDays,
      }, (id, text) => setLiveFiles(prev => ({ ...prev, [id]: text })));
      state = result.space;
      set(state);
      if (result.processed?.length !== group.length)
        throw Error("返回的文件数与当前批次不符，请刷新后继续。");
      let pause = false;
      const unfinished: Doc[] = [];
      for (const original of group) {
        const f = state.files.find(d => d.id === original.id)!;
        if (f.error) {
          finished++;
          if (++failures >= 2) pause = true;
        } else {
          if (f.kind === "exercise" || f.kind === "document") failures = 0;
          if (f.partial?.length) unfinished.push(f);
          else finished++;
        }
      }
      todo.unshift(...unfinished);
      if (pause || stop.current || !todo.length) await refresh();
      if (pause) {
        status("连续两次制作失败，队列已暂停。本批成果已保留，请检查错误或降低并发数后继续。");
        return;
      }
    }
    status(
      stop.current
        ? "已暂停，继续制作将从未完成的批次开始。"
        : state.files.some((d) => d.error)
          ? "部分文件制作失败，请查看提示并单独重试。"
          : "本轮制作完成，请预览并核对内容。",
    );
  }
  async function applyDraft(f: Doc) {
    const original = files.find((d) => d.id === f.id);
    const next = { ...f, name: f.name.trim(), approved: false };
    if (original?.source && original.instruction !== f.instruction) {
      next.error = "制作要求已调整，当前保留原稿，请按需重新制作。";
    }
    await save(original ? replace(s, next) : withFiles(s, [...files, next]));
    change(undefined);
  }
  const current = files.find((f) => f.id === edit);
  const canPreview = (f: Doc) => f.imported !== "docx" && available(s, f);
  const preview = (f: Doc, replace = false) => nav(
    { id: String(item.id), tab: "files", edit: f.id, view: "finished" }, { replace },
  );
  if (edit && query.get("view") === "finished") {
    if (!current || !canPreview(current)) return (
      <section className="panel">成品已不可用。<button onClick={() => go("files")}>返回资料制作</button></section>
    );
    const ready = files.filter(canPreview);
    const index = ready.indexOf(current);
    const root = current.parent ? files.find(f => f.id === current.parent) : current;
    return (
      <Suspense fallback="正在打开成品…">
        <Preview
          key={`finished-${current.id}`}
          id={2} kind="" demo={false} defaultLayout="smart" remember={() => {}}
          result={{ material: { title: current.name, sections: [] }, sources: [] }}
          back={() => nav({ id: String(item.id), tab: "files" }, { replace: true })}
          finished={{
            path: `${base}/file/${current.id}/pdf?v=${s.version}`,
            layout: (root?.source?.mode === "复习资料" || current.kind === "answers") &&
              root?.kind !== "award" && root?.kind !== "tracker" ? {
                path: `${base}/layout/${current.id}`,
                version: s.version,
                saved: current.finishedLayout ?? null,
                ai: root?.kind === "document" && current.kind !== "answers",
                save: async finishedLayout => {
                  await save(withFiles(s, files.map(f => f.id === current.id
                    ? { ...f, finishedLayout, approved: false } : f)));
                },
              } : undefined,
            actions: <>
              <small>可预览文件 {index + 1} / {ready.length}</small>
              {ready.length > 1 && <div className="between">
                <button disabled={!index} onClick={() => preview(ready[index - 1], true)}>上一份</button>
                <button disabled={index === ready.length - 1} onClick={() => preview(ready[index + 1], true)}>下一份</button>
              </div>}
              {root?.source && <button className="primary full" onClick={() => go("files", root.id)}>
                {current.parent ? "编辑关联原稿" : "编辑原稿"}
              </button>}
            </>,
          }}
        />
      </Suspense>
    );
  }
  if (edit && current?.source) {
    const src = current.source;
    return (
      <Suspense fallback="正在打开文件…">
        <Preview
          key={current.id}
          id={modes.indexOf(src.mode)}
          kind=""
          demo={false}
          result={{ material: src.material, sources: [] }}
          saved={src}
          defaultLayout={src.reviewLayout || "smart"}
          remember={() => {}}
          back={() => go("files")}
          commit={async (params) => {
            await save(
              replace(s, {
                ...current,
                source: { ...src, ...params },
                previous: src,
                error: "",
                approved: false,
              }),
            );
            go("files");
          }}
        />
      </Suspense>
    );
  }
  const m = s.marketing;
  const updateCopy = (value: Partial<Marketing>) =>
    set({ ...s, marketing: { ...m, ...value } });
  return (
    <div className="work">
      <div className="panel workHead">
        <div className="between">
          <small>
            SG{String(item.id).padStart(4, "0")} · 已制作 {done}/{files.length}{" "}
            · 已审核 {files.filter((d) => d.approved).length}
          </small>
          {busy && <LoaderCircle size={17} className="spin" />}
        </div>
        <h2>{item.title}</h2>
        <div className="meter">
          <i style={{ width: (100 * done) / (files.length || 1) + "%" }} />
        </div>
        <div className="workTabs">
          {Object.entries(tabs).map(([key, title]) => (
            <button
              key={key}
              aria-pressed={tab === key}
              disabled={busy}
              onClick={() => go(key)}
            >
              {title}
            </button>
          ))}
        </div>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {progress && <div role="status">{progress}</div>}
      {Object.keys(liveFiles).length > 0 && (
        <section className="panel batch-progress" aria-label="文件制作进度">
          {Object.entries(liveFiles).map(([id, text]) => (
            <div key={id}><strong>{files.find(f => f.id === id)?.name}</strong><small>{text}</small></div>
          ))}
        </section>
      )}
      {tab === "delivery" &&
        delivery(
          files.length > 1 || (!item.source && !!files.length),
          complete,
        )}
      {tab === "plan" && (
        <section className="panel">
          {planning && (
            <div className="between">
              <strong role="status">正在规划商品文件…</strong>
              <button type="button" className="outline" onClick={() => planning.abort()}>
                取消规划
              </button>
            </div>
          )}
          <fieldset disabled={busy}>
            {!planning && proposal && (
              <div className="between">
                <strong>建议方案 · {proposal.files.length} 份</strong>
                <button className="outline" aria-expanded={expanded} onClick={() => expand(!expanded)}>
                  {expanded ? "收起制作要求" : "修改制作要求"}
                </button>
              </div>
            )}
            {!planning && (!proposal || expanded) && <>
            <div className="between">
              <strong>制作要求</strong>
              <button
                disabled={!!rangeError}
                className="outline"
                onClick={() =>
                  run(async () => {
                    await save(s);
                    status("已保存策划要求");
                  })
                }
              >
                保存要求
              </button>
            </div>
            <label>
              适用人群
              <input
                value={s.brief.audience}
                placeholder="可留空，由 AI 根据商品名判断"
                onChange={(e) =>
                  set({ ...s, brief: { ...s.brief, audience: e.target.value } })
                }
              />
            </label>
            <div className="fields">
              {(["scale", "style"] as const).map((k, i) => (
                <label key={k}>
                  {i ? "内容风格" : "商品规模"}
                  <select
                    value={s.brief[k]}
                    onChange={(e) =>
                      set({ ...s, brief: { ...s.brief, [k]: e.target.value } })
                    }
                  >
                    {(i
                      ? ["清爽教辅", "温暖亲子", "卡通童趣", "简约教师"]
                      : ["AI 决定", "轻量体验", "标准商品", "精品合集"]
                    ).map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            <div className="fields">
              {(["minFiles", "maxFiles"] as const).map((key, i) => (
                <label key={key}>
                  {i ? "最多文件数" : "最少文件数"}
                  <input type="number" min={1} max={40} step={1}
                    placeholder="不限" value={s.brief[key] ?? ""}
                    onChange={e => set({ ...s, brief: { ...s.brief,
                      [key]: e.target.value === "" ? null : e.target.valueAsNumber,
                    } })} />
                </label>
              ))}
            </div>
            <small>每次规划 1–40 份，留空由 AI 决定。独立答案计入，双格式算一份，已有文件不计入。</small>
            <label>
              目标与大纲
              <textarea
                rows={3}
                value={s.brief.goal}
                placeholder="希望解决什么问题？重点覆盖哪些内容？"
                onChange={(e) =>
                  set({ ...s, brief: { ...s.brief, goal: e.target.value } })
                }
              />
            </label>
            <label>
              补充要求
              <textarea
                rows={2}
                value={s.brief.extra}
                placeholder="可填写需要保留或排除的内容、文件形式等"
                onChange={(e) =>
                  set({ ...s, brief: { ...s.brief, extra: e.target.value } })
                }
              />
            </label>
            <button
              className="primary full"
              disabled={!!rangeError}
              onClick={() =>
                run(async () => {
                  const controller = new AbortController();
                  const { signal } = controller;
                  setPlanning(controller);
                  try {
                    const next = await save(s);
                    signal.throwIfAborted();
                    const result = await task("plan", next, "", signal);
                    signal.throwIfAborted();
                    offer(result);
                    expand(false);
                    remember([]);
                    compose("");
                  } catch (err) {
                    if (!signal.aborted || !(err instanceof Error) || err.name !== "AbortError") throw err;
                    status("已取消规划");
                  } finally {
                    setPlanning(undefined);
                  }
                })
              }
            >
              <Sparkles size={17} />
              {proposal ? "重新规划并替换草案" : "AI 规划商品"}
            </button>
            <p>确认方案后再制作正文。也可直接到「资料制作」手动添加文件。</p>
            </>}
            {rangeError && <p role="alert" className="error">{rangeError}</p>}
            {!planning && proposal && (
              <>
                {!rangeError && (s.brief.minFiles || s.brief.maxFiles) && (
                  <small>本次要求 {low === high ? low : low + "–" + high} 份
                    {outsideRange && "，当前草案不符合范围，请微调或重新规划后再采用。"}
                  </small>
                )}
                <p>{proposal.audience}</p>
                <p>{proposal.goal}</p>
                <div className="planChat">
                  <div className="between">
                    <strong>AI 微调方案</strong>
                    {!!history.length && <button onClick={() => {
                      offer(history[history.length - 1].before);
                      remember(history.slice(0, -1));
                      fail("");
                    }}>撤回上次调整</button>}
                  </div>
                  {history.length > 1 && <details>
                    <summary>之前的对话（{history.length - 1}）</summary>
                    {history.slice(0,-1).map((h,i) => <div key={i}><p>我：{h.request}</p><p>AI：{h.reply}</p></div>)}
                  </details>}
                  {history.slice(-1).map(h => <div key={history.length} aria-live="polite">
                    <p>我：{h.request}</p><p>AI：{h.reply}</p>
                  </div>)}
                  <textarea rows={2} value={message} maxLength={1500}
                    aria-label="方案调整要求"
                    placeholder="例如：阅读部分增加答题思路，作文部分保留两篇范文，其他不变"
                    onChange={e => compose(e.target.value)}
                    onKeyDown={e => {
                      if (!e.nativeEvent.isComposing && (e.ctrlKey || e.metaKey) && e.key === "Enter") {
                        e.preventDefault();
                        adjust();
                      }
                    }} />
                  <div className="between">
                    <small>只调整当前草案，不制作正文</small>
                    <button className="primary" disabled={!message.trim() || !!rangeError} onClick={adjust}>
                      <Sparkles size={16}/>发送调整
                    </button>
                  </div>
                </div>
                {proposal.files.map((f) => (
                  <div className="planLine" key={f.id}>
                    <b>{f.name}</b> · {kinds[f.kind]}
                    <p>{f.instruction}</p>
                  </div>
                ))}
                <button
                  className="primary full"
                  disabled={!!rangeError || outsideRange}
                  onClick={() =>
                    run(async () => {
                      await save({
                        ...s,
                        brief: {
                          ...s.brief,
                          audience: proposal.audience,
                          goal: proposal.goal,
                        },
                        files: [...files, ...proposal.files],
                      });
                      offer(undefined);
                      remember([]);
                      compose("");
                      go("files");
                    })
                  }
                >
                  {files.length ? "追加到现有清单" : "采用方案并编辑文件"}
                </button>
              </>
            )}
          </fieldset>
        </section>
      )}
      {tab === "files" && (
        <section className="panel">
          <div className="between">
            <strong>交付清单 · {files.length} 份</strong>
            <div className="shopActions">
              <input
                ref={importer}
                hidden
                style={{ display: "none" }}
                type="file"
                multiple
                accept=".pdf,.docx,.jpg,.jpeg,.png"
                onChange={(e) => {
                  const inputs = Array.from(e.target.files || []);
                  e.target.value = "";
                  if (inputs.length)
                    run(async () => {
                      const next = files.slice();
                      for (const input of inputs) {
                        const ext = input.name
                          .split(".")
                          .pop()
                          ?.toLowerCase()
                          .replace("jpeg", "jpg");
                        if (
                          !ext ||
                          !["pdf", "docx", "png", "jpg"].includes(ext) ||
                          !input.size ||
                          input.size > 30 * 1024 * 1024
                        )
                          throw Error(
                            "请导入单份不超过 30 MB 的 PDF、Word、PNG 或 JPG。",
                          );
                        const content = await new Promise<string>(
                          (resolve, reject) => {
                            const reader = new FileReader();
                            reader.onload = () =>
                              resolve(String(reader.result).split(",")[1]);
                            reader.onerror = () =>
                              reject(Error("文件读取失败"));
                            reader.readAsDataURL(input);
                          },
                        );
                        next.push({
                          ...build(
                            input.name.replace(/\.[^.]+$/, "").slice(0, 120),
                          ),
                          content,
                          imported: ext,
                        });
                      }
                      await save(withFiles(s, next));
                      status("已导入本地文件，打包时保留原格式。");
                    });
                }}
              />
              <button disabled={busy} onClick={() => importer.current?.click()}>
                导入本地文件
              </button>
              <button
                className="outline"
                disabled={busy}
                onClick={() => change(build(""))}
              >
                <Plus size={16} />
                添加文件
              </button>
            </div>
          </div>
          {!files.length && (
            <div className="workEmpty">
              <FileText size={36} />
              <h3>为商品准备第一份资料</h3>
              <p>用 AI 拆分制作任务，或从其他资料预览页添加到此商品。</p>
              <button className="primary" onClick={() => go("plan")}>
                去策划
              </button>
            </div>
          )}
          {draft && (
            <fieldset ref={draftRef} className="fileDraft" disabled={busy}>
              <label>
                文件名称
                <input
                  value={draft.name}
                  maxLength={120}
                  onChange={(e) => change({ ...draft, name: e.target.value })}
                />
              </label>
              <div className="fields">
                <label>
                  制作方式
                  <select
                    disabled={
                      !!draft.source || files.some((d) => d.parent === draft.id)
                    }
                    value={draft.kind}
                    onChange={(e) =>
                      change({
                        ...draft,
                        kind: e.target.value as Doc["kind"],
                        parent: "",
                      })
                    }
                  >
                    {Object.entries(kinds).map(([key, label]) => (
                      <option key={key} value={key}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  格式
                  <select
                    value={draft.format}
                    onChange={(e) =>
                      change({ ...draft, format: e.target.value })
                    }
                  >
                    <option value="pdf">PDF</option>
                    <option value="docx">Word</option>
                    <option value="both">PDF + Word</option>
                  </select>
                </label>
              </div>
              {(["document", "exercise"].includes(draft.kind)) && (
                <label>内容篇幅
                  <select value={draft.lengthMode ?? "auto"} onChange={e =>
                    change({ ...draft, lengthMode: e.target.value as Doc["lengthMode"] })}>
                    <option value="auto">自动判断篇幅</option>
                    <option value="short">短稿 · 最多 4,000 字符</option>
                    <option value="chapters">按章制作 · 2–6 章，共最多 12,000 字符</option>
                  </select>
                  <small>含题目、答案与解析。多日练习按天分批。更改名称、篇幅或内容要求会清空分批进度。</small>
                </label>
              )}
              {["mono", "answers"].includes(draft.kind) ? (
                <label>
                  关联原稿
                  <select
                    value={draft.parent}
                    onChange={(e) =>
                      change({ ...draft, parent: e.target.value })
                    }
                  >
                    <option value="">请选择原稿</option>
                    {files
                      .filter(
                        (d) => !d.parent && !d.imported && d.id !== draft.id,
                      )
                      .map((d) => (
                        <option value={d.id} key={d.id}>
                          {d.name}
                        </option>
                      ))}
                  </select>
                </label>
              ) : (
                <label>
                  制作要求
                  <textarea
                    value={draft.instruction}
                    onChange={(e) =>
                      change({ ...draft, instruction: e.target.value })
                    }
                  />
                </label>
              )}
              <div className="fileRow">
                <button
                  className="primary"
                  disabled={
                    !draft.name.trim() ||
                    (["mono", "answers"].includes(draft.kind) && !draft.parent)
                  }
                  onClick={() => run(() => applyDraft(draft))}
                >
                  保存文件
                </button>
                <button onClick={() => change(undefined)}>取消</button>
              </div>
            </fieldset>
          )}
          {files.length > 0 && (
            <div className="fileRow">
              <select
                aria-label="同时制作文件数"
                style={{ flex: "0 1 148px" }}
                disabled={busy}
                value={parallel}
                onChange={e => setParallel(Number(e.target.value))}
              >
                {[1, 2, 3, 4].map(n => (
                  <option key={n} value={n}>{n === 1 ? "逐份制作" : `同时制作 ${n} 份`}</option>
                ))}
              </select>
              {files.some((f) => f.kind === "exercise" &&
                ((!!f.partial?.length && !f.chapters?.length) || /\d+\s*天/.test(f.name + " " + f.instruction))) && (
                <select
                  style={{ flex: "0 1 148px" }}
                  disabled={busy}
                  aria-label="多日练习批次大小"
                  value={batchDays}
                  onChange={(e) => setBatchDays(Number(e.target.value))}
                >
                  {[1, 2, 3, 5].map((n) => (
                    <option key={n} value={n}>
                      练习每批 {n} 天
                    </option>
                  ))}
                </select>
              )}
              {busy ? (
                <button
                  className="outline"
                  onClick={() => {
                    stop.current = true;
                    status("当前批次保存后暂停");
                  }}
                >
                  暂停队列
                </button>
              ) : (
                <button
                  className="primary"
                  disabled={
                    (complete && !files.some((d) => d.partial?.length || d.chapters?.length)) ||
                    !!draft
                  }
                  onClick={() => run(() => batch())}
                >
                  <Sparkles size={16} />
                  {files.some((d) => d.partial?.length || d.chapters?.length)
                    ? "继续制作"
                    : complete
                      ? "制作完成"
                      : done
                        ? "继续制作"
                        : "一键制作全部文件"}
                </button>
              )}
              <button
                className="outline"
                disabled={busy || !complete}
                onClick={() => go("delivery")}
              >
                打包与交付
              </button>
            </div>
          )}

          {files.map((f, i) => {
            const ok = available(s, f);
            const reorder = (delta: number) =>
              run(async () => {
                const next = files.slice();
                next.splice(i, 1);
                next.splice(i + delta, 0, f);
                await save(withFiles(s, next));
              });
            return (
              <fieldset
                disabled={busy || !!draft}
                id={`file-${f.id}`}
                className="fileCard"
                key={f.id}
              >
                <div className="between">
                  <strong>
                    {String(i + 1).padStart(2, "0")}　{f.name}
                  </strong>
                  <small className={ok ? "ready" : ""}>
                    {f.approved ? "已审核" : ok ? "待审核" : "待制作"}
                  </small>
                </div>
                <small>
                  {f.imported
                    ? "外部文件 · " + f.imported.toUpperCase()
                    : kinds[f.kind] +
                      " · " +
                      (f.format === "both"
                        ? "PDF + Word"
                        : f.format === "docx"
                          ? "Word"
                          : "PDF")}{" "}
                  {f.parent &&
                    " · 关联 " + files.find((d) => d.id === f.parent)?.name}
                </small>
                {!ok && f.kind === "answers" && (
                  <p>需要关联含参考答案的原稿。</p>
                )}
                {f.instruction && <p>{f.instruction}</p>}
                {f.chapters?.length ? (
                  <details>
                    <summary>已保存 {f.partial?.length ?? 0}/{f.chapters.length} 章 · 查看分章提纲</summary>
                    {f.chapters.map((chapter, i) => <p key={i}>
                      {i < (f.partial?.length ?? 0) ? "已保存" : "待制作"} · {chapter.title} · {chapter.focus}
                    </p>)}
                  </details>
                ) : !!f.partial?.length && (
                  <p className="ready">
                    已保存 {f.partial.length} 天 ·{" "}
                    {f.partial[f.partial.length - 1].heading}
                    。继续时从下一天开始。
                  </p>
                )}
                {f.error && <p className="error">{f.error}</p>}
                <div className="fileTools">
                  {ok && (
                    <>
                      {f.imported !== "docx" && (
                        <button onClick={() => preview(f)}>预览成品</button>
                      )}
                      {f.source && (
                        <button onClick={() => go("files", f.id)}>
                          编辑原稿
                        </button>
                      )}
                      {(f.imported
                        ? [f.imported]
                        : f.format === "both"
                          ? ["pdf", "docx"]
                          : [f.format]
                      ).map((ext) => (
                        <button
                          key={ext}
                          onClick={() =>
                            run(async () =>
                              download(
                                await (
                                  await api(base + "/file/" + f.id + "/" + ext)
                                ).blob(),
                                f.name + "." + ext,
                              ),
                            )
                          }
                        >
                          <Download size={13} />
                          {ext.toUpperCase()}
                        </button>
                      ))}
                      <button
                        onClick={() =>
                          run(async () => {
                            await save(
                              replace(s, { ...f, approved: !f.approved }),
                            );
                          })
                        }
                      >
                        <Check size={14} />
                        {f.approved ? "撤销审核" : "审核通过"}
                      </button>
                    </>
                  )}
                  {!f.parent && !f.imported && (
                    <button onClick={() => run(() => batch(f))}>
                      {f.partial?.length || f.chapters?.length
                        ? "继续此文件"
                        : ok
                          ? "重新制作"
                          : f.error
                            ? "重试"
                            : "制作"}
                    </button>
                  )}
                  {!f.imported && (
                    <button
                      onClick={() => {
                        change(f);
                        requestAnimationFrame(() =>
                          draftRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }),
                        );
                      }}
                    >
                      设置
                    </button>
                  )}
                  {f.previous && (
                    <button
                      onClick={() =>
                        run(async () => {
                          await save(
                            replace(s, {
                              ...f,
                              source: f.previous,
                              previous: f.source,
                              approved: false,
                              error: "",
                            }),
                          );
                        })
                      }
                    >
                      恢复上版
                    </button>
                  )}
                  <button
                    title="上移"
                    disabled={!i}
                    onClick={() => reorder(-1)}
                  >
                    <ArrowUp size={15} />
                  </button>
                  <button
                    title="下移"
                    disabled={i === files.length - 1}
                    onClick={() => reorder(1)}
                  >
                    <ArrowDown size={15} />
                  </button>
                  <button
                    title="移除文件"
                    onClick={() => {
                      if (files.some((d) => d.parent === f.id)) {
                        fail("请先移除引用该原稿的派生文件。");
                        return;
                      }
                      if (confirm("移除《" + f.name + "》及对应的宣传图取材？"))
                        run(async () => {
                          await save(
                            withFiles(
                              s,
                              files.filter((d) => d.id !== f.id),
                            ),
                          );
                        });
                    }}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              </fieldset>
            );
          })}
          {!!files.length && (
            <p>
              练习原稿编辑时显示答案，交付时隐藏。添加「参考答案」并关联原稿即可独立导出。请核对题目、插图及答案后再交付。
            </p>
          )}
        </section>
      )}
      {tab === "images" && (
        <Promotion
          item={item}
          space={s}
          set={set}
          busy={busy}
          save={() =>
            run(async () => {
              await save(s);
              status("宣传图设计已保存");
            })
          }
        />
      )}
      {tab === "copy" && (
        <section className="panel">
          <fieldset disabled={busy}>
            <div className="between">
              <strong>上架信息</strong>
              <button
                className="outline"
                onClick={() =>
                  run(async () => {
                    await save(s);
                    status("已保存文案");
                  })
                }
              >
                保存文案
              </button>
            </div>
            <button
              className="primary full"
              disabled={!complete}
              onClick={() =>
                run(async () => {
                  if (
                    (m.notes.length || m.description) &&
                    !confirm("用 AI 新文案替换原有文案？")
                  )
                    return;
                  status("正在整理商品信息与笔记…");
                  const result = await task("copy", s);
                  await save({
                    ...s,
                    marketing: { ...result, price: m.price },
                  });
                  status("已保存，请核对文案与交付文件。");
                })
              }
            >
              <Sparkles size={16} />
              生成商品介绍与 3 组推广笔记
            </button>
            {!complete && <p>完成资料后即可根据真实内容生成文案。</p>}
            <label>
              上架标题
              <input
                value={m.headline}
                maxLength={20}
                onChange={(e) => updateCopy({ headline: e.target.value })}
              />
            </label>
            <label>
              价格（元）
              <input
                value={m.price}
                type="number"
                min="0"
                step="0.01"
                onChange={(e) => updateCopy({ price: e.target.value })}
              />
            </label>
            <label>
              商品介绍
              <textarea
                rows={6}
                value={m.description}
                onChange={(e) => updateCopy({ description: e.target.value })}
              />
            </label>
            <button
              className="outline full"
              onClick={() =>
                run(async () => {
                  await navigator.clipboard.writeText(
                    m.headline + "\n" + m.description,
                  );
                  status("已复制");
                })
              }
            >
              复制上架文案
            </button>
            {m.notes.map((n, i) => (
              <div key={i}>
                <h3>{n.angle}</h3>
                {(["title", "body", "tags"] as const).map((k, index) => (
                  <label key={k}>
                    {["笔记标题", "笔记正文", "话题标签"][index]}
                    <textarea
                      rows={index === 1 ? 6 : 1}
                      value={n[k]}
                      onChange={(e) =>
                        updateCopy({
                          notes: m.notes.map((x, j) =>
                            j === i ? { ...x, [k]: e.target.value } : x,
                          ),
                        })
                      }
                    />
                  </label>
                ))}
                <button
                  className="outline full"
                  onClick={() =>
                    run(async () => {
                      await navigator.clipboard.writeText(
                        [n.title, n.body, n.tags].join("\n"),
                      );
                      status("已复制笔记");
                    })
                  }
                >
                  复制笔记
                </button>
              </div>
            ))}
            <button
              className="outline full"
              onClick={() =>
                updateCopy({
                  notes: [
                    ...m.notes,
                    { angle: "自定义笔记", title: "", body: "", tags: "" },
                  ],
                })
              }
            >
              添加笔记
            </button>
          </fieldset>
        </section>
      )}
    </div>
  );
}
