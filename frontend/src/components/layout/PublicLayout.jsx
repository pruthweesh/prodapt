import { Link, NavLink } from 'react-router-dom'
import { ArrowRight, Sparkles } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { BrandLogo } from '../common/BrandLogo'
import { AmbientStage } from '../visuals/AmbientStage'

const PUBLIC_LINKS = [
  { to: '/features', label: 'Features' },
  { to: '/how-it-works', label: 'How It Works' },
  { to: '/contact', label: 'Contact' },
]

export function PublicLayout({ children }) {
  const { isAuthenticated, user } = useAuth()

  return (
    <div className="relative min-h-screen flex flex-col aurora-backdrop bg-[#F4F9F6] text-[#172923]">
      <AmbientStage />
      <header className="sticky top-0 z-30 border-b border-[#D8E6DF] glass-header">
        <div className="mx-auto flex h-[72px] max-w-7xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
          <BrandLogo size="sm" className="sm:[&_img]:h-12 sm:[&_img]:max-w-[220px]" />

          <nav aria-label="Public navigation" className="hidden items-center gap-7 md:flex">
            {PUBLIC_LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35 rounded-md px-1.5 py-1 ${
                    isActive
                      ? 'text-[#087A5B] font-semibold bg-[#E8F5EF]/70'
                      : 'text-[#64756D] hover:text-[#172923]'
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
                  className="btn-primary inline-flex items-center gap-1.5 px-4 py-2 text-xs"
                >
                  <Sparkles className="size-3.5" aria-hidden="true" />
                  Open Workspace
                </Link>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="btn-secondary px-3.5 py-2 text-xs"
                >
                  Sign In
                </Link>
                <Link
                  to="/signup"
                  className="btn-primary inline-flex items-center gap-1.5 px-4 py-2 text-xs"
                >
                  Get Started
                  <ArrowRight className="size-3.5" aria-hidden="true" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="relative z-10 flex-1">{children}</main>

      <footer className="relative z-10 border-t border-[#D8E6DF] bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 py-8 text-xs text-[#64756D] sm:flex-row sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-center gap-3">
            <BrandLogo size="xs" />
            <span className="hidden sm:inline text-[#DCE8E1]">|</span>
            <span>Product Localization &amp; Regional Market Expansion</span>
          </div>
          <div className="flex flex-wrap items-center gap-5">
            <Link to="/features" className="transition hover:text-[#087A5B]">
              Features
            </Link>
            <Link to="/how-it-works" className="transition hover:text-[#087A5B]">
              How It Works
            </Link>
            <Link to="/contact" className="transition hover:text-[#087A5B]">
              Contact
            </Link>
            <Link to="/terms" className="transition hover:text-[#087A5B]">
              Terms
            </Link>
            <Link to="/privacy" className="transition hover:text-[#087A5B]">
              Privacy
            </Link>
          </div>
        </div>
      </footer>
    </div>
  )
}
