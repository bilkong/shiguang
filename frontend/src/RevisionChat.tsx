import { useEffect, useRef, useState } from "react";
import { Send, Square, Undo2, Redo2 } from "lucide-react";
import { api, modes, type Result } from "./data";
import type { Layout } from "./ReviewLayout";

type Material = Result["material"];
type Turn = { before?: Layout; reviewLayout?: Layout } & (
  | { instruction: string; reply: string; material?: Material }
  | { manualTitle: true; material: Material }
);
export type Conversation = { turns: Turn[]; cursor: number; layout?: Layout };

export function RevisionChat({ id, material, chat, update, locked, reviewLayout, pending, setPending }: {
  id: number;
  material: Material;
  chat: Conversation;
  update: (next: Conversation, layout?: Layout) => void;
  reviewLayout?: Layout;
  locked: boolean;
  pending: string;
  setPending: (instruction: string) => void;
}) {
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);
  const log = useRef<HTMLDivElement>(null);
  const { turns, cursor } = chat;
  const active = turns.slice(0, cursor);
  const undoTo = active.map(t => !!t.material).lastIndexOf(true);
  const redoIndex = turns.findIndex((t, index) => index >= cursor && t.material);
  const nextEdit = turns.findIndex((t, index) => index > redoIndex && t.material);
  const example = ["把第 1 题改简单些，同步修改答案和解析", "给第一节加一个课堂互动例子", "只把第二节整理成重点对照表，其他内容不变", "把第一个活动改成亲子对话"][id];
  const disabled = !!pending || locked;
  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [chat, pending, error]);

  async function send() {
    const instruction = text.trim();
    if (!instruction || disabled || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setPending(instruction);
    setError("");
    try {
      const response = await api("revise", {
        mode: modes[id], material, instruction, reviewLayout,
        history: active.filter(t => "instruction" in t).slice(-6)
          .map(({ instruction, reply }) => ({ instruction, reply })),
      }, controller.signal);
      const data = await response.json();
      if (controller.signal.aborted) return;
      const switched = reviewLayout && data.reviewLayout && data.reviewLayout !== reviewLayout;
      const turn = { instruction, ...data, before: switched ? reviewLayout : undefined };
      update({ turns: [...active, turn], cursor: cursor + 1 }, switched ? data.reviewLayout : undefined);
      setText("");
    } catch (e) {
      if (!controller.signal.aborted) setError((e as Error).message);
    } finally {
      request.current = null;
      setPending("");
    }
  }

  return (
    <section className="revision" aria-label="AI 修改">
      <div className="between">
        <strong>第 {1 + active.filter(t => t.material).length} 版</strong>
        <button disabled={disabled || undoTo < 0} onClick={() => {
          setError("");
          update({ turns, cursor: undoTo }, turns[undoTo].before);
        }}><Undo2 size={15} />撤销</button>
        <button disabled={disabled || redoIndex < 0} onClick={() => {
          setError("");
          const turn = turns[redoIndex];
          update({ turns, cursor: nextEdit < 0 ? turns.length : nextEdit }, turn.before && turn.reviewLayout);
        }}><Redo2 size={15} />重做</button>
      </div>
      <div className="revision-log" ref={log} role="log">
        <div>想改哪里？可以告诉我题号、小节名，或贴出原文。修改会直接更新预览。</div>
        {!cursor && !pending && <button className="revision-example" onClick={() => setText(example)}>
          {example}
        </button>}
        {active.map((turn, index) => "manualTitle" in turn ? (
          <div key={index}><small>手动修改标题为「{turn.material.title}」</small></div>
        ) : (
          <div key={index}>
            <div className="revision-user">{turn.instruction}</div>
            <div>{turn.reply}</div>
            <small>{turn.material ? "已更新资料" : "未修改资料"}</small>
          </div>
        ))}
        {pending && <><div className="revision-user">{pending}</div><div>AI 正在处理…</div></>}
        {error && <div role="alert" className="error">{error}</div>}
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(); }}>
        <textarea aria-label="修改要求" rows={3} maxLength={2000}
          placeholder="输入问题或修改要求…" value={text} disabled={!!pending}
          onChange={e => setText(e.target.value)}
          onKeyDown={e => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              send();
            }
          }} />
        <div className="between">
          <small>Shift + Enter 换行</small>
          {pending ? (
            <button type="button" className="outline" onClick={() => request.current?.abort()}>
              <Square size={14} />停止
            </button>
          ) : (
            <button type="submit" className="primary" disabled={!text.trim() || locked}>
              <Send size={15} />发送
            </button>
          )}
        </div>
      </form>
      <small>发送时会将当前资料和最近对话交给已配置的 AI。刷新前请下载。</small>
    </section>
  );
}
