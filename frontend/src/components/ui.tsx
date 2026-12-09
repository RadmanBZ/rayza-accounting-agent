'use client';
import { AnimatePresence, motion } from 'motion/react';
import { Loader2, X } from 'lucide-react';
import type { ReactNode } from 'react';
import { cn, omr } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

export function Card({ className, children, ...rest }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn('rounded-2xl border border-line bg-white p-5 shadow-card', className)} {...rest}>
      {children}
    </div>
  );
}

export function CardHead({ title, sub, right }: { title: ReactNode; sub?: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-4 flex items-start gap-3">
      <div className="min-w-0">
        <h3 className="text-[14.5px] font-semibold tracking-tight">{title}</h3>
        {sub && <p className="mt-0.5 text-xs text-muted">{sub}</p>}
      </div>
      {right && <div className="ms-auto flex shrink-0 items-center gap-2">{right}</div>}
    </div>
  );
}

const tones = {
  blue: 'bg-brand-soft text-brand',
  green: 'bg-good-soft text-good',
  amber: 'bg-warn-soft text-warn',
  red: 'bg-bad-soft text-bad',
  gray: 'bg-slate-100 text-slate-600',
  navy: 'bg-navy-900 text-white',
};
export type Tone = keyof typeof tones;

export function Badge({ tone = 'blue', children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold', tones[tone], className)}>
      {children}
    </span>
  );
}

export const statusTone: Record<string, Tone> = {
  paid: 'green', posted: 'blue', partial: 'amber', draft: 'gray', void: 'gray', overdue: 'red', matched: 'green',
  suggested: 'blue', unmatched: 'amber', excluded: 'gray', pending: 'amber', executed: 'green', rejected: 'gray',
  failed: 'red', done: 'green', awaiting: 'amber', blocked: 'red', error: 'red', running: 'blue', open: 'blue', closed: 'navy',
  high: 'red', medium: 'amber', low: 'gray', ok: 'green',
};

export function Status({ value }: { value: string }) {
  return <Badge tone={statusTone[value] ?? 'gray'}>{tr(value.replace(/_/g, ' '))}</Badge>;
}

export function Button({
  variant = 'primary', size = 'md', loading, className, children, ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'ghost' | 'soft' | 'danger'; size?: 'sm' | 'md'; loading?: boolean }) {
  const v = {
    primary: 'bg-navy-900 text-white shadow-[0_4px_12px_rgba(11,27,63,.2)] hover:bg-navy-800',
    ghost: 'border border-line bg-white text-ink hover:bg-slate-50',
    soft: 'bg-brand-soft text-brand hover:bg-[#dce5ff]',
    danger: 'bg-bad text-white hover:bg-red-600',
  }[variant];
  const s = size === 'sm' ? 'h-8 px-3 text-xs' : 'h-10 px-4 text-[13px]';
  return (
    <button
      className={cn('inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition active:scale-[.98] disabled:opacity-50', v, s, className)}
      disabled={loading || rest.disabled}
      {...rest}
    >
      {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
      {children}
    </button>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('skeleton', className)} />;
}

export function PageSkeleton() {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-28 rounded-2xl" />)}
      </div>
      <Skeleton className="h-72 rounded-2xl" />
      <Skeleton className="h-48 rounded-2xl" />
    </div>
  );
}

