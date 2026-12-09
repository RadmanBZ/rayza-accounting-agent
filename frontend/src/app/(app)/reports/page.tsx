'use client';
import { Printer } from 'lucide-react';
import { useSearchParams } from 'next/navigation';
import { Suspense, useState } from 'react';
import { AgingBars } from '@/components/charts';
import { Badge, Button, Card, CardHead, DataTable, Field, Money, PageHeader, PageSkeleton, Tabs, inputCls } from '@/components/ui';
import { useApi } from '@/lib/api';
import { cn } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

type Tab = 'pl' | 'bs' | 'cf' | 'tb' | 'aging' | 'group';

function Row({ label, value, bold, indent, line }: { label: string; value: number; bold?: boolean; indent?: boolean; line?: boolean }) {
  return (
    <div className={cn('flex justify-between py-2 text-[13px]', line ? 'border-t border-ink' : 'border-t border-dashed border-line', bold && 'font-semibold', indent && 'ps-4 text-muted')}>
      <span>{label}</span><Money value={value} />
    </div>
  );
}

function Statement({ tab, start, end }: { tab: Tab; start: string; end: string }) {
  const path = { pl: `/reports/pl?start=${start}&end=${end}`, bs: `/reports/bs?end=${end}`, cf: `/reports/cf?start=${start}&end=${end}`,
    tb: `/reports/tb?end=${end}`, aging: '/reports/aging', group: `/reports/consolidated?start=${start}&end=${end}` }[tab];
  const { data: d, isLoading } = useApi<any>(path);
  if (isLoading || !d) return <PageSkeleton />;
  if (tab === 'pl')
    return (
      <Card className="mx-auto max-w-3xl">
        <CardHead title={t('Statement of profit or loss')} sub={t('{start} to {end} · OMR', {
          start: d.period.start,
          end: d.period.end
        })} right={<Badge tone="green">{t('Net margin {net_margin}%', {
            net_margin: d.net_margin
          })}</Badge>} />
        {d.sections.filter((s: any) => s.rows.length).map((s: any) => (
          <div key={s.key} className="mb-2">
            <div className="pt-3 text-[11px] font-semibold uppercase tracking-wider text-muted">{tr(s.label)}</div>
            {s.rows.map((r: any) => <Row key={r.code} label={`${r.code} ${tr(r.name)}`} value={r.amount} indent />)}
            <Row label={t('Total {section}', { section: tr(s.label).toLowerCase() })} value={s.total} bold />
            {s.key === 'cogs' && <Row label={t('Gross profit')} value={d.gross_profit} bold line />}
            {s.key === 'opex' && <Row label={t('EBITDA')} value={d.ebitda} bold line />}
          </div>
        ))}
        <Row label={t('Net profit for the period')} value={d.net_profit} bold line />
      </Card>
    );
  if (tab === 'bs')
    return (
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHead title={t('Assets')} sub={t('As of {as_of}', {
            as_of: d.as_of
          })} right={<Badge tone={d.balanced ? 'green' : 'red'}>{d.balanced ? t('Balanced') : t('Out of balance')}</Badge>} />
          {d.assets.map((r: any) => <Row key={r.code} label={`${r.code} ${tr(r.name)}`} value={r.amount} />)}
          <Row label={t('Total assets')} value={d.total_assets} bold line />
        </Card>
        <Card>
          <CardHead title={t('Liabilities & equity')} right={d.current_ratio && <Badge>{t('Current ratio {current_ratio}', {
              current_ratio: d.current_ratio
            })}</Badge>} />
          {d.liabilities.map((r: any) => <Row key={r.code} label={`${r.code} ${tr(r.name)}`} value={r.amount} />)}
          <Row label={t('Total liabilities')} value={d.total_liabilities} bold />
          {d.equity.map((r: any) => <Row key={r.code + r.name} label={`${r.code} ${tr(r.name)}`} value={r.amount} />)}
          <Row label={t('Total equity')} value={d.total_equity} bold />
          <Row label={t('Liabilities + equity')} value={d.total_liabilities + d.total_equity} bold line />
        </Card>
      </div>
    );
  if (tab === 'cf')
    return (
      <Card className="mx-auto max-w-3xl">
        <CardHead title={t('Statement of cash flows (indirect)')} sub={t('{start} to {end}', {
          start: d.period.start,
          end: d.period.end
        })} right={<Badge tone={d.reconciles ? 'green' : 'red'}>{d.reconciles ? t('Ties to bank') : t('Check')}</Badge>} />
        <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">{t('Operating activities')}</div>
        <Row label={t('Net profit')} value={d.operating.net_income} indent /><Row label={t('Add back depreciation')} value={d.operating.depreciation} indent />
        {d.operating.working_capital.map((r: any) => <Row key={r.name} label={t('Change in {item}', { item: tr(r.name).toLowerCase() })} value={r.amount} indent />)}
        <Row label={t('Net cash from operating activities')} value={d.operating.total} bold />
        <div className="pt-3 text-[11px] font-semibold uppercase tracking-wider text-muted">{t('Investing activities')}</div>
        {d.investing.rows.map((r: any) => <Row key={r.name} label={tr(r.name)} value={r.amount} indent />)}
        <Row label={t('Net cash from investing')} value={d.investing.total} bold />
        <div className="pt-3 text-[11px] font-semibold uppercase tracking-wider text-muted">{t('Financing activities')}</div>
        {d.financing.rows.map((r: any) => <Row key={r.name} label={tr(r.name)} value={r.amount} indent />)}
        <Row label={t('Net cash from financing')} value={d.financing.total} bold />
        <Row label={t('Opening cash')} value={d.cash_open} line /><Row label={t('Net change')} value={d.net_change} /><Row label={t('Closing cash')} value={d.cash_close} bold line />
      </Card>
    );
  if (tab === 'tb')
    return (
      <Card>
        <CardHead title={t('Trial balance')} sub={t('As of {as_of}', {
          as_of: d.as_of
        })} right={<Badge tone={d.balanced ? 'green' : 'red'}>{t('Dr {total_debit} = Cr {total_credit}', {
            total_debit: d.total_debit.toLocaleString('en-US'),
            total_credit: d.total_credit.toLocaleString('en-US')
          })}</Badge>} />
        <DataTable rows={d.rows} dense cols={[
          { key: 'c', label: t('Code'), render: (r: any) => <span className="font-mono text-xs">{r.code}</span> },
          { key: 'n', label: t('Account'), render: (r: any) => r.name },
          { key: 't', label: t('Type'), render: (r: any) => <Badge tone="gray">{tr(r.type)}</Badge> },
          { key: 'd', label: t('Debit'), align: 'right', render: (r: any) => (r.debit ? <Money value={r.debit} /> : '') },
          { key: 'cr', label: t('Credit'), align: 'right', render: (r: any) => (r.credit ? <Money value={r.credit} /> : '') },
        ]} />
      </Card>
    );
  if (tab === 'aging')
    return (
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <Card><CardHead title={t('Receivables aging')} sub={t('Total OMR {total}', {
          total: d.total.toLocaleString('en-US')
        })} /><AgingBars buckets={d.buckets} /></Card>
        <Card>
          <DataTable rows={d.rows} dense cols={[
            { key: 'c', label: t('Customer'), render: (r: any) => <span className="line-clamp-1">{r.contact}</span> },
            ...d.buckets.map((b: any) => ({ key: b.key, label: b.label, align: 'right' as const, render: (r: any) => (r[b.key] ? <Money value={r[b.key]} className={b.key !== 'current' ? 'text-warn' : ''} /> : '') })),
            { key: 't', label: t('Total'), align: 'right', render: (r: any) => <Money value={r.total} className="font-semibold" /> },
          ]} />
        </Card>
      </div>
    );
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {d.entities.map((e: any) => (
          <Card key={e.org_id} className="p-4"><div className="text-[13px] font-semibold">{e.entity}</div><div className="mt-2 text-xs text-muted">{t('Revenue')}</div><Money value={e.revenue} className="text-lg font-semibold" /><div className="mt-1 text-xs">{t('Net')} <Money value={e.net_profit} />· {e.net_margin}%</div></Card>
        ))}
      </div>
      <Card className="mx-auto max-w-3xl">
        <CardHead title={t('Consolidated profit or loss')} sub={t('Same chart in every entity, merged by account code')} />
        {d.group.sections.filter((s: any) => s.rows.length).map((s: any) => <Row key={s.key} label={tr(s.label)} value={s.total} />)}
        <Row label={t('Group net profit')} value={d.group.net_profit} bold line />
      </Card>
    </div>
  );
}

