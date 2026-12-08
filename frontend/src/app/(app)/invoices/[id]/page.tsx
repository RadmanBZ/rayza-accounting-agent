'use client';
import { ArrowLeft, Printer } from 'lucide-react';
import Link from 'next/link';
import { use, useState } from 'react';
import { Logo } from '@/components/shell';
import { Button, Card, CardHead, Field, Money, PageSkeleton, Sheet, Status, inputCls } from '@/components/ui';
import { post, useAction, useApi } from '@/lib/api';
import { day, omr } from '@/lib/format';

export default function InvoiceDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: inv, isLoading } = useApi<any>(`/invoices/${id}`);
  const { data: settings } = useApi<any>('/settings');
  const { data: banks } = useApi<any>('/banking/accounts');
  const [pay, setPay] = useState(false);
  const [amount, setAmount] = useState('');
  const record = useAction(() => post(`/invoices/${id}/payments`, { amount: +amount, date: '2026-12-08', bank_account_id: banks?.accounts?.[0]?.id }), { success: 'Payment recorded' });
  const voidIt = useAction(() => post(`/invoices/${id}/void`), { success: 'Voided and reversed' });
  if (isLoading || !inv) return <PageSkeleton />;
  const sales = inv.kind === 'sales';
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Link href={sales ? '/invoices' : '/bills'} className="flex items-center gap-1 text-[13px] text-muted hover:text-ink"><ArrowLeft className="h-4 w-4" />Back</Link>
        <div className="ml-auto flex gap-2">
          <Button variant="ghost" onClick={() => window.print()}><Printer className="h-4 w-4" />Print</Button>
          {inv.balance > 0 && inv.status !== 'void' && <Button onClick={() => { setAmount(String(inv.balance)); setPay(true); }}>Record payment</Button>}
          {inv.amount_paid === 0 && inv.status !== 'void' && <Button variant="ghost" loading={voidIt.isPending} onClick={() => voidIt.mutate(undefined)}>Void</Button>}
        </div>
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
        <Card className="p-6 md:p-10">
          <div className="flex flex-wrap items-start gap-4">
            <div className="flex items-center gap-3"><Logo size={40} /><div><div className="text-lg font-semibold">{settings?.name}</div><div className="text-xs text-muted">VAT reg. {settings?.vat_number} · Muscat, Sultanate of Oman</div></div></div>
            <div className="ml-auto text-right"><div className="text-2xl font-semibold tracking-tight">{sales ? 'Tax Invoice' : 'Vendor Bill'}</div><div className="font-mono text-sm text-muted">{inv.number}</div><div className="mt-1"><Status value={inv.status} /></div></div>
          </div>
          <div className="mt-8 grid gap-6 text-[13px] md:grid-cols-3">
            <div><div className="text-xs font-semibold uppercase text-muted">{sales ? 'Bill to' : 'From'}</div><div className="mt-1 font-semibold">{inv.contact}</div></div>
            <div><div className="text-xs font-semibold uppercase text-muted">Issue date</div><div className="mt-1">{day(inv.issue_date)}</div></div>
            <div><div className="text-xs font-semibold uppercase text-muted">Due date</div><div className="mt-1">{day(inv.due_date)}</div></div>
          </div>
          <table className="mt-8 w-full text-[13px]">
            <thead><tr className="border-b-2 border-ink text-left text-[11px] uppercase text-muted"><th className="py-2">Description</th><th className="text-right">Qty</th><th className="text-right">Unit price</th><th className="text-right">VAT</th><th className="text-right">Amount</th></tr></thead>
            <tbody>{inv.lines.map((l: any, i: number) => (
              <tr key={i} className="border-b border-line"><td className="py-2.5">{l.description}<span className="ml-2 rounded bg-slate-100 px-1.5 text-[10.5px] text-muted">{l.tax_code}</span></td><td className="num text-right">{l.quantity}</td><td className="num text-right">{omr(l.unit_price)}</td><td className="num text-right">{omr(l.tax)}</td><td className="num text-right font-medium">{omr(l.net)}</td></tr>
            ))}</tbody>
          </table>
          <div className="ml-auto mt-6 w-full max-w-xs space-y-1.5 text-[13px]">
            <div className="flex justify-between"><span>Taxable amount</span><Money value={inv.subtotal} /></div>
            <div className="flex justify-between"><span>VAT 5%</span><Money value={inv.tax_total} /></div>
            <div className="flex justify-between border-t border-ink pt-2 text-base font-semibold"><span>Total {inv.currency}</span><Money value={inv.total} /></div>
            {inv.currency !== 'OMR' && <div className="flex justify-between text-xs text-muted"><span>OMR equivalent @ {inv.fx_rate}</span><Money value={inv.total * inv.fx_rate} /></div>}
            <div className="flex justify-between text-muted"><span>Paid</span><Money value={inv.amount_paid} /></div>
            <div className="flex justify-between font-semibold text-brand"><span>Balance due</span><Money value={inv.balance} /></div>
          </div>
        </Card>
        <div className="space-y-4">
          <Card><CardHead title="Payments" />{inv.payments.length ? inv.payments.map((p: any, i: number) => <div key={i} className="flex justify-between border-t border-line py-2 text-[13px] first:border-0"><span>{day(p.date)}</span><Money value={p.amount} className="font-semibold" /></div>) : <p className="text-sm text-muted">No payments yet.</p>}</Card>
          <Card><CardHead title="Reminders" /><p className="text-[13px] text-muted">{inv.reminders_sent} sent. Ask the assistant to chase overdue invoices; reminders go through approval.</p></Card>
        </div>
      </div>
      <Sheet open={pay} onClose={() => setPay(false)} title="Record payment">
        <Field label="Amount"><input className={inputCls} value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
        <p className="mt-2 text-xs text-muted">Into {banks?.accounts?.[0]?.bank_account} · posts Dr Bank / Cr Receivables</p>
        <Button className="mt-4 w-full" loading={record.isPending} onClick={() => record.mutate(undefined, { onSuccess: () => setPay(false) })}>Record</Button>
      </Sheet>
    </>
  );
}
