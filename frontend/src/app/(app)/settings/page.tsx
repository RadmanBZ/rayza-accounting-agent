'use client';
import { Brain, Mail, Play, Shield, Trash2, Zap } from 'lucide-react';
import { useState } from 'react';
import { Badge, Button, Card, CardHead, Field, PageHeader, PageSkeleton, inputCls } from '@/components/ui';
import { api, post, useAction, useApi } from '@/lib/api';
import { cn, time } from '@/lib/format';

function Toggle({ on, onChange }: { on: boolean; onChange: (v: boolean) => void }) {
  return (
    <button onClick={() => onChange(!on)} className={cn('relative h-6 w-11 rounded-full transition', on ? 'bg-brand' : 'bg-slate-200')} aria-pressed={on}>
      <span className={cn('absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all', on ? 'left-[22px]' : 'left-0.5')} />
    </button>
  );
}

export default function Settings() {
  const { data: s, isLoading } = useApi<any>('/settings');
  const { data: mem } = useApi<any>('/memory');
  const { data: autos } = useApi<any>('/automations');
  const { data: outbox } = useApi<any>('/outbox');
  const [draft, setPolicy] = useState<any>(null);
  const [fact, setFact] = useState({ key: '', value: '' });
  const policy = draft ?? (s ? { auto_approve: s.auto_approve, auto_approve_limit: s.auto_approve_limit, min_cash_buffer: s.min_cash_buffer } : null);
  const save = useAction(() => api('/settings', { method: 'PATCH', body: JSON.stringify(policy) }), { success: 'Agent policy saved (audited)' });
  const addFact = useAction(() => post('/memory', fact), { success: 'Saved to memory' });
  const delFact = useAction((id: number) => api(`/memory/${id}`, { method: 'DELETE' }), { success: 'Forgotten' });
  const toggle = useAction(({ id, enabled }: any) => api(`/automations/${id}`, { method: 'PATCH', body: JSON.stringify({ enabled }) }));
  const runNow = useAction(() => post('/automations/run'), { success: (r: any) => `Automations ran: ${r.approvals.length} new proposals` });
  if (isLoading || !policy) return <PageSkeleton />;
  return (
    <>
      <PageHeader title="Settings & memory" sub={`${s.name} · VAT ${s.vat_number} · ${s.currency} · your role: ${s.role}`} />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card>
          <CardHead title={<span className="flex items-center gap-2"><Shield className="h-4 w-4 text-brand" />Agent policy</span>} sub="Controls what the agent may do without a human" />
          <div className="flex items-center justify-between border-b border-line py-3"><div><div className="text-[13.5px] font-medium">Auto-approve small medium-risk actions</div><div className="text-xs text-muted">High-risk actions (payroll, period lock) always need approval</div></div><Toggle on={policy.auto_approve} onChange={(v) => setPolicy({ ...policy, auto_approve: v })} /></div>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <Field label="Auto-approve limit (OMR)"><input className={inputCls} value={policy.auto_approve_limit} onChange={(e) => setPolicy({ ...policy, auto_approve_limit: +e.target.value })} /></Field>
            <Field label="Minimum cash buffer (OMR)"><input className={inputCls} value={policy.min_cash_buffer} onChange={(e) => setPolicy({ ...policy, min_cash_buffer: +e.target.value })} /></Field>
          </div>
          <Button className="mt-4" loading={save.isPending} onClick={() => save.mutate(undefined)}>Save policy</Button>
        </Card>
        <Card>
          <CardHead title={<span className="flex items-center gap-2"><Brain className="h-4 w-4 text-brand" />Company memory</span>} sub="Facts the agent reads on every run" />
          {mem?.facts?.map((f: any) => (
            <div key={f.id} className="flex items-start gap-2 border-t border-line py-2.5 text-[13px] first:border-0">
              <span className="font-mono text-[11.5px] text-brand">{f.key}</span><span className="flex-1">{f.value}</span>
              <button onClick={() => delFact.mutate(f.id)} className="text-muted hover:text-bad" aria-label="Forget"><Trash2 className="h-3.5 w-3.5" /></button>
            </div>
          ))}
          <div className="mt-3 grid grid-cols-[1fr_2fr_auto] gap-2">
            <input className={inputCls} placeholder="key" value={fact.key} onChange={(e) => setFact({ ...fact, key: e.target.value })} />
            <input className={inputCls} placeholder="e.g. Always CC the CFO on reminders" value={fact.value} onChange={(e) => setFact({ ...fact, value: e.target.value })} />
            <Button onClick={() => addFact.mutate(undefined, { onSuccess: () => setFact({ key: '', value: '' }) })}>Add</Button>
          </div>
        </Card>
        <Card>
          <CardHead title={<span className="flex items-center gap-2"><Zap className="h-4 w-4 text-brand" />Automations</span>} sub="Scheduled agent work; writes become proposals" right={<Button size="sm" variant="soft" loading={runNow.isPending} onClick={() => runNow.mutate(undefined)}><Play className="h-3.5 w-3.5" />Run now</Button>} />
          {autos?.automations?.map((a: any) => (
            <div key={a.id} className="flex items-center gap-3 border-t border-line py-3 first:border-0">
              <div className="min-w-0 flex-1"><div className="text-[13.5px] font-medium">{a.name}</div><div className="text-xs text-muted">{a.schedule} · last run {a.last_run_at ? time(a.last_run_at) : 'never'}</div></div>
              <Toggle on={a.enabled} onChange={(v) => toggle.mutate({ id: a.id, enabled: v })} />
            </div>
          ))}
        </Card>
        <Card>
          <CardHead title={<span className="flex items-center gap-2"><Mail className="h-4 w-4 text-brand" />Outbox</span>} sub="Emails queued by approved agent actions" right={<Badge>{outbox?.messages?.length ?? 0}</Badge>} />
          {outbox?.messages?.length ? outbox.messages.slice(0, 6).map((m: any) => (
            <div key={m.id} className="border-t border-line py-2.5 text-[13px] first:border-0"><div className="flex"><b className="font-semibold">{m.subject}</b><span className="ml-auto text-xs text-muted">{time(m.created_at)}</span></div><div className="text-xs text-muted">to {m.to}</div></div>
          )) : <p className="text-sm text-muted">Nothing sent yet. Approve a reminder proposal to see it here.</p>}
        </Card>
      </div>
    </>
  );
}