function Reports() {
  const params = useSearchParams();
  const [tab, setTab] = useState<Tab>((params.get('tab') as Tab) ?? 'pl');
  const [start, setStart] = useState('2026-01-01');
  const [end, setEnd] = useState('2026-11-30');
  return (
    <>
      <PageHeader title={t('Reports')} sub={t(
        'IFRS statements computed live from the ledger. Every figure drills down to journal lines.'
      )} actions={<Button variant="ghost" onClick={() => window.print()}><Printer className="h-4 w-4" />{t('Print / PDF')}</Button>} />
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <Tabs value={tab} onChange={setTab} items={[{ value: 'pl', label: t('Profit & loss') }, { value: 'bs', label: t('Balance sheet') }, { value: 'cf', label: t('Cash flow') }, { value: 'tb', label: t('Trial balance') }, { value: 'aging', label: t('AR aging') }, { value: 'group', label: t('Consolidated') }]} />
        <div className="ms-auto flex gap-2">
          <Field label={t('From')}><input type="date" className={inputCls} value={start} onChange={(e) => setStart(e.target.value)} /></Field>
          <Field label={t('To')}><input type="date" className={inputCls} value={end} onChange={(e) => setEnd(e.target.value)} /></Field>
        </div>
      </div>
      <Statement tab={tab} start={start} end={end} />
    </>
  );
}

export default function Page() { return <Suspense><Reports /></Suspense>; }
