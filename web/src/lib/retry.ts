/** Lightweight retry + timeout for flaky AI vision calls. Mirrors TaxAssistant. */

export class TimeoutError extends Error {
  constructor(ms: number) {
    super(`Operation timed out after ${ms}ms`);
    this.name = "TimeoutError";
  }
}

export function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const timer = setTimeout(() => reject(new TimeoutError(ms)), ms);
    promise.then(
      (v) => {
        clearTimeout(timer);
        resolve(v);
      },
      (e) => {
        clearTimeout(timer);
        reject(e);
      }
    );
  });
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

function isRetryable(err: unknown): boolean {
  if (err instanceof TimeoutError) return true;
  const status = (err as { status?: number })?.status;
  if (typeof status === "number") {
    return status === 408 || status === 409 || status === 429 || status >= 500;
  }
  const msg = err instanceof Error ? err.message.toLowerCase() : "";
  if (!msg) return false;
  const keywords = [
    "timeout", "econnreset", "etimedout", "network", "fetch failed",
    "overloaded", "unavailable", "high demand", "try again", "rate limit",
    "resource exhausted", "internal error", "503", "502", "500", "429",
  ];
  if (keywords.some((kw) => msg.includes(kw))) return true;
  const codeMatch = msg.match(/"code"\s*:\s*(\d{3})/);
  if (codeMatch) {
    const code = Number(codeMatch[1]);
    return code === 408 || code === 409 || code === 429 || code >= 500;
  }
  return false;
}

export async function withRetry<T>(
  fn: () => Promise<T>,
  opts: { retries?: number; timeoutMs?: number; baseDelayMs?: number } = {}
): Promise<T> {
  const { retries = 2, timeoutMs = 90_000, baseDelayMs = 750 } = opts;
  let lastErr: unknown;
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      return await withTimeout(fn(), timeoutMs);
    } catch (err) {
      lastErr = err;
      if (attempt === retries || !isRetryable(err)) break;
      await sleep(baseDelayMs * 2 ** attempt + Math.random() * 250);
    }
  }
  throw lastErr;
}
