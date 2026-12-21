import { useEffect, useRef, useState } from "react";
import { CalendarDays, ChevronLeft, ChevronRight, Copy, Download, LoaderCircle, Save, SlidersHorizontal, Sparkles } from "lucide-react";
import { api } from "./data";
import { download } from "./Workshop";
import { paint, sample, coverStyles, type CoverStyle, type Draft } from "./dailyCards";
import "./daily.css";

type Prefs = { audience: string; topic: string; tone: string; extra: string; coverStyle: CoverStyle | "rotate" };
type Note = { day: string; id: number; version: number; draft: Draft };
type Week = { angles: string[]; defaults: Prefs; settings: Prefs; notes: Note[]; rotation: CoverStyle[] };
const blank: Prefs = { audience: "", topic: "", tone: "", extra: "", coverStyle: "classic" };
const styles = Object.keys(coverStyles) as CoverStyle[];
const labels = { audience: "目标读者", topic: "长期主题", tone: "写作语气", extra: "补充要求" };
const metrics = { views: "阅读", saves: "收藏", follows: "新增关注" };
const pages = ["封面", "图 2", "图 3", "图 4"];

function iso(d: Date) {
  return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"), String(d.getDate()).padStart(2, "0")].join("-");
}
function shift(day: string, delta: number) {
  const d = new Date(day + "T12:00:00");
  d.setDate(d.getDate() + delta);
  return iso(d);
}
function weekday(day: string) {
  return (new Date(day + "T12:00:00").getDay() + 6) % 7;
}
function requireComplete(d: Draft) {
  if ([...d.titles, d.body, ...d.cards.flatMap(c => [c.heading, c.text])].some(s => !s.trim()))
    throw Error("请补全标题、正文和三张内容图的文字。");
}
async function pack(day: string, d: Draft) {
  requireComplete(d);
  const canvas = document.createElement("canvas");
  const images = pages.map((_, i) => {
    paint(canvas, d, i);
    return canvas.toDataURL().split(",")[1];
  });
  const title = d.titles[d.selected];
  const notes = [{ title, angle: "小红书日更", body: d.body, tags: d.tags }];
  const response = await api("workshop/assets", { images, marketing: { notes } });
  download(await response.blob(), day + "-" + title + ".zip");
}

function Preview({ draft, page, thumbnail }: { draft: Draft; page: number; thumbnail?: CoverStyle }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [error, fail] = useState("");
  useEffect(() => {
    try {
      if (thumbnail) paint(canvas.current!, { ...draft, coverStyle: thumbnail }, 0, 0.25);
      else paint(canvas.current!, draft, page);
      fail("");
    } catch (e) { fail((e as Error).message); }
  }, [draft, page, thumbnail]);
  return <>
    <canvas aria-hidden={!!thumbnail} aria-label={thumbnail ? undefined : pages[page] + "预览"} ref={canvas}/>
    {!thumbnail && error && <p role="alert">{error}</p>}
  </>;
}

