'use client';
import { Activity, Bot, Coins, Gauge, Timer } from 'lucide-react';
import { useSearchParams } from 'next/navigation';
import { Suspense, useState } from 'react';
import { Badge, Card, CardHead, DataTable, PageHeader, PageSkeleton, Sheet, Status } from '@/components/ui';
import { useApi } from '@/lib/api';
import { cn, time } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

const kindColor: Record<string, string> = { llm: 'bg-brand', tool: 'bg-good', guardrail: 'bg-bad', approval: 'bg-warn' };

function Traces() {
  const params = useSearchParams();
  const { data, isLoading } = useApi<any>('/agent/runs');
  const { data: ev } = useApi<any>('/evals');
  const [picked, setSel] = useState<number | null | undefined>(undefined);
  const fromUrl = params.get('run');
  const sel = picked === undefined ? (fromUrl ? +fromUrl : null) : picked;
  const { data: run } = useApi<any>(sel ? `/agent/runs/${sel}` : null);
  if (isLoading) return <PageSkeleton />;
  const s = data.stats;
  return (
    <>
      <PageHeader title={t('Traces & evals')} sub={t(
        'Every agent run is recorded step by step. Evals run on fixed datasets and report real numbers.'
      )} />
      <div className="mb-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
        {[[Activity, t('Runs'), s.runs.toLocaleString('en-US')], [Coins, t('Total cost'), `$${s.cost_usd.toFixed(4)}`], [Timer, t('Avg latency'), `${s.avg_latency_ms} ms`], [Gauge, t('Tokens'), s.tokens.toLocaleString('en-US')]].map(([I, l, v]: any) => (
          <Card key={l} className="p-4"><div className="flex items-center gap-2 text-[12.5px] text-muted"><span className="grid h-6 w-6 place-items-center rounded-lg bg-brand-soft text-brand"><I className="h-3.5 w-3.5" /></span>{l}</div><div className="num mt-2 text-xl font-semibold">{v}</div></Card>
        ))}
      </div>
      {ev?.results?.length > 0 && (
        <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          {ev.results.map((r: any) => (
            <Card key={r.suite} className="p-4">
              <div className="flex items-center"><span className="text-[12.5px] font-semibold capitalize">{r.suite.replace('_', ' ')}</span><Badge tone="gray" className="ms-auto">{r.provider}</Badge></div>
              <div className="num mt-2 text-2xl font-semibold">{r.score}%</div>
              <div className="text-xs text-muted">{t('{passed}/{cases} cases', {
                  passed: r.passed,
                  cases: r.cases
                })}</div>
              <div className="mt-2 space-y-0.5 text-[11px] text-muted">{Object.entries(r.details).filter(([, v]) => typeof v === 'number').map(([k, v]: any) => <div key={k}>{k.replace(/_/g, ' ')}: <b className="text-ink">{v}</b></div>)}</div>
            </Card>
          ))}
        </div>
      )}
      <Card>
        <CardHead title={t('Agent runs')} />
        <DataTable rows={data.runs} onRow={(r: any) => setSel(r.id)} cols={[
          { key: 'i', label: '#', render: (r: any) => <span className="font-mono text-xs">{r.id}</span> },
          { key: 't', label: t('Trigger'), render: (r: any) => <Badge tone={r.trigger === 'automation' ? 'navy' : 'blue'}>{r.trigger}</Badge> },
          { key: 'p', label: t('Prompt'), render: (r: any) => <span className="line-clamp-1 max-w-sm">{r.prompt}</span> },
          { key: 's', label: t('Status'), render: (r: any) => <Status value={tr(r.status)} /> },
          { key: 'st', label: t('Steps'), align: 'right', render: (r: any) => r.steps },
          { key: 'tk', label: t('Tokens'), align: 'right', render: (r: any) => r.tokens.toLocaleString('en-US') },
          { key: 'l', label: t('Latency'), align: 'right', render: (r: any) => `${r.latency_ms} ms` },
          { key: 'w', label: t('When'), render: (r: any) => <span className="text-xs text-muted">{time(r.created_at)}</span> },
        ]} mobile={(r: any) => <div className="flex items-center gap-3"><Bot className="h-4 w-4 text-brand" /><div className="min-w-0 flex-1"><div className="truncate text-[13px] font-medium">{r.prompt}</div><div className="text-xs text-muted">{t('{steps} steps · {latency_ms} ms', {
            steps: r.steps,
            latency_ms: r.latency_ms
          })}</div></div><Status value={tr(r.status)} /></div>} />
      </Card>
      <Sheet open={!!sel} onClose={() => setSel(null)} title={run ? t('Run #{id}', {
        id: run.id
      }) : t('Loading…')} wide>
        {run && (
          <>
            <p className="mb-3 rounded-xl bg-slate-50 p-3 text-[13px]">{run.prompt}</p>
            <div className="mb-4 flex flex-wrap gap-2 text-xs"><Status value={tr(run.status)} /><Badge tone="gray">{run.model}</Badge><Badge tone="gray">{t('{v} tokens', {
                v: run.tokens_in + run.tokens_out
              })}</Badge><Badge tone="gray">${run.cost_usd.toFixed(5)}</Badge><Badge tone="gray">{t('{latency_ms} ms', {
                latency_ms: run.latency_ms
              })}</Badge></div>
            <div className="space-y-2">
              {run.steps.map((st: any) => (
                <details key={st.idx} className="group rounded-xl border border-line p-3">
                  <summary className="flex cursor-pointer list-none items-center gap-2.5 text-[13px]">
                    <span className={cn('h-2.5 w-2.5 rounded-full', st.status === 'blocked' ? 'bg-bad' : st.status === 'pending' ? 'bg-warn' : kindColor[st.kind])} />
                    <span className="w-16 text-[11px] uppercase text-muted">{tr(st.kind)}</span><span className="font-mono text-[12px]">{tr(st.name)}</span>
                    <span className="ms-auto text-xs text-muted">{t('{latency_ms} ms', {
                        latency_ms: st.latency_ms
                      })}</span><Status value={tr(st.status)} />
                  </summary>
                  <pre className="mt-2 max-h-64 overflow-auto rounded-lg bg-navy-950 p-3 font-mono text-[11px] leading-relaxed text-[#c9d3ea]">{JSON.stringify({ input: st.input, output: st.output }, null, 2)}</pre>
                </details>
              ))}
            </div>
            {run.answer && <p className="mt-4 whitespace-pre-wrap text-[13px]">{run.answer}</p>}
          </>
        )}
      </Sheet>
    </>
  );
}

export default function Page() { return <Suspense><Traces /></Suspense>; }
