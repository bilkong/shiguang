import { api } from './data';
import type { Space } from './Workshop';

type Update = { file: string; stage: string; chars?: number; fallback?: boolean; saved?: boolean; failed?: boolean };
type Result = { space: Space; processed: string[] };

export async function produce(body: object, report: (id: string, label: string) => void): Promise<Result> {
  const response = await api('workshop/batch/stream', body);
  if (!response.body) throw Error('没有收到制作进度，请刷新后继续。');
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) throw Error('连接已断开，请刷新查看已保存的章节。');
      buffer += value;
      let end: number;
      while ((end = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, end);
        buffer = buffer.slice(end + 1);
        if (!line.trim()) continue;
        const event = JSON.parse(line) as Update & { error?: string; result?: Result };
        if (event.error) throw Error(event.error);
        if (event.result) return event.result;
        if (!event.file) continue;
        const detail = event.failed ? '本次失败' : event.saved ? '已保存' : event.fallback ? '普通模式，等待返回'
          : event.chars ? `已接收 ${event.chars} 字符` : '等待模型响应';
        report(event.file, `${event.stage} · ${detail}`);
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
}
