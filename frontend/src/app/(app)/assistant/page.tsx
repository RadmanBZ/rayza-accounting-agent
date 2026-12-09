'use client';
import { AnimatePresence, motion } from 'motion/react';
import { ArrowRight, BookOpen, CheckCircle2, Circle, Clock, Loader2, MessageSquarePlus, ShieldAlert, ShieldCheck, Sparkles } from 'lucide-react';
import { useSearchParams } from 'next/navigation';
import { Suspense, useEffect, useRef, useState } from 'react';
import { ApprovalRow } from '@/components/approval';
import { CashForecastChart } from '@/components/charts';
import { Logo } from '@/components/shell';
import { Badge, Card, CardHead, Money, Status } from '@/components/ui';
import { api, useApi } from '@/lib/api';
import { cn, omr } from '@/lib/format';
import { Md } from '@/lib/md';
import { t, tr } from '@/lib/i18n';

const SUGGESTIONS = [
  'Close November', 'Can we afford a new truck and forklift for 68,000 next month?', 'Any duplicate or suspicious transactions?',
  'Prepare the VAT return', 'Remind overdue customers', 'Accrue 412.8 electricity for November', 'How does reverse charge VAT work?',
  'Reconcile the bank',
];

function PlanCard({ plan }: { plan: any[] }) {
  const done = plan.filter((s) => s.status === 'done').length;
  return (
    <div className="my-2.5 rounded-xl border border-line bg-[#fbfcff] p-3.5">
      <div className="mb-2 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-muted">{t('Plan')} <Badge>{done} / {plan.length}</Badge></div>
      {plan.map((s, i) => (
        <motion.div key={i} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.08 }} className="flex items-center gap-2.5 py-1 text-[13px]">
          {s.status === 'done' ? <CheckCircle2 className="h-[18px] w-[18px] text-good" /> : s.status === 'awaiting' ? <Clock className="h-[18px] w-[18px] text-warn" /> : <Circle className="h-[18px] w-[18px] text-slate-300" />}
          {tr(s.title)}
          <span className="ms-auto hidden font-mono text-[11px] text-muted sm:inline">{tr(s.tool)}{s.status === 'awaiting' && t(' · needs approval')}</span>
        </motion.div>
      ))}
    </div>
  );
}

function Block({ b }: { b: any }) {
  const d = b.data;
  if (b.tool === 'forecast_cash' && d.scenario) {
    const s = d.scenario, base = d.baseline;
    return (
      <div className="my-2 rounded-xl border border-line p-3">
        <div className="mb-1 flex text-xs text-muted"><span>{d.scenarios[0].label || t('Scenario')}</span><span className="ms-auto">{t('Low')} <Money value={s.lowest.balance} className={s.lowest.balance < base.buffer ? 'font-semibold text-bad' : 'font-semibold text-good'} /></span></div>
        <CashForecastChart history={[{ date: base.today, balance: base.start_cash }]} forecast={s} buffer={base.buffer} height={130} />
      </div>
    );
  }
  if (b.tool === 'compute_vat_return')
    return (
      <div className="scroll-thin overflow-x-auto"><table className="my-2 w-full whitespace-nowrap text-[12.5px]">
          <thead><tr className="border-b border-line text-start text-[11px] uppercase text-muted"><th className="py-1.5">{t('Box')}</th><th>{t('Description')}</th><th className="text-end">{t('Net')}</th><th className="text-end">{t('VAT')}</th></tr></thead>
          <tbody>{d.boxes.filter((x: any) => x.net || x.vat).map((x: any) => (
            <tr key={x.box} className="border-b border-line/70"><td className="py-1.5 font-semibold">{x.box}</td><td>{tr(x.label)}</td><td className="num text-end">{omr(x.net)}</td><td className="num text-end font-semibold">{omr(x.vat)}</td></tr>
          ))}</tbody>
        </table></div>
    );
  if (b.tool === 'detect_anomalies' && d.findings?.length)
    return (
      <div className="my-2 space-y-1.5">{d.findings.slice(0, 4).map((f: any, i: number) => (
          <div key={i} className="flex items-start gap-2 rounded-lg bg-slate-50 px-3 py-2 text-[12.5px]"><Status value={f.severity} /><div><b className="font-semibold">{tr(f.title)}</b><p className="text-xs text-muted">{f.fix}</p></div></div>
        ))}</div>
    );
  if (b.tool === 'list_invoices' && d.invoices?.length)
    return (
      <div className="scroll-thin overflow-x-auto"><table className="my-2 w-full whitespace-nowrap text-[12.5px]">
          <thead><tr className="border-b border-line text-start text-[11px] uppercase text-muted"><th className="py-1.5">{t('Invoice')}</th><th>{t('Customer')}</th><th className="text-end">{t('Overdue')}</th><th className="text-end">{t('Balance')}</th></tr></thead>
          <tbody>{d.invoices.slice(0, 6).map((x: any) => (
            <tr key={x.number} className="border-b border-line/70"><td className="py-1.5 font-semibold">{x.number}</td><td className="max-w-[140px] truncate">{x.contact}</td><td className="text-end">{x.days_overdue}d</td><td className="num text-end font-semibold">{omr(x.balance)}</td></tr>
          ))}</tbody>
        </table></div>
    );
  return null;
}

