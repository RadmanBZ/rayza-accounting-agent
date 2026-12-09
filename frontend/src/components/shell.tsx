'use client';
import { Command } from 'cmdk';
import { AnimatePresence, motion } from 'motion/react';
import { ChevronsUpDown, Grid3x3, Home, Landmark, LogOut, Search, Sparkles, CheckCircle2, Check } from 'lucide-react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { type ReactNode, useEffect, useState, useSyncExternalStore } from 'react';
import { DemoBanner } from './demo-banner';
import { LangSwitch } from './lang-switch';
import { getOrg, setOrg, useApi } from '@/lib/api';
import { cn } from '@/lib/format';
import { ALL, NAV } from './nav';
import { t, tr } from '@/lib/i18n';

export function Logo({ size = 30 }: { size?: number }) {
  return (
    <div
      className="grid shrink-0 place-items-center rounded-[9px] bg-gradient-to-br from-[#5b85ff] via-brand to-navy-700 shadow-[0_6px_16px_rgba(47,91,234,.45),inset_0_1px_0_rgba(255,255,255,.35)]"
      style={{ width: size, height: size }}
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth={2.4} strokeLinecap="round" style={{ width: size * 0.53, height: size * 0.53 }}>
        <path d="M5 19V5h7a4 4 0 0 1 0 8H5m7 0 5 6" />
      </svg>
    </div>
  );
}

function useBadges() {
  const { data: ap } = useApi<any>('/approvals?status=pending', { refetchInterval: 30_000 });
  const { data: bank } = useApi<any>('/banking/transactions?status=open');
  const { data: od } = useApi<any>('/invoices?kind=sales&status=overdue');
  return { approvals: ap?.approvals?.length ?? 0, bank: bank?.transactions?.length ?? 0, overdue: od?.total ?? 0 };
}

