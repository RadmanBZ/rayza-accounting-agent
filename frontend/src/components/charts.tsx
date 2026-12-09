'use client';
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { dateLocale, t, tr } from '@/lib/i18n';
import { compact, dayShort, omr } from '@/lib/format';

const axis = { fontSize: 11, fill: '#94a3b8' };

function Tip({ active, payload, label, fmt }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl bg-navy-900 px-3 py-2 text-xs text-white shadow-lift">
      <div className="mb-1 text-[#9fb2dd]">{fmt ? fmt(label) : label}</div>
      {payload.filter((p: any) => p.value != null && p.dataKey !== 'band').map((p: any) => (
        <div key={p.dataKey} className="num flex items-center gap-2">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color }} />
          {tr(p.name)}: <b className="font-semibold">{omr(p.value)}</b>
        </div>
      ))}
    </div>
  );
}

export function CashForecastChart({ history, forecast, buffer, height = 240 }: { history: any[]; forecast: any; buffer: number; height?: number }) {
  const today = history[history.length - 1];
  const data = [
    ...history.map((h) => ({ date: h.date, actual: h.balance })),
    ...(forecast?.series ?? []).map((s: any, i: number) => ({
      date: s.date, forecast: s.balance, band: [s.low, s.high], ...(i === 0 && today ? {} : {}),
    })),
  ];
  if (today && data.length > history.length) (data[history.length - 1] as any).forecast = today.balance;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={data} margin={{ top: 10, right: 6, left: -8, bottom: 0 }}>
        <defs>
          <linearGradient id="gActual" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#2f5bea" stopOpacity={0.25} />
            <stop offset="1" stopColor="#2f5bea" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="#eef1f7" vertical={false} />
        <XAxis dataKey="date" tick={axis} tickFormatter={(d) => new Date(d).toLocaleDateString(dateLocale(), { day: '2-digit', month: 'short' })} axisLine={false} tickLine={false} minTickGap={40} />
        <YAxis tick={axis} tickFormatter={compact} axisLine={false} tickLine={false} width={50} />
        <Tooltip content={<Tip fmt={dayShort} />} />
        <Area dataKey="band" stroke="none" fill="#6e93ff" fillOpacity={0.14} name={t('Range')} isAnimationActive />
        <Area dataKey="actual" stroke="#2f5bea" strokeWidth={2.6} fill="url(#gActual)" name={t('Actual')} dot={false} animationDuration={900} />
        <Line dataKey="forecast" stroke="#6e93ff" strokeWidth={2.2} strokeDasharray="6 5" dot={false} name={t('Forecast')} animationDuration={1200} />
        <ReferenceLine y={buffer} stroke="#d94848" strokeDasharray="4 4" />
        {today && <ReferenceLine x={today.date} stroke="#cbd5e1" strokeDasharray="2 3" />}
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function TrendBars({ data, height = 220 }: { data: any[]; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 0, left: -8, bottom: 0 }} barGap={3}>
        <CartesianGrid stroke="#eef1f7" vertical={false} />
        <XAxis dataKey="month" tick={axis} axisLine={false} tickLine={false} tickFormatter={(m) => new Date(m + '-01').toLocaleDateString(dateLocale(), { month: 'short' })} />
        <YAxis tick={axis} tickFormatter={compact} axisLine={false} tickLine={false} width={50} />
        <Tooltip content={<Tip />} cursor={{ fill: '#f1f4fa' }} />
        <Bar dataKey="income" name={t('Income')} fill="#2f5bea" radius={[6, 6, 0, 0]} maxBarSize={18} />
        <Bar dataKey="expense" name={t('Expenses')} fill="#c7d4fb" radius={[6, 6, 0, 0]} maxBarSize={18} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function SimpleArea({ data, x, y, height = 180, color = '#2f5bea' }: { data: any[]; x: string; y: string; height?: number; color?: string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 4, left: -8, bottom: 0 }}>
        <defs>
          <linearGradient id={`g${y}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor={color} stopOpacity={0.22} />
            <stop offset="1" stopColor={color} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="#eef1f7" vertical={false} />
        <XAxis dataKey={x} tick={axis} axisLine={false} tickLine={false} />
        <YAxis tick={axis} tickFormatter={compact} axisLine={false} tickLine={false} width={50} />
        <Tooltip content={<Tip />} />
        <Area dataKey={y} stroke={color} strokeWidth={2.4} fill={`url(#g${y})`} name={y} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function StackBars({ data, keys, height = 200 }: { data: any[]; keys: { key: string; label: string; color: string }[]; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 0, left: -8, bottom: 0 }}>
        <CartesianGrid stroke="#eef1f7" vertical={false} />
        <XAxis dataKey="label" tick={axis} axisLine={false} tickLine={false} />
        <YAxis tick={axis} tickFormatter={compact} axisLine={false} tickLine={false} width={50} />
        <Tooltip content={<Tip />} cursor={{ fill: '#f1f4fa' }} />
        {keys.map((k) => <Bar key={k.key} dataKey={k.key} name={tr(k.label)} fill={k.color} radius={[5, 5, 0, 0]} maxBarSize={22} />)}
      </BarChart>
    </ResponsiveContainer>
  );
}

export function Spark({ values, color = '#2f5bea' }: { values: number[]; color?: string }) {
  if (values.length < 2) return null;
  const min = Math.min(...values), max = Math.max(...values);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 200},${28 - ((v - min) / (max - min || 1)) * 24}`).join(' ');
  return (
    <svg viewBox="0 0 200 30" preserveAspectRatio="none" className="mt-3 hidden h-8 w-full md:block">
      <polyline points={pts} fill="none" stroke={color} strokeWidth={2} strokeLinejoin="round" />
    </svg>
  );
}

export function AgingBars({ buckets }: { buckets: { label: string; amount: number; key: string }[] }) {
  const max = Math.max(...buckets.map((b) => b.amount), 1);
  const colors: Record<string, string> = { current: '#2f5bea', '1_30': '#6e93ff', '31_60': '#c9821b', '61_90': '#e0a24a', '90_plus': '#d94848' };
  return (
    <div className="space-y-2.5">
      {buckets.map((b) => (
        <div key={b.key} className="flex items-center gap-3 text-xs">
          <span className="w-14 text-muted">{tr(b.label)}</span>
          <div className="h-3.5 flex-1 overflow-hidden rounded-md bg-slate-100">
            <div className="h-full rounded-md transition-all duration-700" style={{ width: `${(b.amount / max) * 100}%`, background: colors[b.key] }} />
          </div>
          <span className="num w-16 text-end font-semibold">{compact(b.amount)}</span>
        </div>
      ))}
    </div>
  );
}
