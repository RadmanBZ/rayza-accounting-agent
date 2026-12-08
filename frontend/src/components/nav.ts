import {
  Activity, BadgePercent, BookOpen, Building2, CheckCircle2, FileText, Gauge, Landmark, Layers, ListTree, Lock,
  PieChart, Receipt, ScrollText, Settings, ShieldCheck, Sparkles, Target, Users, Wallet,
} from 'lucide-react';

export type NavItem = { href: string; label: string; icon: typeof Gauge; badge?: 'approvals' | 'bank' | 'overdue' };

export const NAV: { group: string | null; items: NavItem[] }[] = [
  { group: null, items: [
    { href: '/', label: 'Dashboard', icon: Gauge },
    { href: '/assistant', label: 'Assistant', icon: Sparkles },
    { href: '/approvals', label: 'Approvals', icon: CheckCircle2, badge: 'approvals' },
  ] },
  { group: 'Accounting', items: [
    { href: '/ledger', label: 'General Ledger', icon: BookOpen },
    { href: '/accounts', label: 'Chart of Accounts', icon: ListTree },
    { href: '/journals', label: 'Journals', icon: ScrollText },
    { href: '/assets', label: 'Fixed Assets', icon: Building2 },
  ] },
  { group: 'Sales & Purchases', items: [
    { href: '/invoices', label: 'Invoices', icon: FileText, badge: 'overdue' },
    { href: '/bills', label: 'Bills & Expenses', icon: Receipt },
    { href: '/contacts', label: 'Customers & Vendors', icon: Users },
  ] },
  { group: 'Cash & Compliance', items: [
    { href: '/banking', label: 'Banking', icon: Landmark, badge: 'bank' },
    { href: '/tax', label: 'VAT & Tax', icon: BadgePercent },
    { href: '/payroll', label: 'Payroll', icon: Wallet },
    { href: '/budgets', label: 'Budgets', icon: Target },
  ] },
  { group: 'Insights & Control', items: [
    { href: '/reports', label: 'Reports', icon: PieChart },
    { href: '/close', label: 'Period Close', icon: Lock },
    { href: '/traces', label: 'Traces & Evals', icon: Activity },
    { href: '/audit', label: 'Audit Log', icon: ShieldCheck },
    { href: '/settings', label: 'Settings & Memory', icon: Settings },
  ] },
];

export const ALL = NAV.flatMap((g) => g.items);
export { Layers };