function EntitySwitcher({ me, dark }: { me: any; dark?: boolean }) {
  const [open, setOpen] = useState(false);
  const current = me?.entities?.find((e: any) => String(e.id) === getOrg()) ?? me?.entities?.[0];
  return (
    <div className="relative">
      <button onClick={() => setOpen(!open)} className={cn('flex w-full items-center gap-2.5 rounded-xl p-2.5 text-start text-[12.5px]', dark ? 'bg-white/5 hover:bg-white/10' : 'hover:bg-slate-100')}>
        <div className="grid h-8 w-8 place-items-center rounded-full bg-gradient-to-br from-[#f0c987] to-warn text-xs font-bold text-white">
          {current?.name?.split(' ').slice(0, 2).map((w: string) => w[0]).join('') ?? '··'}
        </div>
        <div className="min-w-0 flex-1">
          <div className={cn('truncate font-semibold', dark ? 'text-white' : 'text-ink')}>{current?.name ?? t('Loading…')}</div>
          <div className={cn('text-[11px]', dark ? 'text-[#8fa2cc]' : 'text-muted')}>{t('{length} entities · {currency}', {
              length: me?.entities?.length ?? 0,
              currency: current?.currency ?? 'OMR'
            })}</div>
        </div>
        <ChevronsUpDown className={cn('h-4 w-4', dark ? 'text-[#8fa2cc]' : 'text-muted')} />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 6 }}
            className="absolute bottom-full start-0 z-50 mb-2 w-full min-w-60 rounded-xl border border-line bg-white p-1.5 text-ink shadow-lift">
            {me?.entities?.map((e: any) => (
              <button key={e.id} onClick={() => { setOrg(e.id); setOpen(false); }} className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-start text-[13px] hover:bg-slate-50">
                <span className="flex-1"><b className="font-semibold">{tr(e.name)}</b><br /><span className="text-[11px] text-muted">{t('VAT {vat_number} · {role}', {
                    vat_number: e.vat_number,
                    role: e.role
                  })}</span></span>
                {e.id === current?.id && <Check className="h-4 w-4 text-brand" />}
              </button>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function Sidebar({ me }: { me: any }) {
  const path = usePathname();
  const badges = useBadges();
  return (
    <aside className="fixed inset-y-0 start-0 z-30 hidden w-[248px] flex-col bg-navy-900 px-3.5 py-4 text-[#c9d3ea] lg:flex">
      <div className="flex items-center gap-2.5 px-2 pb-3">
        <Logo />
        <div className="leading-tight">
          <div className="text-[15.5px] font-bold tracking-tight text-white">{t('RAYZA Books')}</div>
          <div className="text-[11px] font-medium text-[#8fa2cc]">{t('AI Accounting Agent')}</div>
        </div>
      </div>
      <nav className="scroll-thin -mx-1 flex-1 overflow-y-auto px-1">
        {NAV.map((g) => (
          <div key={g.group ?? 'top'}>
            {g.group && <div className="px-2.5 pb-1 pt-3 text-[10px] font-semibold uppercase tracking-[.09em] text-[#6f82ae]">{tr(g.group)}</div>}
            {g.items.map((it) => {
              const active = it.href === '/' ? path === '/' : path.startsWith(it.href);
              const n = it.badge ? badges[it.badge] : 0;
              return (
                <Link key={it.href} href={it.href} className={cn('relative flex items-center gap-2.5 rounded-lg px-2.5 py-[6px] text-[13px] font-medium transition', active ? 'text-white' : 'hover:bg-white/5 hover:text-white')}>
                  {active && <motion.span layoutId="nav-active" className="absolute inset-0 rounded-lg bg-white/10 shadow-[inset_2px_0_0_#6e93ff] rtl:shadow-[inset_-2px_0_0_#6e93ff]" transition={{ type: 'spring', duration: 0.4, bounce: 0.15 }} />}
                  <it.icon className="relative h-4 w-4 opacity-85" />
                  <span className="relative">{tr(it.label)}</span>
                  {n > 0 && (
                    <span className={cn('relative ms-auto rounded-full px-1.5 text-[10.5px] font-semibold text-white', it.badge === 'approvals' ? 'bg-brand' : it.badge === 'bank' ? 'bg-warn' : 'bg-bad')}>{n}</span>
                  )}
                </Link>
              );
            })}
          </div>
        ))}
      </nav>
      <div className="pt-2"><EntitySwitcher me={me} dark /></div>
    </aside>
  );
}

function Palette({ open, setOpen }: { open: boolean; setOpen: (v: boolean) => void }) {
  const router = useRouter();
  const [q, setQ] = useState('');
  const { data } = useApi<any>(q.length > 1 ? `/search?q=${encodeURIComponent(q)}` : null);
  const go = (href: string) => { setOpen(false); setQ(''); router.push(href); };
  return (
    <AnimatePresence>
      {open && (
        <motion.div className="fixed inset-0 z-[60] flex items-start justify-center bg-navy-950/40 p-4 pt-[12vh] backdrop-blur-[2px]" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setOpen(false)}>
          <motion.div initial={{ scale: 0.97, y: -8 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.97 }} onClick={(e) => e.stopPropagation()} className="w-full max-w-xl overflow-hidden rounded-2xl border border-line bg-white shadow-lift">
            <Command shouldFilter={false}>
              <div className="flex items-center gap-2 border-b border-line px-4">
                <Search className="h-4 w-4 text-muted" />
                <Command.Input autoFocus value={q} onValueChange={setQ} placeholder={t('Search accounts, invoices, contacts, pages… or ask RAYZA')} className="h-12 flex-1 bg-transparent text-sm outline-none" />
              </div>
              <Command.List className="max-h-80 overflow-y-auto p-2 text-sm">
                {q.length > 2 && (
                  <Command.Item onSelect={() => go(`/assistant?q=${encodeURIComponent(q)}`)} className="flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 data-[selected=true]:bg-brand-soft">
                    <Sparkles className="h-4 w-4 text-brand" /> {t('Ask RAYZA:')} <b className="font-semibold">{q}</b>
                  </Command.Item>
                )}
                {data?.results?.map((r: any) => (
                  <Command.Item key={r.type + r.id} onSelect={() => go(r.href)} className="flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 data-[selected=true]:bg-slate-100">
                    <span className="w-16 text-[11px] uppercase text-muted">{tr(r.type)}</span>{tr(r.label)}
                  </Command.Item>
                ))}
                {ALL.filter((i) => i.label.toLowerCase().includes(q.toLowerCase())).map((i) => (
                  <Command.Item key={i.href} onSelect={() => go(i.href)} className="flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 data-[selected=true]:bg-slate-100">
                    <i.icon className="h-4 w-4 text-muted" /> {tr(i.label)}
                  </Command.Item>
                ))}
              </Command.List>
            </Command>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

function MobileBar({ onMore }: { onMore: () => void }) {
  const path = usePathname();
  const badges = useBadges();
  const items = [
    { href: '/', label: t('Home'), icon: Home },
    { href: '/banking', label: t('Bank'), icon: Landmark },
    { href: '/assistant', label: '', icon: Sparkles, fab: true },
    { href: '/approvals', label: t('Approve'), icon: CheckCircle2, n: badges.approvals },
  ];
  return (
    <div className="fixed inset-x-0 bottom-0 z-40 flex justify-around border-t border-line bg-white/90 px-1.5 pb-[calc(env(safe-area-inset-bottom)+8px)] pt-2 backdrop-blur-xl lg:hidden">
      {items.map((it) => {
        const active = it.href === '/' ? path === '/' : path.startsWith(it.href);
        if (it.fab)
          return (
            <Link key={it.href} href={it.href} aria-label={t('Assistant')} className="-mt-6 grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-[#5b85ff] to-navy-700 text-white shadow-[0_8px_20px_rgba(27,58,158,.45)]">
              <it.icon className="h-5 w-5" />
            </Link>
          );
        return (
          <Link key={it.href} href={it.href} className={cn('relative flex w-16 flex-col items-center gap-0.5 text-[10.5px] font-medium', active ? 'text-navy-900' : 'text-muted')}>
            <it.icon className="h-5 w-5" />
            {tr(it.label)}
            {!!it.n && <span className="absolute -top-1 end-3 rounded-full bg-brand px-1.5 text-[9.5px] font-bold text-white">{it.n}</span>}
          </Link>
        );
      })}
      <button onClick={onMore} className="flex w-16 flex-col items-center gap-0.5 text-[10.5px] font-medium text-muted">
        <Grid3x3 className="h-5 w-5" /> {t('More')}</button>
    </div>
  );
}

function MoreSheet({ open, onClose, me }: { open: boolean; onClose: () => void; me: any }) {
  return (
    <AnimatePresence>
      {open && (
        <motion.div className="fixed inset-0 z-50 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          <div className="absolute inset-0 bg-navy-950/40" onClick={onClose} />
          <motion.div initial={{ y: '100%' }} animate={{ y: 0 }} exit={{ y: '100%' }} transition={{ type: 'spring', duration: 0.45, bounce: 0.1 }}
            className="absolute inset-x-0 bottom-0 max-h-[85vh] overflow-y-auto rounded-t-3xl bg-white p-5 pb-10">
            <div className="mx-auto mb-4 h-1 w-10 rounded-full bg-slate-200" />
            <EntitySwitcher me={me} />
            {NAV.filter((g) => g.group).map((g) => (
              <div key={g.group} className="mt-4">
                <div className="mb-2 text-[10.5px] font-semibold uppercase tracking-wider text-muted">{tr(g.group)}</div>
                <div className="grid grid-cols-4 gap-2">
                  {g.items.map((it) => (
                    <Link key={it.href} href={it.href} onClick={onClose} className="flex flex-col items-center gap-1.5 rounded-2xl p-2 text-center text-[11px] font-medium active:bg-slate-50">
                      <span className="grid h-11 w-11 place-items-center rounded-2xl bg-brand-soft text-brand"><it.icon className="h-5 w-5" /></span>
                      {tr(it.label)}
                    </Link>
                  ))}
                </div>
              </div>
            ))}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

const noop = () => () => {};
const hasToken = () => !!localStorage.getItem('rayza.token');

export function Shell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const ready = useSyncExternalStore(noop, hasToken, () => false);
  const [palette, setPalette] = useState(false);
  const [more, setMore] = useState(false);
  const { data: me } = useApi<any>(ready ? '/me' : null);
  useEffect(() => {
    // Token lives in localStorage, which only exists after hydration.
    if (!hasToken()) router.replace('/login');
    const k = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') { e.preventDefault(); setPalette((v) => !v); }
    };
    window.addEventListener('keydown', k);
    return () => window.removeEventListener('keydown', k);
  }, [router]);
  useEffect(() => {
    if (me?.entities?.length && !getOrg()) setOrg(me.entities[0].id);
  }, [me]);
  if (!ready) return null;
  const title = ALL.find((i) => (i.href === '/' ? path === '/' : path.startsWith(i.href)))?.label ?? 'RAYZA';
  const current = me?.entities?.find((e: any) => String(e.id) === getOrg()) ?? me?.entities?.[0];
  return (
    <div className="min-h-screen">
      <Sidebar me={me} />
      <DemoBanner className="lg:ms-[248px]" />
      <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-line/0 bg-canvas/85 px-4 py-3 backdrop-blur-xl lg:ms-[248px] lg:px-8">
        <div className="flex items-center gap-2.5 lg:hidden">
          <Logo size={28} />
          <div className="leading-tight">
            <div className="text-[11px] text-muted">{current?.name ?? ''}</div>
            <div className="text-[15px] font-semibold tracking-tight">{tr(title)}</div>
          </div>
        </div>
        <button onClick={() => setPalette(true)} className="ms-auto flex h-10 items-center gap-2 rounded-xl border border-line bg-white px-3 text-[13px] text-slate-400 transition hover:border-slate-300 md:w-80">
          <Search className="h-4 w-4" /><span className="hidden md:inline">{t('Search or ask anything')}</span>
          <kbd className="ms-auto hidden rounded border border-line px-1.5 text-[11px] md:inline">⌘K</kbd>
        </button>
        <LangSwitch />
        <Link href="/assistant" className="hidden h-10 items-center gap-2 rounded-xl bg-navy-900 px-4 text-[13px] font-semibold text-white shadow-[0_4px_12px_rgba(11,27,63,.2)] md:flex">
          <Sparkles className="h-4 w-4" /> {t('Ask RAYZA')}</Link>
        <button onClick={() => { localStorage.removeItem('rayza.token'); router.replace('/login'); }} className="hidden h-10 w-10 place-items-center rounded-xl border border-line bg-white text-muted hover:text-ink md:grid" aria-label={t('Sign out')}>
          <LogOut className='h-4 w-4 rtl:-scale-x-100' />
        </button>
      </header>
      <main className="px-4 pb-28 pt-2 lg:ms-[248px] lg:px-8 lg:pb-12">
        <motion.div key={path + (getOrg() ?? '')} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, ease: 'easeOut' }}>
          {children}
        </motion.div>
      </main>
      <MobileBar onMore={() => setMore(true)} />
      <MoreSheet open={more} onClose={() => setMore(false)} me={me} />
      <Palette open={palette} setOpen={setPalette} />
    </div>
  );
}
