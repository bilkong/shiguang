import { useState, useEffect, useRef } from "react";
import { X, Check, LoaderCircle } from "lucide-react";
import { api } from "./data";
const blank = { url: "", model: "", hasKey: false };
type Config = typeof blank;
export function Settings({ close, tab, changeTab }: {
  close: () => void;
  tab: "ai" | "search";
  changeTab: (tab: "ai" | "search") => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const name = tab;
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
        key,
        clear,
      });
      if (action === "test") message("连接成功");
      else {
        const data: Config = await r.json();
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
            : "使用 Tavily 兼容接口。联网时会发送年级、学科、教材、范围和资料类型。"}
        </p>
        <label>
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
        </label>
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
        <label>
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
        </label>
        <small>密钥仅存于本机数据库。更换地址后需重新填写。</small>
        <p role="status">{busy ? <LoaderCircle className="spin" /> : ready ? notice : ""}</p>
        <div className="actions">
          <button
            className="clear"
            disabled={!saved[name].hasKey}
            onClick={() => run("clear")}
          >
            清除密钥
          </button>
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
