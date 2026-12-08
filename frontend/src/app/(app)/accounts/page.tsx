'use client';
import Link from 'next/link';
import { useState } from 'react';
import { Badge, Button, Card, CardHead, Field, Money, PageHeader, PageSkeleton, Sheet, inputCls } from '@/components/ui';
import { post, useAction, useApi } from '@/lib/api';

const TYPES = [['asset', 'Assets'], ['liability', 'Liabilities'], ['equity', 'Equity'], ['income', 'Income'], ['expense', 'Expenses']];

export default function Accounts() {
  const { data, isLoading } = useApi<any>('/accounts');
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ code: '', name: '', type: 'expense', subtype: 'opex' });
  const create = useAction(() => post('/accounts', form), { success: 'Account created' });
  if (isLoading) return <PageSkeleton />;
  return (
    <>
      <PageHeader title="Chart of accounts" sub="IFRS-style chart for a GCC trading company. Balances as of today." actions={<Button onClick={() => setOpen(true)}>+ New account</Button>} />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        {TYPES.map(([t, label]) => {
          const rows = data.accounts.filter((a: any) => a.type === t);
          const total = rows.reduce((s: number, a: any) => s + a.balance, 0);
          return (
            <Card key={t}>
              <CardHead title={label} right={<Money value={total} className="text-sm font-semibold" />} />
              {rows.map((a: any) => (
                <Link key={a.id} href={`/ledger?account=${a.id}`} className="flex items-center gap-3 border-t border-line/70 py-2 text-[13px] first:border-0 hover:bg-slate-50">
                  <span className="w-12 font-mono text-xs text-muted">{a.code}</span>
                  <span className="flex-1 truncate">{a.name}</span>
                  <Badge tone="gray" className="hidden md:inline-flex">{a.subtype.replace(/_/g, ' ')}</Badge>
                  <Money value={a.balance} className="w-28 text-right font-medium" />
                </Link>
              ))}
            </Card>
          );
        })}
      </div>
      <Sheet open={open} onClose={() => setOpen(false)} title="New account">
        <div className="grid grid-cols-2 gap-3">
          <Field label="Code"><input className={inputCls} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} /></Field>
          <Field label="Type"><select className={inputCls} value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>{TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
          <div className="col-span-2"><Field label="Name"><input className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field></div>
        </div>
        <Button className="mt-4 w-full" loading={create.isPending} onClick={() => create.mutate(undefined, { onSuccess: () => setOpen(false) })}>Create account</Button>
      </Sheet>
    </>
  );
}
