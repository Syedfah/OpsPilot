import { useCallback, useEffect, useMemo, useState } from 'react'
import PageHeader from '../components/PageHeader'
import MetricCard from '../components/MetricCard'
import LoadingState from '../components/LoadingState'
import PurchaseOrderForm from '../components/PurchaseOrderForm'
import { purchaseOrderApi, loadPurchaseOrders } from '../api/purchaseOrders'
import { loadVendors } from '../api/vendors'
import '../styles/purchaseOrders.css'

const pageSize = 10

function normalizeStatus(status) {
  return String(status ?? '').trim().toLowerCase()
}

function isCancelled(status) {
  return ['cancelled', 'canceled'].includes(normalizeStatus(status))
}

function formatMoney(amount, currency) {
  try {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency,
    }).format(String(amount))
  } catch {
    return `${currency} ${amount}`
  }
}

function OrderStatus({ status }) {
  const normalized = normalizeStatus(status)

  const color =
    normalized === 'approved'
      ? 'approved'
      : normalized === 'pending'
        ? 'pending'
        : isCancelled(status)
          ? 'cancelled'
          : 'neutral'

  return (
    <span className={`po-status ${color}`}>
      {status || 'Unknown'}
    </span>
  )
}

export default function PurchaseOrders() {
  const [orders, setOrders] = useState([])
  const [vendors, setVendors] = useState([])
  const [limited, setLimited] = useState(false)
  const [vendorLimited, setVendorLimited] = useState(false)
  const [loading, setLoading] = useState(true)
  const [loaded, setLoaded] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('all')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(1)
  const [panel, setPanel] = useState(null)

  const fetchRecords = useCallback(async () => {
    const [orderResult, vendorResult] = await Promise.all([
      loadPurchaseOrders(),
      loadVendors(),
    ])

    return { orderResult, vendorResult }
  }, [])

  const applyRecords = useCallback(result => {
    setOrders(result.orderResult.records)
    setVendors(result.vendorResult.records)
    setLimited(result.orderResult.limited)
    setVendorLimited(result.vendorResult.limited)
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
      setError(err.message || 'Unable to refresh purchase orders.')
    } finally {
      setLoading(false)
    }
  }

  const vendorMap = useMemo(
    () => new Map(
      vendors.map(vendor => [
        vendor.vendor_id,
        vendor.vendor_name,
      ])
    ),
    [vendors]
  )

  const statuses = [...new Set(
    orders.map(order => normalizeStatus(order.status))
      .filter(Boolean)
  )].sort()

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase()

    return orders.filter(order => {
      const matchesStatus =
        status === 'all' ||
        normalizeStatus(order.status) === status

      const matchesSearch = [
        order.po_id,
        order.po_number,
        order.vendor_id,
        vendorMap.get(order.vendor_id),
        order.currency,
      ].some(value =>
        String(value ?? '').toLowerCase().includes(query)
      )

      return matchesStatus && matchesSearch
    }).sort((a, b) => {
      if (sort === 'oldest') return a.po_id - b.po_id

      if (sort === 'number') {
        return a.po_number.localeCompare(b.po_number)
      }

      return b.po_id - a.po_id
    })
  }, [orders, search, status, sort, vendorMap])

  const approved = orders.filter(
    order => normalizeStatus(order.status) === 'approved'
  ).length

  const pending = orders.filter(
    order => normalizeStatus(order.status) === 'pending'
  ).length

  const cancelled = orders.filter(
    order => isCancelled(order.status)
  ).length

  const totalPages = Math.max(
    1,
    Math.ceil(filtered.length / pageSize)
  )

  const currentPage = Math.min(page, totalPages)

  const visible = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  async function openOrder(id, mode) {
    setSaving(true)
    setError('')
    setNotice('')

    try {
      const order = await purchaseOrderApi.get(id)

      setPanel({ mode, order })
    } catch (err) {
      setError(err.message || 'Unable to retrieve purchase order.')
    } finally {
      setSaving(false)
    }
  }

  async function saveOrder(payload) {
    if (saving) return

    setSaving(true)

    try {
      if (panel.mode === 'edit') {
        await purchaseOrderApi.update(panel.order.po_id, payload)
        setNotice('Purchase order updated successfully.')
      } else {
        await purchaseOrderApi.create(payload)
        setNotice('Purchase order created successfully.')
      }

      setPanel(null)
      setPage(1)
      await refresh()
    } finally {
      setSaving(false)
    }
  }

  async function cancelOrder() {
    if (saving || !panel?.order) return

    setSaving(true)
    setError('')

    try {
      await purchaseOrderApi.cancel(panel.order.po_id)

      setPanel(null)
      setNotice('Purchase order cancelled successfully.')

      await refresh()
    } catch (err) {
      setError(err.message || 'Unable to cancel purchase order.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <PageHeader
        title="Purchase Orders"
        description="Manage procurement orders and supplier commitments."
      >
        <div className="d-flex gap-2">
          <button
            className="btn btn-outline-primary"
            disabled={loading || saving}
            onClick={refresh}
          >
            <i className="bi bi-arrow-clockwise me-2" />
            Refresh
          </button>

          <button
            className="btn btn-primary"
            disabled={!loaded || loading || saving}
            onClick={() => {
              setNotice('')
              setError('')
              setPanel({ mode: 'create' })
            }}
          >
            <i className="bi bi-plus-lg me-2" />
            New Order
          </button>
        </div>
      </PageHeader>

      {error && (
        <div className="alert alert-danger" role="alert">
          {error}
          {loaded && (
            <div className="small mt-1">
              Previously loaded records may be out of date.
            </div>
          )}
        </div>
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

      {(limited || vendorLimited) && (
        <div className="alert alert-warning">
          Lists are limited to 1,000 records per resource.
          Counts, filters and vendor choices apply to loaded records.
        </div>
      )}

      <div className="row g-3 mb-4">
        {[
          ['Loaded orders', orders.length, 'cart-check', 'primary'],
          ['Approved', approved, 'check-circle', 'success'],
          ['Pending', pending, 'clock', 'warning'],
          ['Cancelled', cancelled, 'x-circle', 'secondary'],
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

      {panel && (
        <section className="card panel-card mb-4">
          <div className="card-body">
            <div className="d-flex justify-content-between align-items-center mb-4">
              <h2 className="panel-title mb-0">
                {{
                  create: 'Create purchase order',
                  edit: 'Edit purchase order',
                  view: 'Purchase order details',
                  cancel: 'Cancel purchase order',
                }[panel.mode]}
              </h2>

              <button
                className="btn-close"
                aria-label="Close purchase order panel"
                disabled={saving}
                onClick={() => setPanel(null)}
              />
            </div>

            {['create', 'edit'].includes(panel.mode) && (
              <PurchaseOrderForm
                key={`${panel.mode}-${panel.order?.po_id ?? 'new'}`}
                order={panel.order}
                vendors={vendors}
                saving={saving}
                onSave={saveOrder}
                onCancel={() => setPanel(null)}
              />
            )}

            {panel.mode === 'view' && (
              <>
                <div className="mb-3">
                  <OrderStatus status={panel.order.status} />
                </div>

                <div className="row g-3">
                  {[
                    ['Order ID', panel.order.po_id],
                    ['PO number', panel.order.po_number],
                    [
                      'Vendor',
                      vendorMap.get(panel.order.vendor_id) ??
                      `Vendor #${panel.order.vendor_id}`,
                    ],
                    ['Order date', panel.order.order_date],
                    ['Expected delivery', panel.order.expected_delivery_date],
                    [
                      'Total amount',
                      formatMoney(
                        panel.order.total_amount,
                        panel.order.currency
                      ),
                    ],
                    ['Currency', panel.order.currency],
                    [
                      'Created',
                      panel.order.created_at
                        ? new Date(panel.order.created_at).toLocaleString()
                        : null,
                    ],
                  ].map(([label, value]) => (
                    <div className="col-md-6" key={label}>
                      <div className="po-detail">
                        <small className="text-secondary">{label}</small>
                        <div className="fw-medium mt-1">
                          {value ?? 'Not provided'}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}

            {panel.mode === 'cancel' && (
              <>
                <div className="alert alert-warning">
                  Cancel purchase order{' '}
                  <strong>{panel.order.po_number}</strong>?
                  This may affect future invoice validation.
                </div>

                <p className="text-secondary">
                  The backend will determine whether cancellation
                  is permitted.
                </p>

                <div className="d-flex justify-content-end gap-2">
                  <button
                    className="btn btn-light border"
                    disabled={saving}
                    onClick={() => setPanel(null)}
                  >
                    Keep order
                  </button>

                  <button
                    className="btn btn-danger"
                    disabled={saving}
                    onClick={cancelOrder}
                  >
                    {saving ? 'Processing...' : 'Confirm cancellation'}
                  </button>
                </div>
              </>
            )}
          </div>
        </section>
      )}

      <section className="card panel-card">
        <div className="card-body">
          <h2 className="panel-title mb-3">
            Purchase order directory
          </h2>

          <div className="row g-2 mb-4">
            <div className="col-lg-6">
              <div className="input-group">
                <span className="input-group-text bg-white">
                  <i className="bi bi-search" />
                </span>

                <input
                  className="form-control"
                  aria-label="Search purchase orders"
                  placeholder="Search PO number, vendor or ID..."
                  value={search}
                  onChange={event => {
                    setSearch(event.target.value)
                    setPage(1)
                  }}
                />
              </div>
            </div>

            <div className="col-6 col-lg-3">
              <select
                className="form-select text-capitalize"
                aria-label="Filter purchase order status"
                value={status}
                onChange={event => {
                  setStatus(event.target.value)
                  setPage(1)
                }}
              >
                <option value="all">All statuses</option>
                {statuses.map(value => (
                  <option value={value} key={value}>
                    {value}
                  </option>
                ))}
              </select>
            </div>

            <div className="col-6 col-lg-3">
              <select
                className="form-select"
                aria-label="Sort purchase orders"
                value={sort}
                onChange={event => {
                  setSort(event.target.value)
                  setPage(1)
                }}
              >
                <option value="newest">Newest ID first</option>
                <option value="oldest">Oldest ID first</option>
                <option value="number">PO number: A to Z</option>
              </select>
            </div>
          </div>

          {loading ? <LoadingState /> : !loaded ? (
            <p className="text-center text-secondary py-4">
              Records unavailable. Please refresh.
            </p>
          ) : (
            <>
              <div className="table-responsive">
                <table className="table po-table align-middle">
                  <thead>
                    <tr>
                      <th scope="col">PO number</th>
                      <th scope="col">Vendor</th>
                      <th scope="col">Order date</th>
                      <th scope="col">Amount</th>
                      <th scope="col">Status</th>
                      <th scope="col">Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {visible.map(order => (
                      <tr key={order.po_id}>
                        <td>
                          <div className="fw-semibold">
                            {order.po_number}
                          </div>
                          <small className="text-secondary">
                            #{order.po_id}
                          </small>
                        </td>

                        <td>
                          {vendorMap.get(order.vendor_id) ??
                            `Vendor #${order.vendor_id}`}
                        </td>

                        <td>{order.order_date}</td>

                        <td className="text-nowrap">
                          {formatMoney(
                            order.total_amount,
                            order.currency
                          )}
                        </td>

                        <td>
                          <OrderStatus status={order.status} />
                        </td>

                        <td>
                          <div className="d-flex gap-1">
                            <button
                              className="btn btn-sm btn-light border"
                              title="View order"
                              aria-label={`View ${order.po_number}`}
                              disabled={saving}
                              onClick={() => openOrder(order.po_id, 'view')}
                            >
                              <i className="bi bi-eye" />
                            </button>

                            <button
                              className="btn btn-sm btn-light border"
                              title="Edit pending order"
                              aria-label={`Edit ${order.po_number}`}
                              disabled={
                                saving ||
                                normalizeStatus(order.status) !== 'pending'
                              }
                              onClick={() => openOrder(order.po_id, 'edit')}
                            >
                              <i className="bi bi-pencil" />
                            </button>

                            <button
                              className="btn btn-sm btn-outline-danger"
                              title="Cancel pending order"
                              aria-label={`Cancel ${order.po_number}`}
                              disabled={
                                saving ||
                                normalizeStatus(order.status) !== 'pending'
                              }
                              onClick={() => openOrder(order.po_id, 'cancel')}
                            >
                              <i className="bi bi-x-circle" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}

                    {visible.length === 0 && (
                      <tr>
                        <td colSpan={6} className="text-center py-5">
                          <i className="bi bi-cart fs-3 text-secondary" />
                          <p className="text-secondary mt-2 mb-0">
                            No matching purchase orders.
                          </p>
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <div className="d-flex justify-content-between align-items-center flex-wrap gap-3">
                <small className="text-secondary">
                  Showing {visible.length} of {filtered.length} matching orders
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