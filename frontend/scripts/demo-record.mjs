#!/usr/bin/env node
/**
 * Records the static live-demo snapshot (public/demo-data) from a running stack.
 *
 *   API seeded with `python -m app.seed --today 2026-12-08`, web on :3000 (`pnpm dev`), then:
 *   node scripts/demo-record.mjs [--web http://localhost:3000]
 *
 * 1. Replays the assistant's suggested prompts per entity, so the demo can show real agent runs.
 * 2. Crawls every page of every entity in a real browser and clicks every tab, saving each GET.
 * 3. Fetches the detail endpoints the UI opens on click (invoices, journals, runs, ledgers).
 * Files are named by the same FNV-1a hash src/lib/demo.ts uses at read time.
 */
import { mkdir, rm, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const WEB = process.argv.includes('--web') ? process.argv[process.argv.indexOf('--web') + 1] : 'http://localhost:3000';
const OUT = join(dirname(fileURLToPath(import.meta.url)), '..', 'public', 'demo-data');
const LOGIN = { email: 'admin@rayza.demo', password: 'Rayza-Demo-2026' };

const PAGES = ['/', '/approvals', '/ledger', '/accounts', '/journals', '/assets', '/invoices', '/bills', '/contacts', '/banking',
  '/tax', '/payroll', '/budgets', '/reports', '/close', '/traces', '/audit', '/settings', '/assistant'];
const SUGGESTIONS = ['Close November', 'Can we afford a new truck and forklift for 68,000 next month?', 'Any duplicate or suspicious transactions?',
  'Prepare the VAT return', 'Remind overdue customers', 'Accrue 412.8 electricity for November', 'How does reverse charge VAT work?', 'Reconcile the bank'];

function hash(s) {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193); }
  return (h >>> 0).toString(16).padStart(8, '0');
}

const store = new Map(); // scope -> Map(key -> json)
function put(scope, key, json) {
  if (!store.has(scope)) store.set(scope, new Map());
  store.get(scope).set(key, json);
}

