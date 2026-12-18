import { useState } from "react";
import { RefreshCw } from "lucide-react";
import type { Result } from "./data";

const batchSize = 3;
const topics = {
  英语启蒙: [
    "水果小商店",
    "小动物打招呼",
    "找找家里的颜色",
    "早安小熊",
    "小兔穿衣服",
    "今天什么天气",
    "小猫找家",
    "摸摸鼻子拍拍手",
    "玩具捉迷藏",
    "一起去野餐",
    "我喜欢的早餐",
    "大小皮球",
    "晚安月亮",
    "颜色小火车",
    "动物音乐会",
  ],
  思维训练: [
    "袜子配对",
    "动作找规律",
    "玩具分类",
    "谁的影子",
    "少了哪件玩具",
    "图形小火车",
    "找出不一样",
    "从小排到大",
    "谁住哪间房",
    "水果排排队",
    "积木照着搭",
    "先做哪一步",
    "猜猜藏在哪",
    "颜色接龙",
    "小兔走迷宫",
  ],
  数感启蒙: [
    "给小熊分餐",
    "台阶数一数",
    "谁多谁少",
    "小猫钓几条鱼",
    "数数小汽车",
    "给花朵找花盆",
    "盘子里还剩几个",
    "拍手数节奏",
    "找找身边的数字",
    "小兔分苹果",
    "谁的积木高",
    "给玩偶排座位",
    "一双有几只",
    "小熊买水果",
    "星星数到五",
  ],
  语言表达: [
    "续编睡前故事",
    "猜猜我是谁",
    "说说今天的趣事",
    "小熊打电话",
    "给故事换结尾",
    "玩具自我介绍",
    "小兔来做客",
    "看图说天气",
    "我来当小导游",
    "假如我会飞",
    "听声音编故事",
    "我最喜欢的水果",
    "给小猫起名字",
    "谁敲了门",
    "一句话接龙",
  ],
  科学探索: [
    "影子变变变",
    "风在哪里",
    "听声音猜物品",
    "冰块去哪了",
    "纸船浮起来",
    "磁铁能吸什么",
    "树叶像什么",
    "小车滚多远",
    "哪种纸更吸水",
    "水滴去旅行",
    "颜色混一混",
    "光能穿过去吗",
    "种子发芽了",
    "摸摸软和硬",
    "云朵变形记",
  ],
  情绪与社交: [
    "轮流玩玩具",
    "生气了怎么办",
    "第一次交朋友",
    "我会说谢谢",
    "想妈妈的时候",
    "输了也能再来",
    "一起收玩具",
    "朋友难过了",
    "怎么说不",
    "小熊学道歉",
    "耐心等一等",
    "表情猜猜看",
    "勇敢说出需要",
    "玩具借给谁",
    "给朋友一个赞",
  ],
};
export const formats = {
  亲子游戏: ["材料清单和准备方法", "分步玩法与示范对话", "难度调整与观察提示"],
  互动故事: ["原创故事与角色对话", "共读提问与回应示范", "故事后的延伸游戏"],
  一周计划: [
    "连续 7 天的主题活动",
    "每日材料、玩法和引导语",
    "每天一个观察重点",
  ],
};
export const earlyInitial = {
  age: "3–4 岁",
  area: "英语启蒙" as keyof typeof topics,
  minutes: 10,
  scope: "",
  extra: "",
  online: false,
};
type EarlyForm = typeof earlyInitial;
export function EarlyFields({
  form,
  set,
  kind,
  choose,
}: {
  form: EarlyForm;
  set: (form: EarlyForm) => void;
  kind: string;
  choose: (v: string) => void;
}) {
  const [start, setStart] = useState(0);
  const pool = topics[form.area];
  const suggestions = pool.slice(start, start + batchSize);
  function update(p: Partial<EarlyForm>) {
    set({ ...form, ...p });
  }
  return (
    <>
      <h3>活动设置</h3>
      <div className="fields">
        <label>
          孩子年龄
          <select
            value={form.age}
            onChange={(e) => update({ age: e.target.value })}
          >
            {["2–3 岁", "3–4 岁", "4–5 岁", "5–6 岁"].map((a) => (
              <option key={a}>{a}</option>
            ))}
          </select>
        </label>
        <label>
          启蒙方向
          <select
            value={form.area}
            onChange={(e) => {
              const area = e.target.value as EarlyForm["area"];
              setStart(0);
              update({
                area,
                scope: topics[form.area].includes(form.scope) ? "" : form.scope,
              });
            }}
          >
            {Object.keys(topics).map((a) => (
              <option key={a}>{a}</option>
            ))}
          </select>
        </label>
        <label>
          资料形式
          <select value={kind} onChange={(e) => choose(e.target.value)}>
            {Object.keys(formats).map((a) => (
              <option key={a}>{a}</option>
            ))}
          </select>
        </label>
        <label>
          {kind === "一周计划" ? "每天" : "每次"}时长
          <select
            value={form.minutes}
            onChange={(e) => update({ minutes: Number(e.target.value) })}
          >
            {[5, 10, 15, 20].map((m) => (
              <option value={m} key={m}>
                {m} 分钟
              </option>
            ))}
          </select>
        </label>
      </div>
      <label>
        活动主题
        <input
          required
          maxLength={500}
          value={form.scope}
          placeholder={"例如：" + suggestions[0]}
          onChange={(e) => update({ scope: e.target.value })}
        />
      </label>
      <div className="topicPicks">
        <div className="topicOptions" aria-live="polite" aria-atomic="true">
          {suggestions.map((t) => (
            <button
              type="button"
              key={t}
              aria-pressed={form.scope === t}
              onClick={() => update({ scope: t })}
            >
              {t}
            </button>
          ))}
        </div>
        <button
          className="nextTopics"
          type="button"
          onClick={() =>
            setStart((i) => (i + batchSize >= pool.length ? 0 : i + batchSize))
          }
        >
          <RefreshCw size={15} aria-hidden="true" />
          换一批
        </button>
      </div>
    </>
  );
}
export const earlySample: Result = {
  sources: [],
  material: {
    title: "水果小商店 · 英语启蒙",
    sections: [
      {
        pictures: ["小熊", "苹果", "香蕉", "小兔"],
        layout: "场景",
        heading: "开店准备 · 3–4 岁 · 约 10 分钟",
        items: [
          {
            text: "小熊和小兔开店啦！请孩子指一指，小动物中间摆着什么水果？今天只听两个词，apple（苹果）和 banana（香蕉）。孩子指一指也算回答。",
          },
        ],
      },
      {
        pictures: ["苹果", "香蕉"],
        english: true,
        heading: "先听一听 · 2 分钟",
        items: [
          {
            text: "请大人沿边框剪下两张图卡，或直接指图玩。拿起苹果卡，慢慢说 “An apple!”（一个苹果！）假装咬一口。再拿起香蕉卡，说 “A banana!”（一根香蕉！）一起做剥香蕉的动作。",
          },
        ],
      },
      {
        heading: "请你当店员 · 5 分钟",
        items: [
          {
            text: "把两张图卡并排放好，说 “An apple, please.”（请给我一个苹果。）等一会儿，让孩子自己选。递来苹果时，笑着说 “Thank you!”（谢谢！）",
          },
          {
            text: "如果孩子递来香蕉，就接过来说 “A banana! Thank you!”（一根香蕉！谢谢！）再指着苹果重复一次请求。交换两张图卡的位置，再玩一轮。",
          },
        ],
      },
      {
        pictures: ["香蕉", "苹果", "香蕉", "苹果"],
        english: true,
        heading: "换我来卖 · 3 分钟",
        items: [
          {
            text: "看看上面的水果队伍，下一张该摆什么？孩子当顾客，可以指、做动作或说单词。家长递出图卡，说 “Here you are.”（给你。）请孩子把喜欢的水果带回玩偶家。",
          },
        ],
      },
      {
        heading: "下次怎么玩",
        items: [
          {
            text: "换过位置后，孩子听到 banana 会看向哪张画？如果还在犹豫，下次先只放一张。已经熟悉了，可以让孩子给玩偶点单。",
          },
        ],
      },
    ],
  },
};
