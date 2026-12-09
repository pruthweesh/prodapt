import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'

export default function ImmersiveStage3D({ isDark = false }) {
  const hostRef = useRef(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const host = hostRef.current
    if (!host) return undefined

    let renderer
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: false,
        alpha: true,
        powerPreference: 'low-power',
      })
    } catch {
      setFailed(true)
      return undefined
    }

    const width = window.innerWidth || 1280
    const height = window.innerHeight || 720
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5))
    renderer.setSize(width, height, false)
    renderer.domElement.style.width = '100%'
    renderer.domElement.style.height = '100%'
    renderer.domElement.style.display = 'block'
    host.innerHTML = ''
    host.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    // Subtle emerald-tinted depth fog matching exact Prodapt theme palette
    const fogColor = isDark ? 0x07120f : 0xf4f9f6
    scene.fog = new THREE.FogExp2(fogColor, isDark ? 0.065 : 0.045)

    const camera = new THREE.PerspectiveCamera(52, width / height, 0.1, 80)
    camera.position.set(0, 0, 14)

    const disposables = []

    // 1. Subtle 3D Ambient Emerald/Teal Particle Field
    const particleCount = 150
    const positions = new Float32Array(particleCount * 3)
    const colors = new Float32Array(particleCount * 3)
    const cPrimary = new THREE.Color(isDark ? 0x34d399 : 0x087a5b)
    const cTeal = new THREE.Color(isDark ? 0x00a878 : 0x0b8068)
    const cSoft = new THREE.Color(isDark ? 0x0d9488 : 0x5fb89d)

    for (let i = 0; i < particleCount; i += 1) {
      const i3 = i * 3
      positions[i3] = (Math.random() - 0.5) * 28
      positions[i3 + 1] = (Math.random() - 0.5) * 18
      positions[i3 + 2] = (Math.random() - 0.5) * 18 - 2

      const pick = i % 3 === 0 ? cPrimary : i % 3 === 1 ? cTeal : cSoft
      colors[i3] = pick.r
      colors[i3 + 1] = pick.g
      colors[i3 + 2] = pick.b
    }

    const particleGeo = new THREE.BufferGeometry()
    particleGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3))
    particleGeo.setAttribute('color', new THREE.BufferAttribute(colors, 3))
    const particleMat = new THREE.PointsMaterial({
      size: isDark ? 0.13 : 0.14,
      vertexColors: true,
      transparent: true,
      opacity: isDark ? 0.65 : 0.55,
      depthWrite: false,
    })
    const particles = new THREE.Points(particleGeo, particleMat)
    scene.add(particles)
    disposables.push(particleGeo, particleMat)

    // 2. Subtle Far-Field Geodesic Hologram Ring + Polyhedron
    const icoGeo = new THREE.IcosahedronGeometry(3.8, 1)
    const icoMat = new THREE.MeshBasicMaterial({
      color: isDark ? 0x00a878 : 0x087a5b,
      wireframe: true,
      transparent: true,
      opacity: isDark ? 0.12 : 0.095,
    })
    const ico = new THREE.Mesh(icoGeo, icoMat)
    ico.position.set(5.5, 1.2, -5)
    scene.add(ico)
    disposables.push(icoGeo, icoMat)

    const torusGeo = new THREE.TorusGeometry(6.2, 0.018, 8, 84)
    const torusMat = new THREE.MeshBasicMaterial({
      color: isDark ? 0x34d399 : 0x0b8068,
      transparent: true,
      opacity: isDark ? 0.18 : 0.15,
    })
    const torus = new THREE.Mesh(torusGeo, torusMat)
    torus.position.set(-4.5, -1.5, -6)
    torus.rotation.x = 1.15
    torus.rotation.y = 0.4
    scene.add(torus)
    disposables.push(torusGeo, torusMat)

    // Pointer & Scroll Parallax Targets (throttled cleanly in RAF)
    const targetPointer = { x: 0, y: 0 }
    let scrollFactor = 0

    const onMouseMove = (e) => {
      if (!window.innerWidth || !window.innerHeight) return
      targetPointer.x = (e.clientX / window.innerWidth - 0.5) * 1.4
      targetPointer.y = (e.clientY / window.innerHeight - 0.5) * 1.0
    }

    const onScroll = () => {
      scrollFactor = Math.min(2.5, (window.scrollY || 0) / 700)
    }

    const onResize = () => {
      const w = window.innerWidth || 1280
      const h = window.innerHeight || 720
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer.setSize(w, h, false)
    }

    window.addEventListener('pointermove', onMouseMove, { passive: true })
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onResize)

    let rafId = null
    const animate = () => {
      if (document.visibilityState !== 'hidden') {
        particles.rotation.y += 0.00045
        particles.rotation.x += 0.00018
        ico.rotation.y += 0.0011
        ico.rotation.x += 0.0006
        torus.rotation.z += 0.0008

        // Smooth camera parallax + scroll depth drift
        const desiredX = targetPointer.x * 0.65
        const desiredY = -targetPointer.y * 0.45 - scrollFactor * 0.85
        const desiredZ = 14 - scrollFactor * 0.9
        camera.position.x += (desiredX - camera.position.x) * 0.05
        camera.position.y += (desiredY - camera.position.y) * 0.05
        camera.position.z += (desiredZ - camera.position.z) * 0.05
        camera.lookAt(0, -scrollFactor * 0.3, -2)

        renderer.render(scene, camera)
      }
      rafId = window.requestAnimationFrame(animate)
    }
    rafId = window.requestAnimationFrame(animate)

    return () => {
      if (rafId !== null) window.cancelAnimationFrame(rafId)
      window.removeEventListener('pointermove', onMouseMove)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onResize)
      disposables.forEach((d) => d.dispose?.())
      renderer.dispose?.()
    }
  }, [isDark])

  if (failed) return null

  return (
    <div
      ref={hostRef}
      aria-hidden="true"
      className="pointer-events-none h-full w-full overflow-hidden"
    />
  )
}
