'use client';
import { CheckCircle2 } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';
import { ApprovalRow } from '@/components/approval';
import { Card, Empty, PageHeader, PageSkeleton, Tabs } from '@/components/ui';
import { useApi } from '@/lib/api';
import { time } from '@/lib/format';
import { t, tr } from '@/lib/i18n';

export default function Approvals() {
  const [tab, setTab] = useState<'pending' | 'executed' | 'rejected' | 'all'>('pending');
  const { data, isLoading } = useApi<any>(`/approvals?status=${tab}`);
  const c = data?.counts ?? {};
  return (
    <>
      <PageHeader title={t('Approval queue')} sub={t(
        'The agent proposes, a human decides. Every proposal passed a ledger pre-flight before it got here.'
      )} />
      <div className="mb-4"><Tabs value={tab} onChange={setTab} items={[
        { value: 'pending', label: t('Pending'), count: c.pending ?? 0 }, { value: 'executed', label: t('Executed'), count: c.executed ?? 0 },
        { value: 'rejected', label: t('Rejected'), count: c.rejected ?? 0 }, { value: 'all', label: t('All') }]} /></div>
      {isLoading ? <PageSkeleton /> : (
        <Card>
          {!data.approvals.length ? <Empty icon={<CheckCircle2 className="h-5 w-5" />} title={t('All clear')} sub={t('New proposals from chats and nightly automations will appear here.')} /> :
            data.approvals.map((a: any) => (
              <div key={a.id} className="border-t border-line pt-3 first:border-0 first:pt-0">
                <ApprovalRow a={a} />
                <div className="-mt-1 mb-3 ms-11 flex flex-wrap gap-x-4 gap-y-1 text-[11.5px] text-muted">
                  <span>#{a.id} · {tr(a.tool)}</span><span>{time(a.created_at)}</span>
                  {a.run_id && <Link href={`/traces?run=${a.run_id}`} className="text-brand">{t('View agent trace')}</Link>}
                  {a.decided_by && <span>{t('Decided by {decided_by}', {
                      decided_by: a.decided_by
                    })}</span>}
                  {a.result?.error && <span className="text-bad">{a.result.error}</span>}
                </div>
              </div>
            ))}
        </Card>
      )}
    </>
  );
}
