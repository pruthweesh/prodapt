import { Link } from 'react-router-dom'

const SIZE_CLASSES = {
  xs: 'h-9 sm:h-10 max-w-[160px]',
  sm: 'h-10 sm:h-11 max-w-[195px]',
  md: 'h-11 sm:h-12 max-w-[225px]',
  lg: 'h-12 sm:h-14 max-w-[260px]',
}

/**
 * Official Prodapt brand logo rendered strictly on light surfaces to preserve
 * readability and original green/emerald artwork with zero distortion.
 */
export function BrandLogo({
  variant = 'full',
  size = 'md',
  to = '/',
  asLink = true,
  className = '',
}) {
  const heightCls = variant === 'mark' ? 'h-10 w-10' : SIZE_CLASSES[size] || SIZE_CLASSES.md

  const graphic =
    variant === 'mark' ? (
      <img
        src="/brand/prodapt-mark.png"
        alt="Prodapt"
        className={`${heightCls} shrink-0 object-contain select-none`}
      />
    ) : (
      <picture className="inline-flex shrink-0 items-center">
        <source srcSet="/brand/prodapt-logo.webp" type="image/webp" />
        <img
          src="/brand/prodapt-logo.png"
          alt="Prodapt — Adapt, Expand, Grow"
          className={`${heightCls} w-auto object-contain select-none`}
        />
      </picture>
    )

  if (!asLink) {
    return <span className={`inline-flex items-center ${className}`}>{graphic}</span>
  }

  return (
    <Link
      to={to}
      aria-label="Prodapt home"
      className={`inline-flex items-center rounded-lg focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35 ${className}`}
    >
      {graphic}
    </Link>
  )
}
