// How long a 429 says to wait, in its Retry-After header.
export function retryAfterSeconds(res: { headers?: Headers }): number | null {
  const n = Number(res.headers?.get?.("Retry-After"));
  return Number.isFinite(n) && n > 0 ? n : null;
}

// "5 hours 30 minutes", "2 hours", "12 minutes". Rounds up, so it never promises too early.
export function waitText(seconds: number): string {
  const minutes = Math.max(1, Math.ceil(seconds / 60));
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  const part = (n: number, unit: string) => `${n} ${unit}${n === 1 ? "" : "s"}`;
  return [h > 0 ? part(h, "hour") : "", m > 0 ? part(m, "minute") : ""].filter(Boolean).join(" ");
}
