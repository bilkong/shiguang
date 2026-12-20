import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Cloud,
  CloudUpload,
  Copy,
  Download,
  ExternalLink,
  Package,
  Plus,
  X,
} from "lucide-react";
import { api } from "./data";
import "./products.css";
import { Workshop } from "./Workshop";
import { Ideas, type PickedIdea } from "./Ideas";

export type Product = {
  id: number;
  title: string;
  link: string | null;
  pwd: string;
  expires: string | null;
  source: boolean;
  changed?: boolean;
  linkedUpload?: string | null;
  uploads: { path: string; size: number; id: string }[];
};
const blank: Product = {
  id: 0,
  title: "",
  link: "",
  pwd: "",
  expires: "",
  source: false,
  uploads: [],
};
const number = (id: number) => "SG" + String(id).padStart(4, "0");
const expired = (item: Product) =>
  !!item.expires && new Date(item.expires + "T23:59:59") < new Date();
const outdated = (item: Product) =>
  item.changed ||
  (!!item.uploads.length && item.linkedUpload !== item.uploads[0].id);
function stage(item: Product) {
  if (item.changed && !item.link) return "待交付";
  if (outdated(item)) return "待分享";
  if (expired(item)) return "已过期";
  if (item.link) return "已回填";
  return item.uploads.length ? "待分享" : item.source ? "待上传" : "待回填";
}
function parse(text: string) {
  const value = text
    .match(/https?:\/\/[^\s，。；、！【】《》“”‘’（）<>"']+/i)?.[0]
    .replace(/[.,;)]*$/, "");
  if (!value) return;
  try {
    const url = new URL(value);
    if (url.username || url.password) return;
    const pwd =
      text.match(
        /(?:提取码|访问码|密码)\s*[:：]?\s*([a-z0-9_-]{1,32})/i,
      )?.[1] ||
      url.searchParams.get("pwd") ||
      "";
    if (url.searchParams.has("pwd") && pwd) url.searchParams.set("pwd", pwd);
    return { link: url.href, pwd };
  } catch {
    return;
  }
}

async function request(path: string, body?: unknown) {
  return (await api("delivery" + path, body)).json();
}

function Drive({
  app,
  change,
  close,
}: {
  app: string;
  change: (app: string) => void;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [cfg, set] = useState({ app: "", key: "", secret: "" });
  const [code, show] = useState("");
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  async function submit() {
    wait(true);
    fail("");
    try {
      if (app || code) {
        const data = await request(app ? "/disconnect" : "/confirm", { code });
        change(data.app);
        close();
      } else {
        const data = await request("/connect", cfg);
        set({ ...cfg, secret: "" });
        show(data.code);
      }
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <dialog
      className="drive"
      ref={ref}
      onCancel={close}
      aria-label="百度网盘连接"
    >
      <div className="between">
        <strong>百度网盘连接</strong>
        <button onClick={close} aria-label="关闭">
          <X size={19} />
        </button>
      </div>
      {app ? (
        <p>
          已连接 /apps/{app}
          。断开后会移除本机授权记录，保留网盘文件和已保存的分享地址。
        </p>
      ) : code ? (
        <>
          <p>
            在百度授权页面输入以下设备码，确认使用的账号后完成授权，再回到这里。
          </p>
          <strong className="deviceCode">{code}</strong>
          <a
            target="_blank"
            rel="noreferrer"
            href={
              "https://openapi.baidu.com/device?code=" +
              encodeURIComponent(code)
            }
          >
            打开百度授权页面 ↗
          </a>
          <button className="full outline" onClick={() => show("")}>
            重新填写
          </button>
        </>
      ) : (
        <>
          <p>
            在{" "}
            <a
              href="https://pan.baidu.com/union/console/applist"
              target="_blank"
              rel="noreferrer"
            >
              百度网盘开放平台
            </a>{" "}
            创建软件应用，填入应用信息。手动交付可跳过此步骤。
          </p>
          {(["app", "key", "secret"] as const).map((k, i) => (
            <label key={k}>
              {["应用目录名（/apps/ 后的名称）", "AppKey", "SecretKey"][i]}
              <input
                type={k === "secret" ? "password" : "text"}
                autoComplete="off"
                value={cfg[k]}
                onChange={(e) => set({ ...cfg, [k]: e.target.value.trim() })}
              />
            </label>
          ))}
          <p>仅用于此次授权，授权到期后需重新连接。请勿填写百度账号密码。</p>
        </>
      )}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <button
        className="primary full"
        disabled={busy || (!app && !code && !Object.values(cfg).every(Boolean))}
        onClick={submit}
      >
        {busy
          ? "处理中…"
          : app
            ? "断开本机连接"
            : code
              ? "我已授权，确认连接"
              : "获取设备码"}
      </button>
    </dialog>
  );
}

export function Products() {
  const [query, navigate] = useSearchParams();
  const selected = query.get("id");
  const tab = query.get("tab") || "delivery";
  const [items, list] = useState<Product[]>([]);
  const [loaded, ready] = useState(false);
  const [error, fail] = useState("");
  const [app, change] = useState("");
  const [dialog, open] = useState(false);
  const [filter, search] = useState("");
  const [busy, wait] = useState(false);
  useEffect(() => {
    request("")
      .then(list)
      .catch((e) => fail(e.message))
      .finally(() => ready(true));
    request("/status")
      .then((data) => change(data.app))
      .catch((e) => fail(e.message));
  }, []);
  const current = selected
    ? (items.find((i) => String(i.id) === selected) ?? blank)
    : (items[0] ?? blank);
  const visible = items.filter((i) =>
    (number(i.id) + i.title).toLowerCase().includes(filter.toLowerCase()),
  );
  function update(item: Product, remove = false) {
    list((old) =>
      remove
        ? old.filter((i) => i.id !== item.id)
        : [item, ...old.filter((i) => i.id !== item.id)],
    );
    search("");
    navigate(
      remove
        ? {}
        : {
            id: String(item.id),
            tab: !current.id && selected !== "new" ? "plan" : tab,
          },
      { replace: true },
    );
  }
  return (
    <div className="delivery">
      {!query.has("edit") && (
        <div className="between deliveryHead">
          <div>
            <h2>商品工坊</h2>
            <p>从一个创意开始，组合多份资料，制作推广素材并打包交付。</p>
          </div>
          <div className="shopActions">
            <button
              className="outline"
              disabled={busy}
              onClick={() => open(true)}
            >
              <Cloud size={17} />
              {app ? "网盘已连接" : "连接百度网盘"}
            </button>
            <button
              className="primary"
              disabled={busy}
              onClick={() => navigate({ id: "create" })}
            >
              <Plus size={16} />
              创建商品
            </button>
          </div>
        </div>
      )}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <div className={query.has("edit") ? "" : "deliveryGrid"}>
        {!query.has("edit") && (
          <aside className="panel">
            <div className="between">
              <strong>我的商品 · {items.length}</strong>
              <button disabled={busy} onClick={() => navigate({ id: "new" })}>
                <Plus size={16} />
                登记商品
              </button>
            </div>
            <input
              type="search"
              aria-label="搜索商品"
              placeholder="搜索名称或编号"
              value={filter}
              onChange={(e) => search(e.target.value)}
            />
            <div className="goodsList">
              {visible.map((item) => (
                <button
                  key={item.id}
                  disabled={busy}
                  aria-pressed={current.id === item.id}
                  onClick={() =>
                    navigate({ id: String(item.id), tab: "files" })
                  }
                >
                  <span>{item.title}</span>
                  <small>
                    {number(item.id)} · {stage(item)}
                  </small>
                </button>
              ))}
              {loaded && !visible.length && (
                <p>
                  {items.length
                    ? "没有找到匹配的商品"
                    : "可从资料预览页「保存为商品」，也可在这里登记已有网盘资料。"}
                </p>
              )}
            </div>
          </aside>
        )}
        {loaded &&
          (current.id ? (
            <Workshop
              key={current.id}
              item={current}
              busy={busy}
              wait={wait}
              refresh={() => request("").then(list)}
              delivery={(bundle, ready) => (
                <Editor
                  item={current}
                  app={app}
                  busy={busy}
                  wait={wait}
                  update={update}
                  connect={() => open(true)}
                  bundle={bundle}
                  complete={ready}
                />
              )}
            />
          ) : (
            <Editor
              key={selected}
              item={current}
              app={app}
              busy={busy}
              wait={wait}
              update={update}
              connect={() => open(true)}
              create={selected !== "new"}
            />
          ))}
      </div>
      {dialog && <Drive app={app} change={change} close={() => open(false)} />}
    </div>
  );
}

function Editor({
  item,
  app,
  busy,
  wait,
  update,
  connect,
  create,
  bundle,
  complete,
}: {
  create?: boolean;
  bundle?: boolean;
  complete?: boolean;
  item: Product;
  app: string;
  busy: boolean;
  wait: (b: boolean) => void;
  update: (i: Product, remove?: boolean) => void;
  connect: () => void;
}) {
  const [title, rename] = useState(item.title);
  const [picked, pick] = useState<PickedIdea>();
  const [link, address] = useState(item.link || "");
  const [pwd, password] = useState(item.pwd);
  const [expires, date] = useState(item.expires || "");
  const [format, choose] = useState(bundle ? "bundle" : "pdf");
  const [auto, mode] = useState(!!app);
  const [msg, notify] = useState("");
  const [error, fail] = useState("");
  const dirty =
    title !== item.title ||
    link !== (item.link || "") ||
    pwd !== item.pwd ||
    expires !== (item.expires || "");
  const base = "/" + item.id;
  const last = item.uploads[0];
  const message = [
    "您好，感谢购买《" + item.title + "》！",
    "资料链接：" + item.link,
    item.pwd && "提取码：" + item.pwd,
    item.expires && "有效期至 " + item.expires,
    "请及时转存。如有文件缺失或无法打开，请通过平台联系我。",
    "拾光教研",
  ]
    .filter(Boolean)
    .join("\n");
  async function run(fn: () => Promise<void>) {
    wait(true);
    fail("");
    notify("");
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function paste(text: string) {
    const parsed = parse(text);
    if (!parsed) {
      address("");
      password("");
      date("");
      notify("");
      fail("未识别到有效链接，请检查分享文案。");
      return;
    }
    address(parsed.link);
    password(parsed.pwd);
    date("");
    fail("");
    notify("已识别分享信息，请核对后保存。");
  }
  async function save() {
    if (link && !parse(link))
      throw Error("请填写完整的 http 或 https 分享地址。");
    const url = link ? new URL(link) : null;
    if (url?.searchParams.has("pwd")) {
      if (pwd) url.searchParams.set("pwd", pwd);
      else url.searchParams.delete("pwd");
    }
    const data = await request(item.id ? base + "/save" : "", {
      title: title.trim(),
      brief: create ? picked?.brief : undefined,
      link: url?.href || null,
      pwd,
      expires: expires || null,
    });
    rename(data.title);
    address(data.link || "");
    update(data);
    notify("已保存");
  }
  async function transfer() {
    if (auto) {
      const data = await request(base + "/upload", { format });
      update(data);
      notify("上传已校验。请在网盘手动分享新文件，回填新链接。");
    } else {
      const blob = await (
        await api("delivery" + base + "/download", { format })
      ).blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download =
        number(item.id) +
        "-" +
        item.title.replace(/[\\/:*?"<>|]/g, "_") +
        "." +
        (format === "bundle" ? "zip" : format);
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      notify("已发起下载，请自行上传网盘并回填分享地址。");
    }
  }
  return (
    <section className="panel">
      <fieldset
        disabled={busy}
        onChange={() => {
          notify("");
          fail("");
        }}
      >
        <div className="between">
          <strong>
            <Package size={18} />
            {item.id
              ? number(item.id) + " · " + stage(item)
              : create
                ? "新建商品方案"
                : "登记已有商品"}
          </strong>
          {!!item.id && (
            <button
              className="removeGoods"
              onClick={() => {
                if (
                  confirm(
                    "移除本地商品和保存的排版资料？此操作无法撤销，网盘文件不受影响。",
                  )
                )
                  run(async () => {
                    await request(base + "/remove", {});
                    update(item, true);
                  });
              }}
            >
              移除记录
            </button>
          )}
        </div>
        {create && (
          <Ideas
            selected={picked}
            choose={(idea) => {
              pick(idea);
              if (idea) rename(idea.title);
            }}
            wait={wait}
          />
        )}
        <label>
          商品名称
          <input
            maxLength={120}
            placeholder="例如 4–5 岁儿童趣味思维训练 30 天"
            value={title}
            onChange={(e) => rename(e.target.value)}
          />
        </label>
        {create ? (
          <>
            <p>
              {picked
                ? "已带入选题的人群、交付内容和推广角度，商品名称可修改。"
                : "也可以直接填写名称，创建后再规划资料。"}
            </p>
            <button
              className="primary full"
              disabled={!title.trim()}
              onClick={() => run(save)}
            >
              创建并策划
            </button>
          </>
        ) : (
          <>
            {(item.source || bundle) && (
              <>
                <h3>交付文件</h3>
                <div className="seg">
                  <button aria-pressed={!auto} onClick={() => mode(false)}>
                    手动上传
                  </button>
                  <button aria-pressed={auto} onClick={() => mode(true)}>
                    自动上传
                  </button>
                </div>
                <div className="fileRow">
                  <select
                    aria-label="文件格式"
                    value={format}
                    onChange={(e) => choose(e.target.value)}
                  >
                    {bundle ? (
                      <option value="bundle">整套交付文件 ZIP</option>
                    ) : (
                      <>
                        <option value="pdf">PDF 打印版</option>
                        <option value="docx">Word 可编辑版</option>
                        <option value="zip">PDF + Word 压缩包</option>
                      </>
                    )}
                  </select>
                  {auto && !app ? (
                    <button className="outline" onClick={connect}>
                      连接百度网盘
                    </button>
                  ) : (
                    <button
                      className="outline"
                      disabled={dirty || (bundle && !complete)}
                      onClick={() => run(transfer)}
                    >
                      {auto ? (
                        <CloudUpload size={16} />
                      ) : (
                        <Download size={16} />
                      )}
                      {auto ? "上传至网盘" : "下载文件"}
                    </button>
                  )}
                </div>
                <p>
                  {bundle && !complete
                    ? "请先完成所有资料制作。"
                    : dirty
                      ? "请先保存修改再获取文件。"
                      : auto
                        ? "每次上传创建新目录，已保存的分享地址不会自动更换。"
                        : "下载后自行上传至网盘，再手动创建分享链接。"}
                </p>
                {last && (
                  <div className="uploadPath">
                    最近上传 · 已校验 · {Math.ceil(last.size / 1024)} KB
                    <br />
                    {last.path}
                  </div>
                )}
              </>
            )}
            <h3>分享地址</h3>
            <p>
              支持粘贴整段百度网盘文案，也可填写其他网盘链接。
              <a
                href="https://pan.baidu.com/disk/main"
                target="_blank"
                rel="noreferrer"
              >
                打开百度网盘 ↗
              </a>
            </p>
            <input
              aria-label="分享链接"
              placeholder="在这里粘贴分享文案或 https:// 链接"
              value={link}
              onPaste={(e) => {
                e.preventDefault();
                paste(e.clipboardData.getData("text"));
              }}
              onChange={(e) => {
                address(e.target.value);
                password("");
                date("");
              }}
            />
            <div className="fields">
              <label>
                提取码（选填）
                <input
                  value={pwd}
                  maxLength={32}
                  onChange={(e) => password(e.target.value.trim())}
                />
              </label>
              <label>
                有效期至（选填）
                <input
                  type="date"
                  value={expires}
                  onChange={(e) => date(e.target.value)}
                />
              </label>
            </div>
            <div className="fileRow">
              <button
                className="primary"
                disabled={!title.trim() || !dirty}
                onClick={() => run(save)}
              >
                保存商品
              </button>
              {item.link && !dirty && (
                <a target="_blank" rel="noreferrer" href={item.link}>
                  打开核对 <ExternalLink size={14} />
                </a>
              )}
            </div>
            {item.link &&
              !dirty &&
              (outdated(item) ? (
                <p className="error">
                  交付内容已更新，请核对最新文件并回填新分享地址。
                </p>
              ) : expired(item) ? (
                <p className="error">已超过登记的有效期，请更新分享地址。</p>
              ) : (
                <>
                  <h3>发货文案</h3>
                  <textarea
                    aria-label="发货文案"
                    readOnly
                    rows={5}
                    value={message}
                  />
                  <button
                    className="outline full"
                    onClick={() =>
                      run(async () => {
                        await navigator.clipboard.writeText(message);
                        notify("已复制发货文案");
                      })
                    }
                  >
                    <Copy size={16} />
                    复制发货文案
                  </button>
                </>
              ))}
          </>
        )}
      </fieldset>
      <div role="status">{busy ? "正在处理，请稍候…" : msg}</div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </section>
  );
}
