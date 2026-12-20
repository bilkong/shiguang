import { useEffect, useState, useRef } from "react";
import { Check, Clock3, Sparkles, Square } from "lucide-react";
import { api, type Result } from "./data";

export type Step = {
  stage: "prepare" | "search" | "write" | "check" | "layout";
  attempt?: number;
  batch?: number;
  total?: number;
  sources?: number;
  heading?: string;
  chars?: number;
  fallback?: boolean;
};
export async function generateStream(
  body: unknown,
  signal: AbortSignal,
  onProgress: (step: Step) => void,
): Promise<Result> {
  const response = await api("generate/stream", body, signal);
  if (!response.body) throw Error("未收到生成结果，请检查本地服务。");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      pending += value;
      const lines = pending.split("\n");
      pending = lines.pop()!;
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.error) throw Error(event.error);
        if (event.result) return event.result;
        if (event.stage) onProgress(event);
      }
    }
    throw Error("连接提前结束，未收到完整资料，请重新生成。");
  } finally {
    reader.releaseLock();
  }
}

export function Progress({
  id,
  online,
  step,
  cancel,
  started,
  summary,
}: {
  id: number;
  online: boolean;
  step: Step;
  cancel: () => void;
  started: number;
  summary: string;
}) {
  const [seconds, tick] = useState(0);
  const box = useRef<HTMLElement>(null);
  useEffect(() => {
    const timer = setInterval(
      () => tick(Math.floor((Date.now() - started) / 1000)),
      1000,
    );
    const el = box.current;
    if (el?.getClientRects().length)
      el.scrollIntoView({ block: "nearest", behavior: "smooth" });
    return () => clearInterval(timer);
  }, [started]);
  const steps = [
    ["prepare", id === 0 ? "检查试卷结构" : "检查生成要求"],
    ...(online ? [["search", "检索教学资料"]] : []),
    [
      "write",
      ["生成试题与解析", "编写教学设计", "整理复习资料", "设计启蒙活动"][id],
    ],
    ["check", id === 0 ? "检查题量、分值和答案完整性" : "检查资料结构"],
    ["layout", "排版并准备预览"],
  ];
  const current = steps.findIndex(([key]) => key === step.stage);
  return (
    <section className="progressBox" ref={box} aria-label="生成进度">
      <div className="between">
        <strong>
          <Sparkles size={18} />
          生成进度
        </strong>
        <time>
          <Clock3 size={14} />
          {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}
        </time>
      </div>
      <p>{summary}</p>
      <ol>
        {steps.map(([key, text], i) => (
          <li
            key={key}
            className={
              i < current ? "finished" : i === current ? "current" : ""
            }
            aria-current={i === current ? "step" : undefined}
          >
            <span className="stepDot">
              {i < current ? (
                <Check size={14} />
              ) : i === current ? (
                <i />
              ) : (
                i + 1
              )}
            </span>
            <div>
              {text}
              {key === "search" && !!step.sources && (
                <small>已找到 {step.sources} 条参考资料</small>
              )}
              {key === "write" && step.attempt === 2 && (
                <small>首次校验未通过，已发起第 2 次生成</small>
              )}
              {key === "write" && i === current && (
                <>
                  <small role="status">
                    {step.heading
                      ? `正在编写 · ${step.heading}`
                      : step.chars
                        ? "正在接收内容"
                        : step.fallback
                          ? "接口仅返回完整结果，正在等待模型回复"
                          : "等待模型返回内容…"}
                  </small>
                  {id === 2 ? (
                    <small>{step.total ? `第 ${step.batch} / ${step.total} 批 · ` : ""}综合复习目标约 2 万字</small>
                  ) : !!step.chars && (
                    <small>已接收 {step.chars.toLocaleString()} 个字符</small>
                  )}
                </>
              )}
            </div>
          </li>
        ))}
      </ol>
      {step.stage !== "layout" && (
        <button type="button" className="outline full" onClick={cancel}>
          <Square size={13} />
          停止生成
        </button>
      )}
    </section>
  );
}
