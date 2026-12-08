'use client';
import { Plus, Trash2 } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Badge, Button, Card, DataTable, Field, Kpi, Money, PageHeader, PageSkeleton, Sheet, Status, Tabs, inputCls } from '@/components/ui';
import { post, useAction, useApi } from '@/lib/api';
import { day } from '@/lib/format';

export function InvoiceList({ kind }: { kind: 'sales' | 'purchase' }) {
  const router = useRouter();
  const [status, setStatus] = useState<'all' | 'open' | 'overdue' | 'paid'>('all');
  const [q, setQ] = useState('');
  const { data, isLoading } = useApi<any>(`/invoices?kind=${kind}&status=${status}&q=${encodeURIComponent(q)}`);
  const { data: over } = useApi<any>(`/invoices?kind=${kind}&status=overdue`);
  const { data: open } = useApi<any>(`/invoices?kind=${kind}&status=open`);
  const [create, setCreate] = useState(false);
  const sales = kind === 'sales';
  return (
    <>
      <PageHeader title={sales ? 'Invoices' : 'Bills & expenses'} sub={sales ? 'Tax invoices with Oman VAT, multi-currency, payments and reminders.' : 'Vendor bills with input VAT and reverse charge.'}
        actions={<Button onClick={() => setCreate(true)}>+ New {sales ? 'invoice' : 'bill'}</Button>} />
      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-3">
        <Kpi label={sales ? 'Outstanding' : 'Payable'} value={open?.sum_balance ?? 0} delta={`${open?.total ?? 0} open`} deltaTone="blue" />
        <Kpi label="Overdue" value={over?.sum_balance ?? 0} delta={`${over?.total ?? 0} documents`} deltaTone="red" />
        <div className="hidden md:block"><Kpi label="Listed total" value={data?.sum_total ?? 0} delta={`${data?.total ?? 0} documents`} deltaTone="gray" /></div>
      </div>
      <div className="mb-4 flex flex-wrap gap-3">
        <Tabs value={status} onChange={setStatus} items={[{ value: 'all', label: 'All' }, { value: 'open', label: 'Open' }, { value: 'overdue', label: 'Overdue', count: over?.total }, { value: 'paid', label: 'Paid' }]} />
        <input placeholder="Search number or contact" className={`${inputCls} md:w-72`} value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {isLoading ? <PageSkeleton /> : (
        <Card>
          <DataTable rows={data.invoices} onRow={(r: any) => router.push(`/invoices/${r.id}`)} cols={[
            { key: 'n', label: 'Number', render: (r: any) => <span className="font-mono text-xs font-semibold">{r.number}</span> },
            { key: 'c', label: sales ? 'Customer' : 'Vendor', render: (r: any) => <span className="line-clamp-1">{r.contact}</span> },
            { key: 'i', label: 'Issued', render: (r: any) => day(r.issue_date) },
            { key: 'd', label: 'Due', render: (r: any) => <span className={r.balance > 0 && new Date(r.due_date) < new Date('2026-12-08') ? 'font-medium text-bad' : ''}>{day(r.due_date)}</span> },
            { key: 's', label: 'Status', render: (r: any) => <Status value={r.balance > 0 && new Date(r.due_date) < new Date('2026-12-08') && r.status !== 'void' ? 'overdue' : r.status} /> },
            { key: 't', label: 'Total', align: 'right', render: (r: any) => <Money value={r.total} currency={r.currency !== 'OMR' ? r.currency : undefined} /> },
            { key: 'b', label: 'Balance', align: 'right', render: (r: any) => <Money value={r.balance} className="font-semibold" /> },
          ]} mobile={(r: any) => (
            <div className="flex items-center gap-3"><div className="min-w-0 flex-1"><div className="truncate text-[13px] font-semibold">{r.contact}</div><div className="text-xs text-muted">{r.number} · due {day(r.due_date)}</div></div>
              <div className="text-right"><Money value={r.total} className="text-[13px] font-semibold" /><div className="mt-0.5"><Status value={r.status} /></div></div></div>
          )} />
        </Card>
      )}
      <NewInvoice kind={kind} open={create} onClose={() => setCreate(false)} />
    </>
  );
}

