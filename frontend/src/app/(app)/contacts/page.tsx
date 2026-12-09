'use client';
import { useState } from 'react';
import { Badge, Card, Money, PageHeader, PageSkeleton, Tabs } from '@/components/ui';
import { useApi } from '@/lib/api';
import { t, tr } from '@/lib/i18n';

export default function Contacts() {
  const [kind, setKind] = useState<'customer' | 'vendor'>('customer');
  const { data, isLoading } = useApi<any>(`/contacts?kind=${kind}`);
  return (
    <>
      <PageHeader title={t('Customers & vendors')} sub={t('Counterparties with terms, VAT numbers and open balances.')} />
      <div className="mb-4"><Tabs value={kind} onChange={setKind} items={[{ value: 'customer', label: t('Customers') }, { value: 'vendor', label: t('Vendors') }]} /></div>
      {isLoading ? <PageSkeleton /> : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {data.contacts.map((c: any) => (
            <Card key={c.id} className="flex items-center gap-3 p-4 transition hover:shadow-lift">
              <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-brand-soft to-white text-sm font-bold text-brand">{c.name.split(' ').slice(0, 2).map((w: string) => w[0]).join('')}</div>
              <div className="min-w-0 flex-1">
                <div className="truncate text-[13.5px] font-semibold">{tr(c.name)}</div>
                <div className="flex items-center gap-1.5 text-xs text-muted"><Badge tone="gray">{c.country}</Badge>{t('Net {terms} ·', {
                    terms: c.terms
                  })} {c.email || t('no email')}</div>
              </div>
              <div className="text-end"><div className="text-[11px] text-muted">{t('Open')}</div><Money value={c.open_balance} className="text-[13px] font-semibold" /></div>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
