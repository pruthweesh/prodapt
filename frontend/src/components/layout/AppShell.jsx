import { useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import {
  BookOpen,
  ChevronDown,
  Compass,
  Database,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  PackagePlus,
  Settings,
  UserCircle2,
  X,
} from 'lucide-react'
import { useOptionalAuth } from '../../context/AuthContext'
import { BrandLogo } from '../common/BrandLogo'
import { ToastContainer } from '../common/ToastContainer'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/products', label: 'My Products', icon: PackagePlus },
  { to: '/expand', label: 'Market Expansion', icon: Compass },
  { to: '/knowledge', label: 'Knowledge Base', icon: Database },
  { to: '/playbook', label: 'Reports & Playbooks', icon: BookOpen },
  { to: '/copilot', label: 'AI Copilot', icon: MessageSquareText },
  { to: '/settings', label: 'Account Settings', icon: Settings },
]

export function AppShell({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const auth = useOptionalAuth()
  const navigate = useNavigate()

  const handleSignOut = async () => {
    setMenuOpen(false)
    if (auth?.logout) {
      await auth.logout()
    }
    navigate('/login', { replace: true })
  }

  const navContent = (
    <nav aria-label="Main navigation" className="flex flex-1 flex-col gap-1 px-3 py-4">
      {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={() => setMobileOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35 ${
              isActive
                ? 'bg-[#E8F5EF] text-[#064B3C] font-semibold'
                : 'text-[#64756D] hover:bg-[#F5FAF7] hover:text-[#172923]'
            }`
          }
        >
          {({ isActive }) => (
            <>
              <Icon
                className={`size-4 shrink-0 ${isActive ? 'text-[#087A5B]' : 'text-[#64756D]'}`}
                aria-hidden="true"
              />
              <span>{label}</span>
            </>
          )}
        </NavLink>
      ))}
    </nav>
  )

  return (
    <div className="min-h-screen bg-[#F5FAF7] text-[#172923] flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:border-r lg:border-[#DCE8E1] lg:bg-white">
        <div className="flex h-[72px] items-center border-b border-[#DCE8E1] bg-white px-4">
          <BrandLogo size="md" to="/dashboard" />
        </div>
        {navContent}
        <div className="border-t border-[#DCE8E1] p-3 space-y-1 text-xs">
          <Link
            to="/profile"
            className="flex items-center gap-2 rounded-md px-2.5 py-1.5 text-[#64756D] hover:bg-[#F5FAF7] hover:text-[#172923]"
          >
            <UserCircle2 className="size-3.5" aria-hidden="true" />
            Profile
          </Link>
          <Link
            to="/contact"
            className="flex items-center gap-2 rounded-md px-2.5 py-1.5 text-[#64756D] hover:bg-[#F5FAF7] hover:text-[#172923]"
          >
            <HelpCircle className="size-3.5" aria-hidden="true" />
            Help &amp; Support
          </Link>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#07372F]/35 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 flex w-64 flex-col bg-white shadow-xl">
            <div className="flex h-[72px] items-center justify-between border-b border-[#DCE8E1] bg-white px-4">
              <BrandLogo size="sm" to="/dashboard" />
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
                className="rounded-md p-1.5 text-[#64756D] hover:bg-[#F5FAF7] hover:text-[#172923]"
              >
                <X className="size-5" />
              </button>
            </div>
            {navContent}
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex min-h-[72px] items-center justify-between gap-2 border-b border-[#DCE8E1] bg-white/95 px-4 py-2 backdrop-blur-sm sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="shrink-0 rounded-md p-2 text-[#64756D] hover:bg-[#F5FAF7] hover:text-[#172923] lg:hidden focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35"
            >
              <Menu className="size-5" />
            </button>
            <span className="lg:hidden inline-flex shrink-0 items-center">
              <BrandLogo size="sm" to="/dashboard" />
            </span>
            <h1 className="hidden lg:block truncate text-sm font-semibold text-[#07372F]">
              Product Localization &amp; Market Expansion
            </h1>
          </div>

          <div className="flex items-center gap-2.5">
            <Link
              to="/copilot"
              className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-3 py-1.5 text-xs font-semibold text-[#064B3C] hover:bg-[#d8efe4] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35"
            >
              <MessageSquareText className="size-3.5 text-[#087A5B]" aria-hidden="true" />
              <span>Prodapt AI Copilot</span>
            </Link>

            {auth?.user && (
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setMenuOpen((prev) => !prev)}
                  aria-expanded={menuOpen}
                  aria-haspopup="menu"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#DCE8E1] bg-white px-2.5 py-1 text-xs font-medium text-[#172923] hover:bg-[#F5FAF7] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35"
                >
                  <UserCircle2 className="size-4 text-[#087A5B]" aria-hidden="true" />
                  <span className="hidden md:inline max-w-[120px] truncate">{auth.user.full_name}</span>
                  <ChevronDown className="size-3 text-[#64756D]" aria-hidden="true" />
                </button>

                {menuOpen && (
                  <div
                    role="menu"
                    className="absolute right-0 mt-2 w-56 rounded-xl border border-[#DCE8E1] bg-white py-1.5 shadow-lg z-50"
                  >
                    <div className="border-b border-[#DCE8E1] px-3.5 py-2">
                      <div className="truncate text-xs font-semibold text-[#172923]">
                        {auth.user.full_name}
                      </div>
                      <div className="truncate text-[11px] text-[#64756D]">{auth.user.email}</div>
                    </div>
                    <Link
                      to="/profile"
                      onClick={() => setMenuOpen(false)}
                      className="flex items-center gap-2 px-3.5 py-2 text-xs text-[#172923] hover:bg-[#F5FAF7]"
                    >
                      <UserCircle2 className="size-3.5 text-[#087A5B]" aria-hidden="true" />
                      Profile &amp; Security
                    </Link>
                    <Link
                      to="/settings"
                      onClick={() => setMenuOpen(false)}
                      className="flex items-center gap-2 px-3.5 py-2 text-xs text-[#172923] hover:bg-[#F5FAF7]"
                    >
                      <Settings className="size-3.5 text-[#087A5B]" aria-hidden="true" />
                      Account Settings
                    </Link>
                    <Link
                      to="/contact"
                      onClick={() => setMenuOpen(false)}
                      className="flex items-center gap-2 px-3.5 py-2 text-xs text-[#172923] hover:bg-[#F5FAF7]"
                    >
                      <HelpCircle className="size-3.5 text-[#087A5B]" aria-hidden="true" />
                      Help &amp; Support
                    </Link>
                    <button
                      type="button"
                      onClick={handleSignOut}
                      className="flex w-full items-center gap-2 border-t border-[#DCE8E1] px-3.5 py-2 text-left text-xs font-medium text-rose-600 hover:bg-rose-50"
                    >
                      <LogOut className="size-3.5" aria-hidden="true" />
                      Sign Out
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </header>

        <main className="min-w-0 flex-1 overflow-x-hidden p-4 sm:p-6 lg:p-8">
          <div className="mx-auto min-w-0 max-w-7xl">{children}</div>
        </main>
      </div>

      <ToastContainer />
    </div>
  )
}
