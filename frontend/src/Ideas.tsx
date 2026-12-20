import { useState } from "react";
import { Check, Sparkles, RefreshCw, LoaderCircle } from "lucide-react";
import { api } from "./data";

type Idea = {
  title: string;
  audience: string;
  need: string;
  contents: string;
  hook: string;
};
export type PickedIdea = {
  title: string;
  brief: { audience: string; goal: string; extra: string };
};
const fields = [
  "自由探索",
  "幼儿早教",
  "小学教育",
  "初高中教育",
  "家庭教育",
  "教师办公",
  "学习方法",
  "英语学习",
  "兴趣与素质教育",
  "成人与职业教育",
  "研学实践",
];
const forms = [
  "AI 自由发挥",
  "练习册",
  "亲子游戏卡",
  "打卡与记录表",
  "活动方案",
  "实用手册",
  "组合资料包",
];
const defaults = {
  field: fields[0],
  audience: "",
  scene: "",
  form: forms[0],
  wishes: "",
};

export function Ideas({
  selected,
  choose,
  wait,
}: {
  selected?: PickedIdea;
  choose: (v?: PickedIdea) => void;
  wait: (b: boolean) => void;
}) {
  const [settings, set] = useState(defaults);
  const [ideas, show] = useState<Idea[]>([]);
  const [seen, remember] = useState<string[]>([]);
  const [loading, spin] = useState(false);
  const [error, fail] = useState("");
  const [last, save] = useState(defaults);
  async function generate() {
    wait(true);
    spin(true);
    fail("");
    try {
      const res = await api("workshop/ideas", { ...settings, exclude: seen });
      const next: Idea[] = (await res.json()).ideas;
      show(next);
      save(settings);
      remember((old) => [...old, ...next.map((x) => x.title)].slice(-24));
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
      spin(false);
    }
  }
  function adopt(idea: Idea) {
    choose({
      title: idea.title,
      brief: {
        audience: idea.audience,
        goal: idea.need + "\n" + idea.contents,
        extra: [
          last.field !== fields[0] && "教育领域 · " + last.field,
          last.scene && "使用场景 · " + last.scene,
          last.form !== forms[0] && "资料形式 · " + last.form,
          last.wishes,
          "小红书展示角度 · " + idea.hook + "（仅供推广参考，不写入交付资料）",
        ]
          .filter(Boolean)
          .join("\n"),
      },
    });
  }
  return (
    <div className="ideaBox">
      <div className="ideaIntro">
        <Sparkles size={18} />
        AI 选题灵感
      </div>
      <p>选一个教育领域，看看谁会买、能解决什么问题、适合怎样展示。</p>
      <div className="ideaControls">
        <label>
          教育领域
          <select
            value={settings.field}
            onChange={(e) => set({ ...settings, field: e.target.value })}
          >
            {fields.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <label>
          资料形式
          <select
            value={settings.form}
            onChange={(e) => set({ ...settings, form: e.target.value })}
          >
            {forms.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
      </div>
      <details>
        <summary>更多偏好（选填）</summary>
        <div className="ideaControls">
          <label>
            目标人群
            <input
              placeholder="例如 幼儿园中班家长"
              maxLength={100}
              value={settings.audience}
              onChange={(e) => set({ ...settings, audience: e.target.value })}
            />
          </label>
          <label>
            使用场景
            <input
              placeholder="例如 亲子出行、睡前陪伴"
              maxLength={120}
              value={settings.scene}
              onChange={(e) => set({ ...settings, scene: e.target.value })}
            />
          </label>
        </div>
        <label>
          补充想法
          <textarea
            rows={2}
            maxLength={500}
            placeholder="例如 想做一套无需额外教具、黑白打印就能玩的小游戏"
            value={settings.wishes}
            onChange={(e) => set({ ...settings, wishes: e.target.value })}
          />
        </label>
      </details>
      <div className="ideaActions">
        <button className="outline" onClick={generate}>
          {loading ? (
            <LoaderCircle className="spin" />
          ) : ideas.length ? (
            <RefreshCw size={16} />
          ) : (
            <Sparkles size={16} />
          )}
          {loading ? "正在构思…" : ideas.length ? "换一批" : "生成商品创意"}
        </button>
        <small>每次调用一次 AI，仅生成选题</small>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {!!ideas.length && (
        <>
          <p>
            {last.field} · {ideas.length} 个建议，供选品参考，未经市场验证。
          </p>
          <div className="ideaResults">
            {ideas.map((idea, i) => (
              <button
                key={idea.title}
                aria-pressed={selected?.title === idea.title}
                onClick={() => adopt(idea)}
              >
                <strong>{idea.title}</strong>
                <small>{idea.audience}</small>
                <span>{idea.need}</span>
                <span>
                  <b>交付</b>
                  {idea.contents}
                </span>
                <span>
                  <b>笔记</b>
                  {idea.hook}
                </span>
                <em>
                  {selected?.title === idea.title ? (
                    <>
                      <Check size={15} />
                      已选用
                    </>
                  ) : (
                    "选用此创意"
                  )}
                </em>
              </button>
            ))}
          </div>
        </>
      )}
      {selected && (
        <div className="ideaChoice">
          已选《{selected.title}》
          <button onClick={() => choose()}>仅保留名称</button>
        </div>
      )}
    </div>
  );
}
