'use client';
import { motion } from 'motion/react';
import { dateLocale, t, tr } from '@/lib/i18n';
import { AlertTriangle, ArrowRight, Banknote, CheckCircle2, Landmark, Receipt, TrendingUp } from 'lucide-react';
import Link from 'next/link';
import { AgingBars, CashForecastChart, Spark, TrendBars } from '@/components/charts';
import { Badge, Card, CardHead, Kpi, Money, PageSkeleton, Rise, Stagger, Tabs } from '@/components/ui';
import { useApi } from '@/lib/api';
import { cn, day, omr, pct } from '@/lib/format';
import { useState } from 'react';
import { ApprovalRow } from '@/components/approval';

export default function Dashboard() {
  const { data, isLoading } = useApi<any>('/dashboard');
  const [range, setRange] = useState<'6m' | '90d'>('6m');
  if (isLoading || !data) return <PageSkeleton />;
  const k = data.kpis;
  const hist = data.cash_history.map((h: any) => h.balance);
  const trend = data.trend ?? [];
  const hour = new Date().getHours();
  return (
    <Stagger className="space-y-4">
      <Rise className="flex flex-wrap items-end gap-3">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight md:text-2xl">{t('Good')} {hour < 12 ? t('morning') : hour < 18 ? t('afternoon') : t('evening')}</h1>
          <p className="mt-0.5 text-[13px] text-muted">{t('{entity} · {day} · Period {today} open', {
              entity: data.entity,
              day: day(data.today),
              today: new Date(data.today).toLocaleDateString(dateLocale(), { month: 'short', year: 'numeric' })
            })}</p>
        </div>
      </Rise>
      {data.agent_summary && (
        <Rise>
          <div className="relative flex items-center gap-3 overflow-hidden rounded-2xl bg-gradient-to-r from-navy-900 via-navy-700 to-brand px-4 py-3.5 text-white shadow-[0_12px_30px_-12px_rgba(27,58,158,.55)] md:px-5">
            <div className="absolute -end-10 -top-16 h-56 w-56 rounded-full bg-[radial-gradient(circle,rgba(255,255,255,.18),transparent_65%)]" />
            <span className="relative h-2 w-2 shrink-0 rounded-full bg-[#5be3a8] shadow-[0_0_0_4px_rgba(91,227,168,.2)]" />
            <p className="relative text-[12.5px] text-[#d6e0ff] md:text-[13px]"><b className="text-white">{t('Overnight automations:')}</b> {tr(data.agent_summary.text)}</p>
            <Link href="/approvals" className="relative ms-auto hidden shrink-0 items-center gap-1.5 rounded-xl bg-white px-3.5 py-2 text-[13px] font-semibold text-navy-900 md:flex">{t('Review')} <ArrowRight className='h-4 w-4 rtl:-scale-x-100' /></Link>
          </div>
        </Rise>
      )}
      <div className="grid grid-cols-2 gap-3 md:gap-4 xl:grid-cols-4">
        <Rise><Kpi label={t('Cash on hand')} value={k.cash.value} icon={<Banknote className="h-3.5 w-3.5" />} delta={`${k.cash.change_pct >= 0 ? '▲' : '▼'} ${pct(k.cash.change_pct)}`} deltaTone={k.cash.change_pct >= 0 ? 'green' : 'red'} note={t('vs last month')}><Spark values={hist} /></Kpi></Rise>
        <Rise><Kpi label={t('Revenue (MTD)')} value={k.revenue_mtd.value} icon={<TrendingUp className="h-3.5 w-3.5" />} delta={`${k.revenue_mtd.change_pct >= 0 ? '▲' : '▼'} ${pct(k.revenue_mtd.change_pct)}`} deltaTone={k.revenue_mtd.change_pct >= 0 ? 'green' : 'red'} note={t('same days last month')}><Spark values={trend.map((tx: any) => tx.income ?? 0)} color="#0f9d6b" /></Kpi></Rise>
        <Rise><Kpi label={t('Receivables')} value={k.receivables.value} icon={<Receipt className="h-3.5 w-3.5" />} delta={t('● {overdue_count} overdue', {
          overdue_count: k.receivables.overdue_count
        })} deltaTone="amber" note={t('open invoices')}><Spark values={data.aging.map((b: any) => b.amount)} color="#c9821b" /></Kpi></Rise>
        <Rise><Kpi label={t('VAT payable · quarter')} value={k.vat_payable.value} icon={<Landmark className="h-3.5 w-3.5" />} delta={t('Due {due}', {
          due: new Date(k.vat_payable.due).toLocaleDateString(dateLocale(), { day: 'numeric', month: 'short' })
        })} deltaTone="red" note={t('Oman 5%')}><Spark values={trend.map((tx: any) => tx.expense ?? 0)} color="#0b1b3f" /></Kpi></Rise>
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
        <Rise>
          <Card>
            <CardHead title={t('Cash flow & 90-day forecast')} sub={t('Actual month-end balances + agent forecast with uncertainty band')}
              right={<Tabs value={range} onChange={setRange} items={[{ value: '6m', label: '6m + 90d' }, { value: '90d', label: t('Forecast') }]} />} />
            <div className="mb-2 flex flex-wrap gap-4 text-xs text-muted">
              <span className="flex items-center gap-1.5"><i className="h-[3px] w-3 rounded bg-brand" />{t('Actual')}</span>
              <span className="flex items-center gap-1.5"><i className="h-[3px] w-3 rounded bg-sky" />{t('Forecast')}</span>
              <span className="flex items-center gap-1.5"><i className="h-[3px] w-3 rounded bg-bad" />{t('Min. buffer {omr}', {
                  omr: omr(data.forecast.buffer, 0)
                })}</span>
              <span className="ms-auto font-medium text-ink">{t('Low point')} <Money value={data.forecast.lowest.balance} /> {t('on {day}', {
                  day: day(data.forecast.lowest.date)
                })}</span>
            </div>
            <CashForecastChart history={range === '6m' ? data.cash_history : data.cash_history.slice(-1)} forecast={data.forecast} buffer={data.forecast.buffer} height={260} />
          </Card>
        </Rise>
        <Rise>
          <Card className="h-full">
            <CardHead title={t('Approval queue')} right={<Badge>{t('{approvals_count} pending', {
                approvals_count: data.approvals_count
              })}</Badge>} />
            {data.approvals.length ? data.approvals.slice(0, 4).map((a: any) => <ApprovalRow key={a.id} a={a} compact />) : (
              <p className="py-8 text-center text-sm text-muted">{t('Nothing waiting. The agent will queue proposals here.')}</p>
            )}
            <Link href="/approvals" className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-brand">{t('Open queue')} <ArrowRight className='h-3.5 w-3.5 rtl:-scale-x-100' /></Link>
          </Card>
        </Rise>
      </div>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Rise>
          <Card className="h-full">
            <CardHead title={t('Profit & loss')} sub={t('Month to date · IFRS')} right={<Link href="/reports" className="text-xs font-semibold text-brand">{t('Full report')}</Link>} />
            {[[t('Revenue'), data.pnl.revenue], ...data.pnl.sections.filter((s: any) => ['cogs', 'opex', 'depreciation'].includes(s.key)).map((s: any) => [s.label, -s.total])].map(([l, v]: any) => (
              <div key={l} className="flex justify-between border-t border-dashed border-line py-2.5 text-[13px] first:border-0"><span>{tr(l)}</span><Money value={v} className="font-semibold" /></div>
            ))}
            <div className="mt-1 flex justify-between border-t border-ink pt-2.5 text-[13px] font-bold"><span>{t('Net profit')}</span><Money value={data.pnl.net_profit} className={data.pnl.net_profit >= 0 ? 'text-good' : ''} /></div>
          </Card>
        </Rise>
        <Rise>
          <Card className="h-full">
            <CardHead title={t('Month-end close')} sub={`${new Date(data.close.year, data.close.month - 1).toLocaleDateString(dateLocale(), { month: 'long', year: 'numeric' })}`} right={<Badge>{t('Agent-assisted')}</Badge>} />
            <div className="flex items-baseline gap-1 text-[13px]"><b className="text-2xl font-semibold">{data.close.done}</b>{t('/ {total} steps', {
                total: data.close.total
              })}</div>
            <div className="my-3 h-2 overflow-hidden rounded-full bg-slate-100"><motion.div initial={{ width: 0 }} animate={{ width: `${(data.close.done / data.close.total) * 100}%` }} transition={{ duration: 0.9 }} className="h-full rounded-full bg-gradient-to-r from-brand to-sky" /></div>
            <div className="space-y-1.5">
              {data.close.steps.slice(0, 5).map((s: any) => (
                <div key={s.key} className="flex items-center gap-2.5 text-[13px]">
                  <span className={cn('grid h-[18px] w-[18px] place-items-center rounded-full', s.done ? 'bg-good text-white' : 'border-[1.5px] border-dashed border-slate-300')}>{s.done && <CheckCircle2 className="h-3 w-3" />}</span>
                  {tr(s.label)}<span className="ms-auto text-xs text-muted">{s.done ? t('done') : s.detail}</span>
                </div>
              ))}
            </div>
          </Card>
        </Rise>
        <Rise>
          <Card className="h-full">
            <CardHead title={t('Receivables aging')} sub={t('OMR, by days overdue')} right={<Link href="/reports?tab=aging" className="text-xs font-semibold text-brand">{t('Details')}</Link>} />
            <AgingBars buckets={data.aging} />
            {data.anomalies.length > 0 && (
              <div className="mt-5 rounded-xl border border-[#f1d9a8] bg-gradient-to-b from-[#fffbf3] to-white p-3">
                <div className="flex items-center gap-2 text-[13px] font-semibold"><AlertTriangle className="h-4 w-4 text-warn" />{t('{length} anomalies found', {
                    length: data.anomalies.length
                  })}</div>
                <p className="mt-1 text-xs text-muted">{tr(data.anomalies[0].title)}</p>
              </div>
            )}
          </Card>
        </Rise>
      </div>
      <Rise>
        <Card>
          <CardHead title={t('Income vs expenses')} sub={t('Last 12 months, from the ledger')} />
          <TrendBars data={trend} />
        </Card>
      </Rise>
    </Stagger>
  );
}