function AssistantMsg({ m }: { m: any }) {
  const p = m.payload ?? {};
  return (
    <div className="flex gap-3">
      <div className="hidden sm:block"><Logo size={30} /></div>
      <div className="min-w-0 flex-1 text-[13.5px] leading-relaxed">
        {p.plan?.length > 0 && <PlanCard plan={p.plan} />}
        <Md text={m.content} />
        {p.blocks?.map((b: any, i: number) => <Block key={i} b={b} />)}
        {p.citations?.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">{p.citations.slice(0, 3).map((c: any, i: number) => (
            <span key={i} className="inline-flex items-center gap-1 rounded-md bg-brand-soft px-2 py-0.5 text-[11.5px] font-medium text-brand"><BookOpen className="h-3 w-3" />{c.source}</span>
          ))}</div>
        )}
        {p.guardrails?.map((g: any, i: number) => (
          <div key={i} className="mt-2 flex items-center gap-2 rounded-lg bg-bad-soft px-3 py-1.5 text-xs text-bad"><ShieldAlert className="h-3.5 w-3.5" /><b>{t('Guardrail · {name}', {
              name: g.name.replace(/_/g, ' ')
            })}</b> {g.detail}</div>
        ))}
        {p.approvals?.length > 0 && (
          <div className="mt-3 rounded-xl border border-[#f1d9a8] bg-gradient-to-b from-[#fffbf3] to-white p-3.5">
            <div className="mb-2 flex items-center gap-2 text-[13px] font-semibold">{t('⚠ Approval needed · {length} proposal', {
                length: p.approvals.length
              })}{p.approvals.length > 1 && 's'}</div>
            {p.approvals.map((a: any) => <LiveApproval key={a.id} id={a.id} fallback={a} />)}
          </div>
        )}
      </div>
    </div>
  );
}

function LiveApproval({ id, fallback }: { id: number; fallback: any }) {
  const { data } = useApi<any>('/approvals?status=all');
  const a = data?.approvals?.find((x: any) => x.id === id) ?? fallback;
  return <ApprovalRow a={a} />;
}

