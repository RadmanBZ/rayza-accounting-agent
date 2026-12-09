'use client';
import { motion } from 'motion/react';
import { AlertTriangle, CheckCircle2, Landmark, Mail, Receipt, ScrollText, Sparkles, Wallet } from 'lucide-react';
import { Badge, Button } from '@/components/ui';
import { post, useAction } from '@/lib/api';
import { cn } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

const toolIcon: Record<string, any> = {
  post_journal_entry: [ScrollText, 'bg-brand-soft text-brand'], void_invoice: [AlertTriangle, 'bg-bad-soft text-bad'],
  match_bank_transactions: [Landmark, 'bg-good-soft text-good'], send_payment_reminders: [Mail, 'bg-warn-soft text-warn'],
  run_depreciation: [Receipt, 'bg-slate-100 text-slate-600'], lock_period: [CheckCircle2, 'bg-navy-900 text-white'],
  run_payroll: [Wallet, 'bg-brand-soft text-brand'], create_invoice: [Receipt, 'bg-brand-soft text-brand'],
};

export function ApprovalRow({ a, compact }: { a: any; compact?: boolean }) {
  const approve = useAction(() => post(`/approvals/${a.id}/approve`), { success: (r: any) => (r.status === 'executed' ? t('Done: {title}', { title: tr(a.title) }) : t('Failed: {error}', { error: r.result?.error })) });
  const reject = useAction(() => post(`/approvals/${a.id}/reject`, { reason: 'Rejected from dashboard' }), { success: t('Rejected') });
  const [Icon, cls] = toolIcon[a.tool] ?? [Sparkles, 'bg-brand-soft text-brand'];
  return (
    <motion.div layout className="flex items-start gap-3 border-t border-line py-3 first:border-0 first:pt-0">
      <div className={cn('grid h-8 w-8 shrink-0 place-items-center rounded-[10px]', cls)}><Icon className="h-4 w-4" /></div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2"><b className="truncate text-[13px] font-semibold">{tr(a.title)}</b>{a.risk === 'high' && <Badge tone="red">{t('high')}</Badge>}</div>
        <p className="mt-0.5 line-clamp-2 text-xs leading-relaxed text-muted">{a.detail}</p>
      </div>
      {a.status === 'pending' ? (
        <div className={cn('flex shrink-0 gap-1.5', compact && 'hidden sm:flex')}>
          <Button size="sm" variant="ghost" onClick={() => reject.mutate(undefined)} loading={reject.isPending} aria-label={t('Reject')}>✕</Button>
          <Button size="sm" onClick={() => approve.mutate(undefined)} loading={approve.isPending}>{t('Approve')}</Button>
        </div>
      ) : <Badge tone={a.status === 'executed' ? 'green' : 'gray'}>{tr(a.status)}</Badge>}
    </motion.div>
  );
}

