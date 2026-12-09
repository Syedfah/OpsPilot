import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import RecordDetails, { StatusLabel } from './RecordDetails'
import { formatDateTime } from '../utils/formatters'
import ExtractionReport from './ExtractionReport'
import { documentApi } from '../api/documents'
import '../styles/intelligence.css'

// Preserve the existing local approval demonstration.
const protectedDemoDocuments = new Set([1, 2])

export default function InvoiceIntelligence({
  document,
  busy,
  setBusy,
  onDocumentUpdated,
}) {
  const [history, setHistory] = useState([])
  const [historyLoaded, setHistoryLoaded] = useState(false)
  const [selected, setSelected] = useState(null)
  const [report, setReport] = useState(null)
  const [registration, setRegistration] = useState(null)
  const [registrationUncertain, setRegistrationUncertain] = useState(false)
  const [operation, setOperation] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const operationLock = useRef(false)

  const protectedDemo = protectedDemoDocuments.has(
    document.document_id
  )

  const processed =
    document.processing_status === 'completed'

  const registered =
    document.invoice_id != null ||
    registration?.status === 'registered'

  const canValidate =
    processed &&
    selected !== null &&
    !registered

  const checks = report?.checks ?? []

  const canRegister =
    canValidate &&
    !protectedDemo &&
    !registrationUncertain &&
    report?.extraction_id === selected?.extraction_id &&
    report?.document_id === document.document_id &&
    report?.status === 'valid' &&
    Array.isArray(report?.checks) &&
    Array.isArray(report?.errors) &&
    Array.isArray(report?.warnings) &&
    checks.length > 0 &&
    checks.every(check => check.passed === true) &&
    report.errors.length === 0 &&
    report.warnings.length === 0 &&
    report.vendor_id > 0 &&
    report.purchase_order_id > 0

  function verifyExtraction(record) {
    if (
      record.document_id !== document.document_id ||
      !Number.isInteger(record.extraction_id) ||
      !record.extracted_data
    ) {
      throw new Error('Unexpected extraction record.')
    }

    return record
  }

  function selectExtraction(record) {
    setSelected(verifyExtraction(record))
    setReport(null)
    setNotice('')
  }

  async function execute(label, action) {
    if (busy || operationLock.current) return

    operationLock.current = true

    setBusy(true)
    setOperation(label)
    setError('')
    setNotice('')

    try {
      await action()
    } catch (err) {
      setError(err.message || 'Operation failed.')
    } finally {
      setOperation('')
      setBusy(false)
      operationLock.current = false
    }
  }

  async function fetchHistory() {
    const result = await documentApi.extractions(
      document.document_id,
      0,
      100
    )

    if (!Array.isArray(result)) {
      throw new Error('Unexpected extraction history response.')
    }

    const records = result
      .map(verifyExtraction)
      .sort((a, b) => b.extraction_id - a.extraction_id)

    setHistory(records)
    setHistoryLoaded(true)

    return records
  }

  async function loadHistory() {
    await execute('Loading extraction history', async () => {
      setSelected(null)
      setReport(null)

      const records = await fetchHistory()

      if (records.length > 0) {
        selectExtraction(records[0])
      }

      setNotice(
        `${records.length} extraction records loaded.`
      )
    })
  }

  async function runExtraction() {
    if (busy || !processed || registered || protectedDemo) return

    if (!window.confirm(
      'Run a new AI extraction? This sends invoice text to the configured LLM provider and may consume API tokens.'
    )) return

    await execute('Running AI extraction', async () => {
      setReport(null)
      setSelected(null)

      const result = verifyExtraction(
        await documentApi.extractInvoice(document.document_id)
      )

      setSelected(result)

      setHistory(previous => [
        result,
        ...previous.filter(
          item => item.extraction_id !== result.extraction_id
        ),
      ])

      setNotice(
        `AI extraction #${result.extraction_id} completed.`
      )
    })
  }

  async function openExtraction(id) {
    await execute('Retrieving extraction', async () => {
      setReport(null)
      setSelected(null)

      const record = await documentApi.getExtraction(id)

      if (record.extraction_id !== id) {
        throw new Error('Extraction ID mismatch.')
      }

      selectExtraction(record)
    })
  }

  async function validate() {
    if (busy || !canValidate || protectedDemo) return

    await execute('Running business validation', async () => {
      setReport(null)

      const result = await documentApi.validateExtraction(
        selected.extraction_id
      )

      if (
        result.extraction_id !== selected.extraction_id ||
        result.document_id !== document.document_id ||
        !Array.isArray(result.checks) ||
        !Array.isArray(result.errors) ||
        !Array.isArray(result.warnings)
      ) {
        throw new Error('Unexpected validation response.')
      }

      setReport(result)

      setNotice(
        result.status === 'valid'
          ? 'Validation returned a valid result.'
          : 'Validation requires further review.'
      )
    })
  }

  async function register() {
    if (busy || !canRegister) return

    const invoiceNumber =
      selected.extracted_data.invoice_number

    if (!window.confirm(
      `Register invoice ${invoiceNumber} in the database? This creates a financial record. It does not authorize payment.`
    )) return

    await execute('Registering invoice', async () => {
      const current = await documentApi.get(
        document.document_id
      )

      if (current.invoice_id != null) {
        onDocumentUpdated(current)
        setReport(null)

        throw new Error(
          'This document already has a registered invoice.'
        )
      }

      let result

      try {
        result = await documentApi.registerInvoice(
          selected.extraction_id
        )

        if (
          result.status !== 'registered' ||
          result.document_id !== document.document_id ||
          result.extraction_id !== selected.extraction_id ||
          !Number.isInteger(result.invoice_id) ||
          result.invoice_id <= 0
        ) {
          throw new Error('Unexpected registration response.')
        }
      } catch (err) {
        setRegistrationUncertain(true)
        setReport(null)

        try {
          const latest = await documentApi.get(
            document.document_id
          )

          onDocumentUpdated(latest)
        } catch {
          // Do not retry a potentially completed write.
        }

        throw new Error(
          `${err.message} Check the document and invoice directory before attempting registration again.`
        )
      }

      setRegistration(result)
      setReport(null)

      setNotice(
        `Invoice #${result.invoice_id} registered successfully.`
      )

      try {
        const updated = await documentApi.get(
          document.document_id
        )

        onDocumentUpdated(updated)
      } catch {
        setNotice(
          `Invoice #${result.invoice_id} registered. Document refresh failed; use Refresh Details.`
        )
      }
    })
  }

  const data = selected?.extracted_data

  return (
    <section className="intelligence-section mt-4">
      <div className="d-flex align-items-center gap-2 mb-2">
        <i className="bi bi-stars text-primary fs-5" />
        <h2 className="h5 mb-0">AI Invoice Intelligence</h2>
      </div>

      <p className="small text-secondary">
        Extract structured invoice information, validate business
        rules and register eligible invoices.
      </p>

      {protectedDemo && (
        <div className="alert alert-light border">
          Protected demonstration document. Existing extraction
          history can be viewed, but new extraction, validation
          and registration are disabled in this interface.
        </div>
      )}

      {!processed && (
        <div className="alert alert-warning">
          Complete PDF processing before running AI extraction.
        </div>
      )}

      {registered && (
        <div className="alert alert-success">
          Linked invoice #{document.invoice_id ?? registration?.invoice_id}.
          {' '}
          <Link to="/invoices">Open Invoice Management</Link>
        </div>
      )}

      {error && (
        <div className="alert alert-danger" role="alert">
          {error}
        </div>
      )}

      {notice && (
        <div className="alert alert-success" role="status">
          {notice}
        </div>
      )}

      {operation && (
        <div className="alert alert-info" role="status">
          <span className="spinner-border spinner-border-sm me-2" />
          {operation}. Please wait.
        </div>
      )}

      <div className="d-flex flex-wrap gap-2 mb-4">
        <button
          className="btn btn-primary"
          disabled={
            busy ||
            !processed ||
            registered ||
            protectedDemo
          }
          onClick={runExtraction}
        >
          <i className="bi bi-stars me-2" />
          Run AI Extraction
        </button>

        <button
          className="btn btn-outline-primary"
          disabled={busy}
          onClick={loadHistory}
        >
          <i className="bi bi-clock-history me-2" />
          Load Extraction History
        </button>
      </div>

      {historyLoaded && history.length === 0 && (
        <p className="text-secondary">
          No existing extraction records found.
        </p>
      )}

      {history.length > 0 && (
        <div className="mb-4">
          <h3 className="h6">Extraction History</h3>

          <p className="small text-secondary">
            {history.length} loaded records.
            History retrieval returns up to 100 records.
          </p>

          <div className="table-responsive">
            <table className="table record-table align-middle">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Model</th>
                  <th>Review status</th>
                  <th>Created</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {history.map(record => (
                  <tr
                    key={record.extraction_id}
                    className={
                      selected?.extraction_id === record.extraction_id
                        ? 'table-primary'
                        : ''
                    }
                  >
                    <td>#{record.extraction_id}</td>
                    <td>{record.model_name}</td>

                    <td>
                      <StatusLabel value={record.review_status} />
                    </td>

                    <td>{formatDateTime(record.created_at)}</td>

                    <td>
                      <button
                        className="btn btn-sm btn-light border"
                        disabled={busy}
                        onClick={() =>
                          openExtraction(record.extraction_id)
                        }
                      >
                        <i className="bi bi-eye me-1" />
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {selected && data && (
        <div className="intelligence-result">
          <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
            <h3 className="h6 mb-0">
              Structured Extraction #{selected.extraction_id}
            </h3>

            <StatusLabel value={selected.review_status} />
          </div>

          <RecordDetails fields={[
            ['Invoice number', data.invoice_number],
            ['Vendor name', data.vendor_name],
            ['Vendor tax ID', data.vendor_tax_id],
            ['Purchase order number', data.purchase_order_number],
            ['Invoice date', data.invoice_date],
            ['Due date', data.due_date],
            ['Invoice amount', data.invoice_amount],
            ['Currency', data.currency],
            ['LLM model', selected.model_name],
            ['Extracted at', formatDateTime(selected.created_at)],
          ]} />

          <details className="mt-3">
            <summary className="small text-primary">
              View structured JSON
            </summary>

            <pre className="document-text mt-2">
              {JSON.stringify(data, null, 2)}
            </pre>
          </details>

          <p className="small text-secondary mt-3">
            AI-extracted information may contain errors.
            Review it against the original document.
          </p>

          <div className="d-flex flex-wrap gap-2">
            <button
              className="btn btn-primary"
              disabled={busy || !canValidate || protectedDemo}
              onClick={validate}
            >
              <i className="bi bi-shield-check me-2" />
              Run Validation
            </button>

            <button
              className="btn btn-success"
              disabled={busy || !canRegister}
              onClick={register}
            >
              <i className="bi bi-database-check me-2" />
              Register Invoice
            </button>
          </div>

          {!registered && !protectedDemo && (
            <p className="small text-secondary mt-2 mb-0">
              Registration requires a valid report with all checks
              passed and no errors or warnings.
            </p>
          )}
        </div>
      )}

      <ExtractionReport report={report} />

      {registrationUncertain && !registered && (
        <div className="alert alert-warning mt-3">
          Registration outcome requires reconciliation.
          Check the document and invoice directory before retrying.
        </div>
      )}

      {registration && (
        <div className="alert alert-success mt-3">
          <h3 className="h6">Registration Result</h3>

          <div>Invoice ID: {registration.invoice_id}</div>
          <div>Invoice number: {registration.invoice_number}</div>
          <div>{registration.message}</div>

          {(registration.warnings ?? []).map((warning, index) => (
            <div className="text-warning-emphasis" key={index}>
              {warning}
            </div>
          ))}

          <Link to="/invoices" className="btn btn-sm btn-success mt-3">
            Open Invoice Directory
          </Link>
        </div>
      )}

      <p className="small text-secondary mt-3 mb-0">
        Invoice registration does not approve or execute payment.
      </p>
    </section>
  )
}