function Trace({ runId }: { runId?: number }) {
  const { data } = useApi<any>(runId ? `/agent/runs/${runId}` : null);
  const { data: ev } = useApi<any>('/evals');
  const colors: Record<string, string> = { llm: '#2f5bea', tool: '#0f9d6b', guardrail: '#d94848', approval: '#c9821b' };
  return (
    <div className="space-y-4">
      <Card>
        <CardHead title={t('Run trace')} right={data && <Status value={tr(data.status)} />} />
        {!data ? <p className="py-6 text-center text-xs text-muted">{t(
          'Ask something to see every step: model calls, tools, guardrails and approvals.'
        )}</p> : (
          <>
            <div className="relative space-y-0">
              {data.steps.slice(0, 12).map((s: any) => (
                <div key={s.idx} className="relative flex items-center gap-2.5 py-1.5 text-[12.5px]">
                  <span className="h-[11px] w-[11px] shrink-0 rounded-full border-2 border-white shadow-[0_0_0_1px_#e6eaf2]" style={{ background: s.status === 'blocked' ? '#d94848' : s.status === 'pending' ? '#c9821b' : colors[s.kind] }} />
                  <span className="truncate font-mono text-[11.5px]">{s.kind === 'llm' ? t('model') : s.name}</span>
                  <span className="ms-auto shrink-0 font-mono text-[11px] text-muted">{s.status === 'pending' ? t('awaiting') : t('{latency_ms}ms', {
                    latency_ms: s.latency_ms
                  })}</span>
                </div>
              ))}
            </div>
            <div className="mt-3 flex justify-between text-xs text-muted"><span>{t('Tokens {tokens_out}', {
                tokens_out: (data.tokens_in + data.tokens_out).toLocaleString('en-US')
              })}</span><span>{t('Cost ${cost_usd}', {
                cost_usd: data.cost_usd.toFixed(4)
              })}</span><span>{(data.latency_ms / 1000).toFixed(2)}s</span></div>
            <div className="mt-1 text-[11px] text-muted">{t('Model: {model}', {
                model: data.model
              })}</div>
          </>
        )}
      </Card>
      <Card>
        <CardHead title={t('Guardrails')} />
        {['Entries must balance (Dr = Cr)', 'Closed periods are read-only', 'Writes need human approval', 'Untrusted text filtered', 'PII redacted before the model', 'Daily cost cap'].map((g) => (
          <div key={g} className="flex items-center gap-2 py-1 text-[12.5px]"><ShieldCheck className="h-3.5 w-3.5 text-good" />{tr(g)}</div>
        ))}
      </Card>
      {ev?.results?.length > 0 && (
        <Card>
          <CardHead title={t('Eval suite')} sub={t('provider: {provider}', {
            provider: ev.results[0].provider
          })} />
          {ev.results.map((r: any) => (
            <div key={r.suite} className="flex justify-between border-t border-dashed border-line py-2 text-[12.5px] first:border-0"><span className="capitalize">{r.suite.replace('_', ' ')}</span><b className="num font-semibold">{r.score}%</b></div>
          ))}
        </Card>
      )}
    </div>
  );
}

