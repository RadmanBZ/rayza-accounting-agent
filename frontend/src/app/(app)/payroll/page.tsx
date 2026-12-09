'use client';
import { Badge, Button, Card, CardHead, DataTable, Kpi, Money, PageHeader, PageSkeleton } from '@/components/ui';
import { post, useAction, useApi } from '@/lib/api';
import { t, tr } from '@/lib/i18n';

export default function Payroll() {
  const { data, isLoading } = useApi<any>('/payroll');
  const run = useAction(() => post('/payroll/run', { year: 2026, month: 12 }), { success: (r: any) => t('December payroll posted, net {net}', { net: r.net.toFixed(3) }) });
  if (isLoading) return <PageSkeleton />;
  const g = data.employees.reduce((s: number, e: any) => s + e.gross, 0);
  const er = data.employees.reduce((s: number, e: any) => s + e.employer_contrib + e.eosb, 0);
  return (
    <>
      <PageHeader title={t('Payroll')} sub={t('Oman SPF contributions, expat end-of-service accrual, WPS-ready net pay.')} actions={<Button loading={run.isPending} onClick={() => run.mutate(undefined)}>{t('Run December payroll')}</Button>} />
      <div className="mb-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Kpi label={t('Monthly gross')} value={g} delta={t('{length} employees', {
          length: data.employees.length
        })} deltaTone="blue" />
        <Kpi label={t('Net pay')} value={data.employees.reduce((s: number, e: any) => s + e.net, 0)} />
        <Kpi label={t('Employer cost on top')} value={er} note={t('SPF + EOSB')} />
        <Kpi label={t('Omanisation')} value={(data.employees.filter((e: any) => e.nationality === 'omani').length / data.employees.length) * 100} currency="%" />
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,2.3fr)_minmax(0,1fr)]">
        <Card>
          <CardHead title={t('Employees')} sub={t('Contributions on wages capped at OMR 3,000')} />
          <DataTable rows={data.employees} dense cols={[
            { key: 'n', label: t('Employee'), render: (e: any) => <div><span className="flex items-center gap-2"><b className="font-semibold">{tr(e.name)}</b><Badge tone={e.nationality === 'omani' ? 'green' : 'gray'}>{e.nationality}</Badge></span><div className="text-[11.5px] text-muted">{e.position} · {e.department}</div></div> },
            
            { key: 'g', label: t('Gross'), align: 'right', render: (e: any) => <Money value={e.gross} /> },
            { key: 'ee', label: t('Emp. SPF'), align: 'right', render: (e: any) => <Money value={e.employee_contrib} /> },
            { key: 'er', label: t('Employer'), align: 'right', render: (e: any) => <Money value={e.employer_contrib + e.eosb} /> },
            { key: 'net', label: t('Net'), align: 'right', render: (e: any) => <Money value={e.net} className="font-semibold" /> },
          ]} mobile={(e: any) => <div className="flex items-center gap-3"><div className="min-w-0 flex-1"><div className="text-[13px] font-semibold">{tr(e.name)}</div><div className="text-xs text-muted">{e.position} · {e.nationality}</div></div><Money value={e.net} className="text-[13px] font-semibold" /></div>} />
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHead title={t('Contribution rates')} sub={t('Configuration, not code')} />
            {Object.entries(data.rates).map(([k, v]: any) => <div key={k} className="flex justify-between border-t border-line py-2 text-[13px] first:border-0"><span className="capitalize">{k}</span><span>{t('Employee {employee}% · Employer {employer}%', {
                employee: v.employee,
                employer: v.employer
              })}</span></div>)}
          </Card>
          <Card>
            <CardHead title={t('Payroll runs')} />
            {data.runs.map((r: any) => <div key={r.id} className="flex items-center gap-2 border-t border-line py-2 text-[13px] first:border-0"><span className="font-mono text-xs">{r.period}</span><Badge tone="green">{tr(r.status)}</Badge><span className="ms-auto"><Money value={r.net} className="font-semibold" /></span></div>)}
          </Card>
        </div>
      </div>
    </>
  );
}