export function PageHeader({ title, sub, actions }: { title: string; sub?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end gap-3">
      <div className="min-w-0">
        <h1 className="text-[22px] font-semibold tracking-tight md:text-2xl">{title}</h1>
        {sub && <p className="mt-0.5 text-[13px] text-muted">{sub}</p>}
      </div>
      {actions && <div className="ms-auto flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function Tabs<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: { value: T; label: string; count?: number }[] }) {
  return (
    <div className="scroll-thin flex max-w-full gap-1 overflow-x-auto rounded-xl bg-slate-100/80 p-1 text-[13px] font-medium text-muted">
      {items.map((it) => (
        <button
          key={it.value}
          onClick={() => onChange(it.value)}
          className={cn('relative whitespace-nowrap rounded-lg px-3 py-1.5 transition', value === it.value ? 'text-ink' : 'hover:text-ink')}
        >
          {value === it.value && (
            <motion.span layoutId={`tab-${items.map((i) => i.value).join()}`} className="absolute inset-0 rounded-lg bg-white shadow-sm" transition={{ type: 'spring', duration: 0.35, bounce: 0.15 }} />
          )}
          <span className="relative">
            {tr(it.label)}
            {it.count != null && <span className="ms-1.5 rounded-full bg-slate-200 px-1.5 text-[10.5px]">{it.count}</span>}
          </span>
        </button>
      ))}
    </div>
  );
}

export function Money({ value, className, currency }: { value: number; className?: string; currency?: string }) {
  return (
    <span className={cn('num whitespace-nowrap', value < 0 && 'text-bad', className)}>
      {currency && <span className="me-1 text-[0.8em] font-medium text-muted">{currency}</span>}
      {value < 0 ? `(${omr(-value)})` : omr(value)}
    </span>
  );
}

export function Empty({ icon, title, sub }: { icon?: ReactNode; title: string; sub?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      <div className="mb-3 grid h-12 w-12 place-items-center rounded-2xl bg-brand-soft text-brand">{icon}</div>
      <p className="font-semibold">{title}</p>
      {sub && <p className="mt-1 max-w-sm text-sm text-muted">{sub}</p>}
    </div>
  );
}

export function Sheet({ open, onClose, title, children, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; wide?: boolean }) {
  return (
    <AnimatePresence>
      {open && (
        <motion.div className="fixed inset-0 z-50 flex items-end justify-center md:items-center" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          <div className="absolute inset-0 bg-navy-950/40 backdrop-blur-[2px]" onClick={onClose} />
          <motion.div
            initial={{ y: 40, opacity: 0, scale: 0.98 }} animate={{ y: 0, opacity: 1, scale: 1 }} exit={{ y: 30, opacity: 0 }}
            transition={{ type: 'spring', duration: 0.4, bounce: 0.12 }}
            className={cn('relative max-h-[90vh] w-full overflow-y-auto rounded-t-3xl bg-white p-5 shadow-lift md:rounded-3xl', wide ? 'md:max-w-3xl' : 'md:max-w-lg')}
          >
            <div className="mb-4 flex items-center">
              <h3 className="text-lg font-semibold tracking-tight">{title}</h3>
              <button onClick={onClose} className="ms-auto grid h-8 w-8 place-items-center rounded-lg hover:bg-slate-100" aria-label={t('Close')}><X className="h-4 w-4" /></button>
            </div>
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-semibold text-muted">{label}</span>
      {children}
    </label>
  );
}

export const inputCls = 'h-10 w-full rounded-xl border border-line bg-white px-3 text-sm outline-none transition focus:border-brand focus:ring-4 focus:ring-brand/10';

export function Stagger({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <motion.div className={className} initial="hidden" animate="show" variants={{ hidden: {}, show: { transition: { staggerChildren: 0.05 } } }}>
      {children}
    </motion.div>
  );
}

export function Rise({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <motion.div className={className} variants={{ hidden: { opacity: 0, y: 12 }, show: { opacity: 1, y: 0, transition: { type: 'spring', duration: 0.5, bounce: 0.1 } } }}>
      {children}
    </motion.div>
  );
}

export type Col<T> = { key: string; label: string; render: (r: T) => ReactNode; align?: 'right'; hideMobile?: boolean; className?: string };

export function DataTable<T>({ rows, cols, onRow, mobile, empty, dense }: {
  rows: T[]; cols: Col<T>[]; onRow?: (r: T) => void; mobile?: (r: T) => ReactNode; empty?: string; dense?: boolean;
}) {
  if (!rows.length) return <Empty title={empty ?? t('Nothing here yet')} />;
  return (
    <>
      <div className={cn('scroll-thin overflow-x-auto', mobile && 'hidden md:block')}>
        <table className="w-full text-[13px]">
          <thead>
            <tr className="border-b border-line text-start text-[11px] font-semibold uppercase tracking-wider text-muted">
              {cols.map((c) => (
                <th key={c.key} className={cn('whitespace-nowrap px-3 py-2.5 font-semibold', c.align === 'right' && 'text-end', c.className)}>{tr(c.label)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} onClick={() => onRow?.(r)} className={cn('border-b border-line/70 last:border-0 transition', onRow && 'cursor-pointer hover:bg-slate-50/80')}>
                {cols.map((c) => (
                  <td key={c.key} className={cn('whitespace-nowrap px-3', dense ? 'py-2' : 'py-3', c.align === 'right' && 'num text-end', c.className)}>{c.render(r)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {mobile && (
        <div className="divide-y divide-line md:hidden">
          {rows.map((r, i) => (
            <div key={i} onClick={() => onRow?.(r)} className="py-3 active:bg-slate-50">{mobile(r)}</div>
          ))}
        </div>
      )}
    </>
  );
}

export function Kpi({ label, value, currency = 'OMR', delta, deltaTone, note, icon, children }: {
  label: string; value: number; currency?: string; delta?: string; deltaTone?: Tone; note?: string; icon?: ReactNode; children?: ReactNode;
}) {
  return (
    <Card className="relative overflow-hidden p-4 md:p-5">
      <div className="flex items-center gap-2 text-[12.5px] font-medium text-muted">
        {icon && <span className="grid h-6 w-6 place-items-center rounded-lg bg-brand-soft text-brand">{icon}</span>}
        {label}
      </div>
      <div className="num mt-2 text-lg font-semibold tracking-tight md:text-[24px]">
        <span className="me-1 text-[12px] font-medium text-muted md:text-[13px]">{currency}</span>
        {omr(value)}
      </div>
      <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
        {delta && <Badge tone={deltaTone ?? 'blue'}>{delta}</Badge>}
        {note && <span className="hidden text-xs text-muted md:inline">{note}</span>}
      </div>
      {children}
    </Card>
  );
}
