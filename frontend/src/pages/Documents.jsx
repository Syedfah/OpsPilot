import { useMemo, useState } from 'react'
import PageHeader from '../components/PageHeader'
import MetricCard from '../components/MetricCard'
import DocumentUpload from '../components/DocumentUpload'
import InvoiceIntelligence from '../components/InvoiceIntelligence'
import RecordDetails, { StatusLabel } from '../components/RecordDetails'
import { formatDateTime } from '../utils/formatters'
import { documentApi } from '../api/documents'
import '../styles/records.css'

const documentTypes = [
  ['invoice', 'Invoice'],
  ['purchase_order', 'Purchase order'],
  ['policy', 'Company policy'],
  ['vendor_document', 'Vendor document'],
]

function typeLabel(value) {
  return documentTypes.find(([key]) => key === value)?.[1] ?? value
}

function fileSize(value) {
  return value >= 1024 * 1024
    ? `${(value / (1024 * 1024)).toFixed(2)} MB`
    : `${(value / 1024).toFixed(1)} KB`
}

export default function Documents() {
  const [records, setRecords] = useState([])
  const [selected, setSelected] = useState(null)
  const [documentId, setDocumentId] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [type, setType] = useState('all')
  const [status, setStatus] = useState('all')
  const [processedText, setProcessedText] = useState(null)

  function remember(document) {
    setRecords(previous => [
      document,
      ...previous.filter(item =>
        item.document_id !== document.document_id
      ),
    ])
  }

  function selectDocument(document) {
    remember(document)
    setSelected(document)
    setProcessedText(null)
  }

  async function upload(file, documentType) {
    if (busy) return

    setBusy(true)
    setError('')
    setNotice('')

    try {
      const document = await documentApi.upload(file, documentType)

      selectDocument(document)
      setDocumentId(String(document.document_id))

      setNotice(
        `Document uploaded successfully. Document ID: ${document.document_id}`
      )
    } finally {
      setBusy(false)
    }
  }

  async function lookup(id) {
    if (busy) return

    const value = Number(id)

    if (!Number.isSafeInteger(value) || value <= 0) {
      setError('Enter a valid positive document ID.')
      return
    }

    setBusy(true)
    setError('')
    setNotice('')
    setSelected(null)
    setProcessedText(null)

    try {
      const document = await documentApi.get(value)

      selectDocument(document)
      setDocumentId(String(value))
      setNotice(`Document #${value} retrieved successfully.`)
    } catch (err) {
      setError(err.message || 'Document lookup failed.')
    } finally {
      setBusy(false)
    }
  }

  async function processDocument() {
    if (!selected || busy) return

    const id = selected.document_id

    if (!window.confirm(`Process document #${id} to extract PDF text?`)) {
      return
    }

    setBusy(true)
    setError('')
    setNotice('')
    setProcessedText(null)

    try {
      const result = await documentApi.process(id)

      const { extracted_text, error_message, ...metadata } = result

      remember(metadata)
      setSelected(metadata)
      setProcessedText(extracted_text ?? null)

      if (result.processing_status === 'completed') {
        setNotice('PDF text processing completed.')
      } else {
        setError(
          error_message ||
          `Processing returned status: ${result.processing_status}`
        )
      }
    } catch (err) {
      setError(err.message || 'Document processing failed.')

      try {
        const current = await documentApi.get(id)
        remember(current)
        setSelected(current)
      } catch {
        setSelected(null)
      }
    } finally {
      setBusy(false)
    }
  }

  async function refreshDocuments() {
    if (busy) return

    setBusy(true)
    setError('')
    setNotice('')

    const refreshed = []
    let failures = 0

    try {
      for (const item of records) {
        try {
          refreshed.push(await documentApi.get(item.document_id))
        } catch {
          failures++
        }
      }

      setRecords(refreshed)

      if (selected) {
        setSelected(
          refreshed.find(item =>
            item.document_id === selected.document_id
          ) ?? null
        )
      }

      setProcessedText(null)

      if (failures > 0) {
        setError(
          `${failures} document lookups failed. Failed records were removed from the workspace.`
        )
      } else {
        setNotice('Workspace records refreshed.')
      }
    } finally {
      setBusy(false)
    }
  }

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase()

    return records.filter(item => {
      const matchesType = type === 'all' || item.document_type === type
      const matchesStatus = status === 'all' || item.processing_status === status

      const matchesSearch = [
        item.document_id,
        item.original_filename,
        item.document_type,
      ].some(value =>
        String(value ?? '').toLowerCase().includes(query)
      )

      return matchesType && matchesStatus && matchesSearch
    }).sort((a, b) => b.document_id - a.document_id)
  }, [records, search, type, status])

  const statuses = [...new Set(
    records.map(item => item.processing_status)
  )].sort()

  return (
    <>
      <PageHeader
        title="Document Library"
        description="Upload, retrieve and process procurement PDF documents."
      >
        <button
          className="btn btn-outline-primary"
          disabled={busy || records.length === 0}
          onClick={refreshDocuments}
        >
          <i className="bi bi-arrow-clockwise me-2" />
          Refresh Workspace
        </button>
      </PageHeader>

      <div className="alert alert-light border">
        <i className="bi bi-info-circle me-2" />
        This workspace displays documents uploaded or retrieved during
        this page session. Use document ID lookup to access existing
        records. A global document listing API is not yet available.
      </div>

      {error && (
        <div className="alert alert-danger" role="alert">{error}</div>
      )}

      {notice && (
        <div className="alert alert-success d-flex justify-content-between">
          <span>{notice}</span>

          <button
            className="btn-close"
            aria-label="Dismiss notification"
            onClick={() => setNotice('')}
          />
        </div>
      )}

      <div className="row g-3 mb-4">
        {[
          ['Workspace documents', records.length, 'files', 'primary'],
          ['Processed', records.filter(r => r.processing_status === 'completed').length, 'check-circle', 'success'],
          ['Invoice PDFs', records.filter(r => r.document_type === 'invoice').length, 'receipt', 'warning'],
          ['Policy PDFs', records.filter(r => r.document_type === 'policy').length, 'book', 'secondary'],
        ].map(([label, value, icon, color]) => (
          <div className="col-6 col-xl-3" key={label}>
            <MetricCard
              label={label}
              value={value}
              icon={icon}
              color={color}
            />
          </div>
        ))}
      </div>

      <div className="row g-3 mb-4">
        <div className="col-xl-7">
          <section className="card panel-card h-100">
            <div className="card-body">
              <h2 className="panel-title mb-3">
                <i className="bi bi-cloud-arrow-up me-2" />
                Upload Document
              </h2>

              <DocumentUpload busy={busy} onUpload={upload} />
            </div>
          </section>
        </div>

        <div className="col-xl-5">
          <section className="card panel-card h-100">
            <div className="card-body">
              <h2 className="panel-title mb-3">
                <i className="bi bi-search me-2" />
                Find Existing Document
              </h2>

              <form onSubmit={event => {
                event.preventDefault()
                lookup(documentId)
              }}>
                <label htmlFor="document-id" className="form-label">
                  Document ID
                </label>

                <div className="input-group">
                  <input
                    id="document-id"
                    className="form-control"
                    type="number"
                    min="1"
                    step="1"
                    value={documentId}
                    disabled={busy}
                    onChange={event => setDocumentId(event.target.value)}
                    placeholder="Enter document ID"
                    required
                  />

                  <button
                    className="btn btn-primary"
                    type="submit"
                    disabled={busy}
                  >
                    Find
                  </button>
                </div>
              </form>

              <p className="small text-secondary mt-3">
                Enter the ID assigned by the backend when a document
                was uploaded.
              </p>
            </div>
          </section>
        </div>
      </div>

      {busy && (
        <div className="alert alert-info" role="status">
          <span className="spinner-border spinner-border-sm me-2" />
          Document operation in progress. Please wait.
        </div>
      )}

      {selected && (
        <section className="card panel-card mb-4">
          <div className="card-body">
            <div className="d-flex justify-content-between align-items-center mb-3">
              <h2 className="panel-title mb-0">
                Document #{selected.document_id}
              </h2>

              <button
                className="btn-close"
                aria-label="Close document details"
                disabled={busy}
                onClick={() => {
                  setSelected(null)
                  setProcessedText(null)
                }}
              />
            </div>

            <div className="mb-3">
              <StatusLabel value={selected.processing_status} />
            </div>

            <RecordDetails fields={[
              ['Filename', selected.original_filename],
              ['Document type', typeLabel(selected.document_type)],
              ['File size', fileSize(selected.file_size)],
              ['Content type', selected.content_type],
              ['Linked invoice', selected.invoice_id ?? 'Not registered'],
              ['Created', formatDateTime(selected.created_at)],
              ['Last updated', formatDateTime(selected.updated_at)],
            ]} />

            <div className="d-flex flex-wrap gap-2 mt-4">
              <button
                className="btn btn-primary"
                disabled={
                  busy ||
                  selected.processing_status === 'completed' ||
                  selected.processing_status === 'processing'
                }
                onClick={processDocument}
              >
                <i className="bi bi-file-text me-2" />
                Process PDF
              </button>

              <button
                className="btn btn-outline-secondary"
                disabled={busy}
                onClick={() => lookup(selected.document_id)}
              >
                Refresh Details
              </button>
            </div>

            {selected.processing_status === 'completed' && (
              <div className="alert alert-success mt-3 mb-0">
                PDF processing is complete.
              </div>
            )}

            {selected.document_type === 'invoice' && (
              <InvoiceIntelligence
                key={selected.document_id}
                document={selected}
                busy={busy}
                setBusy={setBusy}
                onDocumentUpdated={updated => {
                  remember(updated)
                  setSelected(updated)
                }}
              />
            )}

            {processedText !== null && (
              <div className="mt-4">
                <h3 className="h6">Extracted PDF text</h3>

                <p className="small text-secondary">
                  Text returned by the current processing operation.
                </p>

                <pre className="document-text">
                  {processedText.slice(0, 50000)}
                </pre>

                {processedText.length > 50000 && (
                  <small className="text-secondary">
                    Display limited to the first 50,000 characters.
                  </small>
                )}
              </div>
            )}
          </div>
        </section>
      )}

      <section className="card panel-card">
        <div className="card-body">
          <h2 className="panel-title mb-3">Workspace documents</h2>

          <div className="row g-2 mb-4">
            <div className="col-lg-6">
              <input
                className="form-control"
                aria-label="Search documents"
                placeholder="Search filename, document ID or type..."
                value={search}
                onChange={event => setSearch(event.target.value)}
              />
            </div>

            <div className="col-6 col-lg-3">
              <select
                className="form-select"
                aria-label="Filter document type"
                value={type}
                onChange={event => setType(event.target.value)}
              >
                <option value="all">All types</option>

                {documentTypes.map(([key, label]) => (
                  <option key={key} value={key}>{label}</option>
                ))}
              </select>
            </div>

            <div className="col-6 col-lg-3">
              <select
                className="form-select text-capitalize"
                aria-label="Filter processing status"
                value={status}
                onChange={event => setStatus(event.target.value)}
              >
                <option value="all">All statuses</option>

                {statuses.map(value => (
                  <option key={value} value={value}>
                    {value.replaceAll('_', ' ')}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="table-responsive">
            <table className="table record-table align-middle">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Filename</th>
                  <th>Type</th>
                  <th>Size</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {filtered.map(document => (
                  <tr key={document.document_id}>
                    <td>#{document.document_id}</td>

                    <td className="document-filename">
                      <i className="bi bi-file-earmark-pdf text-danger me-2" />
                      {document.original_filename}
                    </td>

                    <td>{typeLabel(document.document_type)}</td>
                    <td className="text-nowrap">{fileSize(document.file_size)}</td>

                    <td>
                      <StatusLabel value={document.processing_status} />
                    </td>

                    <td>
                      <button
                        className="btn btn-sm btn-light border"
                        disabled={busy}
                        onClick={() => lookup(document.document_id)}
                      >
                        <i className="bi bi-eye me-1" />
                        View
                      </button>
                    </td>
                  </tr>
                ))}

                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={6} className="text-center py-5">
                      <i className="bi bi-folder2-open fs-2 text-secondary" />

                      <p className="text-secondary mt-2 mb-0">
                        {records.length === 0
                          ? 'Upload a PDF or find an existing document to begin.'
                          : 'No matching documents.'}
                      </p>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <small className="text-secondary">
            {filtered.length} matching workspace documents
          </small>
        </div>
      </section>
    </>
  )
}