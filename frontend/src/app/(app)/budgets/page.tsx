'use client';
import { Badge, Card, CardHead, DataTable, Money, PageHeader, PageSkeleton } from '@/components/ui';
import { useApi } from '@/lib/api';
import { cn } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

export default function Budgets() {
  const { data, isLoading } = useApi<any>('/reports/budget?year=2026&month=11');
  if (isLoading) return <PageSkeleton />;
  return (
    <>
      <PageHeader title={t('Budgets')} sub={t(
        'Budget vs actual, January – November {year}. Ask the assistant to explain any variance.',
        {
          year: data.year
        }
      )} />
      <Card>
        <CardHead title={t('Year to date')} />
        <DataTable rows={data.rows} cols={[
          { key: 'a', label: t('Account'), render: (r: any) => <span><span className="me-2 font-mono text-xs text-muted">{r.code}</span>{tr(r.name)}</span> },
          { key: 'b', label: t('Budget'), align: 'right', render: (r: any) => <Money value={r.budget} /> },
          { key: 'ac', label: t('Actual'), align: 'right', render: (r: any) => <Money value={r.actual} className="font-semibold" /> },
          { key: 'bar', label: t('Used'), render: (r: any) => (
            <div className="flex items-center gap-2"><div className="h-2 w-32 overflow-hidden rounded-full bg-slate-100"><div className={cn('h-full rounded-full', r.favourable ? 'bg-good' : 'bg-bad')} style={{ width: `${Math.min(100, (r.actual / r.budget) * 100)}%` }} /></div><span className="text-xs text-muted">{Math.round((r.actual / r.budget) * 100)}%</span></div>
          ) },
          { key: 'v', label: t('Variance'), align: 'right', render: (r: any) => <Badge tone={r.favourable ? 'green' : 'red'}>{r.variance_pct > 0 ? '+' : ''}{r.variance_pct}%</Badge> },
        ]} mobile={(r: any) => <div className="flex items-center gap-3"><div className="min-w-0 flex-1"><div className="text-[13px] font-medium">{tr(r.name)}</div><div className="text-xs text-muted">{t('Budget')} <Money value={r.budget} /></div></div><div className="text-end"><Money value={r.actual} className="text-[13px] font-semibold" /><div><Badge tone={r.favourable ? 'green' : 'red'}>{r.variance_pct}%</Badge></div></div></div>} />
      </Card>
    </>
  );
}
