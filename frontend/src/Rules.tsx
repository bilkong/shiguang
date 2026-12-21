import { useSearchParams } from "react-router-dom";
import Templates, { type Template } from "./Templates";
import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  BookOpen,
  GraduationCap,
  Copy,
  Check,
  Download,
  Eye,
  History,
  LockKeyhole,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Upload,
  X,
} from "lucide-react";
import { api } from "./data";
import "./rules.css";

type Scope = { subject: string; grade: string; scene: string; topic: string };
type Rule = Scope & {
  id: string;
  name: string;
  text: string;
  enabled: boolean;
  kind: "rule" | "method";
  level: "必须" | "建议";
  description: string;
  condition: string;
  stage: string;
};
type Usage = Scope & { revision: number; ids: string[] };
type Library = {
  schemaVersion: number;
  rules: Rule[];
  layout: Template;
  templates: Template[];
};
type State = {
  revision: number;
  library: Library;
  defaults: Library;
  options: Record<keyof Scope, string[]>;
  groups: Record<string, string>;
  locked: string[];
  stages: string[];
  conditions: string[];
  history: { revision: number; saved: string; note: string }[];
};
const empty = { subject: "", grade: "", scene: "", topic: "" };
const scopes = {
  subject: "学科",
  grade: "年级",
  scene: "资料类型",
  topic: "训练主题",
};
const keys = Object.keys(scopes) as (keyof Scope)[];
const scopeText = (s: Scope) =>
  keys
    .map((k) => s[k])
    .filter(Boolean)
    .join(" · ") || "全部范围";
