'use client';
import { useSearchParams } from 'next/navigation';
import { Suspense, useState } from 'react';
import { Badge, Card, DataTable, Field, Money, PageHeader, PageSkeleton, inputCls } from '@/components/ui';
import { useApi } from '@/lib/api';
import { day } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

function Ledger() {
  const params = useSearchParams();
  const { data: accts } = useApi<any>('/accounts');
  const [picked, setAccount] = useState<string>(params.get('account') ?? '');
  const [start, setStart] = useState('2026-09-01');
  const [end, setEnd] = useState('2026-12-31');
  const fallback = accts?.accounts?.length ? String(accts.accounts.find((a: any) => a.subtype === 'bank')?.id ?? accts.accounts[0].id) : '';
  const account = picked || fallback;
  const { data, isLoading } = useApi<any>(account ? `/ledger/${account}?start=${start}&end=${end}` : null);
  return (
    <>
      <PageHeader title={t('General ledger')} sub={t(
        'Every posting by account, with running balance. Drill into any entry from Journals.'
      )} />
      <Card className="mb-4 grid gap-3 md:grid-cols-[2fr_1fr_1fr]">
        <Field label={t('Account')}>
          <select className={inputCls} value={account} onChange={(e) => setAccount(e.target.value)}>
            {accts?.accounts?.map((a: any) => <option key={a.id} value={a.id}>{a.code} · {tr(a.name)}</option>)}
          </select>
        </Field>
        <Field label={t('From')}><input type="date" className={inputCls} value={start} onChange={(e) => setStart(e.target.value)} /></Field>
        <Field label={t('To')}><input type="date" className={inputCls} value={end} onChange={(e) => setEnd(e.target.value)} /></Field>
      </Card>
      {isLoading || !data ? <PageSkeleton /> : (
        <>
          <div className="mb-4 grid grid-cols-3 gap-2 md:gap-3">
            {[['Opening', data.opening], ['Movement', data.closing - data.opening], ['Closing', data.closing]].map(([l, v]: any) => (
              <Card key={l} className="p-3 md:p-4"><div className="text-xs text-muted">{tr(l)}</div><Money value={v} className="mt-1 block text-[13px] font-semibold md:text-lg" /></Card>
            ))}
          </div>
          <Card>
            <DataTable rows={data.rows} dense cols={[
              { key: 'd', label: t('Date'), render: (r: any) => day(r.date) },
              { key: 'n', label: t('Entry'), render: (r: any) => <span className="font-mono text-xs">{r.number}</span> },
              { key: 'm', label: t('Description'), render: (r: any) => <span className="line-clamp-1">{r.memo}</span> },
              { key: 's', label: t('Source'), render: (r: any) => <Badge tone="gray">{r.source}</Badge> },
              { key: 'dr', label: t('Debit'), align: 'right', render: (r: any) => (r.debit ? <Money value={r.debit} /> : '') },
              { key: 'cr', label: t('Credit'), align: 'right', render: (r: any) => (r.credit ? <Money value={r.credit} /> : '') },
              { key: 'b', label: t('Balance'), align: 'right', render: (r: any) => <Money value={r.balance} className="font-semibold" /> },
            ]} mobile={(r: any) => (
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1"><div className="truncate text-[13px] font-medium">{r.memo}</div><div className="text-xs text-muted">{day(r.date)} · {r.number}</div></div>
                <div className="text-end"><Money value={r.debit || -r.credit} className="text-[13px] font-semibold" /><div className="text-[11px] text-muted">{t('bal')} <Money value={r.balance} /></div></div>
              </div>
            )} />
          </Card>
        </>
      )}
    </>
  );
}

export default function Page() { return <Suspense><Ledger /></Suspense>; }
