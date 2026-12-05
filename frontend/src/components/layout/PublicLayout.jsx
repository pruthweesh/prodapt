import { Link, NavLink } from 'react-router-dom'
import { ArrowRight, Sparkles } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { BrandLogo } from '../common/BrandLogo'

const PUBLIC_LINKS = [
  { to: '/features', label: 'Features' },
  { to: '/how-it-works', label: 'How It Works' },
  { to: '/contact', label: 'Contact' },
]

export function PublicLayout({ children }) {
  const { isAuthenticated, user } = useAuth()

  return (
    <div className="min-h-screen flex flex-col bg-[#F5FAF7] text-[#172923]">
      <header className="sticky top-0 z-30 border-b border-[#DCE8E1] bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex h-[72px] max-w-7xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
          <BrandLogo size="sm" className="sm:[&_img]:h-12 sm:[&_img]:max-w-[220px]" />

          <nav aria-label="Public navigation" className="hidden items-center gap-7 md:flex">
            {PUBLIC_LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35 rounded-md px-1 py-0.5 ${
                    isActive ? 'text-[#087A5B] font-semibold' : 'text-[#64756D] hover:text-[#172923]'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-2.5">
            {isAuthenticated ? (
              <>
                <span className="hidden text-xs text-[#64756D] sm:inline">
                  Signed in as {user?.full_name}
                </span>
                <Link
                  to="/dashboard"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#06634A] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/40"
                >
                  <Sparkles className="size-3.5" aria-hidden="true" />
                  Open Workspace
                </Link>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-lg border border-[#DCE8E1] bg-white px-3.5 py-2 text-xs font-semibold text-[#172923] hover:bg-[#F5FAF7] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35"
                >
                  Sign In
                </Link>
                <Link
                  to="/signup"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#06634A] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/40"
                >
                  Get Started
                  <ArrowRight className="size-3.5" aria-hidden="true" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">{children}</main>

      <footer className="border-t border-[#DCE8E1] bg-white">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 py-8 text-xs text-[#64756D] sm:flex-row sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-center gap-3">
            <BrandLogo size="xs" />
            <span className="hidden sm:inline text-[#DCE8E1]">|</span>
            <span>Product Localization &amp; Regional Market Expansion</span>
          </div>
          <div className="flex flex-wrap items-center gap-5">
            <Link to="/features" className="hover:text-[#087A5B]">
              Features
            </Link>
            <Link to="/how-it-works" className="hover:text-[#087A5B]">
              How It Works
            </Link>
            <Link to="/contact" className="hover:text-[#087A5B]">
              Contact
            </Link>
            <Link to="/terms" className="hover:text-[#087A5B]">
              Terms
            </Link>
            <Link to="/privacy" className="hover:text-[#087A5B]">
              Privacy
            </Link>
          </div>
        </div>
      </footer>
    </div>
  )
}