const custom = (r: Rule) => r.id.startsWith("custom_");
const newRule = (scope: Scope): Rule => ({
  ...scope,
  id: "custom_" + crypto.randomUUID(),
  name: "",
  text: "",
  enabled: true,
  kind: "rule",
  level: "必须",
  description: "",
  stage: "",
  condition: "",
});
async function load<T>(path = "rules", body?: unknown): Promise<T> {
  return (await api(path, body)).json();
}
function useLibrary() {
  const [data, set] = useState<State>(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [notice, tell] = useState("");
  async function refresh() {
    fail("");
    try {
      set(await load<State>());
      return true;
    } catch (e) {
      fail((e as Error).message);
      return false;
    }
  }
  async function save(library: Library, note: string) {
    if (!data || busy) return false;
    wait(true);
    fail("");
    tell("");
    try {
      set(
        await load<State>("rules", { revision: data.revision, library, note }),
      );
      tell("已保存 · " + note);
      return true;
    } catch (e) {
      fail((e as Error).message);
      return false;
    } finally {
      wait(false);
    }
  }
  return { data, error, fail, busy, notice, tell, refresh, save };
}
export type Store = ReturnType<typeof useLibrary>;
function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog ref={ref} className="rc-modal" aria-label={title} onCancel={close}>
      <div className="rc-row">
        <h2>{title}</h2>
        <button type="button" aria-label="关闭" onClick={close}>
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
function ScopeFields({
  options,
  value,
  update,
}: {
  options: State["options"];
  value: Scope;
  update: (s: Scope) => void;
}) {
  return (
    <div className="rc-fields">
      {keys.map((k) => (
        <label key={k}>
          {scopes[k]}
          <select
            value={value[k]}
            onChange={(e) => update({ ...value, [k]: e.target.value })}
          >
            <option value="">不限{scopes[k]}</option>
            {options[k].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
      ))}
    </div>
  );
}
function Switch({
  on,
  toggle,
  label,
  disabled,
}: {
  on: boolean;
  toggle: () => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      className="rc-switch"
      disabled={disabled}
      role="switch"
      aria-label={label}
      aria-checked={on}
      onClick={toggle}
    >
      <i />
    </button>
  );
}
function Editor({
  store,
  initial,
  close,
  onCreated,
}: {
  store: Store;
  initial: Rule;
  close: () => void;
  onCreated?: () => void;
}) {
  const [rule, set] = useState(initial);
  const method = rule.kind === "method";
  const noun = method ? "方法" : "规范";
  const { library, defaults, options } = store.data!;
  const exists = library.rules.some((r) => r.id === rule.id),
    base = defaults.rules.find((r) => r.id === rule.id);
  async function submit(remove = false) {
    if (remove && !confirm(`删除这条自定义${noun}？可在历史版本中恢复。`))
      return;
    const rules = remove
      ? library.rules.filter((r) => r.id !== rule.id)
      : exists
        ? library.rules.map((r) => (r.id === rule.id ? rule : r))
        : [...library.rules, rule];
    if (
      await store.save(
        { ...library, rules },
        (remove ? "删除" : exists ? "修改" : "新增") + "「" + rule.name + "」",
      )
    ) {
      if (!exists) onCreated?.();
      close();
    }
  }
  return (
    <Modal title={(exists ? "编辑" : "新增") + noun} close={close}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <label>
          {noun}名称
          <input
            required
            maxLength={50}
            value={rule.name}
            onChange={(e) => set({ ...rule, name: e.target.value })}
            placeholder="例如，丰富阅读选材"
          />
        </label>
        {base ? (
          <p>适用范围　{label(rule, store.data!)} · 内置</p>
        ) : (
          <ScopeFields
            options={options}
            value={rule}
            update={(s) =>
              set({
                ...rule,
                ...s,
                stage:
                  method && s.scene && s.scene !== rule.scene
                    ? stageFor(s.scene)
                    : rule.stage,
              })
            }
          />
        )}
        {method ? (
          <>
            {!base && (
              <div className="rc-fields">
                <label>
                  生效阶段
                  <select
                    value={rule.stage}
                    onChange={(e) => set({ ...rule, stage: e.target.value })}
                  >
                    <option value="">不限阶段</option>
                    {store
                      .data!.stages.filter(
                        (v) =>
                          !rule.scene ||
                          v === stageFor(rule.scene) ||
                          (v === "资料修改" &&
                            stageFor(rule.scene) === "原稿制作"),
                      )
                      .map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                  </select>
                </label>
                <label>
                  附加条件
                  <select
                    value={rule.condition}
                    onChange={(e) =>
                      set({ ...rule, condition: e.target.value })
                    }
                  >
                    <option value="">无附加条件</option>
                    {store.data!.conditions.map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                </label>
              </div>
            )}
            <label>
              方法说明（仅供查看，不发送给模型）
              <textarea
                maxLength={4000}
                rows={4}
                value={rule.description}
                onChange={(e) => set({ ...rule, description: e.target.value })}
              />
            </label>
          </>
        ) : (
          <label>
            约束等级
            <select
              value={rule.level}
              onChange={(e) =>
                set({ ...rule, level: e.target.value as Rule["level"] })
              }
            >
              <option>必须</option>
              <option>建议</option>
            </select>
          </label>
        )}
        <label>
          {method
            ? `执行指令 · ${Array.from(rule.text).length} 字符`
            : "规范内容"}
          <textarea
            required
            rows={6}
            maxLength={2000}
            value={rule.text}
            onChange={(e) => set({ ...rule, text: e.target.value })}
            placeholder="直接写下你对生成内容的要求…"
          />
        </label>
        <div className="rc-row">
          <span>启用此{noun}</span>
          <Switch
            label={"启用此" + noun}
            on={rule.enabled}
            toggle={() => set({ ...rule, enabled: !rule.enabled })}
          />
        </div>
        <p>
          保存后用于后续生成，不会改写已有内容。
          {!base && "所选范围须同时满足，未指定的条件不限。"}
        </p>
        {store.error && <p role="alert">{store.error}</p>}
        <div className="rc-row">
          {base ? (
            <button type="button" onClick={() => set(base)}>
              <RotateCcw size={15} />
              恢复默认值
            </button>
          ) : exists ? (
            <button
              type="button"
              className="rc-danger"
              disabled={store.busy}
              onClick={() => submit(true)}
            >
              删除{noun}
            </button>
          ) : (
            <span />
          )}
          <div className="rc-actions">
            <button type="button" onClick={close}>
              取消
            </button>
            <button
              className="primary"
              disabled={store.busy || !rule.name.trim() || !rule.text.trim()}
            >
              保存{noun}
            </button>
          </div>
        </div>
      </form>
    </Modal>
  );
}
function List({ rules }: { rules: Rule[] }) {
  return (
    <div className="rc-summary">
      {rules.map((r) => (
        <div key={r.id}>
          <strong>{r.name}</strong>
          <small>
            {!r.enabled ? "已停用 · " : ""}
            {r.kind === "method" ? "教研方法" : r.level} · {scopeText(r)}{" "}
            {r.stage} {r.condition}
          </small>
          {r.description && <p>{r.description}</p>}
          <p>{r.text}</p>
        </div>
      ))}
      {!rules.length && <p>没有匹配的规范</p>}
    </div>
  );
}
type Evaluation = {
  usage: Usage;
  stage: string;
  matched: { id: string; group: string; reason: string; text: string }[];
  skipped: { id: string; reason: string }[];
  duplicates: number;
  warnings: string[];
  prompt: string;
  characters: number;
};
function stageFor(scene: string) {
  return ["商品策划", "课程规划"].includes(scene) ? scene : "原稿制作";
}
function Effective({ data }: { data: State }) {
  const [scope, set] = useState<Scope>({
    subject: "语文",
    grade: "八年级",
    scene: "专项练习",
    topic: "",
  });
  const [hints, describe] = useState("昆虫记整本书阅读");
  const [revisionMode, revise] = useState(false);
  const [result, show] = useState<Evaluation>();
  const [error, fail] = useState("");
  const stage = revisionMode ? "资料修改" : stageFor(scope.scene);
  useEffect(() => {
    const controller = new AbortController();
    show(undefined);
    fail("");
    const timer = setTimeout(async () => {
      try {
        const response = await api(
          "rules/preview",
          { ...scope, hints, stage },
          controller.signal,
        );
        const value: Evaluation = await response.json();
        if (controller.signal.aborted) return;
        if (value.usage.revision !== data.revision)
          throw Error("规范已更新，请刷新页面后预览。");
        show(value);
      } catch (e) {
        if (!controller.signal.aborted) fail((e as Error).message);
      }
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [scope, hints, stage, data.revision]);
  const name = (id: string) =>
    data.library.rules.find((r) => r.id === id)?.name;
  const methods =
    result?.matched.filter((r) => r.group === "教研方法").length ?? 0;
  return (
    <div className="rc-simulation">
      <section className="panel rc-list">
        <h3>模拟生成场景</h3>
        <p>本地实时匹配，不调用模型。</p>
        <ScopeFields
          options={data.options}
          value={scope}
          update={(v) => {
            set(v);
            if (v.scene !== scope.scene) revise(false);
          }}
        />
        <label>
          生成阶段
          <select
            value={stage}
            onChange={(e) => revise(e.target.value === "资料修改")}
          >
            <option>{stageFor(scope.scene)}</option>
            {stageFor(scope.scene) === "原稿制作" && <option>资料修改</option>}
          </select>
        </label>
        <label>
          任务描述
          <textarea
            rows={4}
            value={hints}
            maxLength={4000}
            placeholder="例如，现代文阅读，含两道选择题"
            onChange={(e) => describe(e.target.value)}
          />
        </label>
        <p>
          未选主题时从描述推断。学科和年级请手动指定。商品策划、课程规划请在资料类型中选择。
        </p>
        <small>
          优先级从高到低为系统格式、本次明确要求、必须规范、教研方法、建议规范。
        </small>
      </section>
      <section className="panel rc-list">
        <div className="rc-row">
          <h3>生效结果</h3>
          <small>
            {result &&
              [result.stage, result.usage.topic].filter(Boolean).join(" · ")}
          </small>
        </div>
        {error && <p role="alert">{error}</p>}
        {!error && !result && <p>正在匹配…</p>}
        {result && (
          <>
            <div className="rc-metrics">
              {[
                ["内容规范", result.matched.length - methods],
                ["教研方法", methods],
                ["去除重复", result.duplicates],
                ["指令字符", result.characters],
              ].map(([label, count]) => (
                <div key={label}>
                  <small>{label}</small>
                  <strong>{count}</strong>
                </div>
              ))}
            </div>
            <p>
              约 {Math.round(result.characters * 0.8)} Token（按每字符 0.8
              粗估，仅含规范中心注入部分，实际用量随模型变化）。
            </p>
            {result.warnings.map((text, i) => (
              <p className="rc-warning" key={i}>
                {text}
              </p>
            ))}
            <details>
              <summary>查看最终执行指令</summary>
              <pre>{result.prompt || "没有额外指令"}</pre>
            </details>
            {["必须", "教研方法", "建议"].map((group) => {
              const items = result.matched.filter((r) => r.group === group);
              return items.length ? (
                <details key={group} open>
                  <summary>
                    {group === "教研方法" ? group : group + "规范"} ·{" "}
                    {items.length}
                  </summary>
                  {items.map((item) => (
                    <div key={item.id} className="rc-hit">
                      <strong>{name(item.id)}</strong>
                      <small>{item.reason}</small>
                      <p>{item.text}</p>
                    </div>
                  ))}
                </details>
              ) : null;
            })}
            <details>
              <summary>未生效及重复项 · {result.skipped.length}</summary>
              {result.skipped.map((item) => (
                <div className="rc-row rc-hit" key={item.id}>
                  <span>{name(item.id)}</span>
                  <small>{item.reason}</small>
                </div>
              ))}
            </details>
          </>
        )}
      </section>
    </div>
  );
}
function Versions({ store, close }: { store: Store; close: () => void }) {
  const { revision, history } = store.data!;
  const [value, set] = useState<Library>(),
    [choice, select] = useState(revision);
  useEffect(() => {
    let active = true;
    set(undefined);
    load<Library>("rules/version/" + choice)
      .then((v) => {
        if (active) set(v);
      })
      .catch((e) => store.fail(e.message));
    return () => {
      active = false;
    };
  }, [choice]);
  return (
    <Modal title="历史版本" close={close}>
      <select
        aria-label="选择历史版本"
        value={choice}
        onChange={(e) => select(+e.target.value)}
      >
        {history.map((h) => (
          <option key={h.revision} value={h.revision}>
            V{h.revision} · {new Date(h.saved).toLocaleString()} · {h.note}
          </option>
        ))}
        <option value={0}>V0 · 系统默认</option>
      </select>
      {value && (
        <>
          <p>
            {value.rules.length} 条规范与方法 · {value.templates.length + 1}{" "}
            套模板 · 语文阅读缩进 {value.layout.indent} 字 ·{" "}
            {value.layout.lines
              ? `最多 ${value.layout.maximum} 行，间距 ${value.layout.spacing} 磅`
              : "隐藏横线"}
          </p>
          <button
            className="outline"
            disabled={store.busy || choice === revision}
            onClick={async () => {
              if (
                confirm(
                  "恢复该版本的全部规范、教研方法和排版？当前版本仍会保留。",
                ) &&
                (await store.save(value, "恢复 V" + choice))
              )
                close();
            }}
          >
            恢复此版本
          </button>
          <List rules={value.rules} />
        </>
      )}
      {store.error && <p role="alert">{store.error}</p>}
    </Modal>
  );
}
export function PreviewRules({
  sections,
  scene,
}: {
  sections: unknown[];
  scene: string;
}) {
  const store = useLibrary(),
    [draft, edit] = useState<Rule>(),
    [records, show] = useState<{ use: Usage; rules: Rule[] }[]>();
  const usages = Array.from(
    new Map(
      (sections as { ruleUse?: Usage }[]).flatMap((s) =>
        s.ruleUse ? [[JSON.stringify(s.ruleUse), s.ruleUse] as const] : [],
      ),
    ).values(),
  );
  async function open() {
    store.tell("");
    if (!(await store.refresh())) return;
    const first = usages[0];
    edit(
      newRule(
        first
          ? {
              subject: first.subject,
              grade: first.grade,
              scene: first.scene,
              topic: first.topic,
            }
          : { ...empty, scene },
      ),
    );
  }
  async function applied() {
    try {
      store.fail("");
      show(
        await Promise.all(
          usages.map(async (use) => ({
            use,
            rules: (
              await load<Library>("rules/version/" + use.revision)
            ).rules.filter((r) => use.ids.includes(r.id)),
          })),
        ),
      );
    } catch (e) {
      store.fail((e as Error).message);
    }
  }
  return (
    <span className="rc-quick">
      <button onClick={open}>
        <Plus size={15} />
        添加生成规范
      </button>
      {!!usages.length && <button onClick={applied}>生成时的规范</button>}
      {store.notice && <small>已保存</small>}
      {store.error && !draft && <small role="alert">{store.error}</small>}
      {draft && store.data && (
        <Editor store={store} initial={draft} close={() => edit(undefined)} />
      )}
      {records && (
        <Modal title="生成时的规范与教研方法" close={() => show(undefined)}>
          {records.map(({ use, rules }, i) => (
            <div key={i}>
              <p>
                V{use.revision} · {scopeText(use)}
              </p>
              <List rules={rules} />
            </div>
          ))}
        </Modal>
      )}
    </span>
  );
}
const categories = [
  "全部规范",
  "通用规范",
  "学科规范",
  "场景规范",
  "自定义规范",
  "系统约束",
];
function category(r: Rule) {
  return custom(r) ? 4 : r.subject ? 2 : r.scene ? 3 : 1;
}
function label(r: Rule, data: State) {
  const key = data.groups[r.id];
  if (key === "reading") return "语文阅读 · 智能出卷 / 专项练习";
  if (key === "write") return "语文 · 专项练习 / 教学讲义";
  return [scopeText(r), r.stage, r.condition].filter(Boolean).join(" · ");
}
export default function Rules() {
  const store = useLibrary();
  const [params, setParams] = useSearchParams();
  const tabs = ["content", "methods", "layout", "preview"];
  const tab = params.get("tab") || "content";
  const methods = tab === "methods";
  const noun = methods ? "方法" : "规范";
  const [grade, setGrade] = useState(""),
    [scene, setScene] = useState("");
  const [cat, choose] = useState(0),
    [query, search] = useState(""),
    [status, filter] = useState("全部状态"),
    [subject, limit] = useState("");
  const [draft, edit] = useState<Rule>(),
    [modal, open] = useState("");
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => {
    store.refresh();
  }, []);
  const data = store.data;
  if (!data)
    return (
      <section className="panel">
        {store.error ? (
          <>
            <p role="alert">{store.error}</p>
            <button onClick={store.refresh}>重新加载</button>
          </>
        ) : (
          "正在读取规范…"
        )}
      </section>
    );
  const { library, history, locked } = data;
  const rules = library.rules.filter(
    (r) => r.kind === (methods ? "method" : "rule"),
  );
  const groups = methods
    ? categories.slice(0, 5).map((c) => c.replace("规范", "方法"))
    : categories;
  function fitsScene(r: Rule) {
    if (!scene) return true;
    if (r.scene) return r.scene === scene;
    if (
      data?.groups[r.id] === "reading" ||
      ["练习或试卷", "选择题"].includes(r.condition)
    )
      return ["专项练习", "智能出卷"].includes(scene);
    if (data?.groups[r.id] === "write")
      return ["专项练习", "教学讲义"].includes(scene);
    return (
      !r.stage ||
      r.stage === stageFor(scene) ||
      (r.stage === "资料修改" && stageFor(scene) === "原稿制作")
    );
  }
  const visible = rules.filter(
    (r) =>
      (!cat || category(r) === cat) &&
      (!subject || !r.subject || r.subject === subject) &&
      (!grade || !r.grade || r.grade === grade) &&
      fitsScene(r) &&
      (status === "全部状态" || r.enabled === (status === "已启用")) &&
      [r.name, r.text, r.description, label(r, data)]
        .join(" ")
        .includes(query.trim()),
  );
  function exportFile() {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(library, null, 2)], {
        type: "application/json",
      }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = `拾光教研-规范-V${data!.revision}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  async function importFile(input: HTMLInputElement) {
    const incoming = input.files?.[0];
    input.value = "";
    if (!incoming) return;
    try {
      if (incoming.size > 3000000) throw Error();
      const value = JSON.parse(await incoming.text());
      if (
        value?.schemaVersion !== 1 ||
        !Array.isArray(value.rules) ||
        !value.layout
      )
        throw Error();
      if (
        confirm(
          `导入 ${value.rules.length} 条规范与方法及排版设置？当前版本会保留在历史记录中。`,
        )
      )
        await store.save(value, "导入规范");
    } catch {
      store.fail("无法导入，请选择规范中心导出的 JSON 文件。");
    }
  }
  function changeCat(i: number) {
    choose(i);
    setGrade("");
    setScene("");
    limit("");
    search("");
    filter("全部状态");
  }
  function dialog(name: string) {
    store.fail("");
    store.tell("");
    open(name);
  }
  return (
    <div className="rc-page">
      <div className="rc-row rc-top">
        <div>
          <h2>规范中心</h2>
          <p>管理内容要求、教研方法和排版模板，预览生成时采用的指令</p>
        </div>
        <div className="rc-actions">
          <button onClick={() => dialog("history")}>
            <History size={16} />
            历史版本
          </button>
          <button onClick={() => file.current?.click()}>
            <Upload size={16} />
            导入
          </button>
          <input
            hidden
            style={{ display: "none" }}
            ref={file}
            type="file"
            accept=".json"
            onChange={(e) => importFile(e.target)}
          />
          <button onClick={exportFile}>
            <Download size={16} />
            导出
          </button>
        </div>
      </div>
      <div className="rc-row rc-tabs">
        <div className="rc-actions">
          {["内容规范", "教研方法", "排版设置", "生效预览"].map((v, i) => (
            <button
              key={v}
              aria-pressed={tab === tabs[i]}
              onClick={() => {
                const next = new URLSearchParams(params);
                if (i) next.set("tab", tabs[i]);
                else next.delete("tab");
                changeCat(0);
                setParams(next, { replace: true });
                store.tell("");
              }}
            >
              {i === 3 ? (
                <Eye size={17} />
              ) : i === 2 ? (
                <SlidersHorizontal size={17} />
              ) : i === 1 ? (
                <GraduationCap size={17} />
              ) : (
                <BookOpen size={17} />
              )}
              {v}
            </button>
          ))}
        </div>
        <small>本机保存 · V{data.revision}</small>
      </div>
      {(store.error || store.notice) && !draft && !modal && (
        <div className="rc-msg" role={store.error ? "alert" : "status"}>
          {!store.error && <Check size={15} />}
          {store.error || store.notice}
          <button
            aria-label="关闭提示"
            onClick={() => {
              store.tell("");
              store.fail("");
            }}
          >
            <X size={15} />
          </button>
        </div>
      )}
      {tab === "preview" ? (
        <Effective data={data} />
      ) : tab === "layout" ? (
        <Templates key={history.length} store={store} />
      ) : (
        <div className="rc-grid">
          <div className="rc-menu panel">
            {groups.map((c, i) => (
              <button
                key={c}
                aria-pressed={cat === i}
                onClick={() => changeCat(i)}
              >
                {c}
                <small>
                  {i === 5
                    ? locked.length
                    : rules.filter((r) => !i || category(r) === i).length}
                </small>
              </button>
            ))}
            <hr />
            <button
              onClick={() => setParams({ tab: "preview" }, { replace: true })}
            >
              <Eye size={16} />
              生效预览
            </button>
          </div>
          <section className="panel rc-list">
            {cat === 5 ? (
              <>
                <h3>系统约束</h3>
                <p>这些检查保障资料能够正常生成和交付，仅供查看。</p>
                {locked.map((t) => (
                  <div className="rc-rule" key={t}>
                    <LockKeyhole size={16} />
                    {t}
                  </div>
                ))}
              </>
            ) : (
              <>
                {methods && (
                  <div className="rc-intro">
                    <h3>教研方法</h3>
                    <p>
                      按任务匹配，只发送执行指令。复制内置方法可自定义范围，修改后请在生效预览中核对。
                    </p>
                  </div>
                )}
                <div className="rc-filters">
                  <div>
                    <Search size={16} />
                    <input
                      type="search"
                      value={query}
                      onChange={(e) => search(e.target.value)}
                      placeholder="搜索名称、内容或范围"
                      aria-label={"搜索" + noun}
                    />
                  </div>
                  <select
                    aria-label="按学科筛选"
                    value={subject}
                    onChange={(e) => limit(e.target.value)}
                  >
                    <option value="">全部学科</option>
                    {data.options.subject.map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                  <select
                    aria-label="按状态筛选"
                    value={status}
                    onChange={(e) => filter(e.target.value)}
                  >
                    {["全部状态", "已启用", "已停用"].map((t) => (
                      <option key={t}>{t}</option>
                    ))}
                  </select>
                  <button
                    className="primary"
                    onClick={() => {
                      dialog("");
                      const fresh = newRule({
                        ...empty,
                        subject,
                        grade,
                        scene,
                      });
                      edit(
                        methods
                          ? { ...fresh, kind: "method", stage: stageFor(scene) }
                          : fresh,
                      );
                    }}
                  >
                    <Plus size={16} />
                    新增{noun}
                  </button>
                </div>
                <div className="rc-row rc-refine">
                  <select
                    aria-label="按年级筛选"
                    value={grade}
                    onChange={(e) => setGrade(e.target.value)}
                  >
                    <option value="">全部年级</option>
                    {data.options.grade.map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                  <select
                    aria-label="按资料类型筛选"
                    value={scene}
                    onChange={(e) => setScene(e.target.value)}
                  >
                    <option value="">全部资料类型</option>
                    {data.options.scene.map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                  <div className="rc-count">
                    {groups[cat]} · {visible.length} 条，其中{" "}
                    {visible.filter((r) => r.enabled).length} 条已启用
                  </div>
                </div>
                {visible.map((r) => (
                  <div className="rc-rule" key={r.id}>
                    <div>
                      <div className="rc-title">
                        <strong>{r.name}</strong>
                        <small>{label(r, data)}</small>
                        {!methods && (
                          <em
                            className={r.level === "必须" ? "rc-required" : ""}
                          >
                            {r.level}
                          </em>
                        )}
                        {custom(r) && <em>自定义</em>}
                      </div>
                      {methods && r.description && <p>{r.description}</p>}
                      {methods ? (
                        <details>
                          <summary>
                            执行指令 · {Array.from(r.text).length} 字符
                          </summary>
                          <p>{r.text}</p>
                        </details>
                      ) : (
                        <p>{r.text}</p>
                      )}
                    </div>
                    <div className="rc-actions">
                      <Switch
                        label={r.name}
                        on={r.enabled}
                        disabled={store.busy}
                        toggle={() =>
                          store.save(
                            {
                              ...library,
                              rules: library.rules.map((a) =>
                                a.id === r.id
                                  ? { ...r, enabled: !r.enabled }
                                  : a,
                              ),
                            },
                            (r.enabled ? "停用" : "启用") +
                              "「" +
                              r.name +
                              "」",
                          )
                        }
                      />
                      <button
                        aria-label={"复制" + r.name}
                        title="复制"
                        onClick={() => {
                          dialog("");
                          edit({
                            ...r,
                            id: newRule(empty).id,
                            name: r.name.slice(0, 46) + " 副本",
                            enabled: false,
                          });
                        }}
                      >
                        <Copy size={15} />
                      </button>
                      <button
                        onClick={() => {
                          dialog("");
                          edit(r);
                        }}
                      >
                        <Pencil size={14} />
                        编辑
                      </button>
                    </div>
                  </div>
                ))}
                {!visible.length && (
                  <p className="rc-empty">
                    {cat === 4 && !query
                      ? `还没有自定义${noun}，可以新增或复制。`
                      : `没有匹配的${noun}，请调整筛选条件。`}
                  </p>
                )}
              </>
            )}
          </section>
        </div>
      )}
      {draft && (
        <Editor
          initial={draft}
          store={store}
          close={() => edit(undefined)}
          onCreated={() => changeCat(4)}
        />
      )}
      {modal === "history" && <Versions store={store} close={() => open("")} />}
    </div>
  );
}
