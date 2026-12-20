import { useState, useEffect, useRef } from "react";
import { X, Check, LoaderCircle } from "lucide-react";
import { api } from "./data";
const blank = { url: "", model: "", hasKey: false };
type Config = typeof blank;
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
  const [saved, setSaved] = useState({ ai: blank, search: blank }),
    [form, setForm] = useState(blank);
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
  const ai = name === "ai",
    changed = form.url.trim().replace(/\/+$/, "") !== saved[name].url;
  async function run(action: string) {
    setBusy(true);
    message("");
    try {
      const clear = action === "clear";
      const r = await api(action === "test" ? "test" : "settings", {
        name,
        ...(clear ? saved[name] : form),
        key: local ? "" : key,
        options: ai ? undefined : options,
        clear,
      });
      if (action === "test") {
        const response = await r.json();
        message(ai ? "连接成功" : `连接成功，找到 ${response.count} 条资料`);
      }
      else {
        const data: Config & typeof defaults = await r.json();
        if (!ai) setOptions(optionsOf(data));
        setSaved({ ...saved, [name]: data });
        setForm(data);
        setKey("");
        message(clear ? "已清除保存的密钥" : "配置已保存");
      }
    } catch (e) {
      message((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <dialog ref={ref} onCancel={close}>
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
        <p>
          {ai
            ? "支持 OpenAI Chat Completions 兼容接口，地址填到 /v1 或供应商指定的基础路径。"
            : "联网时会向所选服务发送年级、学科、教材、范围和资料类型。"}
        </p>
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
        {ai && (
          <label>
            模型名称
            <input
              value={form.model}
              placeholder="填写服务商提供的模型 ID"
              onChange={(e) => setForm({ ...form, model: e.target.value })}
            />
          </label>
        )}
        {!local && <label>
          API Key
          <input
            type="password"
            autoComplete="new-password"
            value={key}
            placeholder={
              saved[name].hasKey && !changed
                ? "已保存，留空保留原密钥"
                : "按接口需要填写"
            }
            onChange={(e) => setKey(e.target.value)}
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
            disabled={!saved[name].hasKey}
            onClick={() => run("clear")}
          >
            清除密钥
          </button>}
          <button className="outline" onClick={() => run("test")}>
            测试连接
          </button>
          <button className="primary" onClick={() => run("save")}>
            <Check size={16} />
            保存配置
          </button>
        </div>
      </fieldset>
    </dialog>
  );
}
