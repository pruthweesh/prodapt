import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Eye,
  FileText,
  Image as ImageIcon,
  Maximize2,
  Pencil,
  Play,
  Plus,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import {
  confirmProductProfile,
  createProduct,
  createProductFromDocuments,
  deleteProduct,
  deleteProductAsset,
  extractProductProfile,
  getProductAssetContentUrl,
  getProductProfile,
  previewProductAsset,
  reprocessProductImages,
  runProductProfiler,
  updateProduct,
  uploadProductDocuments,
  uploadProductImages,
} from '../api/endpoints'
import { AgentResultCard } from '../components/agents/AgentResultCard'
import { Card, ErrorBanner } from '../components/common/Card'
import { InfoPopover } from '../components/common/InfoPopover'
import { StatusBadge } from '../components/common/StatusBadge'
import { CATEGORY_SUGGESTIONS, PRODUCT_TYPES } from '../constants/agents'
import { useOptionalAuth } from '../context/AuthContext'
import { useWorkspace } from '../context/WorkspaceContext'
import { formatCurrency } from '../utils/formatters'
import { validateProductForm } from '../utils/validation'

const MAX_FILE_BYTES = 10 * 1024 * 1024
const IMAGE_EXTS = ['.png', '.jpg', '.jpeg', '.webp']
const DOC_EXTS = ['.pdf', '.docx', '.txt', '.md', '.json', '.csv', '.xlsx', '.pptx']

const IMAGE_ROLES = [
  { value: 'front', label: 'Product Front' },
  { value: 'back', label: 'Product Back' },
  { value: 'packaging', label: 'Packaging' },
  { value: 'ingredient_label', label: 'Ingredient Label' },
  { value: 'nutrition_label', label: 'Nutritional Label' },
  { value: 'appearance', label: 'Product Appearance' },
  { value: 'reference', label: 'Additional Reference' },
]

const DOC_CATEGORIES = [
  { value: 'specification', label: 'Product Specification' },
  { value: 'catalogue', label: 'Product Catalogue' },
  { value: 'label_doc', label: 'Label / Packaging Doc' },
  { value: 'nutrition_sheet', label: 'Nutrition / Excel Sheet' },
  { value: 'compliance_doc', label: 'Certification / Compliance' },
  { value: 'reference', label: 'Additional Reference' },
]

