import { useEffect, useRef, useState } from "react";
import { Plus, Download, Trash2 } from "lucide-react";
import { api } from "./data";
import { paintSeries, series } from "./posterSeries";
import { coverDefaults, drawCover } from "./cover";
import type { Product } from "./Products";
import { available, download, type Space, type Poster } from "./Workshop";

const palettes = {
  blue: ["#e1eeff", "#13366b", "#306ce6", "#ffbc57"],
  peach: ["#fff0dd", "#632f24", "#c95832", "#f4a946"],
  green: ["#e2f4e9", "#153834", "#29776c", "#ebb754"],
};

async function draw(
  canvas: HTMLCanvasElement,
  item: Product,
  p: Poster,
  showLogo: boolean,
  main: boolean,
  files: Space["files"],
) {
  const names = files.map(f => f.name);
  const c = canvas.getContext("2d")!;
  c.resetTransform();
  c.textAlign = "left";
  const custom = p.style && p.style !== "classic";
  if (p.catalog || (custom && main)) {
    paintSeries(c, { ...p, badge: p.badge ?? coverDefaults(item.title).badge }, showLogo, names, main);
    return;
  }
  if (main) {
    const defaults = coverDefaults(item.title);
    drawCover(
      c,
      { ...p, art: p.art ?? defaults.art, badge: p.badge ?? defaults.badge },
      showLogo,
    );
    return;
  }
  const [bg, ink, accent, sun] = palettes[p.theme];
  let y: number;
  if (custom) {
    y = paintSeries(c, p, showLogo, names, false);
    c.textAlign = "center";
  } else {
    c.fillStyle = bg;
    c.fillRect(0, 0, 1080, 1440);
    function dot(x: number, y: number, r: number, color: string) {
      c.beginPath();
      c.arc(x, y, r, 0, 2 * Math.PI);
      c.fillStyle = color;
      c.fill();
    }
    dot(1030, 42, 204, sun);
    dot(1040, 44, 151, bg);
    dot(0, 1420, 185, accent);
    c.fillStyle = ink;
    c.font = "bold 34px Microsoft YaHei";
    if (showLogo) c.fillText("拾 光 教 研", 70, 95);
    c.textAlign = "center";
    function lines(
      text: string,
      top: number,
      max: number,
      sz: number,
      bold: boolean,
    ) {
      let rows: string[] = [];
      do {
        c.font = (bold ? "bold " : "") + sz + "px Microsoft YaHei";
        rows = [""];
        for (const char of text) {
          if (
            char === "\n" ||
            c.measureText(rows[rows.length - 1] + char).width > 945
          )
            rows.push("");
          if (char !== "\n") rows[rows.length - 1] += char;
        }
        if (rows.length <= max) break;
        sz -= 2;
      } while (sz >= 22);
      if (rows.length > max) throw Error("标题或副标题太长，请缩短后再生成。");
      rows.forEach((v, i) => c.fillText(v, 540, top + sz * (i + 1) * 1.16));
      return top + sz * rows.length * 1.16;
    }
    c.fillStyle = ink;
    const bottom = lines(
      p.title,
      p.takes.length ? (showLogo ? 140 : 84) : 395,
      3,
      83,
      true,
    );
    c.fillStyle = accent;
    y = lines(p.subtitle, bottom + 20, 3, 40, false) + 65;
  }
  const n = p.takes.length;
  for (const [i, t] of p.takes.entries()) {
    const blob = await (
      await api("workshop/" + item.id + "/page/" + t.file + "/" + t.page)
    ).blob();
    const image = await createImageBitmap(blob);
    const cols = n === 1 ? 1 : 2,
      rows = Math.ceil(n / cols),
      w = 972 / cols,
      h = (1340 - y) / rows;
    const scale = Math.min((w - 34) / image.width, (h - (custom ? 80 : 40)) / image.height);
    const dw = image.width * scale,
      dh = image.height * scale;
    c.save();
    c.translate(
      n === 3 && i === 2 ? 540 : 54 + ((i % cols) + 0.5) * w,
      y + (Math.floor(i / cols) + 0.5) * h,
    );
    if (custom) {
      const file = files.find(f => f.id === t.file);
      c.fillStyle = ink;
      c.font = `bold ${n === 1 ? 31 : 24}px "PingFang SC", "Microsoft YaHei", sans-serif`;
      c.fillText(`${file?.name ?? "资料"} · 第${t.page}页`, 0, dh/2 + 18, w-32);
      c.translate(0,-21);
    } else if (n === 2) c.rotate(i ? 0.044 : -0.044);
    c.shadowColor = "#20385f35";
    c.shadowBlur = 28;
    c.shadowOffsetY = 15;
    c.drawImage(image, -dw / 2, -dh / 2, dw, dh);
    image.close();
    c.shadowColor = "transparent";
    if (p.style === "journal") {
      c.fillStyle = "#ffda4599";
      c.fillRect(-dw*.16, -dh/2-9, dw*.32, 18);
    }
    if (p.watermark) {
      c.rotate(-0.38);
      c.fillStyle = "#27406635";
      c.font = "bold " + Math.floor(dw / 11) + "px Microsoft YaHei";
      c.fillText(showLogo ? "拾光教研 · 预览" : "资料预览", 0, 0);
    }
    c.restore();
  }
  if (custom) return;
  c.fillStyle = ink;
  c.font = "bold 28px Microsoft YaHei";
  c.fillText(
    showLogo ? "电 子 资 料    /    拾 光 教 研" : "电 子 资 料",
    540,
    1381,
  );
}
export function Promotion({
  space,
  set,
  item,
  busy,
  save,
}: {
  space: Space;
  set: (v: Space) => void;
  item: Product;
  busy: boolean;
  save: () => void;
}) {
  const files = space.files.filter(
    (f) => available(space, f) && f.imported !== "docx",
  );
  const listed = space.files.filter(f => available(space, f));
  const [preferred, prefer] = useState("");
  const [at, index] = useState(0),
    [error, fail] = useState(""),
    [ready, loaded] = useState(false);
  const [generating, wait] = useState(false);
  async function produce(pack: boolean) {
    wait(true);
    fail("");
    try {
      if (!pack) {
        if (
          posters.length &&
          !confirm("用新方案替换当前宣传图？保存设计后生效。")
        )
          return;
        const result = await (
          await api("workshop/task", {
            action: "images",
            posterStyle: preferred || null,
            key: item.id,
            version: space.version,
          })
        ).json();
        replace(result.posters);
        index(0);
        return;
      }
      const images: string[] = [];
      const temp = document.createElement("canvas");
      temp.width = 1080;
      temp.height = 1440;
      for (const [i, poster] of posters.entries()) {
        await draw(temp, item, poster, space.showLogo, i === 0, listed);
        images.push(temp.toDataURL().split(",")[1]);
      }
      download(
        await (
          await api("workshop/assets", { images, marketing: space.marketing })
        ).blob(),
        item.title + "-推广素材.zip",
      );
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const canvas = useRef<HTMLCanvasElement>(null);
  const posters = space.posters,
    p = posters[at];
  const defaults = coverDefaults(item.title);
  const hasCatalog = posters.some(x => x.catalog);
  const label = (i: number) => i === 0 ? "主图" : posters[i].catalog ? "目录图" :
    `附图 ${i} · ${["文字", "精读", "对照", "多页", "多页"][posters[i].takes.length]}`;
  function catalog(base: Poster): Poster {
    return { title: "资料目录", subtitle: "", theme: base.theme, style: base.style,
      takes: [], watermark: false, catalog: true };
  }
  function insertCatalog() {
    replace([posters[0], catalog(posters[0]), ...posters.slice(1)]);
    index(1);
  }
  function move(to: number) {
    const next = posters.slice();
    if (to === 0 && hasCatalog) [next[0], next[at]] = [p, next[0]];
    else {
      next.splice(at, 1);
      next.splice(to, 0, p);
    }
    loaded(false);
    replace(next);
    index(to);
  }
  function replace(next: Poster[]) {
    set({ ...space, posters: next });
  }
  function update(patch: Partial<Poster>) {
    replace(posters.map((x, i) => (i === at ? { ...x, ...patch } : x)));
  }
  function add() {
    const next: Poster = {
      title: item.title, subtitle: space.brief.audience, theme: posters[0]?.theme ?? "blue",
      style: posters[0]?.style ?? (preferred as Poster["style"] || "journal"),
      watermark: true, takes: posters.length ? files.slice(0, 2).map(f => ({ file: f.id, page: 1 })) : [],
    };
    replace(posters.length ? [...posters, next] : [next, catalog(next)]);
    index(posters.length);
  }
  useEffect(() => {
    if (!p) return;
    let live = true;
    loaded(false);
    fail("");
    const timer = setTimeout(async () => {
      try {
        const temp = document.createElement("canvas");
        temp.width = 1080;
        temp.height = 1440;
        await draw(temp, item, p, space.showLogo, at === 0, listed);
        if (live) {
          canvas.current!.getContext("2d")!.drawImage(temp, 0, 0);
          loaded(true);
        }
      } catch (e) {
        if (live) fail((e as Error).message);
      }
    }, 350);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [p, item.id, item.title, space.showLogo, at, space.files]);
  return (
    <section className="panel">
      <fieldset disabled={busy || generating}>
        <div className="between">
          <strong>商品宣传图 · {posters.length}/9</strong>
          <button
            className="outline"
            disabled={posters.length >= 9}
            onClick={add}
          >
            <Plus size={15} />
            {posters.length ? "添加附图" : "创建主图"}
          </button>
        </div>
        <p>主图展示主题，第一张附图为资料目录。后续附图可选单页精读、双页对照或多页展示。</p>
        <label>AI 规划风格
          <select value={preferred} onChange={e => prefer(e.target.value)}>
            <option value="">根据资料自动搭配</option>
            {Object.entries(series).map(([v,name]) => <option value={v} key={v}>{name}</option>)}
          </select>
        </label>
        {!!posters.length && !hasCatalog && <button className="outline" disabled={posters.length>=9}
          onClick={insertCatalog}>插入目录图{posters.length>=9 && "（请先腾出一个位置）"}</button>}
        <label className="logoSetting">
          <input
            type="checkbox"
            checked={space.showLogo}
            onChange={(e) => {
              loaded(false);
              set({ ...space, showLogo: e.target.checked });
            }}
          />
          显示拾光教研 Logo
          <small>应用于本商品全部宣传图</small>
        </label>
        <div className="fileRow">
          <button
            className="outline"
            disabled={
              !space.files.length ||
              !space.files.every((f) => available(space, f))
            }
            onClick={() => produce(false)}
          >
            AI 规划宣传图
          </button>
          <button
            className="outline"
            disabled={
              !posters.length &&
              !space.marketing.notes.length &&
              !space.marketing.description
            }
            onClick={() => produce(true)}
          >
            下载宣传图与文案 ZIP
          </button>
        </div>
        {generating && <p>正在制作…</p>}
        {error && <p className="error">{error}</p>}
        {p && (
          <>
            <div className="fileRow">
              {posters.map((x, i) => (
                <button
                  key={i}
                  className={i === at ? "primary" : "outline"}
                  onClick={() => {
                    if (i !== at) {
                      loaded(false);
                      index(i);
                    }
                  }}
                >
                  {label(i)}
                </button>
              ))}
            </div>
            <div className="posterGrid">
              <div>
                {!ready && !error && <p>正在排版…</p>}
                <canvas
                  width="1080"
                  height="1440"
                  ref={canvas}
                  hidden={!ready}
                />
                <button
                  className="full outline"
                  disabled={!ready}
                  onClick={() =>
                    canvas.current?.toBlob((blob) => {
                      if (blob)
                        download(blob, label(at) + "-" + p.title + ".png");
                    })
                  }
                >
                  <Download size={16} />
                  下载 PNG
                </button>
              </div>
              <div>
                <label>
                  {at === 0 ? "封面书名" : "标题"}
                  <input
                    value={p.title}
                    onChange={(e) => update({ title: e.target.value })}
                  />
                </label>
                <label>
                  副标题
                  <textarea
                    value={p.subtitle}
                    onChange={(e) => update({ subtitle: e.target.value })}
                  />
                </label>
                <label>
                  设计风格
                  <select value={p.style ?? "classic"} onChange={e => update({ style: e.target.value as Poster["style"] })}>
                    {Object.entries(series).map(([v,name]) => <option value={v} key={v}>{name}</option>)}
                  </select>
                </label>
                <button className="outline" onClick={() => replace(posters.map(x => ({...x, style:p.style, theme:p.theme})))}>全套使用此风格与配色</button>
                <label>
                  配色
                  <select
                    value={p.theme}
                    onChange={(e) =>
                      update({ theme: e.target.value as Poster["theme"] })
                    }
                  >
                    <option value="blue">晴空蓝</option>
                    <option value="peach">杏仁橙</option>
                    <option value="green">薄荷绿</option>
                  </select>
                </label>
                {at === 0 ? (
                  <>
                    {(!p.style || p.style === "classic") && <label>
                      封面插画
                      <select
                        value={p.art ?? defaults.art}
                        onChange={(e) =>
                          update({ art: e.target.value as Poster["art"] })
                        }
                      >
                        <option value="fox">小狐狸读书</option>
                        <option value="sunrise">书页山川</option>
                      </select>
                    </label>}
                    <label>
                      年龄或年级标识
                      <input
                        maxLength={12}
                        placeholder="留空则隐藏"
                        value={p.badge ?? defaults.badge}
                        onChange={(e) => update({ badge: e.target.value })}
                      />
                    </label>
                    <p>
                      主图只展示封面。切换为附图后，可继续编辑之前选取的内页。
                    </p>
                  </>
                ) : p.catalog ? (
                  <p>按资料制作中的顺序自动列出 {listed.length} 份可用文件，包含参考答案。目录固定在主图之后，长文件名会缩略，最多展示 40 份。</p>
                ) : (
                  <>
                    <div className="fileRow">
                      <button className="outline" onClick={() => move(0)}>
                        设为主图
                      </button>
                      {at > (hasCatalog ? 2 : 1) && (
                        <button onClick={() => move(at - 1)}>前移</button>
                      )}
                      {at < posters.length - 1 && (
                        <button onClick={() => move(at + 1)}>后移</button>
                      )}
                    </div>
                    <label>文件与页码</label>
                    {p.takes.map((t, i) => (
                      <div className="take" key={i}>
                        <select
                          aria-label="来源文件"
                          value={t.file}
                          onChange={(e) =>
                            update({
                              takes: p.takes.map((x, j) =>
                                i === j ? { file: e.target.value, page: 1 } : x,
                              ),
                            })
                          }
                        >
                          {files.map((f) => (
                            <option key={f.id} value={f.id}>
                              {f.name}
                            </option>
                          ))}
                        </select>
                        <input
                          aria-label="页码"
                          type="number"
                          min="1"
                          value={t.page}
                          onChange={(e) =>
                            update({
                              takes: p.takes.map((x, j) =>
                                i === j
                                  ? {
                                      ...x,
                                      page: Math.max(1, Number(e.target.value)),
                                    }
                                  : x,
                              ),
                            })
                          }
                        />
                        <button
                          title="移除此页"
                          onClick={() =>
                            update({ takes: p.takes.filter((_, j) => j !== i) })
                          }
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    ))}
                    <button
                      className="full outline"
                      disabled={!files.length || p.takes.length >= 4}
                      onClick={() =>
                        update({
                          takes: [...p.takes, { file: files[0].id, page: 1 }],
                        })
                      }
                    >
                      添加内页
                    </button>
                    <label>
                      <input
                        type="checkbox"
                        checked={p.watermark}
                        onChange={(e) =>
                          update({ watermark: e.target.checked })
                        }
                      />{" "}
                      显示内页水印
                    </label>
                  </>
                )}
                {!p.catalog && <button
                  className="full"
                  onClick={() => {
                    if (at === 0 && hasCatalog) {
                      if (posters.length === 2) {
                        if (confirm("同时移除主图和目录图？")) replace([]);
                      } else if (confirm("删除主图并将第一张内页图设为主图？")) {
                        replace([posters[2], posters[1], ...posters.slice(3)]);
                      }
                      return;
                    }
                    if (
                      at === 0 &&
                      posters.length > 1 &&
                      !confirm("删除主图后，第一张附图将改为课本封面。继续吗？")
                    )
                      return;
                    replace(posters.filter((_, i) => i !== at));
                    index(0);
                  }}
                >
                  删除当前图
                </button>}
              </div>
            </div>
          </>
        )}
        <button className="primary full" onClick={save}>
          保存宣传图设计
        </button>
      </fieldset>
    </section>
  );
}
