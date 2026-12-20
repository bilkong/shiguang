import { EarlyFields, earlyInitial, formats } from "./Early";
import { ExamPlan, recommended, planError, type Part } from "./ExamPlan";
import { createRoot } from "react-dom/client";
import { useState, useRef, useEffect, useLayoutEffect, lazy, Suspense } from "react";
import {
  BrowserRouter,
  Link,
  NavLink,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Settings2,
  Globe2,
  Sparkles,
  Eye,
  FileText,
  Lightbulb,
  SunMedium,
  Check,
} from "lucide-react";
import { Landscape, Stationery } from "./Art";
import {
  api,
  descriptions,
  grades,
  initial,
  kinds,
  modes,
  samples,
  chineseReview,
  subjects,
  type Result,
} from "./data";
import { custom, editions, recommendation, shenzhen } from "./editions";
import { AIProfileSwitch, Settings } from "./Settings";
import { JobProvider, TaskNav, TaskCenter } from "./Tasks";
import { Products } from "./Products";
import { Progress, generateStream, type Step } from "./Progress";
import { pages, readRoute } from "./routes";
import { ReviewLayout, type Layout } from "./ReviewLayout";
import type { Conversation } from "./RevisionChat";
import "./style.css";
const Preview = lazy(() => import("./Preview"));
function Select({
  label,
  value,
  options,
  update,
}: {
  label: string;
  value: string;
  options: string[];
  update: (v: string) => void;
}) {
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => update(e.target.value)}>
        {options.map((o) => (
          <option key={o}>{o}</option>
        ))}
      </select>
    </label>
  );
}
function PageContent({ children }: { children: React.ReactNode }) {
  const { pathname } = useLocation();
  const mainRef = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    mainRef.current?.scrollTo(0, 0);
  }, [pathname]);
  return (
    <main ref={mainRef}>
      <div className="page-content">{children}</div>
    </main>
  );
}
function App() {
  const location = useLocation();
  const navigate = useNavigate();
  const route = readRoute(location.pathname);
  const conversations = useRef(new Map<string, Conversation>());
  const id = route?.id ?? -1;
  const previews = useRef(
    new Map<string, { id: number; result: Result; kind: string }>(),
  );
  const cached = route?.preview ? previews.current.get(route.preview) : undefined;
  const [reviewLayout, setReviewLayout] = useState<Layout>("smart");
  const chineseSample = id === 2 && route?.preview === "chinese";
  const demo = route?.preview === "sample" || chineseSample;
  const result = demo
    ? chineseSample ? chineseReview : samples[id]
    : cached?.id === id
      ? cached.result
      : undefined;
  const settings = new URLSearchParams(location.search).get("settings");
  const [form, set] = useState(initial),
    [selectedKind, choose] = useState("");
  const kind = kinds[id]?.includes(selectedKind)
    ? selectedKind
    : kinds[id]?.[0] || "";
  const [busy, loading] = useState(false), [error, fail] = useState("");
  const [early, setEarly] = useState(earlyInitial);
  const preschool = id === 3;
  const active = preschool ? early : form;
  function updateShared(p: Partial<Pick<typeof early, "extra" | "online">>) {
    if (preschool) setEarly({ ...early, ...p });
    else change(p);
  }
  const [step, setStep] = useState<Step>({ stage: "prepare" });
  const request = useRef<AbortController | null>(null);
  const started = useRef(0);
  const progress = busy ? (
    <Progress
      id={id}
      online={active.online}
      started={started.current}
      step={step}
      cancel={() => request.current?.abort()}
      summary={
        preschool
          ? `${early.age} · ${early.area} · ${kind}`
          : `${form.grade}${form.subject} · ${kind}`
      }
    />
  ) : null;
  const [manual, setManual] = useState<Part[] | null>(null);
  useEffect(() => {
    choose("");
    setManual(null);
  }, [id]);
  useEffect(() => {
    request.current?.abort();
    fail("");
  }, [location.pathname]);
  useEffect(() => {
    document.title = location.pathname === "/tasks" ? "任务中心 · 拾光教研" : location.pathname === "/products" ? "商品工坊 · 拾光教研" :
      `${route ? (id < 0 ? "工作台" : modes[id]) : "页面不存在"}${route?.preview ? " · 预览" : ""} · 拾光教研`;
  }, [id, location.pathname]);
  function toggleSettings(tab?: "ai" | "search") {
    const query = new URLSearchParams(location.search);
    if (tab) query.set("settings", tab);
    else query.delete("settings");
    navigate(
      { pathname: location.pathname, search: query.toString() },
      { replace: !!settings },
    );
  }
  const plan =
    manual ?? recommended(form.subject, form.grade, kind, form.score);
  const invalidPlan = id === 0 && !!planError(plan, form.score);
  function change(p: Partial<typeof initial>) {
    const next = { ...form, ...p };
    if (next.grade !== form.grade || next.subject !== form.subject)
      setManual(null);
    if (
      next.subject !== form.subject ||
      next.grade !== form.grade ||
      next.region !== form.region
    ) {
      const previous = recommendation(form.grade, form.subject);
      if (
        next.subject !== form.subject ||
        next.region !== form.region ||
        !form.edition ||
        form.edition === previous
      ) {
        next.edition =
          next.region === shenzhen
            ? recommendation(next.grade, next.subject)
            : "";
        next.customEdition = "";
      }
    }
    set(next);
  }
  function open(i: number) {
    if (busy) return;
    navigate(i === -1 ? "/" : pages[i]);
  }
  function preview(data: Result, sample = false) {
    const key = sample ? (data === chineseReview ? "chinese" : "sample") : crypto.randomUUID();
    if (sample) conversations.current.delete(pages[id] + "/preview/" + key);
    if (!sample) previews.current.set(key, { id, result: data, kind });
    navigate(`${pages[id]}/preview/${key}`);
  }
  async function generate() {
    if (invalidPlan || request.current) return;
    const { customEdition, ...fields } = form;
    const edition = (
      form.edition === custom ? customEdition : form.edition
    ).trim();
    if (!active.scope.trim() || (!preschool && !edition)) {
      fail(preschool ? "请填写活动主题" : "请填写教材版本和生成范围");
      return;
    }
    const controller = new AbortController();
    request.current = controller;
    started.current = Date.now();
    setStep({ stage: "prepare" });
    loading(true);
    fail("");
    try {
      const data = await generateStream(
        preschool
          ? { ...early, mode: modes[id], kind }
          : {
              ...fields,
              ...(id === 2 ? { reviewLayout } : {}),
              ...(id === 0
                ? {
                    plan: plan.map((p) => ({
                      ...p,
                      heading: p.heading.trim(),
                    })),
                  }
                : {}),
              edition,
              mode: modes[id],
              kind,
            },
        controller.signal,
        setStep,
      );
      if (controller.signal.aborted) return;
      setStep((prev) => ({ ...prev, stage: "layout" }));
      if (id === 2) data.reviewLayout = reviewLayout;
      try {
        const response = await api("render", {
          material: data.material,
          reviewLayout: data.reviewLayout,
          mode: modes[id],
          color: id !== 0,
          teacher: false,
          paper: id === 0 && kind !== "随堂练习" ? "A3" : "A4",
          output: "pdf",
        });
        data.initialPdf = await response.blob();
      } catch {
        /* Keep generated content available for Word even if PDF rendering fails. */
      }
      if (!controller.signal.aborted) preview(data);
    } catch (e) {
      fail(
        controller.signal.aborted
          ? "已停止生成，设置已保留。"
          : (e as Error).message,
      );
    } finally {
      request.current = null;
      loading(false);
    }
  }
  return (
    <>
      <header>
        <div className="bar">
          <Link
            className="brand"
            to="/"
            onClick={(e) => { if (busy) e.preventDefault(); }}
          >
            <span>
              <SunMedium />
              <BookOpen />
            </span>
            拾光教研
          </Link>
          <nav>
            {["工作台", ...modes].map((s, i) => (
              <NavLink
                to={i === 0 ? "/" : pages[i - 1]}
                end={i === 0}
                aria-disabled={busy}
                key={s}
                className={({ isActive }) => (isActive ? "selected" : "")}
                onClick={(e) => { if (busy) e.preventDefault(); }}
              >
                {s}
              </NavLink>
            ))}
            <NavLink to="/products" aria-disabled={busy} className={({ isActive }) => isActive ? "selected" : ""}
              onClick={e => { if (busy) e.preventDefault(); }}>商品工坊</NavLink>
            <TaskNav busy={busy}/>
          </nav>
          <div className="settings-controls">
            <AIProfileSwitch disabled={busy} open={!!settings} />
            <button className="config" aria-label="系统设置" title="系统设置" onClick={() => toggleSettings("ai")}>
              <Settings2 size={18} />
              <span>系统设置</span>
            </button>
          </div>
        </div>
      </header>
      <PageContent>
        {location.pathname === "/tasks" ? <TaskCenter/> : location.pathname === "/products" ? <Products /> : !route ? (
          <section className="panel">
            <h2>页面不存在</h2>
            <Link to="/">返回工作台</Link>
          </section>
        ) : id === -1 ? (
          <>
            <section className="hero">
              <Landscape />
              <div className="intro">
                <span className="badge">
                  <Sparkles size={15} /> AI 教学助手
                </span>
                <h1>拾光教研</h1>
                <p>让备课更轻松，让教学更高效。</p>
              </div>
            </section>
            <div className="sectionTitle">
              <h2>教学工具</h2>
              <span>选择一项任务，开始创作</span>
            </div>
            <div className="cards">
              {modes.map((mode, i) => (
                <button
                  key={mode}
                  className={"card c" + i}
                  onClick={() => open(i)}
                >
                  <Stationery id={i} />
                  <h2>{mode}</h2>
                  <p>{descriptions[i]}</p>
                  <span>
                    {["开始出卷", "开始备课", "开始复习", "开始启蒙"][i]}{" "}
                    <ArrowRight size={18} />
                  </span>
                </button>
              ))}
            </div>
            <div className="hint">
              <Lightbulb size={18} />
              首次使用请在系统设置中连接 AI
              和搜索服务，也可以进入任一工具查看本地样例。
              <button onClick={() => toggleSettings("ai")}>
                去设置 <ArrowRight size={15} />
              </button>
            </div>
          </>
        ) : result ? (
          <Suspense fallback={<p>正在加载预览…</p>}>
            <Preview
              key={location.pathname}
              conversation={conversations.current.get(location.pathname)}
              remember={(chat) => conversations.current.set(location.pathname, chat)}
              kind={cached?.kind ?? kind}
              id={id}
              result={result}
              defaultLayout={result.reviewLayout ?? reviewLayout}
              demo={demo}
              back={() => open(id)}
            />
          </Suspense>
        ) : route.preview ? (
          <section className="panel">
            <h2>预览内容已失效</h2>
            <p>生成的资料仅在当前网页会话中保留，刷新或关闭网页后请重新生成。</p>
            <Link to={pages[id]}>返回{modes[id]}</Link>
          </section>
        ) : (
          <>
            <button className="back" disabled={busy} onClick={() => open(-1)}>
              <ArrowLeft size={17} />
              返回工作台
            </button>
            <div className={"workspace c" + id}>
              <form
                className="panel"
                onSubmit={(e) => {
                  e.preventDefault();
                  generate();
                }}
              >
                <fieldset disabled={busy}>
                  <h2>{modes[id]}</h2>
                  <p>{descriptions[id]}</p>
                  {preschool ? (
                    <EarlyFields
                      form={early}
                      set={setEarly}
                      kind={kind}
                      choose={choose}
                    />
                  ) : (
                    <>
                      {" "}
                      <h3>教学范围</h3>
                      <div className="region">
                        <span>教材地区</span>
                        {[shenzhen, "不限地区"].map((region) => (
                          <button
                            type="button"
                            key={region}
                            aria-pressed={form.region === region}
                            onClick={() => change({ region })}
                          >
                            {region}
                          </button>
                        ))}
                      </div>
                      <div className="fields">
                        <Select
                          label="年级"
                          value={form.grade}
                          options={grades}
                          update={(grade) =>
                            change({
                              grade,
                              subject: subjects(grade).includes(form.subject)
                                ? form.subject
                                : "数学",
                            })
                          }
                        />
                        <Select
                          label="科目"
                          value={form.subject}
                          options={subjects(form.grade)}
                          update={(subject) => change({ subject })}
                        />
                        <label>
                          教材版本
                          <select
                            required
                            value={form.edition}
                            onChange={(e) =>
                              change({ edition: e.target.value })
                            }
                          >
                            <option value="" disabled>
                              请选择教材版本
                            </option>
                            {editions(form.grade, form.subject).map((v) => (
                              <option key={v} value={v}>
                                {v}
                                {form.region === shenzhen &&
                                recommendation(form.grade, form.subject) === v
                                  ? " · 深圳推荐"
                                  : ""}
                              </option>
                            ))}
                          </select>
                        </label>
                        <Select
                          label="册次"
                          value={form.volume}
                          options={["上册", "下册", "全一册", "全学年"]}
                          update={(volume) => change({ volume })}
                        />
                      </div>
                      {form.edition === custom && (
                        <label>
                          自定义教材版本
                          <input
                            required
                            maxLength={120}
                            value={form.customEdition}
                            placeholder="填写出版社、版本或修订年份"
                            onChange={(e) =>
                              change({ customEdition: e.target.value })
                            }
                          />
                        </label>
                      )}
                      {form.region === shenzhen && (
                        <small className="editionNote">
                          {recommendation(form.grade, form.subject)
                            ? "深圳推荐仅供参考，请按学校实际用书调整。"
                            : "该科目暂无深圳推荐，请按学校实际用书选择。"}
                          搜索和生成将优先参考深圳教学资料。
                        </small>
                      )}
                      <label>
                        生成范围
                        <input
                          required
                          maxLength={500}
                          placeholder="例如：第三单元 长方体和正方体、全册或指定知识点"
                          value={form.scope}
                          onChange={(e) => change({ scope: e.target.value })}
                        />
                      </label>
                      <h3>{["出卷", "备课", "复习"][id]}要求</h3>
                      {id === 2 && (
                        <ReviewLayout value={reviewLayout} change={setReviewLayout} />
                      )}
                      <div className={id === 0 ? "fields three" : ""}>
                        <Select
                          label={["试卷类型", "课时安排", "复习类型"][id]}
                          value={kind}
                          options={kinds[id]}
                          update={(value) => {
                            choose(value);
                            setManual(null);
                          }}
                        />
                        {id === 0 && (
                          <>
                            <label>
                              试卷总分
                              <input
                                required
                                type="number"
                                min="1"
                                max="500"
                                value={form.score || ""}
                                onChange={(e) =>
                                  change({ score: Number(e.target.value) })
                                }
                              />
                            </label>
                            <Select
                              label="试卷难度"
                              value={form.difficulty}
                              options={["基础", "适中", "较难", "拔高"]}
                              update={(difficulty) => change({ difficulty })}
                            />
                          </>
                        )}
                      </div>
                      {id === 0 && (
                        <ExamPlan
                          parts={plan}
                          score={form.score}
                          update={setManual}
                        />
                      )}
                    </>
                  )}
                  <label>
                    补充要求 <small>（选填）</small>
                    <textarea
                      rows={3}
                      maxLength={3000}
                      placeholder={
                        [
                          "例如：增加生活情境应用题",
                          "例如：设计一项小组探究活动",
                          "例如：重点分析易错题",
                          "例如：只用家里的玩具，孩子还不会说英语",
                        ][id]
                      }
                      value={active.extra}
                      onChange={(e) => updateShared({ extra: e.target.value })}
                    />
                  </label>
                  <div className="between search">
                    <span>
                      <Globe2 size={18} />
                      联网搜索
                    </span>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={active.online}
                      aria-label="联网搜索"
                      onClick={() => updateShared({ online: !active.online })}
                    >
                      <i />
                    </button>
                  </div>
                </fieldset>
                {busy && <div className="progressMobile">{progress}</div>}
                <fieldset disabled={busy}>
                  {error && (
                    <p className="error" role="alert">
                      {error}
                    </p>
                  )}
                  <button disabled={invalidPlan} className="primary full">
                    {busy ? (
                      <>
                        {step.stage === "layout"
                          ? "正在排版…"
                          : step.stage === "search"
                            ? "正在检索资料…"
                            : step.stage === "check"
                              ? "正在校验…"
                              : "正在生成…"}
                      </>
                    ) : (
                      <>
                        <Sparkles size={18} />
                        生成{["试卷", "备课资料", "复习资料", "早教资料"][id]}
                      </>
                    )}
                  </button>
                </fieldset>
              </form>
              {busy ? (
                <aside className="panel progressDesktop">{progress}</aside>
              ) : (
                <aside className="panel support">
                  <Stationery id={id} />
                  <h2>生成内容</h2>
                  {[
                    [
                      "按题型分组的完整试卷",
                      "参考答案与详细解析",
                      "学生版和教师版",
                    ],
                    [
                      "教学目标与重难点",
                      "课堂流程与互动设计",
                      "板书、作业与课后反思",
                    ],
                    ["核心考点与关键方法", "高频易错点辨析", "按需搭配典型例题与解析"],
                    formats[kind as keyof typeof formats],
                  ][id].map((t) => (
                    <div className="item" key={t}>
                      <Check size={17} />
                      {t}
                    </div>
                  ))}
                  <hr />
                  <div className="item">
                    <FileText size={17} />
                    Word · PDF · PNG
                  </div>
                  <p>
                    生成后可预览并切换黑白或彩色排版。离开预览前请下载资料。
                  </p>
                  <button
                    className="outline full"
                    disabled={busy}
                    onClick={() => preview(id === 2 && form.subject === "语文" ? chineseReview : samples[id], true)}
                  >
                    <Eye size={17} />
                    查看本地样例
                  </button>
                </aside>
              )}
            </div>
          </>
        )}
      </PageContent>
      {(settings === "ai" || settings === "search") && (
        <Settings tab={settings} changeTab={toggleSettings} close={() => toggleSettings()} />
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter><JobProvider><App /></JobProvider></BrowserRouter>,
);
