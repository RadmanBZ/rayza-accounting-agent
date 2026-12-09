/**
 * Static live-demo mode (GitHub Pages).
 *
 * `NEXT_PUBLIC_DEMO=1` builds the dashboard as a static export with no backend. Every GET the UI makes
 * is answered from a snapshot recorded against the real API (`pnpm demo:record`), scoped per entity.
 * Agent chat replays recorded runs for the suggested prompts. Writes are refused with a clear message,
 * so the demo never pretends to persist anything.
 */
export const IS_DEMO = process.env.NEXT_PUBLIC_DEMO === '1';
export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? '';

export const READ_ONLY_MSG = 'Live demo is read-only. Run it locally (docker compose up) to approve, post and edit.';

/** FNV-1a, shared with scripts/demo-record.mjs so both sides derive the same file name. */
export function demoHash(s: string) {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return (h >>> 0).toString(16).padStart(8, '0');
}

export function demoKey(method: string, path: string, body?: unknown) {
  if (method === 'POST' && path === '/agent/chat') return `POST /agent/chat ${String((body as any)?.message ?? '').trim().toLowerCase()}`;
  return `${method} ${path}`;
}

type Index = Record<string, string[]>; // scope -> recorded keys
let index: Promise<Index> | null = null;
const loadIndex = () => (index ??= fetch(`${BASE_PATH}/demo-data/index.json`).then((r) => r.json()));

async function file(scope: string, key: string) {
  if (!(await loadIndex())[scope]?.includes(key)) return undefined;
  const res = await fetch(`${BASE_PATH}/demo-data/${scope}/${demoHash(key)}.json`);
  return res.ok ? res.json() : undefined;
}

class DemoError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const delay = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Closest recorded variant of a GET whose exact query string was not captured (e.g. a custom date range). */
function nearest(keys: string[], path: string) {
  const [pathname, qs = ''] = path.split('?');
  const want = new URLSearchParams(qs);
  let best: { key: string; score: number } | null = null;
  for (const k of keys) {
    if (!k.startsWith('GET ')) continue;
    const [p, q = ''] = k.slice(4).split('?');
    if (p !== pathname) continue;
    const have = new URLSearchParams(q);
    let score = 0;
    want.forEach((v, n) => { if (have.get(n) === v) score += 2; else if (have.has(n)) score -= 1; });
    have.forEach((v, n) => { if (!want.has(n) && v) score -= 1; });
    if (!best || score > best.score) best = { key: k, score };
  }
  return best?.key;
}

/** Client-side filter for list endpoints searched with `q` (the snapshot holds the unfiltered list). */
function filterQ(data: any, q: string) {
  if (!q) return data;
  const needle = q.toLowerCase();
  const out: any = Array.isArray(data) ? [] : { ...data };
  for (const [k, v] of Object.entries(data)) {
    if (Array.isArray(v)) out[k] = v.filter((row) => JSON.stringify(row).toLowerCase().includes(needle));
  }
  return out;
}

async function search(scope: string, q: string) {
  const needle = q.toLowerCase();
  const [accts, sales, bills, customers, vendors] = await Promise.all([
    file(scope, 'GET /accounts'),
    file(scope, 'GET /invoices?kind=sales&status=all&q='),
    file(scope, 'GET /invoices?kind=purchase&status=all&q='),
    file(scope, 'GET /contacts?kind=customer'),
    file(scope, 'GET /contacts?kind=vendor'),
  ]);
  const hit = (s: string) => s.toLowerCase().includes(needle);
  const invoices = [...(sales?.invoices ?? []), ...(bills?.invoices ?? [])];
  const contacts = [...(customers?.contacts ?? []), ...(vendors?.contacts ?? [])];
  return {
    results: [
      ...(accts?.accounts ?? []).filter((a: any) => hit(`${a.code} ${a.name}`)).slice(0, 5)
        .map((a: any) => ({ type: 'account', id: a.id, label: `${a.code} ${a.name}`, href: `/ledger?account=${a.id}` })),
      ...invoices.filter((i: any) => hit(i.number)).slice(0, 5)
        .map((i: any) => ({ type: 'invoice', id: i.id, label: `${i.number} · ${Number(i.total).toLocaleString('en', { minimumFractionDigits: 3 })}`, href: `/invoices/${i.id}` })),
      ...contacts.filter((c: any) => hit(c.name)).slice(0, 5)
        .map((c: any) => ({ type: 'contact', id: c.id, label: c.name, href: `/contacts?id=${c.id}` })),
    ],
  };
}

const UNSCRIPTED = (message: string) => ({
  conversation_id: 0,
  message: {
    id: Date.now(), role: 'assistant', run_id: null,
    content: `This live demo has no LLM behind it, so I replay recorded agent runs for the suggested prompts.\n\n` +
      `"${message}" was not recorded. Pick one of the suggestions below, or run RAYZA Books locally with ` +
      '`LLM_PROVIDER=gemini` to ask anything.',
  },
});

export async function demoApi(path: string, init: RequestInit, org: string | null): Promise<any> {
  const method = (init.method ?? 'GET').toUpperCase();
  const body = typeof init.body === 'string' ? JSON.parse(init.body) : undefined;
  const global = path.startsWith('/auth') || path === '/me';
  // Before the shell has picked an entity, behave like the API does: default to the first one.
  const scope = global ? 'global' : org ?? Object.keys(await loadIndex()).find((k) => k !== 'global') ?? 'global';
  await delay(method === 'GET' ? 120 : 650); // keep skeletons and spinners visible, like the real thing

  if (method === 'POST' && path === '/auth/login') return { token: 'demo', user: { email: body?.email } };
  if (method === 'GET' && path.startsWith('/search?')) return search(scope, new URLSearchParams(path.split('?')[1]).get('q') ?? '');

  const key = demoKey(method, path, body);
  if (method === 'POST' && path === '/agent/chat') {
    await delay(900);
    return (await file(scope, key)) ?? UNSCRIPTED(body?.message ?? '');
  }
  if (method !== 'GET') throw new DemoError(403, READ_ONLY_MSG);

  const exact = await file(scope, key);
  if (exact !== undefined) return exact;

  const keys = (await loadIndex())[scope] ?? [];
  const qs = new URLSearchParams(path.split('?')[1] ?? '');
  const q = qs.get('q');
  if (q) {
    qs.set('q', '');
    const base = await file(scope, `GET ${path.split('?')[0]}?${qs.toString()}`);
    if (base !== undefined) return filterQ(base, q);
  }
  const near = nearest(keys, path);
  console.info(`[demo] ${key} is not in the snapshot; serving ${near ?? 'nothing'}`);
  if (near) return file(scope, near);
  throw new DemoError(404, 'Not part of the recorded demo snapshot');
}
