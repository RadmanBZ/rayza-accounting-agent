'use client';
import { CheckCircle2, Lock, Sparkles } from 'lucide-react';
import Link from 'next/link';
import { motion } from 'motion/react';
import { useState } from 'react';
import { Badge, Button, Card, CardHead, PageHeader, PageSkeleton, Status, Tabs } from '@/components/ui';
import { post, useAction, useApi } from '@/lib/api';
import { cn, time } from '@/lib/format';

export default function Close() {
  const [m, setM] = useState('11');
  const { data, isLoading } = useApi<any>(`/close?year=2026&month=${m}`);
  const lock = useAction(() => post('/close/lock', { year: 2026, month: +m }), { success: 'Period locked' });
  if (isLoading || !data) return <PageSkeleton />;
  const name = new Date(2026, +m - 1).toLocaleDateString('en-GB', { month: 'long' });
  return (
    <>
      <PageHeader title="Period close" sub="A live checklist computed from the books. The agent can run it end-to-end and asks before locking."
        actions={<Link href={`/assistant?q=${encodeURIComponent(`Close ${name}`)}`}><Button><Sparkles className="h-4 w-4" />Ask agent to close {name}</Button></Link>} />
      <div className="mb-4"><Tabs value={m} onChange={setM} items={['9', '10', '11', '12'].map((x) => ({ value: x, label: new Date(2026, +x - 1).toLocaleDateString('en-GB', { month: 'short' }) + ' 2026' }))} /></div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <Card>
          <CardHead title={`${name} 2026 close`} sub={`${data.done} of ${data.total} steps complete`} right={data.steps.at(-1).done ? <Badge tone="navy"><Lock className="h-3 w-3" />Locked</Badge> : <Button size="sm" loading={lock.isPending} onClick={() => lock.mutate(undefined)}><Lock className="h-3.5 w-3.5" />Lock period</Button>} />
          <div className="mb-5 h-2.5 overflow-hidden rounded-full bg-slate-100"><motion.div initial={{ width: 0 }} animate={{ width: `${(data.done / data.total) * 100}%` }} transition={{ duration: 0.8 }} className="h-full rounded-full bg-gradient-to-r from-brand to-sky" /></div>
          {data.steps.map((s: any, i: number) => (
            <motion.div key={s.key} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.05 }} className="flex items-center gap-3 border-t border-line py-3 first:border-0">
              <span className={cn('grid h-7 w-7 shrink-0 place-items-center rounded-full text-xs font-bold', s.done ? 'bg-good text-white' : 'bg-slate-100 text-muted')}>{s.done ? <CheckCircle2 className="h-4 w-4" /> : i + 1}</span>
              <div className="min-w-0 flex-1"><div className="text-[13.5px] font-medium">{s.label}</div><div className="text-xs text-muted">{s.detail}</div></div>
              <span className="hidden font-mono text-[11px] text-muted md:inline">{s.tool}</span>
            </motion.div>
          ))}
        </Card>
        <Card>
          <CardHead title="Periods" />
          {data.periods.map((p: any) => <div key={p.period} className="flex items-center gap-2 border-t border-line py-2 text-[13px] first:border-0"><span className="font-mono text-xs">{p.period}</span><Status value={p.status} /><span className="ml-auto truncate text-xs text-muted">{p.closed_by ? `${p.closed_by} · ${time(p.closed_at)}` : ''}</span></div>)}
        </Card>
      </div>
    </>
  );
}
