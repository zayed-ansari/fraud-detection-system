import { useState, type ReactNode } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Bell,
  CreditCard,
  Landmark,
  LogOut,
  Menu,
  ReceiptText,
  Send,
  Settings,
  Shield,
  ShieldCheck,
  X,
} from 'lucide-react';
import { BrandMark } from '@/src/components/ui/BrandMark';
import { CountBadge } from '@/src/components/ui/StatusBadge';
import { useBank } from '@/src/context/BankContext';

interface CustomerLayoutProps {
  title: string;
  children: ReactNode;
  accountSubtitle?: string;
  shieldLabel?: string;
  showShield?: boolean;
  backLink?: { to: string; label: string };
  headerAction?: ReactNode;
  maxWidthClass?: string;
}

export function CustomerLayout({
  title,
  children,
  accountSubtitle,
  shieldLabel = 'Fraud screening',
  showShield = true,
  backLink,
  headerAction,
  maxWidthClass = 'max-w-5xl',
}: CustomerLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { user, pendingAlertCount, logout, error, dataLoaded } = useBank();
  const navigate = useNavigate();

  const activeUser = user!;

  const navItems = [
    { to: '/customer/overview', label: 'Account Overview', icon: Landmark },
    { to: '/customer/upi-transfer', label: 'UPI Money Transfer', icon: Send },
    { to: '/customer/atm-simulator', label: 'ATM Simulator', icon: CreditCard },
    { to: '/customer/history', label: 'Transaction History', icon: ReceiptText },
    {
      to: '/customer/notifications',
      label: 'Suspicious Alerts',
      icon: Bell,
      badge: pendingAlertCount,
    },
    {
      to: '/customer/verification',
      label: 'Verification Queue',
      icon: ShieldCheck,
    },
  ];

  async function handleSignOut() {
    try { await logout(); } catch { /* local session already cleared */ }
    navigate('/login');
  }


  const navClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center justify-between gap-2 px-2.5 py-2 rounded font-label text-label-lg transition-colors whitespace-nowrap ${
      isActive
        ? 'bg-light-primary-container text-light-on-primary-container font-semibold'
        : 'text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface'
    }`;

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-light-background text-light-on-background">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <button
          type="button"
          aria-label="Close navigation menu"
          className="fixed inset-0 bg-light-on-surface/40 z-30 lg:hidden cursor-default"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Left Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-60 bg-light-surface-container-lowest border-r border-light-outline-variant flex flex-col justify-between min-h-screen transition-transform duration-150 ease-surface-enter lg:translate-x-0 lg:static lg:shrink-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div>
          <div className="h-14 px-4 border-b border-light-outline-variant flex items-center justify-between">
            <Link
              to="/customer/overview"
              onClick={() => setSidebarOpen(false)}
              className="focus-visible:outline-2 focus-visible:outline-light-primary rounded-sm"
            >
              <BrandMark subtitle="Customer Portal" />
            </Link>
            <button
              type="button"
              className="lg:hidden p-1 rounded text-light-on-surface-variant hover:bg-light-surface-container-low"
              aria-label="Close menu"
              onClick={() => setSidebarOpen(false)}
            >
              <X className="w-5 h-5" aria-hidden="true" />
            </button>
          </div>

          <nav
            aria-label="Customer Banking Navigation"
            className="p-2 flex flex-col gap-1"
          >
            {navItems.map(({ to, label, icon: Icon, badge }) => (
              <NavLink
                key={to}
                to={to}
                onClick={() => setSidebarOpen(false)}
                className={navClass}
              >
                <span className="flex items-center gap-2 min-w-0">
                  <Icon className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />
                  <span className="truncate">{label}</span>
                </span>
                {typeof badge === 'number' && <CountBadge count={badge} />}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="p-2 border-t border-light-outline-variant flex flex-col gap-1">
          <NavLink
            to="/customer/settings"
            onClick={() => setSidebarOpen(false)}
            className={navClass}
          >
            <span className="flex items-center gap-2">
              <Settings className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />
              <span>Account Settings</span>
            </span>
          </NavLink>
          <button
            type="button"
            onClick={handleSignOut}
            className="flex items-center gap-2 px-2.5 py-2 rounded text-light-error hover:bg-light-error-container font-label text-label-lg transition-colors text-left whitespace-nowrap"
          >
            <LogOut className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 bg-light-surface-container-lowest border-b border-light-outline-variant px-4 lg:px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              className="lg:hidden p-1.5 rounded border border-light-outline-variant text-light-on-surface hover:bg-light-surface-container-low shrink-0"
              aria-label="Open navigation menu"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="w-[18px] h-[18px]" aria-hidden="true" />
            </button>
            {backLink && (
              <>
                <Link
                  to={backLink.to}
                  className="inline-flex items-center gap-1 text-light-on-surface-variant hover:text-light-on-surface font-label text-label-sm whitespace-nowrap shrink-0"
                >
                  <ArrowLeft className="w-4 h-4" aria-hidden="true" />
                  <span>{backLink.label}</span>
                </Link>
                <span className="text-light-outline-variant shrink-0">/</span>
              </>
            )}
            <h1
              className={`font-headline text-headline-md text-light-on-surface truncate ${
                backLink ? 'font-mono' : ''
              }`}
            >
              {title}
            </h1>
          </div>

          {headerAction ? (
            <div className="flex items-center gap-3 shrink-0">{headerAction}</div>
          ) : (
            <div className="flex items-center gap-4 shrink-0">
              {showShield && (
                <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-sm bg-light-success-container text-light-on-success-container font-label text-label-sm whitespace-nowrap">
                  <Shield className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span>{shieldLabel}</span>
                </div>
              )}
              <div className="flex items-center gap-2 pl-3 border-l border-light-outline-variant">
                <div className="w-8 h-8 rounded-full bg-light-primary-container text-light-on-primary-container flex items-center justify-center font-label text-label-sm font-semibold shrink-0">
                  {activeUser.initials}
                </div>
                <div className="hidden md:flex flex-col text-right">
                  <span className="font-label text-label-lg text-light-on-surface leading-tight whitespace-nowrap">
                    {activeUser.name}
                  </span>
                  <span className="font-mono text-mono-sm text-light-on-surface-variant leading-tight whitespace-nowrap">
                    {accountSubtitle || activeUser.accountLabel}
                  </span>
                </div>
              </div>
            </div>
          )}
        </header>

        <main
          className={`flex-1 p-4 lg:p-6 ${maxWidthClass} w-full mx-auto flex flex-col gap-6`}
        >
          {error && <div role="alert" className="rounded border border-light-error bg-light-error-container p-3 text-light-error">{error} Data may be stale.</div>}
          {!dataLoaded ? <div className="p-4 text-light-on-surface-variant">Waiting for ledger data…</div> : children}
        </main>
      </div>
    </div>
  );
}
