import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { isValidCoordinatePair } from '../../utils/formatters'

const EARTH_RADIUS = 1.45

// Simplified continental outlines (lon, lat polygons) rendered onto canvas texture so zero external CDN image URLs are required.
const CONTINENT_POLYGONS = [
  // North America
  [[-168, 65], [-140, 70], [-95, 72], [-78, 62], [-60, 47], [-75, 35], [-81, 25], [-90, 29], [-97, 26], [-105, 20], [-84, 9], [-78, 9], [-92, 15], [-112, 29], [-125, 48], [-152, 60]],
  // South America
  [[-80, 10], [-62, 10], [-50, 1], [-35, -6], [-39, -18], [-48, -28], [-58, -38], [-68, -54], [-74, -46], [-71, -30], [-77, -12], [-81, -4]],
  // Europe
  [[-10, 36], [-9, 43], [-2, 44], [2, 51], [8, 55], [5, 61], [18, 70], [32, 70], [42, 66], [42, 46], [28, 41], [23, 37], [15, 38], [8, 44], [3, 43], [-5, 36]],
  // Africa
  [[-17, 15], [-13, 28], [-5, 36], [10, 37], [25, 32], [33, 30], [43, 12], [51, 12], [41, -2], [40, -15], [33, -26], [20, -35], [14, -22], [11, -6], [8, 4], [-5, 5]],
  // Asia & Eurasia
  [[32, 42], [42, 66], [70, 72], [105, 76], [140, 72], [172, 65], [162, 54], [141, 45], [130, 35], [122, 31], [108, 18], [104, 2], [98, 14], [90, 22], [78, 8], [68, 23], [56, 25], [48, 29], [36, 31]],
  // Japan Archipelago
  [[130, 31], [136, 34], [141, 38], [145, 44], [140, 42], [136, 37], [130, 33]],
  // Indonesia / SE Islands
  [[96, 5], [105, -6], [118, -8], [126, -6], [114, 2], [102, 1]],
  // Australia
  [[114, -22], [130, -12], [142, -11], [153, -27], [149, -37], [138, -35], [122, -34], [114, -28]],
  // UK & Ireland
  [[-6, 50], [-5, 58], [1, 53], [-1, 51]],
]

function latLonToVector3(lat, lon, radius = EARTH_RADIUS) {
  const phi = (90 - lat) * (Math.PI / 180)
  const theta = (lon + 180) * (Math.PI / 180)
  const x = -(radius * Math.sin(phi) * Math.cos(theta))
  const z = radius * Math.sin(phi) * Math.sin(theta)
  const y = radius * Math.cos(phi)
  return new THREE.Vector3(x, y, z)
}

