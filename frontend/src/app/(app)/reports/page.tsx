'use client';
import { Printer } from 'lucide-react';
import { useSearchParams } from 'next/navigation';
import { Suspense, useState } from 'react';
import { AgingBars } from '@/components/charts';
import { Badge, Button, Card, CardHead, DataTable, Field, Money, PageHeader, PageSkeleton, Tabs, inputCls } from '@/components/ui';
import { useApi } from '@/lib/api';
import { cn } from '@/lib/format';

type Tab = 'pl' | 'bs' | 'cf' | 'tb' | 'aging' | 'group';

function Row({ label, value, bold, indent, line }: { label: string; value: number; bold?: boolean; indent?: boolean; line?: boolean }) {
  return (
    <div className={cn('flex justify-between py-2 text-[13px]', line ? 'border-t border-ink' : 'border-t border-dashed border-line', bold && 'font-semibold', indent && 'pl-4 text-muted')}>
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
        <CardHead title="Statement of profit or loss" sub={`${d.period.start} to ${d.period.end} · OMR`} right={<Badge tone="green">Net margin {d.net_margin}%</Badge>} />
        {d.sections.filter((s: any) => s.rows.length).map((s: any) => (
          <div key={s.key} className="mb-2">
            <div className="pt-3 text-[11px] font-semibold uppercase tracking-wider text-muted">{s.label}</div>
            {s.rows.map((r: any) => <Row key={r.code} label={`${r.code} ${r.name}`} value={r.amount} indent />)}
            <Row label={`Total ${s.label.toLowerCase()}`} value={s.total} bold />
            {s.key === 'cogs' && <Row label="Gross profit" value={d.gross_profit} bold line />}
            {s.key === 'opex' && <Row label="EBITDA" value={d.ebitda} bold line />}
          </div>
        ))}
        <Row label="Net profit for the period" value={d.net_profit} bold line />
      </Card>
    );
  if (tab === 'bs')
    return (
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHead title="Assets" sub={`As of ${d.as_of}`} right={<Badge tone={d.balanced ? 'green' : 'red'}>{d.balanced ? 'Balanced' : 'Out of balance'}</Badge>} />
          {d.assets.map((r: any) => <Row key={r.code} label={`${r.code} ${r.name}`} value={r.amount} />)}
          <Row label="Total assets" value={d.total_assets} bold line />
        </Card>
        <Card>
          <CardHead title="Liabilities & equity" right={d.current_ratio && <Badge>Current ratio {d.current_ratio}</Badge>} />
          {d.liabilities.map((r: any) => <Row key={r.code} label={`${r.code} ${r.name}`} value={r.amount} />)}
          <Row label="Total liabilities" value={d.total_liabilities} bold />
          {d.equity.map((r: any) => <Row key={r.code + r.name} label={`${r.code} ${r.name}`} value={r.amount} />)}
          <Row label="Total equity" value={d.total_equity} bold />
          <Row label="Liabilities + equity" value={d.total_liabilities + d.total_equity} bold line />
        </Card>
      </div>
    );
  if (tab === 'cf')
    return (
      <Card className="mx-auto max-w-3xl">
        <CardHead title="Statement of cash flows (indirect)" sub={`${d.period.start} to ${d.period.end}`} right={<Badge tone={d.reconciles ? 'green' : 'red'}>{d.reconciles ? 'Ties to bank' : 'Check'}</Badge>} />
        <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">Operating activities</div>
        <Row label="Net profit" value={d.operating.net_income} indent /><Row label="Add back depreciation" value={d.operating.depreciation} indent />
        {d.operating.working_capital.map((r: any) => <Row key={r.name} label={`Change in ${r.name.toLowerCase()}`} value={r.amount} indent />)}
        <Row label="Net cash from operating activities" value={d.operating.total} bold />
        <div className="pt-3 text-[11px] font-semibold uppercase tracking-wider text-muted">Investing activities</div>
        {d.investing.rows.map((r: any) => <Row key={r.name} label={r.name} value={r.amount} indent />)}
        <Row label="Net cash from investing" value={d.investing.total} bold />
        <div className="pt-3 text-[11px] font-semibold uppercase tracking-wider text-muted">Financing activities</div>
        {d.financing.rows.map((r: any) => <Row key={r.name} label={r.name} value={r.amount} indent />)}
        <Row label="Net cash from financing" value={d.financing.total} bold />
        <Row label="Opening cash" value={d.cash_open} line /><Row label="Net change" value={d.net_change} /><Row label="Closing cash" value={d.cash_close} bold line />
      </Card>
    );
  if (tab === 'tb')
    return (
      <Card>
        <CardHead title="Trial balance" sub={`As of ${d.as_of}`} right={<Badge tone={d.balanced ? 'green' : 'red'}>Dr {d.total_debit.toLocaleString()} = Cr {d.total_credit.toLocaleString()}</Badge>} />
        <DataTable rows={d.rows} dense cols={[
          { key: 'c', label: 'Code', render: (r: any) => <span className="font-mono text-xs">{r.code}</span> },
          { key: 'n', label: 'Account', render: (r: any) => r.name },
          { key: 't', label: 'Type', render: (r: any) => <Badge tone="gray">{r.type}</Badge> },
          { key: 'd', label: 'Debit', align: 'right', render: (r: any) => (r.debit ? <Money value={r.debit} /> : '') },
          { key: 'cr', label: 'Credit', align: 'right', render: (r: any) => (r.credit ? <Money value={r.credit} /> : '') },
        ]} />
      </Card>
    );
  if (tab === 'aging')
    return (
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <Card><CardHead title="Receivables aging" sub={`Total OMR ${d.total.toLocaleString()}`} /><AgingBars buckets={d.buckets} /></Card>
        <Card>
          <DataTable rows={d.rows} dense cols={[
            { key: 'c', label: 'Customer', render: (r: any) => <span className="line-clamp-1">{r.contact}</span> },
            ...d.buckets.map((b: any) => ({ key: b.key, label: b.label, align: 'right' as const, render: (r: any) => (r[b.key] ? <Money value={r[b.key]} className={b.key !== 'current' ? 'text-warn' : ''} /> : '') })),
            { key: 't', label: 'Total', align: 'right', render: (r: any) => <Money value={r.total} className="font-semibold" /> },
          ]} />
        </Card>
      </div>
    );
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {d.entities.map((e: any) => (
          <Card key={e.org_id} className="p-4"><div className="text-[13px] font-semibold">{e.entity}</div><div className="mt-2 text-xs text-muted">Revenue</div><Money value={e.revenue} className="text-lg font-semibold" /><div className="mt-1 text-xs">Net <Money value={e.net_profit} /> · {e.net_margin}%</div></Card>
        ))}
      </div>
      <Card className="mx-auto max-w-3xl">
        <CardHead title="Consolidated profit or loss" sub="Same chart in every entity, merged by account code" />
        {d.group.sections.filter((s: any) => s.rows.length).map((s: any) => <Row key={s.key} label={s.label} value={s.total} />)}
        <Row label="Group net profit" value={d.group.net_profit} bold line />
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
      <PageHeader title="Reports" sub="IFRS statements computed live from the ledger. Every figure drills down to journal lines." actions={<Button variant="ghost" onClick={() => window.print()}><Printer className="h-4 w-4" />Print / PDF</Button>} />
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <Tabs value={tab} onChange={setTab} items={[{ value: 'pl', label: 'Profit & loss' }, { value: 'bs', label: 'Balance sheet' }, { value: 'cf', label: 'Cash flow' }, { value: 'tb', label: 'Trial balance' }, { value: 'aging', label: 'AR aging' }, { value: 'group', label: 'Consolidated' }]} />
        <div className="ml-auto flex gap-2">
          <Field label="From"><input type="date" className={inputCls} value={start} onChange={(e) => setStart(e.target.value)} /></Field>
          <Field label="To"><input type="date" className={inputCls} value={end} onChange={(e) => setEnd(e.target.value)} /></Field>
        </div>
      </div>
      <Statement tab={tab} start={start} end={end} />
    </>
  );
}

export default function Page() { return <Suspense><Reports /></Suspense>; }
