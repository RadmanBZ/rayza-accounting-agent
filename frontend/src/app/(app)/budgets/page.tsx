'use client';
import { Badge, Card, CardHead, DataTable, Money, PageHeader, PageSkeleton } from '@/components/ui';
import { useApi } from '@/lib/api';
import { cn } from '@/lib/format';

export default function Budgets() {
  const { data, isLoading } = useApi<any>('/reports/budget?year=2026&month=11');
  if (isLoading) return <PageSkeleton />;
  return (
    <>
      <PageHeader title="Budgets" sub={`Budget vs actual, January – November ${data.year}. Ask the assistant to explain any variance.`} />
      <Card>
        <CardHead title="Year to date" />
        <DataTable rows={data.rows} cols={[
          { key: 'a', label: 'Account', render: (r: any) => <span><span className="mr-2 font-mono text-xs text-muted">{r.code}</span>{r.name}</span> },
          { key: 'b', label: 'Budget', align: 'right', render: (r: any) => <Money value={r.budget} /> },
          { key: 'ac', label: 'Actual', align: 'right', render: (r: any) => <Money value={r.actual} className="font-semibold" /> },
          { key: 'bar', label: 'Used', render: (r: any) => (
            <div className="flex items-center gap-2"><div className="h-2 w-32 overflow-hidden rounded-full bg-slate-100"><div className={cn('h-full rounded-full', r.favourable ? 'bg-good' : 'bg-bad')} style={{ width: `${Math.min(100, (r.actual / r.budget) * 100)}%` }} /></div><span className="text-xs text-muted">{Math.round((r.actual / r.budget) * 100)}%</span></div>
          ) },
          { key: 'v', label: 'Variance', align: 'right', render: (r: any) => <Badge tone={r.favourable ? 'green' : 'red'}>{r.variance_pct > 0 ? '+' : ''}{r.variance_pct}%</Badge> },
        ]} mobile={(r: any) => <div className="flex items-center gap-3"><div className="min-w-0 flex-1"><div className="text-[13px] font-medium">{r.name}</div><div className="text-xs text-muted">Budget <Money value={r.budget} /></div></div><div className="text-right"><Money value={r.actual} className="text-[13px] font-semibold" /><div><Badge tone={r.favourable ? 'green' : 'red'}>{r.variance_pct}%</Badge></div></div></div>} />
      </Card>
    </>
  );
}
