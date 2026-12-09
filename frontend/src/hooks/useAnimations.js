import { useEffect, useRef, useState } from 'react'

/**
 * Subscribe safely to OS reduced-motion preference.
 */
export function usePrefersReducedMotion() {
  const [reduced, setReduced] = useState(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches
  })

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return undefined
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
    const onChange = (e) => setReduced(e.matches)
    if (typeof mq.addEventListener === 'function') {
      mq.addEventListener('change', onChange)
      return () => mq.removeEventListener('change', onChange)
    }
    mq.addListener?.(onChange)
    return () => mq.removeListener?.(onChange)
  }, [])

  return reduced
}

/**
 * Animate numeric counter smoothly for genuine workspace telemetry metrics.
 */
export function useAnimatedCounter(targetValue, { duration = 600 } = {}) {
  const numericTarget = Number.isFinite(Number(targetValue)) ? Number(targetValue) : 0
  const reducedMotion = usePrefersReducedMotion()
  const [displayValue, setDisplayValue] = useState(numericTarget)
  const prevTargetRef = useRef(numericTarget)

  useEffect(() => {
    if (reducedMotion || typeof window === 'undefined' || typeof window.requestAnimationFrame !== 'function') {
      setDisplayValue(numericTarget)
      prevTargetRef.current = numericTarget
      return undefined
    }

    const startVal = prevTargetRef.current
    if (startVal === numericTarget) {
      setDisplayValue(numericTarget)
      return undefined
    }

    let rafId = null
    const startTs = performance.now()
    const step = (now) => {
      const elapsed = now - startTs
      const progress = Math.min(1, elapsed / duration)
      const eased = 1 - (1 - progress) ** 3
      const next = Math.round(startVal + (numericTarget - startVal) * eased)
      setDisplayValue(next)
      if (progress < 1) {
        rafId = window.requestAnimationFrame(step)
      } else {
        prevTargetRef.current = numericTarget
      }
    }
    rafId = window.requestAnimationFrame(step)
    return () => {
      if (rafId !== null) window.cancelAnimationFrame(rafId)
    }
  }, [numericTarget, duration, reducedMotion])

  return displayValue
}

/**
 * Subtle desktop-only pointer tilt interaction (automatically disabled on touch/reduced motion).
 */
export function useSubtleTilt(maxDegrees = 3.5) {
  const reducedMotion = usePrefersReducedMotion()
  const [style, setStyle] = useState({})

  const onMouseMove = (event) => {
    if (reducedMotion || typeof window === 'undefined') return
    if (typeof window.matchMedia === 'function' && window.matchMedia('(pointer: coarse)').matches) return
    const rect = event.currentTarget.getBoundingClientRect()
    if (!rect.width || !rect.height) return
    const px = (event.clientX - rect.left) / rect.width - 0.5
    const py = (event.clientY - rect.top) / rect.height - 0.5
    setStyle({
      transform: `perspective(900px) rotateX(${(-py * maxDegrees).toFixed(2)}deg) rotateY(${(px * maxDegrees).toFixed(2)}deg) translateY(-2px)`,
      transition: 'transform 90ms ease-out',
    })
  }

  const onMouseLeave = () => {
    if (reducedMotion) return
    setStyle({
      transform: 'perspective(900px) rotateX(0deg) rotateY(0deg) translateY(0px)',
      transition: 'transform 260ms cubic-bezier(0.22, 1, 0.36, 1)',
    })
  }

  return { style, onMouseMove, onMouseLeave }
}

/**
 * Tactile magnetic attraction for desktop buttons and HUD triggers.
 */
export function useMagneticHover(strength = 6) {
  const reducedMotion = usePrefersReducedMotion()
  const [style, setStyle] = useState({})

  const onMouseMove = (event) => {
    if (reducedMotion || typeof window === 'undefined') return
    if (typeof window.matchMedia === 'function' && window.matchMedia('(pointer: coarse)').matches) return
    const rect = event.currentTarget.getBoundingClientRect()
    if (!rect.width || !rect.height) return
    const dx = ((event.clientX - rect.left) / rect.width - 0.5) * 2 * strength
    const dy = ((event.clientY - rect.top) / rect.height - 0.5) * 2 * strength
    setStyle({
      transform: `translate3d(${dx.toFixed(2)}px, ${dy.toFixed(2)}px, 0)`,
      transition: 'transform 90ms ease-out',
    })
  }

  const onMouseLeave = () => {
    if (reducedMotion) return
    setStyle({
      transform: 'translate3d(0px, 0px, 0)',
      transition: 'transform 320ms cubic-bezier(0.22, 1, 0.36, 1)',
    })
  }

  return { style, onMouseMove, onMouseLeave }
}
