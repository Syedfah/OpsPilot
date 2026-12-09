import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import MetricCard from '../components/MetricCard'
import LoadingState from '../components/LoadingState'
import RecordDetails, { StatusLabel } from '../components/RecordDetails'
import { formatMoney, formatDateTime } from '../utils/formatters'
import { invoiceApi, loadInvoices } from '../api/invoices'
import { loadVendors } from '../api/vendors'
import { loadPurchaseOrders } from '../api/purchaseOrders'
import '../styles/records.css'

const pageSize = 10

export default function Invoices() {
  const [records, setRecords] = useState([])
  const [vendors, setVendors] = useState([])
  const [orders, setOrders] = useState([])
  const [limited, setLimited] = useState(false)
  const [loading, setLoading] = useState(true)
  const [loaded, setLoaded] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('all')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState(null)
  const [history, setHistory] = useState([])
  const [validation, setValidation] = useState(null)
  const [historyError, setHistoryError] = useState('')

  const fetchRecords = useCallback(async () => {
    return Promise.all([
      loadInvoices(),
      loadVendors(),
      loadPurchaseOrders(),
    ])
  }, [])

  const applyRecords = useCallback(([invoices, suppliers, purchases]) => {
    setRecords(invoices.records)
    setVendors(suppliers.records)
    setOrders(purchases.records)

    setLimited(
      invoices.limited ||
      suppliers.limited ||
      purchases.limited
    )

    setLoaded(true)
  }, [])

  useEffect(() => {
    let active = true

    fetchRecords()
      .then(result => {
        if (active) applyRecords(result)
      })
      .catch(err => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [fetchRecords, applyRecords])

  async function refresh() {
    setLoading(true)
    setError('')

    try {
      applyRecords(await fetchRecords())
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const vendorMap = useMemo(
    () => new Map(vendors.map(v => [v.vendor_id, v.vendor_name])),
    [vendors]
  )

  const orderMap = useMemo(
    () => new Map(orders.map(o => [o.po_id, o.po_number])),
    [orders]
  )

  const statuses = [...new Set(
    records.map(item => item.verification_status)
  )].sort()

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase()

    return records.filter(item => {
      const matchesStatus =
        status === 'all' ||
        item.verification_status === status

      const matchesSearch = [
        item.invoice_id,
        item.invoice_number,
        vendorMap.get(item.vendor_id),
        orderMap.get(item.po_id),
        item.currency,
      ].some(value =>
        String(value ?? '').toLowerCase().includes(query)
      )

      return matchesStatus && matchesSearch
    }).sort((a, b) => b.invoice_id - a.invoice_id)
  }, [records, search, status, vendorMap, orderMap])

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, totalPages)

  const visible = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  async function openInvoice(id) {
    setBusy(true)
    setError('')
    setHistoryError('')
    setSelected(null)
    setHistory([])
    setValidation(null)

    try {
      const invoice = await invoiceApi.get(id)
      setSelected(invoice)

      try {
        const result = await invoiceApi.history(id)

        if (!Array.isArray(result)) {
          throw new Error('Unexpected validation history response.')
        }

        setHistory(result)
      } catch (err) {
        setHistoryError(err.message)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function validateInvoice() {
    if (!selected || busy) return

    if (!window.confirm(
      'Run invoice validation? This may update verification status and create a validation history record.'
    )) return

    const id = selected.invoice_id

    setBusy(true)
    setError('')
    setValidation(null)
    setNotice('')

    try {
      const result = await invoiceApi.validate(id)

      setValidation(result)
      setNotice('Invoice validation returned a result.')

      setSelected(await invoiceApi.get(id))

      try {
        const entries = await invoiceApi.history(id)

        if (!Array.isArray(entries)) {
          throw new Error('Unexpected validation history response.')
        }

        setHistory(entries)
        setHistoryError('')
      } catch (err) {
        setHistoryError(err.message)
      }

      await refresh()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function renderChecks(result) {
    return (
      <>
        <div className="mb-3">
          <StatusLabel value={result.status} />
        </div>

        {(result.checks ?? []).map((check, index) => (
          <div className="validation-check" key={index}>
            <i className={`bi ${
              check.passed
                ? 'bi-check-circle text-success'
                : 'bi-x-circle text-danger'
            }`} />
            <span>{check.check}</span>
          </div>
        ))}

        {(result.issues ?? []).map((issue, index) => (
          <div className="alert alert-warning py-2 mt-2" key={index}>
            {issue}
          </div>
        ))}
      </>
    )
  }

  return (
    <>
      <PageHeader
        title="Invoices"
        description="Inspect registered invoices and business validation results."
      >
        <div className="d-flex flex-wrap gap-2">
          <button
            className="btn btn-outline-primary"
            disabled={loading || busy}
            onClick={refresh}
          >
            <i className="bi bi-arrow-clockwise me-2" />
            Refresh
          </button>

          <Link className="btn btn-primary" to="/documents">
            <i className="bi bi-file-earmark-arrow-up me-2" />
            Upload Invoice
          </Link>
        </div>
      </PageHeader>

      {error && (
        <div className="alert alert-danger" role="alert">
          {error}
          {loaded && <div>Displayed records may be out of date.</div>}
        </div>
      )}

      {notice && (
        <div className="alert alert-success">{notice}</div>
      )}

      {limited && (
        <div className="alert alert-warning">
          Resource lists are limited to 1,000 loaded records each.
          Counts and filters apply to loaded records.
        </div>
      )}

      <div className="row g-3 mb-4">
        {[
          ['Loaded invoices', records.length, 'receipt', 'primary'],
          ['Verified', records.filter(r => r.verification_status === 'verified').length, 'check-circle', 'success'],
          ['Pending', records.filter(r => r.verification_status === 'pending').length, 'clock', 'warning'],
          ['Needs review', records.filter(r => r.verification_status === 'needs_review').length, 'exclamation-circle', 'danger'],
        ].map(([label, value, icon, color]) => (
          <div className="col-6 col-xl-3" key={label}>
            <MetricCard
              label={label}
              value={loaded ? value : '--'}
              icon={icon}
              color={color}
            />
          </div>
        ))}
      </div>

      {selected && (
        <section className="card panel-card mb-4">
          <div className="card-body">
            <div className="d-flex justify-content-between align-items-center mb-3">
              <h2 className="panel-title mb-0">
                Invoice #{selected.invoice_id}
              </h2>

              <button
                className="btn-close"
                aria-label="Close invoice details"
                disabled={busy}
                onClick={() => setSelected(null)}
              />
            </div>

            <div className="mb-3">
              <StatusLabel value={selected.verification_status} />
            </div>

            <RecordDetails fields={[
              ['Invoice number', selected.invoice_number],
              ['Vendor', vendorMap.get(selected.vendor_id) ?? `Vendor #${selected.vendor_id}`],
              ['Purchase order', selected.po_id ? orderMap.get(selected.po_id) ?? `PO #${selected.po_id}` : 'Not linked'],
              ['Invoice date', selected.invoice_date],
              ['Due date', selected.due_date],
              ['Amount', formatMoney(selected.invoice_amount, selected.currency)],
              ['Created', formatDateTime(selected.created_at)],
              ['Document linked', selected.document_path ? 'Yes' : 'No'],
            ]} />

            <button
              className="btn btn-primary mt-4"
              disabled={busy}
              onClick={validateInvoice}
            >
              <i className="bi bi-shield-check me-2" />
              {busy ? 'Please wait...' : 'Run Validation'}
            </button>

            {validation && (
              <div className="record-section mt-4">
                <h3 className="h6">Latest validation result</h3>
                {renderChecks(validation)}
              </div>
            )}

            <div className="record-section mt-4">
              <h3 className="h6">Validation history</h3>
              <small className="text-secondary">
                Up to 100 records returned by the history API.
              </small>

              {historyError ? (
                <div className="alert alert-danger mt-2">
                  {historyError}
                </div>
              ) : history.length === 0 ? (
                <p className="text-secondary mt-2 mb-0">
                  No validation history returned.
                </p>
              ) : history.map(entry => (
                <details className="history-entry" key={entry.validation_id}>
                  <summary>
                    #{entry.validation_id} - {formatDateTime(entry.created_at)}
                    <span className="ms-2">
                      <StatusLabel value={entry.status} />
                    </span>
                  </summary>

                  <div className="mt-3">
                    {renderChecks(entry)}
                  </div>
                </details>
              ))}
            </div>

            <p className="small text-secondary mt-3 mb-0">
              Verification does not authorize payment.
            </p>
          </div>
        </section>
      )}

      <section className="card panel-card">
        <div className="card-body">
          <h2 className="panel-title mb-3">Invoice directory</h2>

          <div className="row g-2 mb-4">
            <div className="col-md-8">
              <input
                className="form-control"
                aria-label="Search invoices"
                placeholder="Search invoice number, vendor, PO or ID..."
                value={search}
                onChange={event => {
                  setSearch(event.target.value)
                  setPage(1)
                }}
              />
            </div>

            <div className="col-md-4">
              <select
                className="form-select text-capitalize"
                aria-label="Filter invoice status"
                value={status}
                onChange={event => {
                  setStatus(event.target.value)
                  setPage(1)
                }}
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

          {loading ? <LoadingState /> : !loaded ? (
            <p className="text-center text-secondary py-4">
              Invoice records unavailable. Please refresh.
            </p>
          ) : (
            <>
              <div className="table-responsive">
                <table className="table record-table align-middle">
                  <thead>
                    <tr>
                      <th>Invoice</th>
                      <th>Vendor</th>
                      <th>Purchase order</th>
                      <th>Amount</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {visible.map(invoice => (
                      <tr key={invoice.invoice_id}>
                        <td>
                          <strong>{invoice.invoice_number}</strong>
                          <div className="small text-secondary">
                            #{invoice.invoice_id}
                          </div>
                        </td>

                        <td>
                          {vendorMap.get(invoice.vendor_id) ??
                            `Vendor #${invoice.vendor_id}`}
                        </td>

                        <td>
                          {invoice.po_id
                            ? orderMap.get(invoice.po_id) ?? `PO #${invoice.po_id}`
                            : 'Not linked'}
                        </td>

                        <td className="text-nowrap">
                          {formatMoney(invoice.invoice_amount, invoice.currency)}
                        </td>

                        <td>
                          <StatusLabel value={invoice.verification_status} />
                        </td>

                        <td>
                          <button
                            className="btn btn-sm btn-light border"
                            disabled={busy}
                            aria-label={`View invoice ${invoice.invoice_number}`}
                            onClick={() => openInvoice(invoice.invoice_id)}
                          >
                            <i className="bi bi-eye me-1" />
                            View
                          </button>
                        </td>
                      </tr>
                    ))}

                    {visible.length === 0 && (
                      <tr>
                        <td colSpan={6} className="text-center py-5">
                          <i className="bi bi-receipt fs-2 text-secondary" />

                          <p className="mt-2 text-secondary">
                            {records.length === 0
                              ? 'No registered invoices yet.'
                              : 'No matching invoices.'}
                          </p>

                          {records.length === 0 && (
                            <Link to="/documents" className="btn btn-outline-primary btn-sm">
                              Open Document Library
                            </Link>
                          )}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <div className="d-flex justify-content-between align-items-center flex-wrap gap-2">
                <small className="text-secondary">
                  {filtered.length} matching invoices
                </small>

                <div className="d-flex align-items-center gap-2">
                  <button
                    className="btn btn-sm btn-light border"
                    disabled={currentPage <= 1}
                    onClick={() => setPage(currentPage - 1)}
                  >
                    Previous
                  </button>

                  <small>Page {currentPage} of {totalPages}</small>

                  <button
                    className="btn btn-sm btn-light border"
                    disabled={currentPage >= totalPages}
                    onClick={() => setPage(currentPage + 1)}
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </section>
    </>
  )
}