function createProceduralEarthTexture(isDark) {
  const canvas = document.createElement('canvas')
  canvas.width = 1024
  canvas.height = 512
  const ctx = canvas.getContext('2d')
  if (!ctx) return null

  const oceanGrad = ctx.createLinearGradient(0, 0, 0, 512)
  if (isDark) {
    oceanGrad.addColorStop(0, '#071b16')
    oceanGrad.addColorStop(0.5, '#09241d')
    oceanGrad.addColorStop(1, '#061511')
  } else {
    oceanGrad.addColorStop(0, '#0b3b31')
    oceanGrad.addColorStop(0.5, '#0c473b')
    oceanGrad.addColorStop(1, '#082c25')
  }
  ctx.fillStyle = oceanGrad
  ctx.fillRect(0, 0, 1024, 512)

  // Subtle lat/lon grid
  ctx.strokeStyle = 'rgba(110, 231, 183, 0.10)'
  ctx.lineWidth = 1
  for (let lon = -150; lon <= 150; lon += 30) {
    const x = ((lon + 180) / 360) * 1024
    ctx.beginPath()
    ctx.moveTo(x, 0)
    ctx.lineTo(x, 512)
    ctx.stroke()
  }
  for (let lat = -60; lat <= 60; lat += 30) {
    const y = ((90 - lat) / 180) * 512
    ctx.beginPath()
    ctx.moveTo(0, y)
    ctx.lineTo(1024, y)
    ctx.stroke()
  }

  // Continents
  ctx.fillStyle = isDark ? 'rgba(16, 120, 88, 0.58)' : 'rgba(20, 148, 108, 0.65)'
  ctx.strokeStyle = 'rgba(110, 231, 183, 0.45)'
  ctx.lineWidth = 1.4

  for (const poly of CONTINENT_POLYGONS) {
    ctx.beginPath()
    poly.forEach(([lon, lat], idx) => {
      const x = ((lon + 180) / 360) * 1024
      const y = ((90 - lat) / 180) * 512
      if (idx === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    })
    ctx.closePath()
    ctx.fill()
    ctx.stroke()
  }

  const tex = new THREE.CanvasTexture(canvas)
  tex.needsUpdate = true
  return tex
}

export default function GlobalGlobe3D({
  markers = [],
  originMarker = null,
  selectedId = null,
  autoRotate = true,
  zoomFactor = 1,
  resetSignal = 0,
  isDark = false,
  onSelectMarker = null,
  onWebGLFailure = null,
}) {
  const containerRef = useRef(null)
  const globeGroupRef = useRef(null)
  const cameraRef = useRef(null)
  const [hoveredInfo, setHoveredInfo] = useState(null)

  const onSelectRef = useRef(onSelectMarker)
  onSelectRef.current = onSelectMarker
  const onFailRef = useRef(onWebGLFailure)
  onFailRef.current = onWebGLFailure
  const autoRotateRef = useRef(autoRotate)
  autoRotateRef.current = autoRotate

  // Apply external zoom controls cleanly
  useEffect(() => {
    if (!cameraRef.current) return
    const clamped = Math.max(0.7, Math.min(1.65, zoomFactor))
    cameraRef.current.position.z = 3.9 / clamped
  }, [zoomFactor])

  // Apply external reset rotation (neutral global equator/Atlantic-Eurasia framing, non-India-centric)
  useEffect(() => {
    if (!globeGroupRef.current) return
    globeGroupRef.current.rotation.y = -0.55
    globeGroupRef.current.rotation.x = 0.28
  }, [resetSignal])

  // Rotate smoothly to highlight selected marker when user selects a country card/marker
  useEffect(() => {
    if (!selectedId || !globeGroupRef.current) return
    const target = markers.find((m) => m.id === selectedId)
    if (!target || !isValidCoordinatePair(target.latitude, target.longitude)) return
    const theta = (Number(target.longitude) + 180) * (Math.PI / 180)
    globeGroupRef.current.rotation.y = -theta + Math.PI * 1.5
    globeGroupRef.current.rotation.x = Math.max(-0.85, Math.min(0.85, (Number(target.latitude) * Math.PI) / 180 * 0.65))
  }, [selectedId, markers])

  useEffect(() => {
    const container = containerRef.current
    if (!container) return undefined

    let renderer
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' })
    } catch {
      onFailRef.current?.()
      return undefined
    }

    const width = container.clientWidth || 640
    const height = container.clientHeight || 360
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(width, height, false)
    renderer.domElement.style.width = '100%'
    renderer.domElement.style.height = '100%'
    renderer.domElement.style.display = 'block'
    container.innerHTML = ''
    container.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 100)
    camera.position.set(0, 0, 3.9 / Math.max(0.7, Math.min(1.65, zoomFactor)))
    cameraRef.current = camera

    const ambient = new THREE.AmbientLight(0xffffff, 1.35)
    scene.add(ambient)
    const dirLight = new THREE.DirectionalLight(0xa7f3d0, 1.1)
    dirLight.position.set(5, 3, 5)
    scene.add(dirLight)

    const globeGroup = new THREE.Group()
    globeGroup.rotation.y = -0.55
    globeGroup.rotation.x = 0.28
    globeGroupRef.current = globeGroup
    scene.add(globeGroup)

    // Core Globe Sphere
    const disposables = []
    const earthGeo = new THREE.SphereGeometry(EARTH_RADIUS, 48, 36)
    const earthTex = createProceduralEarthTexture(isDark)
    const earthMat = new THREE.MeshPhongMaterial({
      map: earthTex || undefined,
      color: earthTex ? 0xffffff : 0x0b3b31,
      specular: 0x0d9488,
      shininess: 14,
    })
    const earthMesh = new THREE.Mesh(earthGeo, earthMat)
    globeGroup.add(earthMesh)
    disposables.push(earthGeo, earthMat)
    if (earthTex) disposables.push(earthTex)

    // Subtle Atmosphere Ring
    const atmoGeo = new THREE.SphereGeometry(EARTH_RADIUS * 1.035, 36, 28)
    const atmoMat = new THREE.MeshBasicMaterial({
      color: 0x10b981,
      transparent: true,
      opacity: 0.08,
      side: THREE.BackSide,
    })
    globeGroup.add(new THREE.Mesh(atmoGeo, atmoMat))
    disposables.push(atmoGeo, atmoMat)

    // Orbital ring accents
    const orbitGeo = new THREE.RingGeometry(EARTH_RADIUS * 1.16, EARTH_RADIUS * 1.168, 72)
    const orbitMat = new THREE.MeshBasicMaterial({
      color: 0x34d399,
      transparent: true,
      opacity: 0.24,
      side: THREE.DoubleSide,
    })
    const orbitMesh = new THREE.Mesh(orbitGeo, orbitMat)
    orbitMesh.rotation.x = Math.PI * 0.44
    orbitMesh.rotation.y = 0.22
    globeGroup.add(orbitMesh)
    disposables.push(orbitGeo, orbitMat)

    const orbitOuterGeo = new THREE.RingGeometry(EARTH_RADIUS * 1.24, EARTH_RADIUS * 1.245, 72)
    const orbitOuterMat = new THREE.MeshBasicMaterial({
      color: 0x00a878,
      transparent: true,
      opacity: 0.14,
      side: THREE.DoubleSide,
    })
    const orbitOuterMesh = new THREE.Mesh(orbitOuterGeo, orbitOuterMat)
    orbitOuterMesh.rotation.x = -Math.PI * 0.36
    orbitOuterMesh.rotation.z = 0.32
    globeGroup.add(orbitOuterMesh)
    disposables.push(orbitOuterGeo, orbitOuterMat)

    // Orbiting emerald beacon field around the globe
    const beaconCount = 72
    const beaconPositions = new Float32Array(beaconCount * 3)
    for (let i = 0; i < beaconCount; i++) {
      const r = EARTH_RADIUS * (1.35 + ((i * 37) % 100) / 100 * 0.55)
      const phi = Math.acos(1 - (2 * (i + 0.5)) / beaconCount)
      const theta = Math.PI * (1 + Math.sqrt(5)) * i
      beaconPositions[i * 3] = r * Math.sin(phi) * Math.cos(theta)
      beaconPositions[i * 3 + 1] = r * Math.cos(phi)
      beaconPositions[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta)
    }
    const beaconGeo = new THREE.BufferGeometry()
    beaconGeo.setAttribute('position', new THREE.BufferAttribute(beaconPositions, 3))
    const beaconMat = new THREE.PointsMaterial({
      color: 0x34d399,
      size: 0.024,
      transparent: true,
      opacity: 0.52,
      depthWrite: false,
    })
    const beaconPoints = new THREE.Points(beaconGeo, beaconMat)
    scene.add(beaconPoints)
    disposables.push(beaconGeo, beaconMat)

    const arcPulses = []

    // Verified Geographic Markers & Connection Arcs
    const markerMeshes = []
    const validMarkers = markers.filter((m) => isValidCoordinatePair(m.latitude, m.longitude))

    const originVec =
      originMarker && isValidCoordinatePair(originMarker.latitude, originMarker.longitude)
        ? latLonToVector3(Number(originMarker.latitude), Number(originMarker.longitude), EARTH_RADIUS + 0.025)
        : null

    if (originVec) {
      const oGeo = new THREE.SphereGeometry(0.042, 16, 16)
      const oMat = new THREE.MeshBasicMaterial({ color: 0xf59e0b })
      const oMesh = new THREE.Mesh(oGeo, oMat)
      oMesh.position.copy(originVec)
      oMesh.userData = { marker: originMarker }
      globeGroup.add(oMesh)
      markerMeshes.push(oMesh)
      disposables.push(oGeo, oMat)
    }

    validMarkers.forEach((m) => {
      const isSelected = m.id === selectedId
      const pos = latLonToVector3(Number(m.latitude), Number(m.longitude), EARTH_RADIUS + 0.025)
      const pinGeo = new THREE.SphereGeometry(isSelected ? 0.052 : 0.036, 16, 16)
      const pinColor = isSelected ? 0xfbbf24 : m.isMandatory ? 0x38bdf8 : 0x34d399
      const pinMat = new THREE.MeshBasicMaterial({ color: pinColor })
      const pin = new THREE.Mesh(pinGeo, pinMat)
      pin.position.copy(pos)
      pin.userData = { marker: m }
      globeGroup.add(pin)
      markerMeshes.push(pin)
      disposables.push(pinGeo, pinMat)

      // Halo ring on surface
      const ringGeo = new THREE.RingGeometry(0.045, 0.068, 24)
      const ringMat = new THREE.MeshBasicMaterial({
        color: pinColor,
        transparent: true,
        opacity: isSelected ? 0.9 : 0.45,
        side: THREE.DoubleSide,
      })
      const ring = new THREE.Mesh(ringGeo, ringMat)
      ring.position.copy(pos)
      ring.lookAt(pos.clone().multiplyScalar(2))
      globeGroup.add(ring)
      disposables.push(ringGeo, ringMat)

      // Great-circle arc ONLY when real origin coordinates or primary->secondary coords exist
      const arcStart = originVec || (validMarkers.length > 1 && validMarkers[0].id !== m.id
        ? latLonToVector3(Number(validMarkers[0].latitude), Number(validMarkers[0].longitude), EARTH_RADIUS + 0.02)
        : null)
      if (arcStart) {
        const mid = arcStart.clone().add(pos).multiplyScalar(0.5)
        const dist = arcStart.distanceTo(pos)
        mid.normalize().multiplyScalar(EARTH_RADIUS + Math.min(0.65, 0.16 + dist * 0.25))
        const curve = new THREE.QuadraticBezierCurve3(arcStart, mid, pos)
        const arcGeo = new THREE.BufferGeometry().setFromPoints(curve.getPoints(36))
        const arcMat = new THREE.LineBasicMaterial({
          color: isSelected ? 0xfbbf24 : 0x6ee7b7,
          transparent: true,
          opacity: isSelected ? 0.85 : 0.4,
        })
        globeGroup.add(new THREE.Line(arcGeo, arcMat))
        disposables.push(arcGeo, arcMat)

        // Traveling signal pulse along real great-circle route
        const pulseGeo = new THREE.SphereGeometry(0.017, 10, 10)
        const pulseMat = new THREE.MeshBasicMaterial({
          color: isSelected ? 0xfbbf24 : 0xa7f3d0,
          transparent: true,
          opacity: 0.9,
        })
        const pulseMesh = new THREE.Mesh(pulseGeo, pulseMat)
        globeGroup.add(pulseMesh)
        disposables.push(pulseGeo, pulseMat)
        arcPulses.push({
          mesh: pulseMesh,
          curve,
          speed: isSelected ? 0.42 : 0.28,
          offset: (arcPulses.length * 0.27) % 1,
        })
      }
    })

    // Pointer drag & raycasting interaction
    let isDragging = false
    let dragDistance = 0
    let prevPointer = { x: 0, y: 0 }
    const raycaster = new THREE.Raycaster()
    const pointerNdc = new THREE.Vector2()

    const onPointerDown = (e) => {
      isDragging = true
      dragDistance = 0
      prevPointer = { x: e.clientX, y: e.clientY }
    }

    const onPointerMove = (e) => {
      const rect = renderer.domElement.getBoundingClientRect()
      if (isDragging) {
        const dx = e.clientX - prevPointer.x
        const dy = e.clientY - prevPointer.y
        dragDistance += Math.abs(dx) + Math.abs(dy)
        globeGroup.rotation.y += dx * 0.006
        globeGroup.rotation.x = Math.max(-1.1, Math.min(1.1, globeGroup.rotation.x + dy * 0.005))
        prevPointer = { x: e.clientX, y: e.clientY }
        return
      }

      if (markerMeshes.length === 0 || !rect.width || !rect.height) return
      pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
      pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1
      raycaster.setFromCamera(pointerNdc, camera)
      const hits = raycaster.intersectObjects(markerMeshes, false)
      if (hits.length > 0 && hits[0].object?.userData?.marker) {
        renderer.domElement.style.cursor = 'pointer'
        setHoveredInfo({
          marker: hits[0].object.userData.marker,
          x: Math.min(rect.width - 180, Math.max(12, e.clientX - rect.left + 12)),
          y: Math.min(rect.height - 90, Math.max(12, e.clientY - rect.top - 12)),
        })
      } else {
        renderer.domElement.style.cursor = 'grab'
        setHoveredInfo(null)
      }
    }

    const onPointerUp = (e) => {
      if (!isDragging) return
      isDragging = false
      if (dragDistance < 6 && markerMeshes.length > 0) {
        const rect = renderer.domElement.getBoundingClientRect()
        if (!rect.width || !rect.height) return
        pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
        pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1
        raycaster.setFromCamera(pointerNdc, camera)
        const hits = raycaster.intersectObjects(markerMeshes, false)
        if (hits.length > 0 && hits[0].object?.userData?.marker) {
          onSelectRef.current?.(hits[0].object.userData.marker)
        }
      }
    }

    const domEl = renderer.domElement
    domEl.style.cursor = 'grab'
    domEl.addEventListener('pointerdown', onPointerDown)
    window.addEventListener('pointermove', onPointerMove)
    window.addEventListener('pointerup', onPointerUp)

    let ro = null
    let resizeRaf = null
    if (typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver((entries) => {
        const entry = entries[0]
        if (!entry) return
        const w = entry.contentRect.width
        const h = entry.contentRect.height
        if (w > 0 && h > 0) {
          if (resizeRaf !== null) window.cancelAnimationFrame(resizeRaf)
          resizeRaf = window.requestAnimationFrame(() => {
            resizeRaf = null
            camera.aspect = w / h
            camera.updateProjectionMatrix()
            renderer.setSize(w, h, false)
          })
        }
      })
      ro.observe(container)
    }

    let rafId = null
    let elapsed = 0
    let lastTime = typeof performance !== 'undefined' ? performance.now() : 0
    const animate = (now) => {
      rafId = window.requestAnimationFrame(animate)
      if (typeof document !== 'undefined' && document.visibilityState === 'hidden') {
        lastTime = now
        return
      }
      const dt = lastTime ? Math.min(0.05, (now - lastTime) / 1000) : 0.016
      lastTime = now
      elapsed += dt

      if (autoRotateRef.current && !isDragging) {
        globeGroup.rotation.y += 0.0022
      }
      orbitMesh.rotation.z += dt * 0.14
      orbitOuterMesh.rotation.z -= dt * 0.09
      beaconPoints.rotation.y -= dt * 0.045

      for (let i = 0; i < arcPulses.length; i++) {
        const p = arcPulses[i]
        const t = (elapsed * p.speed + p.offset) % 1
        p.mesh.position.copy(p.curve.getPointAt(t))
      }

      renderer.render(scene, camera)
    }
    rafId = window.requestAnimationFrame(animate)

    return () => {
      if (rafId !== null) window.cancelAnimationFrame(rafId)
      if (resizeRaf !== null) window.cancelAnimationFrame(resizeRaf)
      ro?.disconnect()
      domEl.removeEventListener('pointerdown', onPointerDown)
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('pointerup', onPointerUp)
      disposables.forEach((d) => d.dispose?.())
      renderer.dispose?.()
    }
  }, [markers, originMarker, selectedId, isDark])

  return (
    <div className="relative h-full w-full select-none">
      <div ref={containerRef} className="h-full w-full" aria-label="Interactive 3D global market globe" />
      {hoveredInfo?.marker && (
        <div
          role="tooltip"
          style={{ left: hoveredInfo.x, top: hoveredInfo.y }}
          className="pointer-events-none absolute z-20 w-44 rounded-xl border border-emerald-400/35 bg-[#061c17]/95 p-2.5 text-xs text-emerald-50 shadow-xl backdrop-blur-md"
        >
          <p className="font-semibold text-white">
            {hoveredInfo.marker.title || hoveredInfo.marker.label}
          </p>
          {hoveredInfo.marker.city && (
            <p className="text-[11px] text-emerald-200/85">Hub: {hoveredInfo.marker.city}</p>
          )}
          <div className="mt-1 flex items-center justify-between text-[10px] text-emerald-300/80 tabular-nums">
            <span>
              {Number(hoveredInfo.marker.latitude).toFixed(2)}, {Number(hoveredInfo.marker.longitude).toFixed(2)}
            </span>
            {hoveredInfo.marker.overallScore != null && (
              <span>{Math.round(Number(hoveredInfo.marker.overallScore) * 100)}%</span>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