function NewInvoice({ kind, open, onClose }: { kind: string; open: boolean; onClose: () => void }) {
  const { data: contacts } = useApi<any>(`/contacts?kind=${kind === 'sales' ? 'customer' : 'vendor'}`);
  const { data: accts } = useApi<any>('/accounts');
  const [contact, setContact] = useState('');
  const [date, setDate] = useState('2026-12-08');
  const [lines, setLines] = useState([{ description: '', quantity: '1', unit_price: '', account_id: '', tax_code: 'SR' }]);
  const accounts = accts?.accounts?.filter((a: any) => (kind === 'sales' ? a.type === 'income' : ['expense', 'asset'].includes(a.type))) ?? [];
  const net = lines.reduce((s, l) => s + (+l.quantity || 0) * (+l.unit_price || 0), 0);
  const vat = lines.reduce((s, l) => s + (l.tax_code === 'SR' ? (+l.quantity || 0) * (+l.unit_price || 0) * 0.05 : 0), 0);
  const save = useAction(() => post('/invoices', { kind, contact_id: +contact, issue_date: date, lines: lines.map((l) => ({ ...l, quantity: +l.quantity, unit_price: +l.unit_price, account_id: +l.account_id || accounts[0]?.id })) }), { success: (r: any) => `Created ${r.number}` });
  return (
    <Sheet open={open} onClose={onClose} title={kind === 'sales' ? 'New tax invoice' : 'New vendor bill'} wide>
      <div className="grid gap-3 md:grid-cols-2">
        <Field label={kind === 'sales' ? 'Customer' : 'Vendor'}><select className={inputCls} value={contact} onChange={(e) => setContact(e.target.value)}><option value="">Select…</option>{contacts?.contacts?.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
        <Field label="Issue date"><input type="date" className={inputCls} value={date} onChange={(e) => setDate(e.target.value)} /></Field>
      </div>
      <div className="mt-4 space-y-2">
        {lines.map((l, i) => (
          <div key={i} className="grid grid-cols-2 gap-2 rounded-xl border border-line p-2 md:grid-cols-[2fr_70px_100px_1.3fr_90px_28px] md:border-0 md:p-0">
            <input className={`${inputCls} col-span-2 md:col-span-1`} placeholder="Description" value={l.description} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, description: e.target.value } : x)))} />
            <input className={inputCls} placeholder="Qty" value={l.quantity} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, quantity: e.target.value } : x)))} />
            <input className={inputCls} placeholder="Price" value={l.unit_price} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, unit_price: e.target.value } : x)))} />
            <select className={inputCls} value={l.account_id} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, account_id: e.target.value } : x)))}>{accounts.map((a: any) => <option key={a.id} value={a.id}>{a.code} {a.name}</option>)}</select>
            <select className={inputCls} value={l.tax_code} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, tax_code: e.target.value } : x)))}>{['SR', 'ZR', 'EX', 'EXP', 'RC', 'OOS'].map((t) => <option key={t}>{t}</option>)}</select>
            <button onClick={() => setLines(lines.filter((_, j) => j !== i))} className="grid place-items-center text-muted" aria-label="Remove"><Trash2 className="h-4 w-4" /></button>
          </div>
        ))}
        <button onClick={() => setLines([...lines, { description: '', quantity: '1', unit_price: '', account_id: '', tax_code: 'SR' }])} className="flex items-center gap-1 text-xs font-semibold text-brand"><Plus className="h-3.5 w-3.5" />Add line</button>
      </div>
      <div className="mt-4 space-y-1 rounded-xl bg-slate-50 p-3 text-[13px]">
        <div className="flex justify-between"><span>Subtotal</span><Money value={net} /></div>
        <div className="flex justify-between"><span>VAT 5%</span><Money value={vat} /></div>
        <div className="flex justify-between font-semibold"><span>Total</span><Money value={net + vat} currency="OMR" /></div>
      </div>
      <Button className="mt-4 w-full" loading={save.isPending} onClick={() => save.mutate(undefined, { onSuccess: onClose })}>Create and post</Button>
      <p className="mt-2 text-center text-xs text-muted"><Badge tone="gray">SR</Badge> 5% · ZR zero-rated · EX exempt · EXP export · RC reverse charge</p>
    </Sheet>
  );
}
