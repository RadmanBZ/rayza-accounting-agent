'use client';
import { ShieldCheck, ShieldX } from 'lucide-react';
import { useState } from 'react';
import { Badge, Button, Card, DataTable, PageHeader, PageSkeleton, Tabs } from '@/components/ui';
import { api, useApi } from '@/lib/api';
import { time } from '@/lib/format';

export default function Audit() {
  const [kind, setKind] = useState('');
  const { data, isLoading } = useApi<any>(`/audit?limit=200${kind ? `&actor_kind=${kind}` : ''}`);
  const [verify, setVerify] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  return (
    <>
      <PageHeader title="Audit log" sub="Append-only and hash-chained. Each row stores sha256(previous hash + payload); any edit breaks the chain."
        actions={<Button loading={busy} onClick={async () => { setBusy(true); setVerify(await api('/audit/verify')); setBusy(false); }}><ShieldCheck className="h-4 w-4" />Verify chain</Button>} />
      {verify && (
        <Card className={`mb-4 flex items-center gap-3 p-4 ${verify.valid ? 'border-good/30 bg-good-soft' : 'border-bad/30 bg-bad-soft'}`}>
          {verify.valid ? <ShieldCheck className="h-5 w-5 text-good" /> : <ShieldX className="h-5 w-5 text-bad" />}
          <span className="text-[13px] font-semibold">{verify.valid ? `Chain intact: ${verify.checked.toLocaleString()} records verified` : `Chain broken at record #${verify.broken_at}`}</span>
        </Card>
      )}
      <div className="mb-4"><Tabs value={kind} onChange={setKind} items={[{ value: '', label: 'Everyone' }, { value: 'user', label: 'People' }, { value: 'agent', label: 'Agent' }, { value: 'system', label: 'System' }]} /></div>
      {isLoading ? <PageSkeleton /> : (
        <Card>
          <DataTable rows={data.rows} dense cols={[
            { key: 'at', label: 'When', render: (r: any) => <span className="whitespace-nowrap text-xs text-muted">{time(r.at)}</span> },
            { key: 'a', label: 'Actor', render: (r: any) => <span className="flex items-center gap-1.5"><Badge tone={r.actor_kind === 'agent' ? 'blue' : r.actor_kind === 'user' ? 'green' : 'gray'}>{r.actor_kind}</Badge><span className="line-clamp-1 max-w-[180px] text-xs">{r.actor}</span></span> },
            { key: 'ac', label: 'Action', render: (r: any) => <span className="font-mono text-[11.5px]">{r.action}</span> },
            { key: 'e', label: 'Entity', render: (r: any) => <span className="text-xs">{r.entity} {r.entity_id}</span> },
            { key: 's', label: 'Summary', render: (r: any) => <span className="line-clamp-1 max-w-xs text-[12.5px]">{r.summary}</span> },
            { key: 'h', label: 'Hash', render: (r: any) => <span className="font-mono text-[11px] text-muted">{r.hash}…</span> },
          ]} mobile={(r: any) => <div><div className="flex items-center gap-2"><Badge tone={r.actor_kind === 'agent' ? 'blue' : 'green'}>{r.actor_kind}</Badge><span className="font-mono text-[11.5px]">{r.action}</span><span className="ml-auto text-[11px] text-muted">{time(r.at)}</span></div><div className="mt-1 truncate text-xs text-muted">{r.summary}</div></div>} />
        </Card>
      )}
    </>
  );
}
