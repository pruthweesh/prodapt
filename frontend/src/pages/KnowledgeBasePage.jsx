import { useCallback, useEffect, useState } from 'react'
import { Database, FileText, FolderPlus, Search, Upload } from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import {
  createKnowledgeBase,
  listKnowledgeBases,
  listKnowledgeDocuments,
  searchKnowledge,
  uploadKnowledgeDocument,
} from '../api/endpoints'
import { Card, EmptyState, ErrorBanner, LoadingState } from '../components/common/Card'
import { StatusBadge } from '../components/common/StatusBadge'
import { useWorkspace } from '../context/WorkspaceContext'
import { formatTimestamp } from '../utils/formatters'

export function KnowledgeBasePage() {
  const { addToast } = useWorkspace()

  const [bases, setBases] = useState([])
  const [selectedKbId, setSelectedKbId] = useState('')
  const [documents, setDocuments] = useState([])
  const [loading, setLoading] = useState(true)
  const [docsLoading, setDocsLoading] = useState(false)
  const [error, setError] = useState(null)

  const [newKb, setNewKb] = useState({ display_name: '', knowledge_type: 'KB_A', description: '' })
  const [creatingKb, setCreatingKb] = useState(false)

  const [uploadFile, setUploadFile] = useState(null)
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadState, setUploadState] = useState('')
  const [uploading, setUploading] = useState(false)

  const [searchQuery, setSearchQuery] = useState('')
  const [searching, setSearching] = useState(false)
  const [searchResults, setSearchResults] = useState(null)

  const loadBases = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const list = await listKnowledgeBases()
      setBases(list || [])
      if (list?.length > 0) {
        setSelectedKbId((prev) => prev || list[0].id)
      }
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadBases()
  }, [loadBases])

  const loadDocuments = useCallback(async (kbId) => {
    if (!kbId) {
      setDocuments([])
      return
    }
    setDocsLoading(true)
    try {
      const res = await listKnowledgeDocuments(kbId)
      setDocuments(res?.documents || [])
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setDocsLoading(false)
    }
  }, [])

  useEffect(() => {
    if (selectedKbId) {
      loadDocuments(selectedKbId)
    }
  }, [selectedKbId, loadDocuments])

  const handleCreateKb = async (e) => {
    e.preventDefault()
    if (creatingKb || newKb.display_name.trim().length < 2) return
    setCreatingKb(true)
    setError(null)
    try {
      const created = await createKnowledgeBase({
        display_name: newKb.display_name.trim(),
        knowledge_type: newKb.knowledge_type,
        description: newKb.description.trim() || null,
      })
      setBases((prev) => [created, ...prev])
      setSelectedKbId(created.id)
      setNewKb({ display_name: '', knowledge_type: 'KB_A', description: '' })
      addToast(`Created Knowledge Base "${created.display_name}".`, 'success')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setCreatingKb(false)
    }
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!selectedKbId || !uploadFile || uploading) return
    setUploading(true)
    setError(null)
    try {
      const fd = new FormData()
      fd.append('file', uploadFile)
      if (uploadTitle.trim()) fd.append('title', uploadTitle.trim())
      if (uploadState.trim()) fd.append('state', uploadState.trim())
      await uploadKnowledgeDocument(selectedKbId, fd)
      addToast(`Uploaded "${uploadFile.name}" and queued chunk indexing.`, 'success')
      setUploadFile(null)
      setUploadTitle('')
      setUploadState('')
      await loadDocuments(selectedKbId)
      await loadBases()
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setUploading(false)
    }
  }

  const handleSearch = async (e) => {
    e.preventDefault()
    if (!searchQuery.trim() || searching) return
    setSearching(true)
    setError(null)
    try {
      const res = await searchKnowledge({
        query: searchQuery.trim(),
        knowledge_base_ids: selectedKbId ? [selectedKbId] : null,
        limit: 5,
      })
      setSearchResults(res)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSearching(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Knowledge Bases &amp; RAG Documents</h2>
        <p className="text-xs text-slate-500">
          Create private Knowledge Bases, upload PDF/DOCX/TXT briefs, and inspect retrieved evidence chunks.
        </p>
      </div>

      <ErrorBanner message={error} />

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Create KB + Base Selector */}
        <div className="space-y-6">
          <Card title="Accessible Knowledge Bases" subtitle="Shared platform KBs + your private KBs">
            {loading ? (
              <LoadingState label="Loading knowledge bases…" />
            ) : bases.length === 0 ? (
              <EmptyState
                icon={Database}
                title="No Knowledge Bases Yet"
                description="Create your first Knowledge Base below to upload market research or compliance docs."
              />
            ) : (
              <div className="space-y-2">
                {bases.map((kb) => (
                  <button
                    key={kb.id}
                    type="button"
                    onClick={() => setSelectedKbId(kb.id)}
                    className={`w-full rounded-lg border px-3 py-2.5 text-left text-xs transition-colors ${
                      selectedKbId === kb.id
                        ? 'border-[#087A5B] bg-[#E8F5EF] text-[#07372F]'
                        : 'border-[#DCE8E1] bg-white hover:bg-[#F5FAF7]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold">{kb.display_name}</span>
                      <StatusBadge value={kb.knowledge_type} />
                    </div>
                    <div className="mt-1 text-[11px] text-slate-500">
                      {kb.document_count} document(s)
                    </div>
                  </button>
                ))}
              </div>
            )}
          </Card>

          <Card title="New Private Knowledge Base">
            <form onSubmit={handleCreateKb} className="space-y-3">
              <div>
                <label htmlFor="kb-name" className="block text-xs font-medium text-slate-700">
                  Display Name
                </label>
                <input
                  id="kb-name"
                  type="text"
                  required
                  value={newKb.display_name}
                  onChange={(e) => setNewKb((p) => ({ ...p, display_name: e.target.value }))}
                  placeholder="e.g. South India Apparel Briefs"
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-xs focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
              </div>
              <div>
                <label htmlFor="kb-type" className="block text-xs font-medium text-slate-700">
                  Knowledge Type
                </label>
                <select
                  id="kb-type"
                  value={newKb.knowledge_type}
                  onChange={(e) => setNewKb((p) => ({ ...p, knowledge_type: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
                >
                  <option value="KB_A">KB_A · Regional &amp; Regulatory</option>
                  <option value="KB_B">KB_B · Product Analogs &amp; Cases</option>
                </select>
              </div>
              <div>
                <label htmlFor="kb-desc" className="block text-xs font-medium text-slate-700">
                  Description (Optional)
                </label>
                <input
                  id="kb-desc"
                  type="text"
                  value={newKb.description}
                  onChange={(e) => setNewKb((p) => ({ ...p, description: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={creatingKb}
                className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#087A5B] px-3 py-2 text-xs font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
              >
                <FolderPlus className="size-3.5" aria-hidden="true" />
                {creatingKb ? 'Creating…' : 'Create Knowledge Base'}
              </button>
            </form>
          </Card>
        </div>

        {/* Upload + Documents + Search */}
        <div className="space-y-6 lg:col-span-2">
          <Card title="Upload Document" subtitle="Supports PDF, DOCX, TXT, and Markdown files">
            <form onSubmit={handleUpload} className="grid gap-3 sm:grid-cols-3">
              <div className="sm:col-span-3">
                <label htmlFor="kb-file" className="block text-xs font-medium text-slate-700">
                  Select File
                </label>
                <input
                  id="kb-file"
                  type="file"
                  accept=".pdf,.docx,.txt,.md"
                  onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                  className="mt-1 block w-full text-xs text-[#64756D] file:mr-3 file:rounded-md file:border-0 file:bg-[#E8F5EF] file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-[#064B3C] hover:file:bg-[#d8efe4]"
                />
              </div>
              <div>
                <label htmlFor="kb-doc-title" className="block text-xs font-medium text-slate-700">
                  Document Title
                </label>
                <input
                  id="kb-doc-title"
                  type="text"
                  value={uploadTitle}
                  onChange={(e) => setUploadTitle(e.target.value)}
                  placeholder="Optional title"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
              </div>
              <div>
                <label htmlFor="kb-doc-state" className="block text-xs font-medium text-slate-700">
                  Target State Tag
                </label>
                <input
                  id="kb-doc-state"
                  type="text"
                  value={uploadState}
                  onChange={(e) => setUploadState(e.target.value)}
                  placeholder="e.g. Karnataka"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
              </div>
              <div className="flex items-end">
                <button
                  type="submit"
                  disabled={!selectedKbId || !uploadFile || uploading}
                  className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-[#DCE8E1] bg-[#E8F5EF] px-3 py-2 text-xs font-semibold text-[#064B3C] hover:bg-[#d8efe4] disabled:opacity-50"
                >
                  <Upload className="size-3.5" aria-hidden="true" />
                  {uploading ? 'Uploading…' : 'Upload & Index'}
                </button>
              </div>
            </form>
          </Card>

          <Card title="Indexed Documents">
            {docsLoading ? (
              <LoadingState label="Loading documents…" />
            ) : documents.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No Documents Indexed"
                description="Select a Knowledge Base and upload files above so agents and Copilot can cite them."
              />
            ) : (
              <div className="divide-y divide-slate-100">
                {documents.map((doc) => (
                  <div key={doc.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                    <div>
                      <div className="font-semibold text-slate-900">{doc.title}</div>
                      <div className="text-[11px] text-slate-500">
                        {doc.original_filename} · v{doc.version_number}
                        {doc.state ? ` · ${doc.state}` : ''} · {formatTimestamp(doc.created_at)}
                      </div>
                    </div>
                    <StatusBadge value={doc.processing_status} />
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card title="Search Uploaded Documents" subtitle="Check which passages match a region or topic">
            <form onSubmit={handleSearch} className="flex gap-2">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search indexed documents (e.g. Karnataka retail compliance)…"
                className="flex-1 rounded-lg border border-[#cadbd2] px-3 py-2 text-xs focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
              />
              <button
                type="submit"
                disabled={searching}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-4 py-2 text-xs font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
              >
                <Search className="size-3.5" aria-hidden="true" />
                {searching ? 'Searching…' : 'Search'}
              </button>
            </form>

            {searchResults && (
              <div className="mt-4 space-y-2">
                {(!searchResults.results || searchResults.results.length === 0) ? (
                  <p className="text-xs text-[#64756D]">No matching passages found for this query.</p>
                ) : (
                  searchResults.results.map((hit, i) => (
                    <div key={hit.chunk_id || i} className="rounded-lg border border-[#DCE8E1] bg-[#F5FAF7] p-3 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-[#07372F]">{hit.source_title || 'Document'}</span>
                        <span className="font-mono text-[11px] text-[#087A5B]">
                          score {Number(hit.score || 0).toFixed(3)}
                        </span>
                      </div>
                      <p className="mt-1 leading-relaxed text-slate-700">{hit.content}</p>
                    </div>
                  ))
                )}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
