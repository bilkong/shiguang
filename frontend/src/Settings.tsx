import { useState, useEffect, useRef } from "react";
import { X, Check, LoaderCircle, Plus, Trash2 } from "lucide-react";
import { api } from "./data";
const blank = { url: "", model: "", hasKey: false };
type Config = typeof blank & { profileId?: number; label?: string };
type Profile = Required<Config>;
type AISettings = Profile & { profiles: Profile[] };
const initialAI: AISettings = { ...blank, profileId: 0, label: "默认配置", profiles: [] };

export function AIProfileSwitch({ disabled, open }: { disabled: boolean; open: boolean }) {
  const [ai, setAI] = useState(initialAI);
  const [switching, setSwitching] = useState(false);
  useEffect(() => {
    if (open || switching) return;
    const controller = new AbortController();
    async function refresh() {
      try {
        const data = await (await api("settings", undefined, controller.signal)).json();
        if (!controller.signal.aborted) setAI(data.ai);
      } catch {
        if (!controller.signal.aborted) setAI(initialAI);
      }
    }
    refresh();
    window.addEventListener("focus", refresh);
    return () => {
      controller.abort();
      window.removeEventListener("focus", refresh);
    };
  }, [open, switching]);
  if (!ai.profiles || ai.profiles.length < 2) return null;
  async function activate(id: number) {
    setSwitching(true);
    try {
      const response = await api(`settings/ai/${id}/activate`, {});
      setAI(await response.json());
    } catch (error) {
      window.alert("切换失败，" + (error as Error).message);
    } finally {
      setSwitching(false);
    }
  }
  return (
    <select
      className="ai-switch"
      aria-label="切换 AI 配置"
      title={`当前 AI 配置 · ${ai.label}（${ai.model}）`}
      value={ai.profileId}
      disabled={disabled || switching}
      onChange={e => activate(Number(e.target.value))}
    >
      {ai.profiles.map(p => (
        <option key={p.profileId} value={p.profileId}>AI · {p.label}</option>
      ))}
    </select>
  );
}
const defaults = {
  provider: "tavily", engines: ["baidu", "bing"], limit: 5, fallback: false,
};
const engineNames = { baidu: "百度", bing: "必应", sogou: "搜狗" };
function optionsOf(data: typeof defaults) {
  const { provider, engines, limit, fallback } = { ...defaults, ...data };
  return { provider, engines, limit, fallback };
}
export function Settings({ close, tab, changeTab }: {
  close: () => void;
  tab: "ai" | "search";
  changeTab: (tab: "ai" | "search") => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const name = tab;
  const [options, setOptions] = useState(defaults);
  const local = tab === "search" && options.provider === "openwebsearch";
  const [saved, setSaved] = useState({ ai: initialAI, search: blank }),
    [form, setForm] = useState<Config>(blank);
  const [key, setKey] = useState(""),
    [notice, message] = useState(""),
    [busy, setBusy] = useState(false),
    [ready, setReady] = useState(false),
    [loading, setLoading] = useState(true),
    [attempt, retry] = useState(0);
  useEffect(() => {
    if (!ref.current?.open) ref.current?.showModal();
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 8000);
    let active = true;
    setReady(false);
    setLoading(true);
    setKey("");
    message("");
    api("settings", undefined, controller.signal)
      .then((r) => r.json())
      .then((d) => {
        if (!active) return;
        setSaved(d);
        setOptions(optionsOf(d.search));
        setForm(d[tab]);
        setReady(true);
      })
      .catch(() => {
        if (active)
          message("设置加载失败或超时，请确认启动窗口中的服务正常运行，然后重试。");
      })
      .finally(() => {
        window.clearTimeout(timeout);
        if (active) setLoading(false);
      });
    return () => {
      active = false;
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [attempt, tab]);
  const ai = name === "ai";
  const profiles = saved.ai.profiles ?? [];
  const selected = profiles.find(p => p.profileId === form.profileId);
  const original = ai ? selected ?? (profiles.length ? blank : saved.ai) : saved.search;
  const changed = form.url.trim().replace(/\/+$/, "") !== original.url;
  const inactive = ai && form.profileId !== saved.ai.profileId;
  function editProfile(id: number) {
    const dirty = key || form.url !== original.url || form.model !== original.model ||
      form.label !== (selected?.label ?? "");
    if (dirty && !window.confirm("放弃当前未保存的修改？")) return;
    setForm(profiles.find(p => p.profileId === id) ?? { ...blank, profileId: 0, label: "" });
    setKey("");
    message("");
  }
  async function run(action: "clear" | "test" | "save" | "delete") {
    if (action === "delete" && !window.confirm(`删除「${selected?.label}」及其本机密钥？`)) return;
    if (action === "clear" && ai && !window.confirm(`清除「${selected?.label}」的本机密钥？`)) return;
    setBusy(true);
    message("");
    try {
      const clear = action === "clear";
      const source = clear ? original : form;
      const r = action === "delete"
        ? await api(`settings/ai/${form.profileId}/delete`, {})
        : await api(action === "test" ? "test" : "settings", {
            name,
            url: source.url,
            model: source.model,
            profileId: ai ? form.profileId : undefined,
            label: ai ? form.label : undefined,
            key: local || clear ? "" : key,
            options: ai ? undefined : options,
            clear,
          });
      if (action === "test") {
        const response = await r.json();
        message(ai ? "连接成功" : `连接成功，找到 ${response.count} 条资料`);
      }
      else {
        if (ai) {
          const data: AISettings = await r.json();
          setSaved({ ...saved, ai: data });
          const edited = data.profiles?.find(p => p.profileId === form.profileId);
          setForm(clear && edited ? edited : data);
        } else {
          const data: Config & typeof defaults = await r.json();
          setOptions(optionsOf(data));
          setSaved({ ...saved, search: data });
          setForm(data);
        }
        setKey("");
        message(clear ? "已清除保存的密钥" : action === "delete" ? "已删除配置" :
          inactive ? "配置已保存并启用" : "配置已保存");
      }
    } catch (e) {
      message((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <dialog ref={ref} onCancel={close} className="settings-dialog">
      <div className="between">
        <h2>系统设置</h2>
        <button onClick={close} aria-label="关闭">
          <X />
        </button>
      </div>
      {!ready && (
        <div role="status">
          <p>{loading ? "正在读取本地设置…" : notice}</p>
          {!loading && (
            <button className="outline" onClick={() => retry(attempt + 1)}>
              重新加载设置
            </button>
          )}
        </div>
      )}
      <fieldset disabled={busy || !ready}>
        <div className="seg">
          {(["ai", "search"] as const).map((n) => (
            <button
              key={n}
              className={n === name ? "active" : ""}
              onClick={() => {
                changeTab(n);
                setKey("");
                setForm(saved[n]);
                message("");
              }}
            >
              {n === "ai" ? "AI 设置" : "联网搜索"}
            </button>
          ))}
        </div>
        {ai ? (
          <>
            {!saved.ai.profiles && <p role="alert">请重启拾光教研服务，以启用多配置功能。</p>}
            {profiles.length > 0 && (
              <div className="profile-picker">
                <select aria-label="管理 AI 配置" value={form.profileId ?? 0}
                  onChange={e => editProfile(Number(e.target.value))}>
                  {!form.profileId && <option value={0}>新配置</option>}
                  {profiles.map(p => (
                    <option key={p.profileId} value={p.profileId}>
                      {p.label}{p.profileId === saved.ai.profileId ? " · 使用中" : ""}
                    </option>
                  ))}
                </select>
                <button className="outline" disabled={!selected} onClick={() => editProfile(0)}>
                  <Plus size={16} />新增
                </button>
                {inactive && selected && (
                  <button className="remove-profile" aria-label="删除配置" title="删除配置"
                    onClick={() => run("delete")}><Trash2 size={17} /></button>
                )}
              </div>
            )}
            <div className="fields">
              <label>配置名称
                <input value={form.label ?? ""} placeholder="例如：日常出卷" maxLength={32}
                  onChange={e => { setForm({ ...form, label: e.target.value }); message(""); }} />
              </label>
              <label>模型名称
                <input value={form.model} placeholder="服务商提供的模型 ID"
                  onChange={e => { setForm({ ...form, model: e.target.value }); message(""); }} />
              </label>
            </div>
          </>
        ) : <p>联网时会向所选服务发送年级、学科、教材、范围和资料类型。</p>}
        {!ai && (
          <>
            <div className="fields">
              <label>搜索服务
                <select value={options.provider} onChange={(e) => {
                  setOptions({ ...options, provider: e.target.value });
                  message("");
                }}>
                  <option value="openwebsearch">OpenWebSearch</option>
                  <option value="tavily">Tavily</option>
                </select>
              </label>
              <label>最多返回
                <select value={options.limit} onChange={(e) => {
                  setOptions({ ...options, limit: Number(e.target.value) });
                  message("");
                }}>
                  {Array.from({ length: 10 }, (_, i) => (
                    <option key={i} value={i + 1}>{i + 1} 条</option>
                  ))}
                </select>
              </label>
            </div>
            {local && (
              <>
                <div className="marks" role="group" aria-label="搜索引擎">
                  {Object.entries(engineNames).map(([engine, title]) => {
                    const checked = options.engines.includes(engine);
                    return (
                      <label key={engine}>
                        <input type="checkbox" checked={checked}
                          disabled={checked && options.engines.length === 1}
                          onChange={() => {
                            const engines = checked
                              ? options.engines.filter((v) => v !== engine)
                              : [...options.engines, engine];
                            setOptions({ ...options, engines });
                            message("");
                          }} />
                        {title}
                      </label>
                    );
                  })}
                </div>
                <small>本机按需启动，无需密钥。至少选择一个搜索引擎。</small>
              </>
            )}
          </>
        )}
        {!local && <label>
          {ai ? "Base URL" : "搜索接口完整地址"}
          <input
            value={form.url}
            placeholder={
              ai ? "https://example.com/v1" : "https://api.tavily.com/search"
            }
            onChange={(e) => {
              setForm({ ...form, url: e.target.value });
              setKey("");
              message("");
            }}
          />
        </label>}
        {ai && <small>兼容 OpenAI Chat Completions，地址填到 /v1 或服务商指定的基础路径。</small>}
        {!local && <label>
          API Key
          <input
            type="password"
            autoComplete="new-password"
            value={key}
            placeholder={
              original.hasKey && !changed
                ? "已保存，留空保留原密钥"
                : "按接口需要填写"
            }
            onChange={(e) => { setKey(e.target.value); message(""); }}
          />
        </label>}
        {!local && <small>密钥仅存于本机数据库。更换地址后需重新填写。</small>}
        {!ai && (
          <div className="marks">
            <label>
              <input type="checkbox" checked={options.fallback}
                onChange={(e) => setOptions({ ...options, fallback: e.target.checked })} />
              生成时搜索失败或无结果，自动改用{local ? " Tavily" : " OpenWebSearch"}
            </label>
          </div>
        )}
        <p role="status">{busy ? <LoaderCircle className="spin" /> : ready ? notice : ""}</p>
        <div className="actions">
          {!local && <button
            className="clear"
            disabled={!original.hasKey}
            onClick={() => run("clear")}
          >
            清除密钥
          </button>}
          <button className="outline" onClick={() => run("test")}>
            测试连接
          </button>
          <button className="primary" onClick={() => run("save")}>
            <Check size={16} />
            {inactive ? "保存并启用" : "保存配置"}
          </button>
        </div>
      </fieldset>
    </dialog>
  );
}
