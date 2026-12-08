import type { Metadata, Viewport } from 'next';
import { Inter, JetBrains_Mono } from 'next/font/google';
import './globals.css';
import { Providers } from './providers';

const inter = Inter({ subsets: ['latin'], variable: '--font-inter' });
const mono = JetBrains_Mono({ subsets: ['latin'], variable: '--font-mono-face' });

export const metadata: Metadata = {
  title: 'RAYZA Books · AI Accounting Agent',
  description: 'Double-entry accounting, GCC VAT, payroll and IFRS reports with a tool-calling AI agent.',
};
export const viewport: Viewport = { themeColor: '#0b1b3f', width: 'device-width', initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${mono.variable}`}>
      <body className="font-sans text-[14px]">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
