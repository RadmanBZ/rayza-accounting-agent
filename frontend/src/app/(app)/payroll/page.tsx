'use client';
import { Badge, Button, Card, CardHead, DataTable, Kpi, Money, PageHeader, PageSkeleton } from '@/components/ui';
import { post, useAction, useApi } from '@/lib/api';

export default function Payroll() {
  const { data, isLoading } = useApi<any>('/payroll');
  const run = useAction(() => post('/payroll/run', { year: 2026, month: 12 }), { success: (r: any) => `December payroll posted, net ${r.net.toFixed(3)}` });
  if (isLoading) return <PageSkeleton />;
  const g = data.employees.reduce((s: number, e: any) => s + e.gross, 0);
  const er = data.employees.reduce((s: number, e: any) => s + e.employer_contrib + e.eosb, 0);
  return (
    <>
      <PageHeader title="Payroll" sub="Oman SPF contributions, expat end-of-service accrual, WPS-ready net pay." actions={<Button loading={run.isPending} onClick={() => run.mutate(undefined)}>Run December payroll</Button>} />
      <div className="mb-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Kpi label="Monthly gross" value={g} delta={`${data.employees.length} employees`} deltaTone="blue" />
        <Kpi label="Net pay" value={data.employees.reduce((s: number, e: any) => s + e.net, 0)} />
        <Kpi label="Employer cost on top" value={er} note="SPF + EOSB" />
        <Kpi label="Omanisation" value={(data.employees.filter((e: any) => e.nationality === 'omani').length / data.employees.length) * 100} currency="%" />
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,2.3fr)_minmax(0,1fr)]">
        <Card>
          <CardHead title="Employees" sub="Contributions on wages capped at OMR 3,000" />
          <DataTable rows={data.employees} dense cols={[
            { key: 'n', label: 'Employee', render: (e: any) => <div><span className="flex items-center gap-2"><b className="font-semibold">{e.name}</b><Badge tone={e.nationality === 'omani' ? 'green' : 'gray'}>{e.nationality}</Badge></span><div className="text-[11.5px] text-muted">{e.position} · {e.department}</div></div> },
            
            { key: 'g', label: 'Gross', align: 'right', render: (e: any) => <Money value={e.gross} /> },
            { key: 'ee', label: 'Emp. SPF', align: 'right', render: (e: any) => <Money value={e.employee_contrib} /> },
            { key: 'er', label: 'Employer', align: 'right', render: (e: any) => <Money value={e.employer_contrib + e.eosb} /> },
            { key: 'net', label: 'Net', align: 'right', render: (e: any) => <Money value={e.net} className="font-semibold" /> },
          ]} mobile={(e: any) => <div className="flex items-center gap-3"><div className="min-w-0 flex-1"><div className="text-[13px] font-semibold">{e.name}</div><div className="text-xs text-muted">{e.position} · {e.nationality}</div></div><Money value={e.net} className="text-[13px] font-semibold" /></div>} />
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHead title="Contribution rates" sub="Configuration, not code" />
            {Object.entries(data.rates).map(([k, v]: any) => <div key={k} className="flex justify-between border-t border-line py-2 text-[13px] first:border-0"><span className="capitalize">{k}</span><span>Employee {v.employee}% · Employer {v.employer}%</span></div>)}
          </Card>
          <Card>
            <CardHead title="Payroll runs" />
            {data.runs.map((r: any) => <div key={r.id} className="flex items-center gap-2 border-t border-line py-2 text-[13px] first:border-0"><span className="font-mono text-xs">{r.period}</span><Badge tone="green">{r.status}</Badge><span className="ml-auto"><Money value={r.net} className="font-semibold" /></span></div>)}
          </Card>
        </div>
      </div>
    </>
  );
}
