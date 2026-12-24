import { api } from './data';
import type { Space } from './Workshop';

type Update = { file: string; stage: string; chars?: number; fallback?: boolean; saved?: boolean; failed?: boolean };
type Result = { space: Space; processed: string[] };

type PlanUpdate = { attempt: number; chars: number; fallback: boolean; connected: boolean };

export async function planStream<T>(body: object, signal: AbortSignal, report: (label: string) => void) {
  const response = await api('workshop/task', { ...body, action: 'plan', stream: true }, signal);
  return readStream<T, PlanUpdate>(response, '策划连接已断开，原方案已保留。', event => {
    if (!event.attempt) return;
    const prefix = event.attempt > 1 ? '首版不符合要求，正在重新规划 · ' : '';
    report(prefix + (event.chars ? `已接收 ${event.chars} 个字符` : event.fallback
      ? '已切换为普通请求，等待完整方案' : event.connected ? '模型接口已响应，等待正文' : '等待模型响应'));
  });
}

export async function produce(body: object, report: (id: string, label: string) => void): Promise<Result> {
  const response = await api('workshop/batch/stream', body);
  return readStream<Result, Update>(response, '连接已断开，请刷新查看已保存的章节。', event => {
    if (!event.file) return;
    const detail = event.failed ? '本次失败' : event.saved ? '已保存' : event.fallback ? '普通模式，等待返回'
      : event.chars ? `已接收 ${event.chars} 字符` : '等待模型响应';
    report(event.file, `${event.stage} · ${detail}`);
  });
}

async function readStream<T, U>(response: Response, disconnected: string, report: (event: U) => void): Promise<T> {
  if (!response.body) throw Error(disconnected);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) throw Error(disconnected);
      buffer += value;
      let end: number;
      while ((end = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, end);
        buffer = buffer.slice(end + 1);
        if (!line.trim()) continue;
        const event = JSON.parse(line) as U & { error?: string; result?: T };
        if (event.error) throw Error(event.error);
        if (event.result) return event.result;
        report(event);
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
}
