'use client';
import { Github, Info } from 'lucide-react';
import { IS_DEMO } from '@/lib/demo';
import { cn } from '@/lib/format';
import { t } from '@/lib/i18n';

/** Shown only in the static GitHub Pages build: says plainly that data is a recorded, read-only snapshot. */
export function DemoBanner({ className }: { className?: string }) {
  if (!IS_DEMO) return null;
  return (
    <div className={cn('flex items-center justify-center gap-2 bg-navy-900 px-4 py-1.5 text-center text-[12px] text-[#c9d3ea]', className)}>
      <Info className="h-3.5 w-3.5 shrink-0 text-[#9fb6ff]" />
      <span><b className="font-semibold text-white">{t('Live demo')}</b> {t('· read-only snapshot of the real API')}<span className="hidden md:inline"> {t('· seeded books, agent replies are recorded runs')}</span></span>
      <a href="https://github.com/RadmanBZ/rayza-accounting-agent" target="_blank" rel="noreferrer" className="ms-1 hidden items-center gap-1 font-semibold text-white underline-offset-2 hover:underline sm:inline-flex">
        <Github className="h-3.5 w-3.5" />{t('Source')}</a>
    </div>
  );
}