async function call(path, { token, org, method = 'GET', body } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (org) headers['X-Org-Id'] = String(org);
  const r = await fetch(`${WEB}/api${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error(`${method} ${path} -> ${r.status}`);
  return r.json();
}

const { token } = await call('/auth/login', { method: 'POST', body: LOGIN });
const me = await call('/me', { token });
put('global', 'GET /me', me);
const orgs = me.entities.map((e) => e.id);
console.log('entities', orgs.join(', '));

// 1. Agent runs for the suggested prompts (local deterministic provider: same answers every time).
for (const org of orgs) {
  for (const message of SUGGESTIONS) {
    const r = await call('/agent/chat', { token, org, method: 'POST', body: { message, conversation_id: null } });
    put(String(org), `POST /agent/chat ${message.trim().toLowerCase()}`, r);
  }
}

// 2. Browser crawl: every page, every tab, every entity.
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } });
let currentOrg = null;
ctx.on('response', async (res) => {
  const url = new URL(res.url());
  const req = res.request();
  if (!url.pathname.startsWith('/api/') || req.method() !== 'GET' || !res.ok()) return;
  const path = url.pathname.slice(4) + url.search;
  const org = req.headers()['x-org-id'] ?? currentOrg;
  try { put(path === '/me' ? 'global' : String(org), `GET ${path}`, await res.json()); } catch { /* aborted */ }
});
const page = await ctx.newPage();
await page.goto(`${WEB}/login`);
const settle = () => page.waitForLoadState('networkidle').catch(() => {});
for (const org of orgs) {
  currentOrg = org;
  await page.evaluate(([t, o]) => { localStorage.setItem('rayza.token', t); localStorage.setItem('rayza.org', String(o)); }, [token, org]);
  for (const p of PAGES) {
    await page.goto(`${WEB}${p}`);
    await settle();
    await page.waitForTimeout(400);
    const tabs = page.locator('div.scroll-thin.rounded-xl > button');
    const n = await tabs.count();
    for (let i = 0; i < n; i++) {
      await tabs.nth(i).click().catch(() => {});
      await settle();
    }
    console.log(`org ${org} ${p} (${n} tabs)`);
  }
}
await browser.close();

// 3. Detail endpoints opened on click.
const invoiceIds = new Set();
for (const org of orgs) {
  const o = String(org);
  const opt = { token, org };
  const keys = [...store.get(o).keys()];
  for (const k of keys.filter((k) => k.startsWith('GET /invoices?'))) for (const i of store.get(o).get(k).invoices ?? []) invoiceIds.add(`${o}:${i.id}`);
  for (const kind of ['sales', 'purchase']) {
    const all = await call(`/invoices?kind=${kind}&status=all&q=`, opt);
    put(o, `GET /invoices?kind=${kind}&status=all&q=`, all);
    for (const i of all.invoices) invoiceIds.add(`${o}:${i.id}`);
  }
  for (const id of [...invoiceIds].filter((x) => x.startsWith(`${o}:`)).map((x) => x.split(':')[1])) put(o, `GET /invoices/${id}`, await call(`/invoices/${id}`, opt));
  for (const src of ['', 'manual', 'invoice', 'bill', 'bank', 'payroll', 'agent']) {
    const j = await call(`/journals?q=${src ? `&source=${src}` : ''}`, opt);
    put(o, `GET /journals?q=${src ? `&source=${src}` : ''}`, j);
    for (const e of j.entries ?? j.journals ?? []) put(o, `GET /journals/${e.id}`, await call(`/journals/${e.id}`, opt));
  }
  const runs = await call('/agent/runs', opt);
  for (const r of runs.runs) put(o, `GET /agent/runs/${r.id}`, await call(`/agent/runs/${r.id}`, opt));
  const convs = await call('/agent/conversations', opt);
  put(o, 'GET /agent/conversations', convs);
  for (const c of convs.conversations) put(o, `GET /agent/conversations/${c.id}`, await call(`/agent/conversations/${c.id}`, opt));
  const accts = await call('/accounts', opt);
  for (const a of accts.accounts) put(o, `GET /ledger/${a.id}?start=2026-09-01&end=2026-12-31`, await call(`/ledger/${a.id}?start=2026-09-01&end=2026-12-31`, opt));
  put(o, 'GET /audit/verify', await call('/audit/verify', opt));
  // Every tab/filter combination the UI offers, in case a click in the crawl raced the network.
  const s = 'start=2026-01-01&end=2026-11-30';
  const extra = [
    ...['pending', 'executed', 'rejected', 'all'].map((x) => `/approvals?status=${x}`),
    `/reports/pl?${s}`, '/reports/bs?end=2026-11-30', `/reports/cf?${s}`, '/reports/tb?end=2026-11-30', '/reports/aging', `/reports/consolidated?${s}`,
    ...['9', '10', '11', '12'].map((m) => `/close?year=2026&month=${m}`),
    ...['1', '2', '3', '4'].map((q) => `/tax/vat-return?year=2026&quarter=${q}`),
    ...['', '&actor_kind=user', '&actor_kind=agent', '&actor_kind=system'].map((k) => `/audit?limit=200${k}`),
    ...['open', 'matched', 'excluded', 'all'].map((x) => `/banking/transactions?status=${x}`),
    ...['customer', 'vendor'].map((k) => `/contacts?kind=${k}`),
    ...['sales', 'purchase'].flatMap((k) => ['all', 'open', 'overdue', 'paid'].map((x) => `/invoices?kind=${k}&status=${x}&q=`)),
  ];
  for (const p of extra) put(o, `GET ${p}`, await call(p, opt));
}

// Write.
await rm(OUT, { recursive: true, force: true });
const index = {};
let files = 0;
for (const [scope, entries] of store) {
  await mkdir(join(OUT, scope), { recursive: true });
  index[scope] = [...entries.keys()].sort();
  for (const [key, json] of entries) { await writeFile(join(OUT, scope, `${hash(key)}.json`), JSON.stringify(json)); files++; }
}
await writeFile(join(OUT, 'index.json'), JSON.stringify(index));
await writeFile(join(OUT, 'manifest.json'), JSON.stringify({
  recordedAt: new Date().toISOString().slice(0, 10),
  invoiceIds: [...new Set([...invoiceIds].map((x) => Number(x.split(':')[1])))].sort((a, b) => a - b),
}, null, 0));
console.log(`wrote ${files} responses for ${store.size} scopes to ${OUT}`);
