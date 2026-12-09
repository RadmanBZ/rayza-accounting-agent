'use client';
import { ShieldCheck, ShieldX } from 'lucide-react';
import { useState } from 'react';
import { Badge, Button, Card, DataTable, PageHeader, PageSkeleton, Tabs } from '@/components/ui';
import { api, useApi } from '@/lib/api';
import { time } from '@/lib/format';
import { t } from '@/lib/i18n';

export default function Audit() {
  const [kind, setKind] = useState('');
  const { data, isLoading } = useApi<any>(`/audit?limit=200${kind ? `&actor_kind=${kind}` : ''}`);
  const [verify, setVerify] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  return (
    <>
      <PageHeader title={t('Audit log')} sub={t(
        'Append-only and hash-chained. Each row stores sha256(previous hash + payload); any edit breaks the chain.'
      )}
        actions={<Button loading={busy} onClick={async () => { setBusy(true); setVerify(await api('/audit/verify')); setBusy(false); }}><ShieldCheck className="h-4 w-4" />{t('Verify chain')}</Button>} />
      {verify && (
        <Card className={`mb-4 flex items-center gap-3 p-4 ${verify.valid ? 'border-good/30 bg-good-soft' : 'border-bad/30 bg-bad-soft'}`}>
          {verify.valid ? <ShieldCheck className="h-5 w-5 text-good" /> : <ShieldX className="h-5 w-5 text-bad" />}
          <span className="text-[13px] font-semibold">{verify.valid ? t('Chain intact: {checked} records verified', {
            checked: verify.checked.toLocaleString('en-US')
          }) : t('Chain broken at record #{broken_at}', {
            broken_at: verify.broken_at
          })}</span>
        </Card>
      )}
      <div className="mb-4"><Tabs value={kind} onChange={setKind} items={[{ value: '', label: t('Everyone') }, { value: 'user', label: t('People') }, { value: 'agent', label: t('Agent') }, { value: 'system', label: t('System') }]} /></div>
      {isLoading ? <PageSkeleton /> : (
        <Card>
          <DataTable rows={data.rows} dense cols={[
            { key: 'at', label: t('When'), render: (r: any) => <span className="whitespace-nowrap text-xs text-muted">{time(r.at)}</span> },
            { key: 'a', label: t('Actor'), render: (r: any) => <span className="flex items-center gap-1.5"><Badge tone={r.actor_kind === 'agent' ? 'blue' : r.actor_kind === 'user' ? 'green' : 'gray'}>{r.actor_kind}</Badge><span className="line-clamp-1 max-w-[180px] text-xs">{r.actor}</span></span> },
            { key: 'ac', label: t('Action'), render: (r: any) => <span className="font-mono text-[11.5px]">{r.action}</span> },
            { key: 'e', label: t('Entity'), render: (r: any) => <span className="text-xs">{r.entity} {r.entity_id}</span> },
            { key: 's', label: t('Summary'), render: (r: any) => <span className="line-clamp-1 max-w-xs text-[12.5px]">{r.summary}</span> },
            { key: 'h', label: t('Hash'), render: (r: any) => <span className="font-mono text-[11px] text-muted">{r.hash}…</span> },
          ]} mobile={(r: any) => <div><div className="flex items-center gap-2"><Badge tone={r.actor_kind === 'agent' ? 'blue' : 'green'}>{r.actor_kind}</Badge><span className="font-mono text-[11.5px]">{r.action}</span><span className="ms-auto text-[11px] text-muted">{time(r.at)}</span></div><div className="mt-1 truncate text-xs text-muted">{r.summary}</div></div>} />
        </Card>
      )}
    </>
  );
}
