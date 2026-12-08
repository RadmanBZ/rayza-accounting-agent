'use client';
import { CheckCircle2 } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';
import { ApprovalRow } from '@/components/approval';
import { Card, Empty, PageHeader, PageSkeleton, Tabs } from '@/components/ui';
import { useApi } from '@/lib/api';
import { time } from '@/lib/format';

export default function Approvals() {
  const [tab, setTab] = useState<'pending' | 'executed' | 'rejected' | 'all'>('pending');
  const { data, isLoading } = useApi<any>(`/approvals?status=${tab}`);
  const c = data?.counts ?? {};
  return (
    <>
      <PageHeader title="Approval queue" sub="The agent proposes, a human decides. Every proposal passed a ledger pre-flight before it got here." />
      <div className="mb-4"><Tabs value={tab} onChange={setTab} items={[
        { value: 'pending', label: 'Pending', count: c.pending ?? 0 }, { value: 'executed', label: 'Executed', count: c.executed ?? 0 },
        { value: 'rejected', label: 'Rejected', count: c.rejected ?? 0 }, { value: 'all', label: 'All' }]} /></div>
      {isLoading ? <PageSkeleton /> : (
        <Card>
          {!data.approvals.length ? <Empty icon={<CheckCircle2 className="h-5 w-5" />} title="All clear" sub="New proposals from chats and nightly automations will appear here." /> :
            data.approvals.map((a: any) => (
              <div key={a.id} className="border-t border-line pt-3 first:border-0 first:pt-0">
                <ApprovalRow a={a} />
                <div className="-mt-1 mb-3 ml-11 flex flex-wrap gap-x-4 gap-y-1 text-[11.5px] text-muted">
                  <span>#{a.id} · {a.tool}</span><span>{time(a.created_at)}</span>
                  {a.run_id && <Link href={`/traces?run=${a.run_id}`} className="text-brand">View agent trace</Link>}
                  {a.decided_by && <span>Decided by {a.decided_by}</span>}
                  {a.result?.error && <span className="text-bad">{a.result.error}</span>}
                </div>
              </div>
            ))}
        </Card>
      )}
    </>
  );
}
