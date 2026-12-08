'use client';
import { useState } from 'react';
import { Badge, Button, Card, DataTable, Field, Kpi, Money, PageHeader, PageSkeleton, Sheet, inputCls } from '@/components/ui';
import { post, useAction, useApi } from '@/lib/api';
import { day } from '@/lib/format';

export default function Assets() {
  const { data, isLoading } = useApi<any>('/assets');
  const run = useAction(() => post('/assets/depreciation', { year: 2026, month: 12 }), { success: (r: any) => (r.posted ? `Posted ${r.entry}: ${r.total.toFixed(3)}` : 'Nothing to depreciate') });
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ name: '', category: 'it', cost: '', salvage_value: '0', useful_life_months: '36', acquired_on: '2026-12-01', asset_account_code: '1510' });
  const create = useAction(() => post('/assets', { ...f, cost: +f.cost, salvage_value: +f.salvage_value, useful_life_months: +f.useful_life_months }), { success: 'Asset registered' });
  if (isLoading) return <PageSkeleton />;
  const cost = data.assets.reduce((s: number, a: any) => s + a.cost, 0), nbv = data.assets.reduce((s: number, a: any) => s + a.nbv, 0);
  return (
    <>
      <PageHeader title="Fixed assets" sub="IAS 16 register with straight-line depreciation posted monthly." actions={<><Button variant="ghost" onClick={() => setOpen(true)}>+ Register asset</Button><Button loading={run.isPending} onClick={() => run.mutate(undefined)}>Run December depreciation</Button></>} />
      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-3">
        <Kpi label="Cost" value={cost} /><Kpi label="Net book value" value={nbv} /><Kpi label="Monthly charge" value={data.assets.reduce((s: number, a: any) => s + a.monthly, 0)} />
      </div>
      <Card>
        <DataTable rows={data.assets} cols={[
          { key: 'n', label: 'Asset', render: (a: any) => <b className="font-semibold">{a.name}</b> },
          { key: 'c', label: 'Category', render: (a: any) => <Badge tone="gray">{a.category}</Badge> },
          { key: 'd', label: 'Acquired', render: (a: any) => day(a.acquired_on) },
          { key: 'l', label: 'Life', render: (a: any) => `${a.life_months} m` },
          { key: 'cost', label: 'Cost', align: 'right', render: (a: any) => <Money value={a.cost} /> },
          { key: 'p', label: 'Depreciated', render: (a: any) => (
            <div className="flex items-center gap-2"><div className="h-2 w-28 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-gradient-to-r from-brand to-sky" style={{ width: `${(a.accumulated / (a.cost - a.salvage)) * 100}%` }} /></div><span className="text-xs text-muted">{Math.round((a.accumulated / (a.cost - a.salvage)) * 100)}%</span></div>
          ) },
          { key: 'nbv', label: 'NBV', align: 'right', render: (a: any) => <Money value={a.nbv} className="font-semibold" /> },
        ]} mobile={(a: any) => (
          <div className="flex items-center gap-3"><div className="min-w-0 flex-1"><div className="text-[13px] font-semibold">{a.name}</div><div className="text-xs text-muted">{a.category} · {a.life_months} months · {Math.round((a.accumulated / (a.cost - a.salvage)) * 100)}% used</div></div><Money value={a.nbv} className="text-[13px] font-semibold" /></div>
        )} />
      </Card>
      <Sheet open={open} onClose={() => setOpen(false)} title="Register asset">
        <div className="grid grid-cols-2 gap-3">
          <div className="col-span-2"><Field label="Name"><input className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field></div>
          <Field label="Cost (OMR)"><input className={inputCls} value={f.cost} onChange={(e) => setF({ ...f, cost: e.target.value })} /></Field>
          <Field label="Residual value"><input className={inputCls} value={f.salvage_value} onChange={(e) => setF({ ...f, salvage_value: e.target.value })} /></Field>
          <Field label="Useful life (months)"><input className={inputCls} value={f.useful_life_months} onChange={(e) => setF({ ...f, useful_life_months: e.target.value })} /></Field>
          <Field label="Acquired"><input type="date" className={inputCls} value={f.acquired_on} onChange={(e) => setF({ ...f, acquired_on: e.target.value })} /></Field>
          <Field label="Category"><select className={inputCls} value={f.category} onChange={(e) => setF({ ...f, category: e.target.value, asset_account_code: e.target.value === 'vehicles' ? '1500' : e.target.value === 'furniture' ? '1520' : '1510' })}><option value="it">IT equipment</option><option value="vehicles">Vehicles</option><option value="furniture">Furniture</option></select></Field>
        </div>
        <Button className="mt-4 w-full" loading={create.isPending} onClick={() => create.mutate(undefined, { onSuccess: () => setOpen(false) })}>Register</Button>
      </Sheet>
    </>
  );
}
