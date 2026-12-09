'use client';
import { motion } from 'motion/react';
import { ArrowRight, BadgePercent, CheckCircle2, ShieldCheck, Sparkles } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { DemoBanner } from '@/components/demo-banner';
import { LangSwitch } from '@/components/lang-switch';
import { Logo } from '@/components/shell';
import { Button, inputCls } from '@/components/ui';
import { api } from '@/lib/api';
import { t, tr } from '@/lib/i18n';

export default function Login() {
  const router = useRouter();
  const [email, setEmail] = useState('admin@rayza.demo');
  const [password, setPassword] = useState('Rayza-Demo-2026');
  const [err, setErr] = useState('');
  const [loading, setLoading] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setErr('');
    try {
      const r = await api<any>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
      localStorage.setItem('rayza.token', r.token);
      localStorage.removeItem('rayza.org');
      router.replace('/');
    } catch (e: any) {
      setErr(e.message);
      setLoading(false);
    }
  }
  return (
    <>
      <DemoBanner />
      <div className="relative grid min-h-screen lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <LangSwitch className="absolute end-5 top-5 z-10" />
        <div className="relative hidden overflow-hidden bg-navy-900 p-12 text-white lg:flex lg:flex-col">
          <div className="absolute -end-32 -top-32 h-[480px] w-[480px] rounded-full bg-[radial-gradient(circle,rgba(110,147,255,.35),transparent_65%)]" />
          <div className="absolute -bottom-40 -start-24 h-[420px] w-[420px] rounded-full bg-[radial-gradient(circle,rgba(47,91,234,.3),transparent_65%)]" />
          <div className="relative flex items-center gap-3"><Logo size={36} /><span className="text-lg font-bold">{t('RAYZA Books')}</span></div>
          <div className="relative mt-auto max-w-lg">
            <motion.h1 initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="text-4xl font-semibold leading-tight tracking-tight">{t('Your books, closed by an agent.')}<br /><span className="text-[#9fb6ff]">{t('Approved by you.')}</span>
            </motion.h1>
            <p className="mt-4 text-[15px] leading-relaxed text-[#c9d3ea]">{t(
              'Double-entry ledger, Oman VAT, payroll, bank reconciliation and IFRS reports in one place, with an AI accountant that plans, calls tools and asks before it changes anything.'
            )}</p>
            <div className="mt-8 grid grid-cols-2 gap-3 text-[13px]">
              {[[Sparkles, '28 agent tools with planning'], [CheckCircle2, 'Human approval for every write'], [BadgePercent, 'Oman VAT return, boxes 1a–6d'], [ShieldCheck, 'Hash-chained audit trail']].map(([I, label]: any) => (
                <div key={label} className="flex items-center gap-2 rounded-xl bg-white/5 p-3"><I className="h-4 w-4 text-[#9fb6ff]" />{tr(label)}</div>
              ))}
            </div>
          </div>
        </div>
        <div className="flex items-center justify-center p-6">
          <motion.form initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} onSubmit={submit} className="w-full max-w-sm">
            <div className="mb-8 flex items-center gap-3 lg:hidden"><Logo size={34} /><span className="text-lg font-bold">{t('RAYZA Books')}</span></div>
            <h2 className="text-2xl font-semibold tracking-tight">{t('Sign in')}</h2>
            <p className="mt-1 text-sm text-muted">{t('Demo credentials are filled in for you.')}</p>
            <div className="mt-6 space-y-3">
              <input className={inputCls} value={email} onChange={(e) => setEmail(e.target.value)} type="email" autoComplete="username" aria-label={t('Email')} />
              <input className={inputCls} value={password} onChange={(e) => setPassword(e.target.value)} type="password" autoComplete="current-password" aria-label={t('Password')} />
            </div>
            {err && <p className="mt-3 text-sm text-bad">{err}</p>}
            <Button className="mt-5 w-full" loading={loading}>{t('Continue')} <ArrowRight className='h-4 w-4 rtl:-scale-x-100' /></Button>
            <p className="mt-6 text-center text-xs text-muted">{t('Al Mouj Group · 3 entities · demo data')}</p>
          </motion.form>
        </div>
      </div>
    </>
  );
}