const PROVENANCE_BADGE_MAP = {
  MANUAL: { label: 'Provided manually', style: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  DOCUMENT: { label: 'Extracted from document', style: 'bg-[#E8F5EF] text-[#064B3C] border-[#B7DFCE]' },
  IMAGE: { label: 'Extracted from image', style: 'bg-teal-50 text-teal-800 border-teal-200' },
  AI_INFERRED: { label: 'Suggested automatically', style: 'bg-amber-50 text-amber-800 border-amber-200' },
  CONFLICTING: { label: 'Conflicting information', style: 'bg-rose-50 text-rose-800 border-rose-200' },
  NOT_AVAILABLE: { label: 'Not available', style: 'bg-slate-100 text-slate-500 border-slate-200' },
}

const INITIAL_FORM = {
  name: '',
  brand_name: '',
  product_type: 'HARD',
  category: '',
  subcategory: '',
  description: '',
  base_price: '',
  currency: 'INR',
  package_size: '',
  production_cost: '',
  distribution_model: '',
  sales_channels: '',
  target_customers: '',
  current_markets: '',
  market_positioning: '',
  competitors: '',
  ingredients_or_materials: '',
  ingredient_proportions: '',
  nutritional_info: '',
  allergens: '',
  shelf_life: '',
  storage_conditions: '',
  manufacturing_info: '',
  packaging_materials: '',
  certifications: '',
  dietary_attributes: '',
  custom_attributes: [],
}

function isFoodLike(category, name) {
  const txt = `${category || ''} ${name || ''}`.toLowerCase()
  return /(food|beverage|drink|snack|spice|masala|biscuit|dairy|tea|coffee|juice|millet|grain|pickle|sauce)/.test(
    txt,
  )
}

export function ProductProfilerPage() {
  const navigate = useNavigate()
  const auth = useOptionalAuth()
  const { products = [], registerProduct, removeProduct, addToast } = useWorkspace()

  const [form, setForm] = useState(() => ({
    ...INITIAL_FORM,
    currency: auth?.settings?.default_currency || 'INR',
  }))
  const [showCommercial, setShowCommercial] = useState(true)
  const [showSpecs, setShowSpecs] = useState(true)
  const [editingId, setEditingId] = useState(null)
  const [confirmDeleteId, setConfirmDeleteId] = useState(null)
  const [fieldErrors, setFieldErrors] = useState({})
  const [apiError, setApiError] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  const [createdProduct, setCreatedProduct] = useState(null)

  // Local pending queues (usable before or after saving product!)
  const [imageRole, setImageRole] = useState('front')
  const [docCategory, setDocCategory] = useState('specification')
  const [queuedImages, setQueuedImages] = useState([])
  const [queuedDocs, setQueuedDocs] = useState([])
  const [uploadError, setUploadError] = useState(null)
  const [uploadingAssets, setUploadingAssets] = useState(false)
  const [dragOverImages, setDragOverImages] = useState(false)
  const [dragOverDocs, setDragOverDocs] = useState(false)
  const [lightboxItem, setLightboxItem] = useState(null)

  // Consolidated extracted profile + review/confirm state
  const [profileSnapshot, setProfileSnapshot] = useState(null)
  const [inputMode, setInputMode] = useState('combined') // 'manual' | 'documents' | 'combined'
  const [creatingFromDocs, setCreatingFromDocs] = useState(false)
  const [extracting, setExtracting] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [acceptAllExtracted, setAcceptAllExtracted] = useState(false)
  const [fieldOverrides, setFieldOverrides] = useState({})
  const [acceptedFields, setAcceptedFields] = useState([])
  const [rejectedFields, setRejectedFields] = useState([])
  const [resolvedConflicts, setResolvedConflicts] = useState([])
  const [customAttrOverrides, setCustomAttrOverrides] = useState({})
  const [acceptedCustomAttrs, setAcceptedCustomAttrs] = useState([])
  const [rejectedCustomAttrs, setRejectedCustomAttrs] = useState([])
  const [assetPreview, setAssetPreview] = useState(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const skipProfileFetchIdRef = useRef(null)
  const imageInputRef = useRef(null)
  const docInputRef = useRef(null)
  const queuedImagesRef = useRef([])

  // Optional direct quick profiler preview
  const [profilerLoading, setProfilerLoading] = useState(false)
  const [profilerError, setProfilerError] = useState(null)
  const [profilerOutput, setProfilerOutput] = useState(null)
  const [profilerCreatedAt, setProfilerCreatedAt] = useState(null)

  const updateField = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }))
    if (fieldErrors[key]) {
      setFieldErrors((prev) => {
        const next = { ...prev }
        delete next[key]
        return next
      })
    }
  }

  const refreshProfile = useCallback(async (productId) => {
    if (!productId) return
    try {
      if (typeof getProductProfile !== 'function') return
      const snap = await getProductProfile(productId)
      setProfileSnapshot(snap)
    } catch {
      // Optional load silently tolerated when mocked cleanly
    }
  }, [])

  useEffect(() => {
    if (createdProduct?.id) {
      if (skipProfileFetchIdRef.current === createdProduct.id) {
        skipProfileFetchIdRef.current = null
        return
      }
      setProfileSnapshot((prev) => (prev?.product_id === createdProduct.id ? prev : null))
      refreshProfile(createdProduct.id)
    } else {
      setProfileSnapshot(null)
    }
  }, [createdProduct?.id, refreshProfile])

  useEffect(() => {
    queuedImagesRef.current = queuedImages
  }, [queuedImages])

  useEffect(() => {
    return () => {
      for (const q of queuedImagesRef.current) {
        if (q.previewUrl && typeof URL.revokeObjectURL === 'function') {
          URL.revokeObjectURL(q.previewUrl)
        }
      }
    }
  }, [])

  const startEditing = (prod) => {
    const meta = prod.product_metadata || {}
    setEditingId(prod.id)
    setForm({
      ...INITIAL_FORM,
      name: prod.name || '',
      brand_name: prod.brand_name || meta.brand_name || '',
      product_type: prod.product_type || 'HARD',
      category: prod.category || '',
      subcategory: prod.subcategory || '',
      description: prod.description || '',
      base_price: prod.base_price ?? '',
      currency: prod.currency || 'INR',
      package_size: meta.package_size || '',
      production_cost: meta.production_cost ?? '',
      distribution_model: meta.distribution_model || '',
      sales_channels: meta.sales_channels || '',
      target_customers: meta.target_customers || '',
      market_positioning: meta.market_positioning || '',
      competitors: Array.isArray(meta.competitors) ? meta.competitors.join(', ') : meta.competitors || '',
      ingredients_or_materials: Array.isArray(prod.ingredients_or_materials)
        ? prod.ingredients_or_materials.join(', ')
        : '',
      ingredient_proportions: meta.ingredient_proportions || '',
      nutritional_info: meta.nutritional_info || '',
      allergens: Array.isArray(meta.allergens) ? meta.allergens.join(', ') : meta.allergens || '',
      shelf_life: meta.shelf_life || '',
      storage_conditions: meta.storage_conditions || '',
      manufacturing_info: meta.manufacturing_info || '',
      packaging_materials: meta.packaging_materials || '',
      certifications: Array.isArray(meta.certifications)
        ? meta.certifications.join(', ')
        : meta.certifications || '',
      dietary_attributes: Array.isArray(meta.dietary_attributes)
        ? meta.dietary_attributes.join(', ')
        : meta.dietary_attributes || '',
      current_markets: Array.isArray(prod.current_markets)
        ? prod.current_markets.join(', ')
        : '',
      custom_attributes:
        meta.custom_attributes && typeof meta.custom_attributes === 'object'
          ? Object.entries(meta.custom_attributes).map(([k, v], i) => ({
              id: `ca-edit-${i}-${k}`,
              name: k.replace(/_/g, ' '),
              value: String(v ?? ''),
            }))
          : [],
    })
    setCreatedProduct(prod)
    setApiError(null)
  }

  const cancelEditing = () => {
    setEditingId(null)
    setCreatedProduct(null)
    setProfileSnapshot(null)
    setAssetPreview(null)
    setForm({ ...INITIAL_FORM, currency: auth?.settings?.default_currency || 'INR' })
    setFieldErrors({})
    setApiError(null)
  }

  const addCustomAttributeRow = () => {
    setForm((prev) => ({
      ...prev,
      custom_attributes: [
        ...(prev.custom_attributes || []),
        { id: `ca-${Date.now()}-${Math.random().toString(16).slice(2, 6)}`, name: '', value: '' },
      ],
    }))
  }

  const updateCustomAttributeRow = (id, key, val) => {
    setForm((prev) => ({
      ...prev,
      custom_attributes: (prev.custom_attributes || []).map((row) =>
        row.id === id ? { ...row, [key]: val } : row,
      ),
    }))
  }

  const removeCustomAttributeRow = (id) => {
    setForm((prev) => ({
      ...prev,
      custom_attributes: (prev.custom_attributes || []).filter((row) => row.id !== id),
    }))
  }

  const validateQueuedFiles = (fileList, allowedExts) => {
    const valid = []
    for (const f of fileList) {
      const lower = f.name.toLowerCase()
      const hasExt = allowedExts.some((ext) => lower.endsWith(ext))
      if (!hasExt) {
        setUploadError(`Unsupported file '${f.name}'. Allowed: ${allowedExts.join(', ')}`)
        continue
      }
      if (f.size === 0) {
        setUploadError(`File '${f.name}' is empty (0 bytes).`)
        continue
      }
      if (f.size > MAX_FILE_BYTES) {
        setUploadError(`File '${f.name}' exceeds 10 MB limit.`)
        continue
      }
      valid.push(f)
    }
    return valid
  }

  const uploadAssetsForProduct = async (productId, imgsToSend, docsToSend) => {
    setUploadingAssets(true)
    setUploadError(null)
    try {
      if (imgsToSend.length > 0 && typeof uploadProductImages === 'function') {
        const grouped = {}
        for (const item of imgsToSend) {
          grouped[item.role] = grouped[item.role] || []
          grouped[item.role].push(item.file)
        }
        for (const [rKey, flist] of Object.entries(grouped)) {
          const fd = new FormData()
          fd.append('role', rKey)
          flist.forEach((f) => fd.append('files', f))
          await uploadProductImages(productId, fd)
        }
        setQueuedImages([])
      }
      if (docsToSend.length > 0 && typeof uploadProductDocuments === 'function') {
        const grouped = {}
        for (const item of docsToSend) {
          grouped[item.category] = grouped[item.category] || []
          grouped[item.category].push(item.file)
        }
        for (const [cKey, flist] of Object.entries(grouped)) {
          const fd = new FormData()
          fd.append('category', cKey)
          flist.forEach((f) => fd.append('files', f))
          await uploadProductDocuments(productId, fd)
        }
        setQueuedDocs([])
      }
      await refreshProfile(productId)
      if (typeof extractProductProfile === 'function') {
        try {
          const extSnap = await extractProductProfile(productId)
          if (extSnap && extSnap.fields) {
            setProfileSnapshot(extSnap)
          }
        } catch {
          // Extraction failure handled gracefully in review panel or manual Extract button
        }
      }
    } catch (err) {
      setUploadError(extractErrorMessage(err))
    } finally {
      setUploadingAssets(false)
    }
  }

  const handleCreateFromDocumentsOnly = async () => {
    if (creatingFromDocs || submitting) return
    const allFiles = [
      ...queuedDocs.map((d) => d.file),
      ...queuedImages.map((img) => img.file),
    ]
    if (allFiles.length === 0) {
      setUploadError('Please add at least one product document (PDF, DOCX, XLSX, CSV, TXT) or packaging image first.')
      return
    }
    if (typeof createProductFromDocuments !== 'function') return
    setUploadError(null)
    setApiError(null)
    setCreatingFromDocs(true)
    try {
      const fd = new FormData()
      allFiles.forEach((f) => fd.append('files', f))
      if (form.name?.trim()) fd.append('name', form.name.trim())
      if (form.brand_name?.trim()) fd.append('brand_name', form.brand_name.trim())
      if (form.product_type) fd.append('product_type', form.product_type)
      if (form.category?.trim()) fd.append('category', form.category.trim())
      if (form.description?.trim()) fd.append('description', form.description.trim())
      if (form.base_price !== '' && form.base_price !== null) fd.append('base_price', String(form.base_price))
      if (form.currency?.trim()) fd.append('currency', form.currency.trim())

      const customObj = {}
      for (const row of form.custom_attributes || []) {
        const k = String(row.name || '').trim()
        const v = String(row.value || '').trim()
        if (k && v) customObj[k] = v
      }
      if (Object.keys(customObj).length > 0) {
        fd.append('custom_attributes_json', JSON.stringify(customObj))
      }

      const res = await createProductFromDocuments(fd)
      const newProduct = res?.product
      const newProfile = res?.profile
      if (newProduct && newProfile) {
        skipProfileFetchIdRef.current = newProduct.id
      }
      if (newProfile) {
        setProfileSnapshot(newProfile)
      }
      if (newProduct) {
        setCreatedProduct(newProduct)
        registerProduct(newProduct)
      }
      setQueuedImages([])
      setQueuedDocs([])
      addToast('Product created & attributes extracted from uploaded files!', 'success')
    } catch (err) {
      setUploadError(extractErrorMessage(err))
    } finally {
      setCreatingFromDocs(false)
    }
  }

  const handlePreviewAsset = async (assetId) => {
    if (!createdProduct?.id || typeof previewProductAsset !== 'function') return
    setPreviewLoading(true)
    try {
      const data = await previewProductAsset(createdProduct.id, assetId)
      setAssetPreview(data)
    } catch (err) {
      setUploadError(extractErrorMessage(err))
    } finally {
      setPreviewLoading(false)
    }
  }

  const processSelectedImages = async (rawFiles) => {
    setUploadError(null)
    const files = validateQueuedFiles(Array.from(rawFiles || []), IMAGE_EXTS)
    if (!files.length) return
    const items = files.map((file) => ({
      id: `${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
      file,
      role: imageRole,
      previewUrl: typeof URL.createObjectURL === 'function' ? URL.createObjectURL(file) : '',
    }))
    if (createdProduct?.id) {
      await uploadAssetsForProduct(createdProduct.id, items, [])
      addToast(`Uploaded ${items.length} product image(s).`, 'success')
    } else {
      setQueuedImages((prev) => [...prev, ...items])
    }
  }

  const handleImagePick = async (e) => {
    // Snapshot live FileList BEFORE resetting input.value (clearing value empties live FileList in Chromium)
    const rawFiles = Array.from(e.target.files || [])
    e.target.value = ''
    await processSelectedImages(rawFiles)
  }

  const processSelectedDocs = async (rawFiles) => {
    setUploadError(null)
    const files = validateQueuedFiles(Array.from(rawFiles || []), DOC_EXTS)
    if (!files.length) return
    const items = files.map((file) => ({
      id: `${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
      file,
      category: docCategory,
    }))
    if (createdProduct?.id) {
      await uploadAssetsForProduct(createdProduct.id, [], items)
      addToast(`Uploaded ${items.length} product document(s).`, 'success')
    } else {
      setQueuedDocs((prev) => [...prev, ...items])
    }
  }

  const handleDocPick = async (e) => {
    // Snapshot live FileList BEFORE resetting input.value (clearing value empties live FileList in Chromium)
    const rawFiles = Array.from(e.target.files || [])
    e.target.value = ''
    await processSelectedDocs(rawFiles)
  }

  const handleDeleteSavedAsset = async (assetId) => {
    if (!createdProduct?.id) return
    try {
      await deleteProductAsset(createdProduct.id, assetId)
      await refreshProfile(createdProduct.id)
      addToast('Asset removed.', 'info')
    } catch (err) {
      setUploadError(extractErrorMessage(err))
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (submitting) return

    const { valid, errors, payload } = validateProductForm(form)
    if (!valid) {
      setFieldErrors(errors)
      return
    }

    setApiError(null)
    setSubmitting(true)
    try {
      const product = editingId
        ? await updateProduct(editingId, payload)
        : await createProduct(payload)
      if (!editingId) {
        setProfileSnapshot(null)
      }
      setCreatedProduct(product)
      setProfilerOutput(null)
      setProfilerError(null)
      registerProduct(product)
      addToast(
        editingId ? `Product "${product.name}" updated.` : `Product "${product.name}" registered.`,
        'success',
      )
      if (queuedImages.length > 0 || queuedDocs.length > 0) {
        await uploadAssetsForProduct(product.id, queuedImages, queuedDocs)
      }
      if (editingId) {
        setEditingId(null)
      }
    } catch (err) {
      setApiError(extractErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  const handleRunExtraction = async () => {
    if (!createdProduct?.id || extracting) return
    setExtracting(true)
    setUploadError(null)
    try {
      const res = await extractProductProfile(createdProduct.id)
      setProfileSnapshot(res)
      addToast('Extraction & conflict review completed.', 'success')
    } catch (err) {
      setUploadError(extractErrorMessage(err))
    } finally {
      setExtracting(false)
    }
  }

  const handleAcceptAllExtracted = () => {
    if (!profileSnapshot) return
    const nextAccepted = new Set(acceptedFields)
    for (const [fk, entry] of Object.entries(profileSnapshot.fields || {})) {
      if (entry?.value !== null && entry?.value !== undefined && entry?.source !== 'CONFLICTING') {
        nextAccepted.add(fk)
      }
    }
    const nextCustomAccepted = new Set(acceptedCustomAttrs)
    for (const [ck, cdata] of Object.entries(profileSnapshot.custom_attributes || {})) {
      if (cdata?.value !== null && cdata?.value !== undefined && cdata?.source !== 'CONFLICTING') {
        nextCustomAccepted.add(ck)
      }
    }
    setAcceptedFields(Array.from(nextAccepted))
    setAcceptedCustomAttrs(Array.from(nextCustomAccepted))
    setAcceptAllExtracted(true)
    addToast('Marked all non-conflicting extracted attributes as accepted.', 'info')
  }

  const handleConfirmProfile = async () => {
    if (!createdProduct?.id || confirming) return
    setConfirming(true)
    setUploadError(null)
    try {
      const payload = {
        field_overrides: fieldOverrides,
        accepted_fields: acceptedFields,
        rejected_fields: rejectedFields,
        resolved_conflicts: resolvedConflicts,
      }
      if (acceptAllExtracted) {
        payload.accept_all_extracted = true
      }
      if (Object.keys(customAttrOverrides).length > 0) {
        payload.custom_attributes = customAttrOverrides
      }
      if (acceptedCustomAttrs.length > 0) {
        payload.accepted_custom_attributes = acceptedCustomAttrs
      }
      if (rejectedCustomAttrs.length > 0) {
        payload.rejected_custom_attributes = rejectedCustomAttrs
      }
      const confirmed = await confirmProductProfile(createdProduct.id, payload)
      setProfileSnapshot(confirmed)
      const updated = { ...createdProduct, profile_status: 'CONFIRMED' }
      setCreatedProduct(updated)
      registerProduct(updated)
      addToast('Product profile confirmed. Choose your expansion strategy next.', 'success')
      navigate(`/expand?productId=${encodeURIComponent(createdProduct.id)}`)
    } catch (err) {
      setUploadError(extractErrorMessage(err))
    } finally {
      setConfirming(false)
    }
  }

  const handleDelete = async (productId) => {
    try {
      await deleteProduct(productId)
      removeProduct?.(productId)
      if (createdProduct?.id === productId) {
        setCreatedProduct(null)
        setProfileSnapshot(null)
      }
      if (editingId === productId) cancelEditing()
      setConfirmDeleteId(null)
      addToast('Product deleted.', 'info')
    } catch (err) {
      addToast(extractErrorMessage(err), 'error')
    }
  }

  const handleRunProfiler = async () => {
    if (!createdProduct || profilerLoading) return
    setProfilerLoading(true)
    setProfilerError(null)
    try {
      const output = await runProductProfiler({
        product_id: createdProduct.id,
        persist_output: false,
      })
      setProfilerCreatedAt(new Date().toISOString())
      setProfilerOutput(output)
      addToast('Quick profile analysis finished.', 'success')
    } catch (err) {
      setProfilerError(extractErrorMessage(err))
    } finally {
      setProfilerLoading(false)
    }
  }

  const foodHighlight = isFoodLike(form.category, form.name)
  const savedAssets = profileSnapshot?.assets || []
  const savedImages = savedAssets.filter((a) => a.asset_kind === 'IMAGE')
  const savedDocs = savedAssets.filter((a) => a.asset_kind === 'DOCUMENT')
  const customAttributeEntries = Object.values(profileSnapshot?.custom_attributes || {})
  const extractedEntries = Object.values(profileSnapshot?.fields || {}).filter(
    (f) => f.value !== null || f.source === 'CONFLICTING' || profileSnapshot?.missing_information?.includes(f.label),
  )

  return (
    <div className="space-y-6">
      {/* Flexible Input Method Switcher */}
      <Card
        title="How would you like to provide product information?"
        subtitle="Enter details manually, upload documents/images for AI extraction, or combine both workflows seamlessly"
      >
        <div className="grid gap-2 sm:grid-cols-3" role="tablist" aria-label="Product input mode">
          {[
            {
              id: 'manual',
              title: 'Manual Entry',
              desc: 'Fill product details and custom attributes directly (documents optional)',
            },
            {
              id: 'documents',
              title: 'Upload Documents Only',
              desc: 'Upload PDF, DOCX, XLSX, CSV, TXT, or images and let Prodapt extract facts',
            },
            {
              id: 'combined',
              title: 'Combine Manual + Documents',
              desc: 'Enter key context manually and cross-verify against uploaded files',
            },
          ].map((m) => {
            const active = inputMode === m.id
            return (
              <button
                key={m.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setInputMode(m.id)}
                className={`rounded-xl border p-3 text-left transition-colors ${
                  active
                    ? 'border-[#087A5B] bg-[#E8F5EF] text-[#07372F]'
                    : 'border-[#DCE8E1] bg-white text-[#172923] hover:bg-[#F5FAF7]'
                }`}
              >
                <div className="text-xs font-bold">{m.title}</div>
                <div className="mt-0.5 text-[11px] text-slate-500">{m.desc}</div>
              </button>
            )
          })}
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Manual Entry Form (hidden cleanly in pure document-only mode, state preserved) */}
        {inputMode !== 'documents' && (
          <Card
            className={inputMode === 'manual' ? 'lg:col-span-12' : 'lg:col-span-7'}
          title={editingId ? 'Edit Product Profile' : 'My Product Information'}
          subtitle="Provide manual product details and combine them with images or specification documents"
          action={
            editingId ? (
              <button
                type="button"
                onClick={cancelEditing}
                className="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                Cancel Edit
              </button>
            ) : null
          }
        >
          <form onSubmit={handleSubmit} noValidate className="space-y-5">
            {apiError && <ErrorBanner message={apiError} />}

            {/* Product Type Selector */}
            <div>
              <span className="block text-xs font-semibold text-slate-700">Product Type</span>
              <div className="mt-1.5 grid gap-2 sm:grid-cols-3">
                {PRODUCT_TYPES.map((t) => {
                  const selected = form.product_type === t.value
                  return (
                    <button
                      key={t.value}
                      type="button"
                      onClick={() => updateField('product_type', t.value)}
                      className={`rounded-lg border p-2.5 text-left transition-colors ${
                        selected
                          ? 'border-[#087A5B] bg-[#E8F5EF] text-[#07372F]'
                          : 'border-[#DCE8E1] bg-white text-[#172923] hover:bg-[#F5FAF7]'
                      }`}
                    >
                      <div className="text-xs font-semibold">{t.label}</div>
                      <div className="mt-0.5 text-[11px] text-slate-500">{t.description}</div>
                    </button>
                  )
                })}
              </div>
            </div>

            {/* Basic Product Details */}
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="prod-name" className="block text-xs font-semibold text-slate-700">
                  Product Name <span className="text-rose-500">*</span>
                </label>
                <input
                  id="prod-name"
                  type="text"
                  value={form.name}
                  onChange={(e) => updateField('name', e.target.value)}
                  placeholder="e.g. Traditional Millet Drink Mix"
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
                {fieldErrors.name && (
                  <p role="alert" className="mt-1 text-xs text-rose-600">
                    {fieldErrors.name}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="prod-brand" className="block text-xs font-semibold text-slate-700">
                  Brand Name
                </label>
                <input
                  id="prod-brand"
                  type="text"
                  value={form.brand_name}
                  onChange={(e) => updateField('brand_name', e.target.value)}
                  placeholder="e.g. Gramin Harvest"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label htmlFor="prod-category" className="block text-xs font-semibold text-slate-700">
                  Category
                </label>
                <input
                  id="prod-category"
                  list="prod-category-suggestions"
                  type="text"
                  value={form.category}
                  onChange={(e) => updateField('category', e.target.value)}
                  placeholder="e.g. Beverages, Snacks, Apparel"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <datalist id="prod-category-suggestions">
                  {CATEGORY_SUGGESTIONS.map((c) => (
                    <option key={c} value={c} />
                  ))}
                </datalist>
              </div>

              <div>
                <label htmlFor="prod-subcategory" className="block text-xs font-semibold text-slate-700">
                  Subcategory
                </label>
                <input
                  id="prod-subcategory"
                  type="text"
                  value={form.subcategory}
                  onChange={(e) => updateField('subcategory', e.target.value)}
                  placeholder="e.g. Instant Health Mix"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label htmlFor="prod-description" className="block text-xs font-semibold text-slate-700">
                Description
              </label>
              <textarea
                id="prod-description"
                rows={2}
                value={form.description}
                onChange={(e) => updateField('description', e.target.value)}
                placeholder="Describe key features, benefits, target usage, and differentiators…"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            {/* Commercial Information */}
            <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5 space-y-3">
              <button
                type="button"
                onClick={() => setShowCommercial((p) => !p)}
                className="flex w-full items-center justify-between text-xs font-semibold text-slate-800"
              >
                <span>Commercial &amp; Market Details</span>
                <span className="text-[#087A5B]">{showCommercial ? 'Hide' : 'Expand'}</span>
              </button>
              {showCommercial && (
                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label htmlFor="prod-price" className="block text-xs font-semibold text-slate-700">
                      Base Price
                    </label>
                    <input
                      id="prod-price"
                      type="number"
                      step="0.01"
                      min="0"
                      value={form.base_price}
                      onChange={(e) => updateField('base_price', e.target.value)}
                      placeholder="180"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                    {fieldErrors.base_price && (
                      <p className="mt-0.5 text-xs text-rose-600">{fieldErrors.base_price}</p>
                    )}
                  </div>
                  <div>
                    <label htmlFor="prod-currency" className="block text-xs font-semibold text-slate-700">
                      Currency
                    </label>
                    <input
                      id="prod-currency"
                      type="text"
                      value={form.currency}
                      onChange={(e) => updateField('currency', e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="prod-size" className="block text-xs font-semibold text-slate-700">
                      Package Size
                    </label>
                    <input
                      id="prod-size"
                      type="text"
                      value={form.package_size}
                      onChange={(e) => updateField('package_size', e.target.value)}
                      placeholder="250 g / 500 ml"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="prod-cost" className="block text-xs font-semibold text-slate-700">
                      Approx. Production Cost
                    </label>
                    <input
                      id="prod-cost"
                      type="number"
                      step="0.01"
                      min="0"
                      value={form.production_cost}
                      onChange={(e) => updateField('production_cost', e.target.value)}
                      placeholder="Optional"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="prod-dist" className="block text-xs font-semibold text-slate-700">
                      Distribution Model
                    </label>
                    <input
                      id="prod-dist"
                      type="text"
                      value={form.distribution_model}
                      onChange={(e) => updateField('distribution_model', e.target.value)}
                      placeholder="D2C, Kirana, Retail"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="prod-customers" className="block text-xs font-semibold text-slate-700">
                      Target Customers
                    </label>
                    <input
                      id="prod-customers"
                      type="text"
                      value={form.target_customers}
                      onChange={(e) => updateField('target_customers', e.target.value)}
                      placeholder="Urban families, Youth"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label htmlFor="prod-markets" className="block text-xs font-semibold text-slate-700">
                      Current Selling Regions
                    </label>
                    <input
                      id="prod-markets"
                      type="text"
                      value={form.current_markets}
                      onChange={(e) => updateField('current_markets', e.target.value)}
                      placeholder="e.g. Bengaluru, Mysuru"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="prod-competitors" className="block text-xs font-semibold text-slate-700">
                      Known Competitors
                    </label>
                    <input
                      id="prod-competitors"
                      type="text"
                      value={form.competitors}
                      onChange={(e) => updateField('competitors', e.target.value)}
                      placeholder="Comma separated"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                </div>
              )}
            </div>

            {/* Category-Adaptive Specifications (Food fields shown selectively/clearly optional) */}
            <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5 space-y-3">
              <button
                type="button"
                onClick={() => setShowSpecs((p) => !p)}
                className="flex w-full items-center justify-between text-xs font-semibold text-slate-800"
              >
                <span>
                  {foodHighlight
                    ? 'Food & Beverage Ingredients, Nutrition & Packaging'
                    : 'Materials, Specifications & Packaging (Optional)'}
                </span>
                <span className="text-[#087A5B]">{showSpecs ? 'Hide' : 'Expand'}</span>
              </button>
              {showSpecs && (
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label htmlFor="prod-ingredients" className="block text-xs font-semibold text-slate-700">
                      {foodHighlight ? 'Ingredients' : 'Core Materials / Components'}
                    </label>
                    <input
                      id="prod-ingredients"
                      type="text"
                      value={form.ingredients_or_materials}
                      onChange={(e) => updateField('ingredients_or_materials', e.target.value)}
                      placeholder="Comma-separated list"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="prod-packaging" className="block text-xs font-semibold text-slate-700">
                      Packaging Materials
                    </label>
                    <input
                      id="prod-packaging"
                      type="text"
                      value={form.packaging_materials}
                      onChange={(e) => updateField('packaging_materials', e.target.value)}
                      placeholder="Stand-up pouch, glass bottle, carton"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="prod-certs" className="block text-xs font-semibold text-slate-700">
                      Existing Certifications
                    </label>
                    <input
                      id="prod-certs"
                      type="text"
                      value={form.certifications}
                      onChange={(e) => updateField('certifications', e.target.value)}
                      placeholder="e.g. FSSAI, ISO, Organic"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="prod-mfg" className="block text-xs font-semibold text-slate-700">
                      Manufacturing / Sourcing Info
                    </label>
                    <input
                      id="prod-mfg"
                      type="text"
                      value={form.manufacturing_info}
                      onChange={(e) => updateField('manufacturing_info', e.target.value)}
                      placeholder="In-house / contract facility"
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>

                  {foodHighlight && (
                    <>
                      <div>
                        <label htmlFor="prod-shelf" className="block text-xs font-semibold text-slate-700">
                          Shelf Life
                        </label>
                        <input
                          id="prod-shelf"
                          type="text"
                          value={form.shelf_life}
                          onChange={(e) => updateField('shelf_life', e.target.value)}
                          placeholder="e.g. 6 months ambient"
                          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                        />
                      </div>
                      <div>
                        <label htmlFor="prod-allergens" className="block text-xs font-semibold text-slate-700">
                          Allergens
                        </label>
                        <input
                          id="prod-allergens"
                          type="text"
                          value={form.allergens}
                          onChange={(e) => updateField('allergens', e.target.value)}
                          placeholder="e.g. Peanuts, Milk, Gluten, None"
                          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                        />
                      </div>
                      <div>
                        <label htmlFor="prod-nutrition" className="block text-xs font-semibold text-slate-700">
                          Nutritional Information
                        </label>
                        <input
                          id="prod-nutrition"
                          type="text"
                          value={form.nutritional_info}
                          onChange={(e) => updateField('nutritional_info', e.target.value)}
                          placeholder="Calories, protein, sugar per 100g"
                          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                        />
                      </div>
                      <div>
                        <label htmlFor="prod-dietary" className="block text-xs font-semibold text-slate-700">
                          Dietary Attributes
                        </label>
                        <input
                          id="prod-dietary"
                          type="text"
                          value={form.dietary_attributes}
                          onChange={(e) => updateField('dietary_attributes', e.target.value)}
                          placeholder="Vegan, Gluten-Free, Sugar-Free"
                          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                        />
                      </div>
                    </>
                  )}
                </div>
              )}
            </div>

            {/* Custom Domain-Specific Attributes */}
            <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-semibold text-slate-800">
                    Custom Product Attributes (Any Industry)
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Add attributes unique to your product (e.g., Battery Capacity, Fabric GSM, Warranty, SaaS Tier).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={addCustomAttributeRow}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#B7DFCE] bg-white px-2.5 py-1 text-xs font-semibold text-[#064B3C] hover:bg-[#E8F5EF]"
                >
                  <Plus className="size-3.5" />
                  Add Custom Attribute
                </button>
              </div>
              {(form.custom_attributes || []).length > 0 && (
                <div className="space-y-2">
                  {(form.custom_attributes || []).map((row) => (
                    <div key={row.id} className="grid grid-cols-12 gap-2 items-center">
                      <input
                        type="text"
                        aria-label="Custom attribute name"
                        value={row.name}
                        onChange={(e) => updateCustomAttributeRow(row.id, 'name', e.target.value)}
                        placeholder="Attribute name (e.g. Warranty)"
                        className="col-span-5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="text"
                        aria-label="Custom attribute value"
                        value={row.value}
                        onChange={(e) => updateCustomAttributeRow(row.id, 'value', e.target.value)}
                        placeholder="Value (e.g. 24 months)"
                        className="col-span-6 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                      />
                      <button
                        type="button"
                        aria-label="Remove custom attribute"
                        onClick={() => removeCustomAttributeRow(row.id)}
                        className="col-span-1 inline-flex justify-center text-rose-600 hover:text-rose-800"
                      >
                        <Trash2 className="size-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="flex items-center justify-end gap-3 pt-1">
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#06634A] disabled:opacity-60"
              >
                {submitting ? 'Saving…' : editingId ? 'Save Product Updates' : 'Register Product'}
              </button>
            </div>
          </form>
        </Card>
        )}

        {/* Right Column: Product Images & Document Upload */}
        {inputMode !== 'manual' && (
        <div className={inputMode === 'documents' ? 'space-y-6 lg:col-span-12' : 'space-y-6 lg:col-span-5'}>
          <Card
            hud
            title="Product Images & Label Photos"
            subtitle="Upload packaging front/back, ingredient labels, or appearance photos (PNG, JPG, WEBP <= 10 MB)"
          >
            {uploadError && (
              <div className="mb-3">
                <ErrorBanner message={uploadError} />
              </div>
            )}

            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Image type"
                  value={imageRole}
                  onChange={(e) => setImageRole(e.target.value)}
                  className="input-control flex-1 px-2.5 py-1.5 text-xs"
                >
                  {IMAGE_ROLES.map((r) => (
                    <option key={r.value} value={r.value}>
                      {r.label}
                    </option>
                  ))}
                </select>
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#B7DFCE] bg-[#E8F5EF] px-3 py-1.5 text-xs font-semibold text-[#064B3C] transition hover:bg-[#d8efe4]">
                  <ImageIcon className="size-3.5" />
                  Add Images
                  <input
                    ref={imageInputRef}
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    multiple
                    onChange={handleImagePick}
                    className="sr-only"
                  />
                </label>
              </div>

              <div
                data-testid="image-dropzone"
                role="button"
                tabIndex={0}
                onClick={() => imageInputRef.current?.click()}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    imageInputRef.current?.click()
                  }
                }}
                onDragOver={(e) => {
                  e.preventDefault()
                  setDragOverImages(true)
                }}
                onDragLeave={() => setDragOverImages(false)}
                onDrop={async (e) => {
                  e.preventDefault()
                  setDragOverImages(false)
                  await processSelectedImages(e.dataTransfer?.files)
                }}
                className={`cursor-pointer rounded-xl border-2 border-dashed px-4 py-4 text-center text-xs transition-all ${
                  dragOverImages
                    ? 'border-[#087A5B] bg-[#E8F5EF]/80 scale-[1.01]'
                    : 'border-[#D8E6DF] bg-[#F5FAF7]/65 hover:border-[#087A5B]/50'
                }`}
              >
                <ImageIcon className="mx-auto mb-1.5 size-5 text-[#087A5B]" aria-hidden="true" />
                <p className="font-medium text-[#07372F]">
                  Drag &amp; drop product views or label photos here (or click to browse)
                </p>
                <p className="mt-0.5 text-[11px] text-[#64756D]">
                  Supports single-angle &amp; multi-view grid sheets (PNG, JPG, WEBP up to 10 MB)
                </p>
              </div>
            </div>

            {uploadingAssets && (
              <div className="mt-3 space-y-1">
                <p className="text-xs font-medium text-[#087A5B]">Uploading &amp; processing files…</p>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#E8F5EF]">
                  <div className="h-full w-2/3 rounded-full bg-[#087A5B] shimmer-skeleton" />
                </div>
              </div>
            )}

            {(queuedImages.length > 0 || savedImages.length > 0) && (
              <div className="mt-3 grid grid-cols-2 gap-2.5">
                {queuedImages.map((qi) => (
                  <div key={qi.id} className="group rounded-xl border border-amber-200 bg-amber-50/40 p-2 text-xs">
                    {qi.previewUrl && (
                      <div className="relative overflow-hidden rounded-lg">
                        <img
                          src={qi.previewUrl}
                          alt={qi.file.name}
                          className="h-24 w-full object-cover transition duration-300 group-hover:scale-105"
                        />
                        <button
                          type="button"
                          onClick={() => setLightboxItem({ url: qi.previewUrl, name: qi.file.name, status: 'QUEUED' })}
                          aria-label={`Inspect ${qi.file.name}`}
                          className="absolute right-1.5 top-1.5 rounded-md bg-black/60 p-1 text-white opacity-0 transition group-hover:opacity-100 focus:opacity-100"
                        >
                          <Maximize2 className="size-3" />
                        </button>
                      </div>
                    )}
                    <div className="mt-1.5 flex items-center justify-between gap-1">
                      <span className="truncate font-medium text-slate-700">{qi.file.name}</span>
                      <button
                        type="button"
                        aria-label={`Remove ${qi.file.name}`}
                        onClick={() => {
                          if (qi.previewUrl && typeof URL.revokeObjectURL === 'function') {
                            URL.revokeObjectURL(qi.previewUrl)
                          }
                          setQueuedImages((prev) => prev.filter((x) => x.id !== qi.id))
                        }}
                        className="text-rose-600 hover:text-rose-800"
                      >
                        <Trash2 className="size-3.5" />
                      </button>
                    </div>
                    <div className="flex items-center justify-between text-[10px] text-amber-700">
                      <span>Queued ({qi.role})</span>
                      {qi.file?.size ? <span>{Math.max(1, Math.round(qi.file.size / 1024))} KB</span> : null}
                    </div>
                  </div>
                ))}

                {savedImages.map((img) => {
                  const imgUrl = getProductAssetContentUrl(createdProduct.id, img.id)
                  return (
                    <div key={img.id} className="group rounded-xl border border-slate-200 bg-white p-2 text-xs">
                      <div className="relative overflow-hidden rounded-lg">
                        <img
                          src={imgUrl}
                          alt={img.original_filename}
                          className="h-24 w-full object-cover transition duration-300 group-hover:scale-105"
                        />
                        <button
                          type="button"
                          onClick={() =>
                            setLightboxItem({
                              url: imgUrl,
                              name: img.original_filename,
                              status: img.extraction_status,
                            })
                          }
                          aria-label={`Inspect ${img.original_filename}`}
                          className="absolute right-1.5 top-1.5 rounded-md bg-black/60 p-1 text-white opacity-0 transition group-hover:opacity-100 focus:opacity-100"
                        >
                          <Maximize2 className="size-3" />
                        </button>
                      </div>
                      <div className="mt-1.5 flex items-center justify-between gap-1">
                        <span className="truncate font-medium text-slate-800">{img.original_filename}</span>
                        <button
                          type="button"
                          aria-label={`Delete ${img.original_filename}`}
                          onClick={() => handleDeleteSavedAsset(img.id)}
                          className="text-rose-600 hover:text-rose-800"
                        >
                          <Trash2 className="size-3.5" />
                        </button>
                      </div>
                      <div className="mt-0.5 flex items-center justify-between">
                        <span className="text-[10px] text-slate-500">{img.role_or_category}</span>
                        <StatusBadge value={img.extraction_status} />
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
            {lightboxItem && (
              <div
                role="dialog"
                aria-modal="true"
                aria-label={`Image preview: ${lightboxItem.name}`}
                className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs"
                onClick={() => setLightboxItem(null)}
              >
                <div
                  className="max-w-3xl w-full rounded-2xl border border-[#D8E6DF] bg-white p-4 shadow-2xl space-y-3"
                  onClick={(e) => e.stopPropagation()}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="truncate text-sm font-semibold text-[#07372F]">
                        {lightboxItem.name}
                      </span>
                      {lightboxItem.status && <StatusBadge value={lightboxItem.status} />}
                    </div>
                    <button
                      type="button"
                      onClick={() => setLightboxItem(null)}
                      aria-label="Close image preview"
                      className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                    >
                      <X className="size-4" />
                    </button>
                  </div>
                  <img
                    src={lightboxItem.url}
                    alt={lightboxItem.name}
                    className="max-h-[70vh] w-full rounded-xl bg-slate-950 object-contain"
                  />
                </div>
              </div>
            )}
          </Card>

          <Card
            hud
            title="Product Specification Documents"
            subtitle="Upload PDFs, Word docs, TXT specs, or CSV/Excel product sheets"
          >
            {uploadError && (
              <div className="mb-3">
                <ErrorBanner message={uploadError} />
              </div>
            )}
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Document category"
                  value={docCategory}
                  onChange={(e) => setDocCategory(e.target.value)}
                  className="input-control flex-1 px-2.5 py-1.5 text-xs"
                >
                  {DOC_CATEGORIES.map((c) => (
                    <option key={c.value} value={c.value}>
                      {c.label}
                    </option>
                  ))}
                </select>
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#B7DFCE] bg-[#E8F5EF] px-3 py-1.5 text-xs font-semibold text-[#064B3C] transition hover:bg-[#d8efe4]">
                  <Upload className="size-3.5" />
                  Upload Documents
                  <input
                    ref={docInputRef}
                    type="file"
                    accept=".pdf,.docx,.txt,.md,.json,.csv,.xlsx,.pptx"
                    multiple
                    onChange={handleDocPick}
                    className="sr-only"
                  />
                </label>
              </div>

              <div
                data-testid="document-dropzone"
                role="button"
                tabIndex={0}
                onClick={() => docInputRef.current?.click()}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    docInputRef.current?.click()
                  }
                }}
                onDragOver={(e) => {
                  e.preventDefault()
                  setDragOverDocs(true)
                }}
                onDragLeave={() => setDragOverDocs(false)}
                onDrop={async (e) => {
                  e.preventDefault()
                  setDragOverDocs(false)
                  await processSelectedDocs(e.dataTransfer?.files)
                }}
                className={`cursor-pointer rounded-xl border-2 border-dashed px-4 py-4 text-center text-xs transition-all ${
                  dragOverDocs
                    ? 'border-[#087A5B] bg-[#E8F5EF]/80 scale-[1.01]'
                    : 'border-[#D8E6DF] bg-[#F5FAF7]/65 hover:border-[#087A5B]/50'
                }`}
              >
                <FileText className="mx-auto mb-1.5 size-5 text-[#087A5B]" aria-hidden="true" />
                <p className="font-medium text-[#07372F]">
                  Drag &amp; drop product catalogs, datasheets, or BOM spreadsheets (or click to browse)
                </p>
                <p className="mt-0.5 text-[11px] text-[#64756D]">
                  Accepted: PDF, DOCX, PPTX, XLSX, CSV, TXT (up to 10 MB per file)
                </p>
              </div>
            </div>

            {uploadingAssets && (
              <div className="mt-3 space-y-1">
                <p className="text-xs font-medium text-[#087A5B]">Uploading &amp; processing files…</p>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#E8F5EF]">
                  <div className="h-full w-2/3 rounded-full bg-[#087A5B] shimmer-skeleton" />
                </div>
              </div>
            )}

            {(queuedDocs.length > 0 || savedDocs.length > 0) && (
              <ul className="mt-3 space-y-2 text-xs">
                {queuedDocs.map((qd) => (
                  <li
                    key={qd.id}
                    className="flex items-center justify-between rounded-lg border border-amber-200 bg-amber-50/40 px-3 py-2"
                  >
                    <span className="truncate font-medium text-slate-800">{qd.file.name} (Queued)</span>
                    <button
                      type="button"
                      onClick={() => setQueuedDocs((prev) => prev.filter((x) => x.id !== qd.id))}
                      className="text-rose-600 hover:text-rose-800"
                    >
                      <Trash2 className="size-3.5" />
                    </button>
                  </li>
                ))}
                {savedDocs.map((doc) => (
                  <li
                    key={doc.id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <FileText className="size-3.5 shrink-0 text-[#087A5B]" />
                        <span className="truncate font-medium text-[#172923]">{doc.original_filename}</span>
                      </div>
                      {doc.extraction_error && (
                        <div className="mt-0.5 text-[11px] text-amber-700">{doc.extraction_error}</div>
                      )}
                    </div>
                    <StatusBadge value={doc.extraction_status} />
                    {typeof previewProductAsset === 'function' && (
                      <button
                        type="button"
                        aria-label={`Preview ${doc.original_filename}`}
                        onClick={() => handlePreviewAsset(doc.id)}
                        disabled={previewLoading}
                        className="text-[#087A5B] hover:text-[#064B3C]"
                      >
                        <Eye className="size-3.5" />
                      </button>
                    )}
                    <button
                      type="button"
                      aria-label={`Delete ${doc.original_filename}`}
                      onClick={() => handleDeleteSavedAsset(doc.id)}
                      className="text-rose-600 hover:text-rose-800"
                    >
                      <Trash2 className="size-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}

            {assetPreview && (
              <div className="mt-3 rounded-lg border border-[#B7DFCE] bg-[#E8F5EF]/50 p-3 text-xs space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">
                    Preview: {assetPreview.original_filename}
                  </span>
                  <button
                    type="button"
                    onClick={() => setAssetPreview(null)}
                    className="text-[11px] font-medium text-slate-600 hover:text-slate-900"
                  >
                    Close
                  </button>
                </div>
                <div className="text-[11px] text-slate-600">
                  Method: {assetPreview.extraction_method || 'pending'} · Confidence:{' '}
                  {assetPreview.confidence != null ? `${Math.round(assetPreview.confidence * 100)}%` : 'n/a'}
                </div>
                {assetPreview.full_text_preview && (
                  <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded border border-slate-200 bg-white p-2 text-[11px] text-slate-700">
                    {assetPreview.full_text_preview}
                  </pre>
                )}
              </div>
            )}

            {!createdProduct && (queuedDocs.length > 0 || queuedImages.length > 0 || inputMode === 'documents') && (
              <div className="mt-4 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={handleCreateFromDocumentsOnly}
                  disabled={creatingFromDocs}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
                >
                  <Sparkles className="size-3.5" />
                  {creatingFromDocs
                    ? 'Creating Product & Extracting…'
                    : 'Create Product & Extract from Uploaded Files'}
                </button>
              </div>
            )}

            {createdProduct && (queuedDocs.length > 0 || queuedImages.length > 0) && (
              <div className="mt-4 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={() => uploadAssetsForProduct(createdProduct.id, queuedImages, queuedDocs)}
                  disabled={uploadingAssets}
                  className="btn-primary inline-flex w-full items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold disabled:opacity-60"
                >
                  <Upload className="size-3.5" />
                  {uploadingAssets
                    ? 'Uploading Queued Files…'
                    : `Upload ${queuedImages.length + queuedDocs.length} Queued File(s) to ${createdProduct.name}`}
                </button>
              </div>
            )}

            {createdProduct && (
              <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={handleRunExtraction}
                  disabled={extracting}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-[#B7DFCE] bg-[#E8F5EF] px-3 py-2 text-xs font-semibold text-[#064B3C] hover:bg-[#d8efe4] disabled:opacity-60"
                >
                  <Sparkles className="size-3.5" />
                  {extracting ? 'Extracting…' : 'Extract Info from Files'}
                </button>
                <button
                  type="button"
                  onClick={handleRunProfiler}
                  disabled={profilerLoading}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Play className="size-3.5" />
                  {profilerLoading ? 'Running…' : 'Quick Preview'}
                </button>
              </div>
            )}
          </Card>
        </div>
        )}
      </div>

      {/* Registered Product Summary Card */}
      {createdProduct && (
        <Card
          title="Registered Product"
          subtitle="Active product selected for uploads, extraction review, or market expansion"
          action={<StatusBadge value={createdProduct.profile_status || 'DRAFT'} />}
        >
          <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold text-slate-900">{createdProduct.name}</span>
                <StatusBadge value={createdProduct.product_type} />
              </div>
              <div className="text-slate-600">
                {createdProduct.category || 'Uncategorized'} ·{' '}
                {formatCurrency(createdProduct.base_price, createdProduct.currency)}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleRunProfiler}
                disabled={profilerLoading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
              >
                <Play className="size-3.5" />
                {profilerLoading ? 'Running…' : 'Run Product Profiler'}
              </button>
              <button
                type="button"
                onClick={() =>
                  navigate(`/expand?productId=${encodeURIComponent(createdProduct.id)}`)
                }
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-3.5 py-2 font-semibold text-white hover:bg-[#06634A]"
              >
                Continue to Market Expansion
                <ArrowRight className="size-3.5" />
              </button>
            </div>
          </div>
        </Card>
      )}

      {/* Extraction Review, Conflict Resolution & Profile Confirmation */}
      {createdProduct && profileSnapshot && (
        <Card
          title="Review Extracted Product Profile & Confirm"
          subtitle="Verify source provenance, resolve contradictions, review custom attributes, and confirm before market expansion"
          action={
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleAcceptAllExtracted}
                className="rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
              >
                Accept All Extracted
              </button>
              <StatusBadge value={profileSnapshot.profile_status || 'DRAFT'} />
            </div>
          }
        >
          {(profileSnapshot.missing_information?.length > 0 ||
            profileSnapshot.impacted_analyses?.length > 0) && (
            <div className="mb-4 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs space-y-1.5">
              <div className="font-semibold text-slate-900">
                Profile Readiness &amp; Impact on Downstream Analysis
              </div>
              {profileSnapshot.missing_information?.length > 0 && (
                <div className="text-slate-600">
                  <span className="font-medium text-slate-800">Missing info:</span>{' '}
                  {profileSnapshot.missing_information.join(', ')}
                </div>
              )}
              {profileSnapshot.impacted_analyses?.length > 0 && (
                <ul className="list-disc pl-4 text-slate-600 space-y-0.5">
                  {profileSnapshot.impacted_analyses.map((imp, idx) => (
                    <li key={idx}>{imp}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
          {profileSnapshot.warnings?.length > 0 && (
            <div className="mb-4 space-y-1.5">
              {profileSnapshot.warnings.map((w, i) => (
                <div
                  key={i}
                  className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800"
                >
                  <AlertTriangle className="mt-0.5 size-4 shrink-0" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          {profileSnapshot.contradictions?.length > 0 && (
            <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50/70 p-4 space-y-3 text-xs">
              <div className="font-bold text-rose-900">
                Conflicting Values Detected Across Sources — Please Choose One:
              </div>
              {profileSnapshot.contradictions.map((c) => (
                <div key={c.field} className="space-y-1.5">
                  <div className="font-semibold text-slate-900">{c.label}</div>
                  <div className="flex flex-wrap gap-2">
                    {c.candidates.map((cand, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => {
                          setFieldOverrides((p) => ({ ...p, [c.field]: cand.value }))
                          setResolvedConflicts((p) => (p.includes(c.field) ? p : [...p, c.field]))
                        }}
                        className="rounded-lg border border-rose-300 bg-white px-2.5 py-1 text-xs font-medium text-[#172923] hover:border-[#087A5B] hover:bg-[#E8F5EF]"
                      >
                        Use &quot;{Array.isArray(cand.value) ? cand.value.join(', ') : String(cand.value)}&quot; ({cand.filename || cand.source})
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}

          {profileSnapshot.image_intelligence &&
            (profileSnapshot.image_intelligence.uploaded_images_count > 0 ||
              profileSnapshot.image_intelligence.image_count > 0) && (
              <div
                data-testid="image-intelligence-panel"
                className="mb-4 rounded-xl border border-[#DCE8E1] bg-[#F5FAF7] p-4 space-y-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-bold text-[#07372F]">
                      Image Intelligence &amp; Document Reconciliation
                    </div>
                    <div className="text-[11px] text-[#64756D]">
                      Provider: <span className="font-semibold text-[#172923]">{profileSnapshot.image_intelligence.processing_provider || 'none'}</span>
                      {' · '}
                      Model: <span className="font-semibold text-[#172923]">{profileSnapshot.image_intelligence.selected_vision_model || 'qwen3-vl:2b'}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge
                      value={
                        profileSnapshot.image_intelligence.processing_status ||
                        profileSnapshot.image_intelligence.vision_status ||
                        'VISION_UNAVAILABLE'
                      }
                    />
                    {createdProduct?.id && typeof reprocessProductImages === 'function' && (
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            const updated = await reprocessProductImages(createdProduct.id)
                            setProfileSnapshot(updated)
                            addToast('Reprocessed product images.', 'info')
                          } catch (err) {
                            setUploadError(extractErrorMessage(err))
                          }
                        }}
                        className="rounded-lg border border-[#B7DFCE] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#064B3C] hover:bg-[#E8F5EF]"
                      >
                        Reprocess Images
                      </button>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                  <div className="rounded-lg border border-slate-200 bg-white p-2">
                    <div className="text-[10px] text-slate-500">Uploaded Images</div>
                    <div className="font-bold text-slate-900">
                      {profileSnapshot.image_intelligence.uploaded_images_count ??
                        profileSnapshot.image_intelligence.image_count ??
                        0}
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-white p-2">
                    <div className="text-[10px] text-slate-500">Views Detected</div>
                    <div className="font-bold text-slate-900">
                      {profileSnapshot.image_intelligence.views_detected ??
                        profileSnapshot.image_intelligence.total_detected_views ??
                        0}
                    </div>
                  </div>
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-2">
                    <div className="text-[10px] text-emerald-700">Successfully Analyzed</div>
                    <div className="font-bold text-emerald-900">
                      {profileSnapshot.image_intelligence.views_succeeded ?? 0}
                    </div>
                  </div>
                  <div className="rounded-lg border border-amber-200 bg-amber-50/50 p-2">
                    <div className="text-[10px] text-amber-700">Partially Analyzed</div>
                    <div className="font-bold text-amber-900">
                      {profileSnapshot.image_intelligence.views_partially_analyzed ?? 0}
                    </div>
                  </div>
                  <div className="rounded-lg border border-rose-200 bg-rose-50/50 p-2">
                    <div className="text-[10px] text-rose-700">Failed Views</div>
                    <div className="font-bold text-rose-900">
                      {profileSnapshot.image_intelligence.views_failed ?? 0}
                    </div>
                  </div>
                </div>

                {Array.isArray(profileSnapshot.image_intelligence.visually_observed_attributes) &&
                  profileSnapshot.image_intelligence.visually_observed_attributes.length > 0 && (
                    <div>
                      <div className="font-semibold text-[#07372F]">Direct Visual Observations</div>
                      <ul className="mt-1 list-disc pl-4 space-y-0.5 text-slate-700">
                        {profileSnapshot.image_intelligence.visually_observed_attributes.slice(0, 6).map((obs, idx) => (
                          <li key={idx}>{obs}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                {Array.isArray(profileSnapshot.image_intelligence.unverified_observations) &&
                  profileSnapshot.image_intelligence.unverified_observations.length > 0 && (
                    <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-amber-900">
                      <div className="font-semibold">Unverified Observations &amp; Model Inferences</div>
                      <ul className="mt-1 list-disc pl-4 space-y-0.5">
                        {profileSnapshot.image_intelligence.unverified_observations.slice(0, 5).map((u, idx) => (
                          <li key={idx}>{u}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                {Array.isArray(profileSnapshot.image_intelligence.document_discrepancies) &&
                  profileSnapshot.image_intelligence.document_discrepancies.length > 0 && (
                    <div className="rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-rose-900">
                      <div className="font-semibold">Document / Image Discrepancies Requiring Clarification</div>
                      <ul className="mt-1 list-disc pl-4 space-y-0.5">
                        {profileSnapshot.image_intelligence.document_discrepancies.map((d, idx) => (
                          <li key={idx}>
                            <span className="font-semibold">{d.dimension}:</span> {d.clarification}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                {Array.isArray(profileSnapshot.image_intelligence.visual_limitations) &&
                  profileSnapshot.image_intelligence.visual_limitations.length > 0 && (
                    <div className="text-[11px] text-[#64756D]">
                      <span className="font-semibold">Visual Limitations:</span>{' '}
                      {profileSnapshot.image_intelligence.visual_limitations.slice(0, 3).join(' ')}
                    </div>
                  )}
              </div>
            )}

          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-semibold">Attribute</th>
                  <th className="py-2 px-3 font-semibold">Review / Edit Value</th>
                  <th className="py-2 px-3 font-semibold">Source Provenance</th>
                  <th className="py-2 pl-3 font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {extractedEntries.map((entry) => {
                  const badge = PROVENANCE_BADGE_MAP[entry.source] || PROVENANCE_BADGE_MAP.NOT_AVAILABLE
                  const currentVal =
                    entry.field in fieldOverrides
                      ? fieldOverrides[entry.field]
                      : Array.isArray(entry.value)
                        ? entry.value.join(', ')
                        : (entry.value ?? '')
                  return (
                    <tr key={entry.field}>
                      <td className="py-2.5 pr-3 font-medium text-slate-800">{entry.label}</td>
                      <td className="py-2.5 px-3">
                        <input
                          type="text"
                          aria-label={`Confirm ${entry.label}`}
                          value={String(currentVal)}
                          placeholder="Not available — type to add"
                          onChange={(e) =>
                            setFieldOverrides((p) => ({ ...p, [entry.field]: e.target.value }))
                          }
                          className="w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                        />
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${badge.style}`}
                          >
                            {badge.label}
                          </span>
                          {entry.filename && entry.source !== 'MANUAL' && entry.source !== 'NOT_AVAILABLE' && (
                            <span className="text-[10px] text-slate-500">
                              {entry.filename}
                              {entry.page_number ? ` (p.${entry.page_number})` : ''}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-2.5 pl-3">
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() =>
                              setAcceptedFields((p) =>
                                p.includes(entry.field) ? p : [...p, entry.field],
                              )
                            }
                            className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 hover:bg-emerald-100"
                          >
                            Accept
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setRejectedFields((p) =>
                                p.includes(entry.field) ? p : [...p, entry.field],
                              )
                              setFieldOverrides((p) => ({ ...p, [entry.field]: '' }))
                            }}
                            className="rounded border border-slate-200 px-2 py-0.5 text-[11px] text-slate-600 hover:bg-slate-50"
                          >
                            Clear
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
                {customAttributeEntries.map((ca) => {
                  const badge = PROVENANCE_BADGE_MAP[ca.source] || PROVENANCE_BADGE_MAP.NOT_AVAILABLE
                  const currentVal =
                    ca.key in customAttrOverrides ? customAttrOverrides[ca.key] : (ca.value ?? '')
                  return (
                    <tr key={`custom-${ca.key}`} className="bg-[#F5FAF7]/60">
                      <td className="py-2.5 pr-3 font-medium text-[#172923]">
                        {ca.label} <span className="text-[10px] text-[#087A5B]">(Custom)</span>
                      </td>
                      <td className="py-2.5 px-3">
                        <input
                          type="text"
                          aria-label={`Confirm ${ca.label}`}
                          value={String(currentVal)}
                          onChange={(e) =>
                            setCustomAttrOverrides((p) => ({ ...p, [ca.key]: e.target.value }))
                          }
                          className="w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                        />
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${badge.style}`}
                          >
                            {badge.label}
                          </span>
                          {ca.filename && ca.source !== 'MANUAL' && (
                            <span className="text-[10px] text-slate-500">
                              {ca.filename}
                              {ca.page_number ? ` (p.${ca.page_number})` : ''}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-2.5 pl-3">
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() =>
                              setAcceptedCustomAttrs((p) => (p.includes(ca.key) ? p : [...p, ca.key]))
                            }
                            className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 hover:bg-emerald-100"
                          >
                            Accept
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setRejectedCustomAttrs((p) => (p.includes(ca.key) ? p : [...p, ca.key]))
                              setCustomAttrOverrides((p) => ({ ...p, [ca.key]: '' }))
                            }}
                            className="rounded border border-slate-200 px-2 py-0.5 text-[11px] text-slate-600 hover:bg-slate-50"
                          >
                            Clear
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
            <div className="flex items-center gap-1.5 text-xs text-slate-500">
              <span>Manual entries always take priority over unconfirmed document/image extractions.</span>
              <InfoPopover
                title="Profile Precedence"
                summary="User-entered and confirmed fields override unconfirmed file extractions and are reused across all market expansion analyses."
              />
            </div>
            <button
              type="button"
              onClick={handleConfirmProfile}
              disabled={confirming}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-700 disabled:opacity-60"
            >
              <CheckCircle2 className="size-4" />
              {confirming ? 'Confirming…' : 'Confirm Product Profile & Continue'}
              <ArrowRight className="size-4" />
            </button>
          </div>
        </Card>
      )}

      {profilerError && <ErrorBanner message={profilerError} />}

      {profilerOutput && (
        <AgentResultCard
          record={{
            agent_name: 'product_profiler',
            status: 'COMPLETED',
            confidence: profilerOutput.confidence,
            has_data: true,
            output_data: profilerOutput,
            created_at: profilerCreatedAt || createdProduct?.updated_at || '',
          }}
        />
      )}

      {products.length > 0 && (
        <Card
          title="Your Saved Products"
          subtitle="Select a product to upload files, confirm its profile, or launch expansion"
        >
          <div className="divide-y divide-slate-100">
            {products.map((prod) => (
              <div
                key={prod.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setCreatedProduct(prod)}
                      className="font-semibold text-[#07372F] hover:text-[#087A5B]"
                    >
                      {prod.name}
                    </button>
                    <StatusBadge value={prod.product_type} />
                    {prod.profile_status && <StatusBadge value={prod.profile_status} />}
                  </div>
                  <div className="mt-0.5 text-slate-500">
                    {prod.category || 'Uncategorized'} · {formatCurrency(prod.base_price, prod.currency)}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => navigate(`/expand?productId=${encodeURIComponent(prod.id)}`)}
                    className="inline-flex items-center gap-1 rounded-md bg-[#E8F5EF] px-2.5 py-1 font-semibold text-[#064B3C] hover:bg-[#d8efe4]"
                  >
                    Expand
                    <ArrowRight className="size-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => startEditing(prod)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-slate-700 hover:bg-slate-50"
                  >
                    <Pencil className="size-3" aria-hidden="true" />
                    Edit
                  </button>
                  {confirmDeleteId === prod.id ? (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => handleDelete(prod.id)}
                        className="rounded-md bg-rose-600 px-2.5 py-1 font-semibold text-white hover:bg-rose-700"
                      >
                        Confirm Delete
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(null)}
                        className="rounded-md border border-slate-200 px-2 py-1 text-slate-600 hover:bg-slate-50"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(prod.id)}
                      className="inline-flex items-center gap-1 rounded-md border border-rose-200 px-2.5 py-1 text-rose-600 hover:bg-rose-50"
                    >
                      <Trash2 className="size-3" aria-hidden="true" />
                      Delete
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}
