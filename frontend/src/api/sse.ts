// Thin wrapper around EventSource for job progress streams.
import { apiBase } from './client';

export interface SseHandlers {
  onRound?: (data: unknown) => void;
  onDone?: (data: unknown) => void;
  onError?: (err: Event | Error) => void;
}

export function subscribeJob(jobId: string, handlers: SseHandlers): () => void {
  const es = new EventSource(`${apiBase}/jobs/${jobId}/events`);
  es.addEventListener('round', (e) => {
    try {
      handlers.onRound?.(JSON.parse((e as MessageEvent).data));
    } catch (err) {
      handlers.onError?.(err as Error);
    }
  });
  es.addEventListener('done', (e) => {
    try {
      handlers.onDone?.(JSON.parse((e as MessageEvent).data));
    } catch (err) {
      handlers.onError?.(err as Error);
    }
    es.close();
  });
  es.addEventListener('error', (ev) => {
    handlers.onError?.(ev);
  });
  return () => es.close();
}
