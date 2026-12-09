'use client';
import { Check, EyeOff, Landmark, Sparkles, Upload } from 'lucide-react';
import { useRef, useState } from 'react';
import { Badge, Button, Card, CardHead, DataTable, Money, PageHeader, PageSkeleton, Status, Tabs } from '@/components/ui';
import { api, post, useAction, useApi } from '@/lib/api';
import { cn, day } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

function Confidence({ v, src }: { v: number; src: string }) {
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-100"><div className={cn('h-full rounded-full', v >= 0.9 ? 'bg-good' : v >= 0.7 ? 'bg-brand' : 'bg-warn')} style={{ width: `${v * 100}%` }} /></div>
      <span className="text-[11px] text-muted">{Math.round(v * 100)}% · {src}</span>
    </div>
  );
}

export default function Banking() {
  const [status, setStatus] = useState<'open' | 'matched' | 'excluded' | 'all'>('open');
  const { data: accts } = useApi<any>('/banking/accounts');
  const { data, isLoading } = useApi<any>(`/banking/transactions?status=${status}`);
  const { data: rules } = useApi<any>('/banking/rules');
  const categorise = useAction(() => post('/banking/categorise'), { success: (r: any) => t('Suggestions: {list}', { list: Object.entries(r).map(([k, v]) => `${v} ${tr(k)}`).join(t(', ')) }) });
  const confirm = useAction((id: number) => post(`/banking/transactions/${id}/confirm`, {}), { success: t('Posted to the ledger') });
  const exclude = useAction((id: number) => post(`/banking/transactions/${id}/exclude`), { success: t('Excluded') });
  const file = useRef<HTMLInputElement>(null);
  const upload = useAction(async (f: File) => {
    const fd = new FormData();
    fd.append('file', f);
    return api(`/banking/import?bank_account_id=${accts?.accounts?.[0]?.id}`, { method: 'POST', body: fd });
  }, { success: (r: any) => t('Imported {created} lines ({duplicates} duplicates skipped)', { created: r.created, duplicates: r.duplicates }) });
  const a = accts?.accounts?.[0];
  return (
    <>
      <PageHeader title={t('Banking & reconciliation')} sub={t('Import statements, let the agent suggest matches, confirm in one tap.')}
        actions={<>
          <input ref={file} type="file" accept=".csv" className="hidden" onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])} />
          <Button variant="ghost" loading={upload.isPending} onClick={() => file.current?.click()}><Upload className="h-4 w-4" />{t('Import CSV')}</Button>
          <Button loading={categorise.isPending} onClick={() => categorise.mutate(undefined)}><Sparkles className="h-4 w-4" />{t('Auto-categorise')}</Button>
        </>} />
      {a && (
        <div className="mb-4 grid gap-3 md:grid-cols-4">
          <Card className="md:col-span-2 bg-gradient-to-br from-navy-900 to-navy-700 text-white">
            <div className="flex items-center gap-2 text-[13px] text-[#c9d3ea]"><Landmark className="h-4 w-4" />{a.bank} · •••• {a.iban_last4}</div>
            <div className="num mt-3 text-2xl font-semibold"><span className="me-1 text-sm text-[#9fb2dd]">{t('OMR')}</span><Money value={a.statement_balance} /></div>
            <div className="mt-1 text-xs text-[#9fb2dd]">{t('Statement balance')}</div>
            <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/10"><div className="h-full rounded-full bg-[#5be3a8]" style={{ width: `${a.matched_pct}%` }} /></div>
            <div className="mt-1.5 text-xs text-[#c9d3ea]">{t('{matched_pct}% reconciled', {
                matched_pct: a.matched_pct
              })}</div>
          </Card>
          <Card className="p-4"><div className="text-xs text-muted">{t('Ledger balance')}</div><Money value={a.ledger_balance} className="mt-1 block text-lg font-semibold" /><div className="mt-2 text-xs text-muted">{t('Unposted')} <Money value={a.unposted_total} /></div></Card>
          <Card className="p-4"><div className="text-xs text-muted">{t('Difference')}</div><Money value={a.difference} className={cn('mt-1 block text-lg font-semibold', a.difference === 0 && 'text-good')} /><div className="mt-2 text-xs text-muted">{a.difference === 0 ? t('Statement = ledger + unposted') : t('Investigate')}</div></Card>
        </div>
      )}
      <div className="mb-4"><Tabs value={status} onChange={setStatus} items={[{ value: 'open', label: t('To review'), count: status === 'open' ? data?.transactions?.length : undefined }, { value: 'matched', label: t('Matched') }, { value: 'excluded', label: t('Excluded') }, { value: 'all', label: t('All') }]} /></div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_300px]">
        <Card>
          {isLoading ? <PageSkeleton /> : (
            <DataTable rows={data.transactions} cols={[
              { key: 'd', label: t('Date'), render: (tx: any) => day(tx.date) },
              { key: 'x', label: t('Description'), render: (tx: any) => <span className="line-clamp-1 max-w-[260px]">{tr(tx.description)}</span> },
              { key: 'a', label: t('Amount'), align: 'right', render: (tx: any) => <Money value={tx.amount} className={cn('font-semibold', tx.amount > 0 && 'text-good')} /> },
              { key: 's', label: t('Agent suggestion'), render: (tx: any) => tx.invoice ? <div><Badge>{tx.invoice.number}</Badge><Confidence v={tx.confidence} src={tx.source} /></div> : tx.account ? <div><span className="text-[12.5px]">{tr(tx.account.label)}</span><Confidence v={tx.confidence} src={tx.source} /></div> : <span className="text-xs text-muted">{tx.status === 'matched' ? '' : t('Needs your input')}</span> },
              { key: 'st', label: '', render: (tx: any) => tx.status === 'suggested' || tx.status === 'unmatched' ? (
                <div className="flex justify-end gap-1.5">
                  <Button size="sm" variant="ghost" onClick={() => exclude.mutate(tx.id)} aria-label={t('Exclude')}><EyeOff className="h-3.5 w-3.5" /></Button>
                  {tx.status === 'suggested' && <Button size="sm" onClick={() => confirm.mutate(tx.id)}><Check className="h-3.5 w-3.5" />{t('Confirm')}</Button>}
                </div>) : <Status value={tr(tx.status)} /> },
            ]} mobile={(tx: any) => (
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1"><div className="truncate text-[13px] font-medium">{tr(tx.description)}</div><div className="text-xs text-muted">{day(tx.date)} · {tx.invoice?.number ?? tx.account?.label ?? t('needs input')}</div>{tx.confidence > 0 && <Confidence v={tx.confidence} src={tx.source} />}</div>
                <div className="text-end"><Money value={tx.amount} className="text-[13px] font-semibold" />{tx.status === 'suggested' && <Button size="sm" className="mt-1" onClick={() => confirm.mutate(tx.id)}>{t('Confirm')}</Button>}</div>
              </div>
            )} />
          )}
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHead title={t('How matching works')} />
            <ol className="space-y-2 text-[12.5px] text-muted">
              {['Your rules (99%)', 'Open invoices: amount, reference, name', 'Payee history', 'Similar past lines (kNN)', 'Agent for the rest'].map((s, i) => <li key={s} className="flex gap-2"><span className="grid h-5 w-5 shrink-0 place-items-center rounded-full bg-brand-soft text-[11px] font-bold text-brand">{i + 1}</span>{tr(s)}</li>)}
            </ol>
          </Card>
          <Card><CardHead title={t('Bank rules')} />{rules?.rules?.map((r: any) => <div key={r.id} className="border-t border-line py-2 text-[12.5px] first:border-0"><b className="font-mono text-[11.5px]">{r.pattern}</b><div className="text-muted">→ {r.account}</div></div>)}</Card>
        </div>
      </div>
    </>
  );
}
