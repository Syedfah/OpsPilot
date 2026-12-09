import { useRef, useState } from 'react'

const maxSize = 10 * 1024 * 1024

export default function DocumentUpload({ busy, onUpload }) {
  const [file, setFile] = useState(null)
  const [documentType, setDocumentType] = useState('invoice')
  const [error, setError] = useState('')
  const inputRef = useRef(null)

  async function submit(event) {
    event.preventDefault()

    if (busy) return

    setError('')

    if (!file) {
      setError('Please select a PDF document.')
      return
    }

    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Only PDF documents are supported.')
      return
    }

    if (file.size === 0 || file.size > maxSize) {
      setError('Select a non-empty PDF no larger than 10 MB.')
      return
    }

    try {
      await onUpload(file, documentType)

      setFile(null)

      if (inputRef.current) {
        inputRef.current.value = ''
      }
    } catch (err) {
      setError(err.message || 'Document upload failed.')
    }
  }

  return (
    <form onSubmit={submit}>
      {error && (
        <div className="alert alert-danger" role="alert">{error}</div>
      )}

      <fieldset disabled={busy}>
        <div className="row g-3">
          <div className="col-md-5">
            <label htmlFor="document-type" className="form-label">
              Document type
            </label>

            <select
              id="document-type"
              className="form-select"
              value={documentType}
              onChange={event => setDocumentType(event.target.value)}
            >
              <option value="invoice">Invoice</option>
              <option value="purchase_order">Purchase order</option>
              <option value="policy">Company policy</option>
              <option value="vendor_document">Vendor document</option>
            </select>
          </div>

          <div className="col-md-7">
            <label htmlFor="document-file" className="form-label">
              Select PDF
            </label>

            <input
              ref={inputRef}
              id="document-file"
              className="form-control"
              type="file"
              accept=".pdf,application/pdf"
              onChange={event => setFile(event.target.files?.[0] ?? null)}
              required
            />

            <div className="form-text">
              PDF only. Maximum 10 MB.
            </div>
          </div>
        </div>

        {file && (
          <div className="record-detail mt-3">
            <i className="bi bi-file-earmark-pdf text-danger me-2" />
            {file.name}
            <small className="text-secondary ms-2">
              {(file.size / 1024).toFixed(1)} KB
            </small>
          </div>
        )}

        <button className="btn btn-primary mt-3" type="submit">
          <i className="bi bi-cloud-arrow-up me-2" />
          {busy ? 'Please wait...' : 'Upload Document'}
        </button>
      </fieldset>

      <p className="small text-secondary mt-3 mb-0">
        Uploading stores the document. It does not register an invoice
        or authorize payment.
      </p>
    </form>
  )
}