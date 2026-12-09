'use client';
import { Plus, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Badge, Button, Card, DataTable, Field, Money, PageHeader, PageSkeleton, Sheet, Status, Tabs, inputCls } from '@/components/ui';
import { api, post, useAction, useApi } from '@/lib/api';
import { day } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

type Line = { account_id: string; debit: string; credit: string };

export default function Journals() {
  const [source, setSource] = useState('');
  const [q, setQ] = useState('');
  const { data, isLoading } = useApi<any>(`/journals?q=${encodeURIComponent(q)}${source ? `&source=${source}` : ''}`);
  const { data: accts } = useApi<any>('/accounts');
  const [sel, setSel] = useState<any>(null);
  const [create, setCreate] = useState(false);
  const [memo, setMemo] = useState('');
  const [date, setDate] = useState('2026-12-08');
  const [lines, setLines] = useState<Line[]>([{ account_id: '', debit: '', credit: '' }, { account_id: '', debit: '', credit: '' }]);
  const dr = lines.reduce((s, l) => s + (+l.debit || 0), 0), cr = lines.reduce((s, l) => s + (+l.credit || 0), 0);
  const save = useAction(() => post('/journals', { date, memo, lines: lines.map((l) => ({ account_id: +l.account_id, debit: +l.debit || 0, credit: +l.credit || 0 })) }), { success: (r: any) => t('Posted {number}', { number: r.number }) });
  const reverse = useAction((id: number) => post(`/journals/${id}/reverse`), { success: (r: any) => t('Reversed with {number}', { number: r.number }) });
  const openEntry = async (id: number) => setSel(await api(`/journals/${id}`));
  return (
    <>
      <PageHeader title={t('Journals')} sub={t(
        '{total} entries · every financial event, double-entry and immutable once posted',
        {
          total: data?.total ?? '…'
        }
      )} actions={<Button onClick={() => setCreate(true)}>{t('+ Manual journal')}</Button>} />
      <div className="mb-4 flex flex-wrap gap-3">
        <Tabs value={source} onChange={setSource} items={[{ value: '', label: t('All') }, { value: 'manual', label: t('Manual') }, { value: 'invoice', label: t('Sales') }, { value: 'bill', label: t('Bills') }, { value: 'bank', label: t('Bank') }, { value: 'payroll', label: t('Payroll') }, { value: 'agent', label: t('Agent') }]} />
        <input placeholder={t('Search memo or number')} className={`${inputCls} md:w-72`} value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {isLoading ? <PageSkeleton /> : (
        <Card>
          <DataTable rows={data.entries} onRow={(r: any) => openEntry(r.id)} cols={[
            { key: 'n', label: t('Number'), render: (r: any) => <span className="font-mono text-xs">{r.number}</span> },
            { key: 'd', label: t('Date'), render: (r: any) => day(r.date) },
            { key: 'm', label: t('Memo'), render: (r: any) => <span className="line-clamp-1">{r.memo}</span> },
            { key: 's', label: t('Source'), render: (r: any) => <Badge tone={r.source === 'agent' ? 'blue' : 'gray'}>{r.source}</Badge> },
            { key: 'b', label: t('By'), render: (r: any) => <span className="line-clamp-1 text-xs text-muted">{r.created_by}</span>, hideMobile: true },
            { key: 'st', label: t('Status'), render: (r: any) => <Status value={tr(r.status)} /> },
            { key: 't', label: t('Amount'), align: 'right', render: (r: any) => <Money value={r.total} className="font-semibold" /> },
          ]} mobile={(r: any) => (
            <div className="flex items-center gap-3"><div className="min-w-0 flex-1"><div className="truncate text-[13px] font-medium">{r.memo}</div><div className="text-xs text-muted">{r.number} · {day(r.date)} · {r.source}</div></div><Money value={r.total} className="text-[13px] font-semibold" /></div>
          )} />
        </Card>
      )}
      <Sheet open={!!sel} onClose={() => setSel(null)} title={sel ? `${sel.number} · ${sel.memo}` : ''} wide>
        {sel && (
          <>
            <div className="mb-3 flex flex-wrap gap-2 text-xs text-muted"><Status value={tr(sel.status)} /><span>{day(sel.date)}</span><span>{t('source {source}', {
                source: sel.source
              })}</span><span>{t('by {created_by}', {
                created_by: sel.created_by
              })}</span></div>
            <table className="w-full text-[13px]"><thead><tr className="border-b border-line text-start text-[11px] uppercase text-muted"><th className="py-2">{t('Account')}</th><th>{t('Description')}</th><th className="text-end">{t('Debit')}</th><th className="text-end">{t('Credit')}</th></tr></thead>
              <tbody>{sel.lines.map((l: any, i: number) => <tr key={i} className="border-b border-line/70"><td className="py-2">{l.account}</td><td className="text-muted">{tr(l.description)}{l.tax_code && <Badge tone="gray" className="ms-1">{l.tax_code}</Badge>}</td><td className="num text-end">{l.debit ? <Money value={l.debit} /> : ''}</td><td className="num text-end">{l.credit ? <Money value={l.credit} /> : ''}</td></tr>)}</tbody></table>
            {sel.status === 'posted' && <Button variant="ghost" className="mt-4" loading={reverse.isPending} onClick={() => reverse.mutate(sel.id, { onSuccess: () => setSel(null) })}>{t('Reverse entry')}</Button>}
          </>
        )}
      </Sheet>
      <Sheet open={create} onClose={() => setCreate(false)} title={t('Manual journal')} wide>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
          <Field label={t('Date')}><input type="date" className={inputCls} value={date} onChange={(e) => setDate(e.target.value)} /></Field>
          <Field label={t('Memo')}><input className={inputCls} value={memo} onChange={(e) => setMemo(e.target.value)} placeholder={t('e.g. Accrue December audit fee')} /></Field>
        </div>
        <div className="mt-4 space-y-2">
          {lines.map((l, i) => (
            <div key={i} className="grid grid-cols-[1fr_90px_90px_32px] gap-2">
              <select className={inputCls} value={l.account_id} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, account_id: e.target.value } : x)))}>
                <option value="">{t('Account…')}</option>{accts?.accounts?.map((a: any) => <option key={a.id} value={a.id}>{a.code} {tr(a.name)}</option>)}
              </select>
              <input className={inputCls} placeholder={t('Debit')} value={l.debit} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, debit: e.target.value, credit: '' } : x)))} />
              <input className={inputCls} placeholder={t('Credit')} value={l.credit} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, credit: e.target.value, debit: '' } : x)))} />
              <button onClick={() => setLines(lines.filter((_, j) => j !== i))} className="grid place-items-center text-muted" aria-label={t('Remove line')}><Trash2 className="h-4 w-4" /></button>
            </div>
          ))}
          <button onClick={() => setLines([...lines, { account_id: '', debit: '', credit: '' }])} className="flex items-center gap-1 text-xs font-semibold text-brand"><Plus className="h-3.5 w-3.5" />{t('Add line')}</button>
        </div>
        <div className="mt-4 flex items-center justify-between rounded-xl bg-slate-50 px-4 py-2.5 text-[13px]">
          <span>{t('Dr')} <Money value={dr} /> {t('· Cr')} <Money value={cr} /></span>
          {Math.abs(dr - cr) < 0.0005 && dr > 0 ? <Badge tone="green">{t('Balanced')}</Badge> : <Badge tone="red">{t('Off by {diff}', {
              diff: (dr - cr).toFixed(3)
            })}</Badge>}
        </div>
        <Button className="mt-4 w-full" loading={save.isPending} onClick={() => save.mutate(undefined, { onSuccess: () => setCreate(false) })}>{t('Post entry')}</Button>
      </Sheet>
    </>
  );
}
