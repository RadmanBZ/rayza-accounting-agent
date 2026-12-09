'use client';
import { FileCheck2 } from 'lucide-react';
import { useState } from 'react';
import { StackBars } from '@/components/charts';
import { Badge, Button, Card, CardHead, DataTable, Kpi, Money, PageHeader, PageSkeleton, Tabs } from '@/components/ui';
import { useApi } from '@/lib/api';
import { day } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

export default function Tax() {
  const [q, setQ] = useState('4');
  const { data, isLoading } = useApi<any>(`/tax/vat-return?year=2026&quarter=${q}`);
  const { data: codes } = useApi<any>('/tax/codes');
  return (
    <>
      <PageHeader title={t('VAT & tax')} sub={t('Oman VAT return built from tax-coded ledger lines. Standard rate 5%.')} actions={<Button variant="ghost" onClick={() => window.print()}><FileCheck2 className="h-4 w-4" />{t('Export return')}</Button>} />
      <div className="mb-4"><Tabs value={q} onChange={setQ} items={['1', '2', '3', '4'].map((x) => ({ value: x, label: `Q${x} 2026` }))} /></div>
      {isLoading || !data ? <PageSkeleton /> : (
        <>
          <div className="mb-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
            <Kpi label={t('Output VAT')} value={data.output_vat} /><Kpi label={t('Input VAT')} value={data.input_vat} />
            <Kpi label={t('Net payable')} value={data.net_payable} delta={data.net_payable < 0 ? t('Refund position') : t('Payable')} deltaTone={data.net_payable < 0 ? 'green' : 'amber'} />
            <Card className="p-4 md:p-5"><div className="text-[12.5px] font-medium text-muted">{t('Filing & payment due')}</div><div className="mt-2 text-lg font-semibold tracking-tight md:text-[24px]">{day(data.due_date)}</div><div className="mt-1.5 text-xs text-muted">{t('VAT no. {vat_number}', {
                vat_number: data.vat_number
              })}</div></Card>
          </div>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
            <Card>
              <CardHead title={t('VAT return boxes')} sub={`${day(data.period.start)} – ${day(data.period.end)}`} />
              <DataTable rows={data.boxes} dense cols={[
                { key: 'b', label: t('Box'), render: (b: any) => <Badge tone="navy">{b.box}</Badge> },
                { key: 'l', label: t('Description'), render: (b: any) => b.label },
                { key: 'n', label: t('Value'), align: 'right', render: (b: any) => <Money value={b.net} /> },
                { key: 'v', label: t('VAT'), align: 'right', render: (b: any) => <Money value={b.vat} className="font-semibold" /> },
              ]} mobile={(b: any) => <div className="flex items-center gap-3"><Badge tone="navy">{b.box}</Badge><span className="flex-1 text-[13px]">{tr(b.label)}</span><Money value={b.vat} className="text-[13px] font-semibold" /></div>} />
              <div className="mt-3 flex justify-between rounded-xl bg-slate-50 px-4 py-3 text-[13px] font-semibold"><span>{t('Net VAT due')}</span><Money value={data.net_payable} currency="OMR" /></div>
            </Card>
            <div className="space-y-4">
              <Card><CardHead title={t('Last quarters')} /><StackBars data={data.history} keys={[{ key: 'output', label: t('Output'), color: '#2f5bea' }, { key: 'input', label: t('Input'), color: '#c7d4fb' }]} /></Card>
              <Card>
                <CardHead title={t('Tax codes')} />
                {codes?.codes?.map((c: any) => <div key={c.code} className="flex items-center gap-2 border-t border-line py-2 text-[12.5px] first:border-0"><Badge tone="gray">{c.code}</Badge><span className="flex-1">{tr(c.name)}</span><span className="text-muted">{c.rate}% · {c.sales_box ?? '—'}/{c.purchase_box ?? '—'}</span></div>)}
              </Card>
            </div>
          </div>
        </>
      )}
    </>
  );
}
