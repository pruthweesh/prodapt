import { motion, useScroll, useTransform } from 'framer-motion'
import { useRef } from 'react'
import { usePrefersReducedMotion, useSubtleTilt } from '../../hooks/useAnimations'

function isTestHeadlessEnv() {
  if (typeof navigator !== 'undefined' && /jsdom/i.test(navigator.userAgent || '')) return true
  return typeof IntersectionObserver === 'undefined'
}

/**
 * Movie-like scroll-triggered section reveal using Framer Motion.
 * Safe in headless/jsdom tests (never leaves content stuck at opacity: 0).
 */
export function CinematicReveal({
  children,
  className = '',
  delay = 0,
  yOffset = 18,
  scaleFrom = 0.985,
}) {
  const reduced = usePrefersReducedMotion()
  const skip = reduced || isTestHeadlessEnv()

  if (skip) {
    return <div className={className}>{children}</div>
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: yOffset, scale: scaleFrom }}
      whileInView={{ opacity: 1, y: 0, scale: 1 }}
      viewport={{ once: true, amount: 0.12 }}
      transition={{ duration: 0.45, delay, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  )
}

function ScrollParallaxStageMotion({ children, className }) {
  const ref = useRef(null)
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ['start start', 'end start'],
  })
  const scale = useTransform(scrollYProgress, [0, 1], [1, 0.96])
  const y = useTransform(scrollYProgress, [0, 1], [0, 28])

  return (
    <motion.div ref={ref} style={{ scale, y }} className={className}>
      {children}
    </motion.div>
  )
}

/**
 * Scroll-linked camera scale/depth wrapper for hero showcases.
 */
export function ScrollParallaxStage({ children, className = '' }) {
  const reduced = usePrefersReducedMotion()

  if (reduced || isTestHeadlessEnv()) {
    return <div className={className}>{children}</div>
  }

  return <ScrollParallaxStageMotion className={className}>{children}</ScrollParallaxStageMotion>
}

/**
 * Staggered HUD container & card items.
 */
export function HudStaggerGrid({ children, className = '' }) {
  const reduced = usePrefersReducedMotion()
  const skip = reduced || isTestHeadlessEnv()

  if (skip) {
    return <div className={className}>{children}</div>
  }

  return (
    <motion.div
      initial="hidden"
      whileInView="visible"
      viewport={{ once: true, amount: 0.1 }}
      variants={{
        hidden: {},
        visible: { transition: { staggerChildren: 0.06 } },
      }}
      className={className}
    >
      {children}
    </motion.div>
  )
}

export function HudStaggerItem({ children, className = '', enableTilt = false }) {
  const tilt = useSubtleTilt(enableTilt ? 4 : 0)
  return (
    <motion.div
      variants={{
        hidden: { opacity: 0, y: 14, scale: 0.98 },
        visible: {
          opacity: 1,
          y: 0,
          scale: 1,
          transition: { duration: 0.38, ease: [0.22, 1, 0.36, 1] },
        },
      }}
      style={enableTilt ? tilt.style : undefined}
      onMouseMove={enableTilt ? tilt.onMouseMove : undefined}
      onMouseLeave={enableTilt ? tilt.onMouseLeave : undefined}
      className={className}
    >
      {children}
    </motion.div>
  )
}

/**
 * Tactile spring interaction wrapper for HUD buttons and quick action pills.
 */
export function SpringInteractive({ children, className = '', onClick = undefined }) {
  const reduced = usePrefersReducedMotion()
  return (
    <motion.div
      whileHover={reduced ? undefined : { y: -2, scale: 1.01 }}
      whileTap={reduced ? undefined : { scale: 0.975 }}
      transition={{ type: 'spring', stiffness: 420, damping: 26 }}
      onClick={onClick}
      className={className}
    >
      {children}
    </motion.div>
  )
}