export default function Daily() {
  const today = iso(new Date());
  const [start, setStart] = useState(today);
  const [day, setDay] = useState(today);
  const [week, setWeek] = useState<Week>();
  const [config, setConfig] = useState<Prefs>();
  const [focus, setFocus] = useState("");
  const [chosen, choose] = useState(0);
  const [edited, edit] = useState<Draft>();
  const [sampleStyle, setSampleStyle] = useState<CoverStyle>();
  const [page, setPage] = useState(0);
  const [busy, wait] = useState("");
  const [message, say] = useState("");
  const [error, fail] = useState("");
  const [batch, batching] = useState(false);
  const stop = useRef(false);
  const topicInput = useRef<HTMLInputElement>(null);
  const editor = useRef<HTMLElement>(null);
  useEffect(() => {
    const controller = new AbortController();
    api("daily?start=" + start, undefined, controller.signal).then(r => r.json()).then(data => {
      if (!controller.signal.aborted) setWeek(data);
    }).catch(e => {
      if (!controller.signal.aborted) fail(e.message === "Not Found" ? "当前拾光服务尚未加载日更模块，请重启拾光再刷新。" : e.message);
    });
    return () => { controller.abort(); stop.current = true; };
  }, [start]);

  useEffect(() => {
    if (!edited) return;
    function warn(e: BeforeUnloadEvent) { e.preventDefault(); e.returnValue = true; }
    function leave(e: MouseEvent) {
      if ((e.target as Element).closest("a[href]") && !confirm("有尚未保存的修改，离开会丢失修改。继续离开？")) {
        e.preventDefault(); e.stopPropagation();
      }
    }
    window.addEventListener("beforeunload", warn);
    document.addEventListener("click", leave, true);
    return () => {
      window.removeEventListener("beforeunload", warn);
      document.removeEventListener("click", leave, true);
    };
  }, [!!edited]);

  const days = Array.from({ length: 7 }, (_, i) => shift(start, i));
  const notes = week?.notes ?? [];
  const missing = days.filter(s => !notes.some(n => n.day === s));
  const entries = notes.filter(n => n.day === day);
  const current = entries.find(n => n.id === chosen) ?? entries[0];
  const preferred = week?.settings.coverStyle;
  const defaultStyle = preferred === "rotate" ? week?.rotation[days.indexOf(day)] : preferred;
  const draft = edited ?? current?.draft ?? sample(weekday(day), sampleStyle ?? defaultStyle);
  const title = draft.titles[draft.selected];
  const card = draft.cards[page - 1];
  const published = notes.filter(n => n.draft.published);
  const prefsChanged = config && JSON.stringify(config) !== JSON.stringify(week?.settings);
  function change(patch: Partial<Draft>) {
    edit({ ...draft, ...patch });
    say(""); fail("");
  }
  function pickStyle(coverStyle: CoverStyle) {
    setPage(0);
    if (draft.coverStyle === coverStyle) return;
    if (current || edited) change({coverStyle});
    else setSampleStyle(coverStyle);
  }
  function select(next: string, id = 0, move = false) {
    if (edited && !confirm("有尚未保存的修改，确定放弃这些修改？")) return false;
    if (move && next !== start) { setWeek(undefined); setStart(next); }
    setDay(next); choose(id); edit(undefined); setSampleStyle(undefined); setPage(0); say(""); fail("");
    return true;
  }
  function continueTopic(note: Note) {
    const source = note.draft.titles[note.draft.selected];
    setFocus("延伸《" + source + "》的主题，换一个具体问题和新例子，写一篇可独立阅读的后续。");
    topicInput.current?.focus();
    topicInput.current?.scrollIntoView({ block: "center" });
  }
  function store(note: Note) {
    setWeek(w => w && { ...w, notes: [note, ...w.notes.filter(n => n.id !== note.id)].sort((a,b) => b.id - a.id) });
    setDay(note.day); choose(note.id); edit(undefined); setSampleStyle(undefined);
  }
  async function run(label: string, action: () => Promise<void>) {
    wait(label); say(""); fail("");
    try { await action(); } catch (e) { fail((e as Error).message); }
    finally { wait(""); batching(false); }
  }
  function generate(many: boolean) {
    const dates = many ? missing : [day];
    if (many && !confirm("将依次请求 AI 生成 " + dates.length + " 篇笔记，可能消耗额度。跳过已有内容的日期，不采用单篇选题。请保持页面打开，继续吗？")) return;
    stop.current = false;
    batching(many);
    run("正在生成…", async () => {
      let total = 0;
      for (const date of dates) {
        if (stop.current) break;
        wait("生成中 " + (total + 1) + " / " + dates.length + " · " + date);
        const result = await api("daily/generate", { day: date, onlyEmpty: many, focus: many ? "" : focus,
          coverStyle: many ? undefined : sampleStyle });
        store(await result.json());
        setPage(0); setFocus(""); total++;
      }
      say("已保存 " + total + " 篇草稿，请核对内容后手动发布。");
    });
  }
  function save() {
    run("保存中…", async () => {
      requireComplete(draft);
      const result = await api("daily/save", { day, id: current?.id ?? 0, version: current?.version ?? 0, draft });
      store(await result.json());
      say("已保存到本机。");
    });
  }
  const locked = !!busy;
  if (!week) return <div className="daily">{error ? <p role="alert">{error}</p> : "正在读取日历…"}</div>;
  const prefs = week.settings;
  return <div className="daily">
    <div className="dyRow">
      <div><h1>小红书日更</h1><p>{prefs.audience || week.defaults.audience} · {prefs.topic || week.defaults.topic}</p></div>
      <button className="outline" disabled={locked} onClick={() => setConfig(config ? undefined : prefs)}>
        <SlidersHorizontal size={16}/>{config ? "收起设置" : "内容偏好"}
      </button>
    </div>
    {config && <section className="dyBox">
      <div className="dyRow"><h3>内容偏好</h3><small>全部选填，留空使用默认值。已保存的笔记会保留原有风格。</small></div>
      <fieldset disabled={locked} className="dyPrefs">
        {(Object.keys(labels) as (keyof typeof labels)[]).map((k, i) => <label key={k}>{labels[k]}
          <input value={config[k]} maxLength={[80,120,60,300][i]} placeholder={week.defaults[k] || "例如 多给亲子对话，不用表情符号"}
            onChange={e => setConfig({ ...config, [k]: e.target.value })}/>
        </label>)}
        <label>默认封面风格
          <select value={config.coverStyle} onChange={e => setConfig({...config, coverStyle:e.target.value as Prefs["coverStyle"]})}>
            {styles.map(style => <option key={style} value={style}>{coverStyles[style]}</option>)}
            <option value="rotate">按日轮换 · 六种风格</option>
          </select>
        </label>
      </fieldset>
      <div className="dyRow"><small>AI 会收到偏好、选题和最近 20 篇标题，请勿填写学生隐私。</small>
        <div className="dyButtons">
          <button disabled={locked} onClick={() => setConfig(blank)}>恢复默认</button>
          <button className="primary" disabled={locked} onClick={() => run("保存中…", async () => {
            const settings = await (await api("daily/settings", config)).json();
            setWeek({ ...week, settings }); setConfig(undefined); setSampleStyle(undefined); say("内容偏好已保存。");
          })}>保存偏好</button>
        </div>
      </div>
    </section>}
    <section className="dyBox dyPlan">
      <div className="dyRow">
        <div className="dyButtons">
          <button aria-label="前七天" disabled={locked} onClick={() => select(shift(start,-7),0,true)}><ChevronLeft size={19}/></button>
          <strong>{start.replaceAll("-", ".")} — {days[6].slice(5).replace("-", ".")}</strong>
          <button aria-label="后七天" disabled={locked} onClick={() => select(shift(start,7),0,true)}><ChevronRight size={19}/></button>
          <button disabled={locked} onClick={() => select(today,0,true)}>今天</button>
        </div>
        <button className="dyLink" disabled={locked || !missing.length || !!edited || prefsChanged} onClick={() => generate(true)}>
          <CalendarDays size={16}/>{missing.length ? "补齐 7 天 · 还差 " + missing.length + " 篇" : "7 天已备齐"}
        </button>
      </div>
      <div className="dyDays">{days.map(date => {
        const list = notes.filter(n => n.day === date);
        const done = list.some(n => n.draft.published);
        const idx = weekday(date);
        return <button key={date} disabled={locked} aria-pressed={date === day} onClick={() => date !== day && select(date)}>
          <span>{date === today ? "今天" : "周" + "一二三四五六日"[idx]} {date.slice(-2)}</span>
          <b>{week.angles[idx]}</b>
          <small className={done ? "dyDone" : ""}>{done ? "已发布" : list.length ? list.length + " 篇草稿" : "待生成"}</small>
        </button>;
      })}</div>
      <div className="dyGenerate">
        <input ref={topicInput} aria-label="本篇选题" placeholder="本篇选题（可选） · 留空按当天栏目自动选题" maxLength={180} disabled={locked} value={focus} onChange={e => setFocus(e.target.value)}/>
        <button className="primary" disabled={locked || !!edited || prefsChanged} onClick={() => generate(false)}><Sparkles size={17}/>
          {current ? "再生成一篇" : day === today ? "生成今日笔记" : "生成当天笔记"}</button>
      </div>
      <small>{edited ? "有未保存的修改，请先保存或撤销再生成。" : prefsChanged ? "请先保存偏好或收起设置。" : "生成会调用当前 AI，自动另存草稿。可直接使用下方本地示例，示例与导出不消耗 AI 额度。"}</small>
      {busy && <div className="dyButtons" role="status"><LoaderCircle className="dySpin" size={17}/>{busy}
        {batch && <button onClick={() => { stop.current = true; wait("当前篇保存后停止…"); }}>停止后续生成</button>}</div>}
      {error && <p role="alert">{error}</p>}{message && <p role="status">{message}</p>}
    </section>
    <section className="dyBox" ref={editor}>
      <div className="dyRow">
        <div className="dyButtons">
          <h3>{day.slice(5).replace("-", "/")} · {current ? current.draft.published ? "已发布" : "草稿" : "本地示例"}</h3>
          {entries.length > 1 && <select aria-label="切换同日笔记" value={current.id} disabled={locked} onChange={e => select(day,Number(e.target.value))}>
            {entries.map(n => <option key={n.id} value={n.id}>{n.draft.published ? "已发布 · " : ""}{n.draft.titles[n.draft.selected]}</option>)}
          </select>}
        </div>
        <div className="dyButtons">
          {edited && <button disabled={locked} onClick={() => { edit(undefined); fail(""); }}>撤销修改</button>}
          <button className="outline" disabled={locked} onClick={() => run("复制中…", async () => {
            await navigator.clipboard.writeText([title, draft.body, draft.tags].join("\n\n")); say("已复制标题、正文和话题。");
          })}><Copy size={15}/>复制文案</button>
          <button className="outline" disabled={locked} onClick={() => run("打包中…", async () => { await pack(day, draft); say("已导出 4 张图片和文案。"); })}>
            <Download size={16}/>下载图文 ZIP</button>
          <button className="primary" disabled={locked || (!!current && !edited)} onClick={save}><Save size={15}/>{current ? "保存修改" : "保存为草稿"}</button>
        </div>
      </div>
      <fieldset className="dyStylePicker" disabled={locked} aria-label="选择封面风格">
        <div className="dyRow">
          <strong>封面风格</strong>
          <small>内页同步配色 · 当前默认{preferred === "rotate" ? "按日轮换" : coverStyles[preferred ?? "classic"]}，可在内容偏好中修改</small>
        </div>
        <div className="dyStyles">
          {styles.map(style => <button key={style} aria-pressed={draft.coverStyle === style} onClick={() => pickStyle(style)}>
            <Preview draft={draft} page={0} thumbnail={style}/>
            <span>{coverStyles[style]}</span>
          </button>)}
        </div>
      </fieldset>
      <fieldset className="dyEditor" disabled={locked}>
        <div>
          <div className="dyRow"><strong>备选标题</strong><small>选中后同步到封面</small></div>
          {draft.titles.map((value, i) => <div className="dyTitle" key={i}>
            <input type="radio" aria-label={"使用标题 " + (i+1)} name="dailyTitle" checked={draft.selected === i} onChange={() => change({selected:i})}/>
            <input aria-label={"标题 " + (i+1)} maxLength={32} value={value} onChange={e => change({titles:draft.titles.map((s,j) => j === i ? e.target.value : s)})}/>
          </div>)}
          <label>笔记正文<textarea value={draft.body} maxLength={1600} rows={10} onChange={e => change({body:e.target.value})}/></label>
          <label>话题<input maxLength={180} value={draft.tags} onChange={e => change({tags:e.target.value})}/></label>
        </div>
        <div className="dyArt">
          <div className="dyTabs">{pages.map((s,i) => <button key={s} aria-pressed={i===page} onClick={() => setPage(i)}>{s}</button>)}</div>
          <Preview draft={draft} page={page}/>
          {card ? <>
            <label>图上标题<input maxLength={20} value={card.heading} onChange={e => change({cards:draft.cards.map(c => c === card ? {...c, heading:e.target.value} : c)})}/></label>
            <label>图上正文<textarea rows={4} maxLength={110} value={card.text} onChange={e => change({cards:draft.cards.map(c => c === card ? {...c, text:e.target.value} : c)})}/></label>
          </> : <small>1080 × 1440 px · 切换到图 2–4 可分别修改图中文字</small>}
        </div>
      </fieldset>
      {current && <fieldset className="dyRecord" disabled={locked}>
        <label><input type="checkbox" checked={draft.published} onChange={e => change({published:e.target.checked})}/>我已手动发布</label>
        {(Object.keys(metrics) as (keyof typeof metrics)[]).map(key => <label key={key}>{metrics[key]}
          <input type="number" min={0} max={999999999} value={draft[key] ?? ""} placeholder="未记录" disabled={!draft.published}
            onChange={e => change({[key]: e.target.value === "" ? null : Math.min(999999999, Math.max(0, Math.floor(Number(e.target.value))))})}/>
        </label>)}
        <button className="outline" disabled={!edited} onClick={save}>保存记录</button>
      </fieldset>}
    </section>
    {published.length > 0 && <section className="dyBox">
      <div className="dyRow"><h3>7 天复盘</h3><small>按手动填写的新增关注排序，未记录的显示为 —</small></div>
      {published.sort((a,b) => (b.draft.follows ?? -1) - (a.draft.follows ?? -1)).map(n =>
        <div className="dySummary" key={n.id}>
          <button disabled={locked} onClick={() => {
            if (select(n.day,n.id)) editor.current?.scrollIntoView({block:"start"});
          }}><strong>{n.day.slice(5)} · {n.draft.titles[n.draft.selected]}</strong></button>
          <span>阅读 {n.draft.views ?? "—"}　收藏 {n.draft.saves ?? "—"}　新增关注 {n.draft.follows ?? "—"}</span>
          <button className="dyLink" disabled={locked || !!edited} onClick={() => continueTopic(n)}>延伸选题</button>
        </div>)}
    </section>}
  </div>;
}