function Chat() {
  const params = useSearchParams();
  const [convId, setConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const { data: convs, refetch } = useApi<any>('/agent/conversations');
  const bottom = useRef<HTMLDivElement>(null);
  const asked = useRef(false);

  async function send(text: string) {
    if (!text.trim() || busy) return;
    setInput('');
    setBusy(true);
    setMessages((m) => [...m, { role: 'user', content: text, id: Date.now() }]);
    try {
      const r = await api<any>('/agent/chat', { method: 'POST', body: JSON.stringify({ message: text, conversation_id: convId }) });
      setConvId(r.conversation_id);
      setMessages((m) => [...m, r.message]);
      refetch();
    } catch (e: any) {
      setMessages((m) => [...m, { role: 'assistant', content: `⚠️ ${e.message}`, id: Date.now() }]);
    } finally {
      setBusy(false);
    }
  }
  async function open(id: number) {
    const r = await api<any>(`/agent/conversations/${id}`);
    setConvId(id);
    setMessages(r.messages);
  }
  useEffect(() => {
    const q = params.get('q');
    if (q && !asked.current) { asked.current = true; send(q); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params]);
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [messages, busy]);
  const lastRun = [...messages].reverse().find((m) => m.run_id)?.run_id;

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-[240px_minmax(0,1fr)_320px]">
      <div className="hidden xl:block">
        <button onClick={() => { setConvId(null); setMessages([]); }} className="mb-3 flex w-full items-center gap-2 rounded-xl bg-navy-900 px-3 py-2.5 text-[13px] font-semibold text-white"><MessageSquarePlus className="h-4 w-4" />{t('New chat')}</button>
        <div className="space-y-0.5">
          {convs?.conversations?.map((c: any) => (
            <button key={c.id} onClick={() => open(c.id)} className={cn('block w-full truncate rounded-lg px-3 py-2 text-start text-[12.5px]', c.id === convId ? 'bg-white font-semibold shadow-sm' : 'text-muted hover:bg-white')}>{tr(c.title)}</button>
          ))}
        </div>
      </div>
      <Card className="flex min-h-[calc(100vh-150px)] flex-col p-0">
        <div className="flex items-center gap-2 border-b border-line px-5 py-3">
          <Sparkles className="h-4 w-4 text-brand" /><b className="text-[14px] font-semibold">{t('Assistant')}</b>
          <span className="hidden text-xs text-muted md:inline">{t('· plans, calls 28 tools, every write goes to approval')}</span>
        </div>
        <div className="flex-1 space-y-5 overflow-y-auto px-4 py-5 md:px-6">
          {messages.length === 0 && !busy && (
            <div className="mx-auto max-w-xl pt-6 text-center">
              <div className="mx-auto mb-4 w-fit"><Logo size={44} /></div>
              <h2 className="text-lg font-semibold tracking-tight">{t('What should we work on?')}</h2>
              <p className="mt-1 text-sm text-muted">{t(
                'I can close the month, reconcile the bank, prepare VAT, chase overdue invoices and model decisions. I ask before changing your books.'
              )}</p>
              <div className="mt-5 flex flex-wrap justify-center gap-2">
                {SUGGESTIONS.map((s) => <button key={s} onClick={() => send(s)} className="rounded-full border border-line bg-white px-3 py-1.5 text-[12.5px] transition hover:border-brand hover:text-brand">{tr(s)}</button>)}
              </div>
            </div>
          )}
          <AnimatePresence initial={false}>
            {messages.map((m) => (
              <motion.div key={m.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ type: 'spring', duration: 0.45, bounce: 0.1 }}>
                {m.role === 'user' ? (
                  <div className="ms-auto w-fit max-w-[85%] rounded-[14px_14px_4px_14px] bg-navy-900 px-4 py-2.5 text-[13.5px] leading-relaxed text-white">{m.content}</div>
                ) : <AssistantMsg m={m} />}
              </motion.div>
            ))}
          </AnimatePresence>
          {busy && (
            <div className="flex items-center gap-3 text-[13px] text-muted">
              <Logo size={30} />
              <span className="flex items-center gap-2"><Loader2 className="h-4 w-4 animate-spin text-brand" />{t('Planning and calling tools…')}</span>
            </div>
          )}
          <div ref={bottom} />
        </div>
        {messages.length > 0 && (
          <div className="flex gap-2 overflow-x-auto px-4 pb-2 md:px-5">
            {SUGGESTIONS.slice(3, 7).map((s) => <button key={s} onClick={() => send(s)} className="shrink-0 rounded-full border border-line bg-white px-3 py-1 text-xs">{tr(s)}</button>)}
          </div>
        )}
        <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="sticky bottom-20 m-3 flex items-center gap-2 rounded-2xl border border-line bg-white px-4 py-2.5 shadow-[0_8px_24px_-14px_rgba(15,23,42,.25)] md:bottom-0 md:m-4">
          <input value={input} onChange={(e) => setInput(e.target.value)} placeholder={t('Ask RAYZA about your books…')} className="flex-1 bg-transparent text-sm outline-none" aria-label={t('Message')} />
          <button disabled={busy} className="grid h-9 w-9 place-items-center rounded-xl bg-navy-900 text-white disabled:opacity-50" aria-label={t('Send')}><ArrowRight className='h-4 w-4 rtl:-scale-x-100' /></button>
        </form>
      </Card>
      <div className="hidden xl:block"><Trace runId={lastRun} /></div>
    </div>
  );
}

export default function AssistantPage() {
  return <Suspense><Chat /></Suspense>;
}
