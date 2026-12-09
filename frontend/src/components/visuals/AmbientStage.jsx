import { Component, Suspense, lazy, useEffect, useState } from 'react'
import { usePrefersReducedMotion } from '../../hooks/useAnimations'

const LazyImmersiveStage3D = lazy(() => import('./ImmersiveStage3D'))

function canUseAmbientWebGL() {
  if (typeof window === 'undefined' || typeof document === 'undefined') return false
  if (typeof navigator !== 'undefined' && /jsdom/i.test(navigator.userAgent || '')) return false
  try {
    const canvas = document.createElement('canvas')
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')),
    )
  } catch {
    return false
  }
}

class StageErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false }
  }

  static getDerivedStateFromError() {
    return { hasError: true }
  }

  render() {
    if (this.state.hasError) return null
    return this.props.children
  }
}

/**
 * Full-viewport ambient 3D particle & depth stage layered behind the Prodapt UI.
 * Automatically disables WebGL under reduced-motion or headless environments.
 */
export function AmbientStage() {
  const reducedMotion = usePrefersReducedMotion()
  const [webglReady] = useState(() => canUseAmbientWebGL())
  const [isDark, setIsDark] = useState(
    () => typeof document !== 'undefined' && document.documentElement.dataset.theme === 'dark',
  )

  useEffect(() => {
    if (typeof document === 'undefined' || typeof MutationObserver === 'undefined') return undefined
    const obs = new MutationObserver(() => {
      setIsDark(document.documentElement.dataset.theme === 'dark')
    })
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => obs.disconnect()
  }, [])

  if (reducedMotion || !webglReady) {
    return (
      <div
        data-testid="ambient-stage-backdrop"
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 z-0 aurora-backdrop telemetry-grid opacity-80"
      />
    )
  }

  return (
    <div
      data-testid="ambient-stage-backdrop"
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 h-screen w-screen overflow-hidden"
    >
      <StageErrorBoundary>
        <Suspense fallback={null}>
          <LazyImmersiveStage3D isDark={isDark} />
        </Suspense>
      </StageErrorBoundary>
    </div>
  )
}
