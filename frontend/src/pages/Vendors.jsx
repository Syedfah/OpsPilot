import { useCallback, useEffect, useMemo, useState } from 'react'
import PageHeader from '../components/PageHeader'
import MetricCard from '../components/MetricCard'
import LoadingState from '../components/LoadingState'
import VendorForm from '../components/VendorForm'
import { vendorApi, loadVendors } from '../api/vendors'
import '../styles/vendors.css'

const pageSize = 10

function VendorStatus({ active }) {
  return (
    <span className={`vendor-status ${active ? 'active' : 'inactive'}`}>
      <span className="status-dot" />
      {active ? 'Active' : 'Inactive'}
    </span>
  )
}

function VendorDetails({ vendor }) {
  const fields = [
    ['Vendor ID', vendor.vendor_id],
    ['Vendor name', vendor.vendor_name],
    ['Email', vendor.email],
    ['Phone', vendor.phone],
    ['Tax ID', vendor.tax_id],
    ['Address', vendor.address],
    [
      'Created',
      vendor.created_at
        ? new Date(vendor.created_at).toLocaleString()
        : null,
    ],
  ]

  return (
    <>
      <div className="mb-3">
        <VendorStatus active={vendor.is_active} />
      </div>

      <div className="row g-3">
        {fields.map(([label, value]) => (
          <div className="col-md-6" key={label}>
            <div className="vendor-detail">
              <small className="text-secondary">{label}</small>
              <div className="fw-medium mt-1">
                {value ?? 'Not provided'}
              </div>
            </div>
          </div>
        ))}
      </div>
    </>
  )
}

export default function Vendors() {
  const [vendors, setVendors] = useState([])
  const [limited, setLimited] = useState(false)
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

  const fetchVendors = useCallback(async (options = {}) => {

    try {
      const result = await loadVendors()

      if (options.signal?.aborted) return

      setVendors(result.records)
      setLimited(result.limited)
      setLoaded(true)
    } catch (err) {
      if (!options.signal?.aborted) {
        setError(err.message || 'Unable to load vendors.')
      }
    } finally {
      if (!options.signal?.aborted) {
        setLoading(false)
      }
    }
  }, [])

  const refresh = useCallback(async () => {
    setLoading(true)
    setError('')
    return fetchVendors()
  }, [fetchVendors])

  useEffect(() => {
    const controller = new AbortController()

    fetchVendors({ signal: controller.signal })

    return () => controller.abort()
  }, [fetchVendors])

  const activeCount = vendors.filter(
    vendor => vendor.is_active
  ).length

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase()

    return vendors
      .filter(vendor => {
        const matchesStatus =
          status === 'all' ||
          (status === 'active' && vendor.is_active) ||
          (status === 'inactive' && !vendor.is_active)

        const matchesSearch = [
          vendor.vendor_id,
          vendor.vendor_name,
          vendor.email,
          vendor.phone,
          vendor.tax_id,
        ].some(value =>
          String(value ?? '').toLowerCase().includes(query)
        )

        return matchesStatus && matchesSearch
      })
      .sort((a, b) => {
        if (sort === 'name-asc') {
          return a.vendor_name.localeCompare(b.vendor_name)
        }

        if (sort === 'name-desc') {
          return b.vendor_name.localeCompare(a.vendor_name)
        }

        if (sort === 'oldest') {
          return a.vendor_id - b.vendor_id
        }

        return b.vendor_id - a.vendor_id
      })
  }, [vendors, search, status, sort])

  const totalPages = Math.max(
    1,
    Math.ceil(filtered.length / pageSize)
  )

  const currentPage = Math.min(page, totalPages)

  const visible = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  function closePanel() {
    if (!saving) setPanel(null)
  }

  async function openVendor(id, mode) {
    setError('')
    setNotice('')
    setSaving(true)

    try {
      const vendor = await vendorApi.get(id)

      setPanel({ mode, vendor })
    } catch (err) {
      setError(err.message || 'Unable to retrieve vendor.')
    } finally {
      setSaving(false)
    }
  }

  async function saveVendor(payload) {
    if (saving) return

    setSaving(true)

    try {
      if (panel.mode === 'edit') {
        await vendorApi.update(
          panel.vendor.vendor_id,
          payload
        )

        setNotice('Vendor updated successfully.')
      } else {
        await vendorApi.create(payload)

        setNotice('Vendor created successfully.')
      }

      setPanel(null)
      setPage(1)

      await refresh()
    } finally {
      setSaving(false)
    }
  }

  async function deactivateVendor() {
    if (saving || !panel?.vendor) return

    setSaving(true)
    setError('')

    try {
      await vendorApi.deactivate(panel.vendor.vendor_id)

      setPanel(null)
      setNotice('Vendor deactivated successfully.')

      await refresh()
    } catch (err) {
      setError(err.message || 'Unable to deactivate vendor.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <PageHeader
        title="Vendors"
        description="Manage supplier information and vendor records."
      >
        <div className="d-flex gap-2">
          <button
            className="btn btn-outline-primary"
            onClick={() => refresh()}
            disabled={loading || saving}
          >
            <i className="bi bi-arrow-clockwise me-2" />
            Refresh
          </button>

          <button
            className="btn btn-primary"
            disabled={saving}
            onClick={() => {
              setNotice('')
              setError('')
              setPanel({ mode: 'create' })
            }}
          >
            <i className="bi bi-plus-lg me-2" />
            Add Vendor
          </button>
        </div>
      </PageHeader>

      {error && (
        <div className="alert alert-danger" role="alert">
          {error}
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

      {limited && (
        <div className="alert alert-warning">
          The current view loads up to 1,000 vendor records.
          Counts and filters apply only to the loaded records.
        </div>
      )}

      {error && loaded && (
        <p className="small text-secondary">
          Previously loaded records may be out of date.
        </p>
      )}

      <div className="row g-3 mb-4">
        <div className="col-md-4">
          <MetricCard
            label="Loaded vendors"
            value={loaded ? vendors.length : '--'}
            icon="people"
          />
        </div>

        <div className="col-md-4">
          <MetricCard
            label="Active vendors"
            value={loaded ? activeCount : '--'}
            icon="person-check"
            color="success"
          />
        </div>

        <div className="col-md-4">
          <MetricCard
            label="Inactive vendors"
            value={loaded ? vendors.length - activeCount : '--'}
            icon="person-dash"
            color="secondary"
          />
        </div>
      </div>

      {panel && (
        <section className="card panel-card mb-4">
          <div className="card-body">
            <div className="d-flex justify-content-between align-items-center mb-4">
              <h2 className="panel-title mb-0">
                {{
                  create: 'Add new vendor',
                  edit: 'Edit vendor',
                  view: 'Vendor details',
                  deactivate: 'Deactivate vendor',
                }[panel.mode]}
              </h2>

              <button
                className="btn-close"
                aria-label="Close vendor panel"
                disabled={saving}
                onClick={closePanel}
              />
            </div>

            {['create', 'edit'].includes(panel.mode) && (
              <VendorForm
                key={`${panel.mode}-${panel.vendor?.vendor_id ?? 'new'}`}
                vendor={panel.vendor}
                onSave={saveVendor}
                onCancel={closePanel}
                saving={saving}
              />
            )}

            {panel.mode === 'view' && (
              <VendorDetails vendor={panel.vendor} />
            )}

            {panel.mode === 'deactivate' && (
              <>
                <div className="alert alert-warning">
                  Deactivate <strong>{panel.vendor.vendor_name}</strong>?
                  The vendor record will be retained but marked inactive.
                </div>

                <p className="text-secondary">
                  Inactive vendors may not be eligible for new
                  procurement operations.
                </p>

                <div className="d-flex justify-content-end gap-2">
                  <button
                    className="btn btn-light border"
                    disabled={saving}
                    onClick={closePanel}
                  >
                    Cancel
                  </button>

                  <button
                    className="btn btn-danger"
                    disabled={saving}
                    onClick={deactivateVendor}
                  >
                    {saving ? 'Processing...' : 'Confirm deactivation'}
                  </button>
                </div>
              </>
            )}
          </div>
        </section>
      )}

      <section className="card panel-card">
        <div className="card-body">
          <h2 className="panel-title mb-3">Vendor directory</h2>

          <div className="row g-2 mb-4">
            <div className="col-lg-6">
              <div className="input-group">
                <span className="input-group-text bg-white">
                  <i className="bi bi-search" />
                </span>

                <input
                  className="form-control"
                  aria-label="Search vendors"
                  placeholder="Search name, ID, email or tax ID..."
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
                className="form-select"
                aria-label="Filter vendor status"
                value={status}
                onChange={event => {
                  setStatus(event.target.value)
                  setPage(1)
                }}
              >
                <option value="all">All statuses</option>
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>

            <div className="col-6 col-lg-3">
              <select
                className="form-select"
                aria-label="Sort vendors"
                value={sort}
                onChange={event => {
                  setSort(event.target.value)
                  setPage(1)
                }}
              >
                <option value="newest">Newest ID first</option>
                <option value="oldest">Oldest ID first</option>
                <option value="name-asc">Name: A to Z</option>
                <option value="name-desc">Name: Z to A</option>
              </select>
            </div>
          </div>

          {loading ? <LoadingState /> : !loaded ? (
            <p className="text-secondary text-center py-4">
              Vendor records are unavailable. Please refresh.
            </p>
          ) : (
            <>
              <div className="table-responsive">
                <table className="table vendor-table align-middle">
                  <thead>
                    <tr>
                      <th scope="col">ID</th>
                      <th scope="col">Vendor name</th>
                      <th scope="col">Contact</th>
                      <th scope="col">Tax ID</th>
                      <th scope="col">Status</th>
                      <th scope="col">Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {visible.map(vendor => (
                      <tr key={vendor.vendor_id}>
                        <td>#{vendor.vendor_id}</td>

                        <td>
                          <div className="fw-semibold">
                            {vendor.vendor_name}
                          </div>
                        </td>

                        <td>
                          <div>{vendor.email || '--'}</div>
                          <small className="text-secondary">
                            {vendor.phone || ''}
                          </small>
                        </td>

                        <td>{vendor.tax_id || '--'}</td>

                        <td>
                          <VendorStatus active={vendor.is_active} />
                        </td>

                        <td>
                          <div className="d-flex gap-1">
                            <button
                              className="btn btn-sm btn-light border"
                              title="View vendor"
                              aria-label={`View ${vendor.vendor_name}`}
                              disabled={saving}
                              onClick={() =>
                                openVendor(vendor.vendor_id, 'view')
                              }
                            >
                              <i className="bi bi-eye" />
                            </button>

                            <button
                              className="btn btn-sm btn-light border"
                              title="Edit vendor"
                              aria-label={`Edit ${vendor.vendor_name}`}
                              disabled={saving}
                              onClick={() =>
                                openVendor(vendor.vendor_id, 'edit')
                              }
                            >
                              <i className="bi bi-pencil" />
                            </button>

                            <button
                              className="btn btn-sm btn-outline-danger"
                              title="Deactivate vendor"
                              aria-label={`Deactivate ${vendor.vendor_name}`}
                              disabled={saving || !vendor.is_active}
                              onClick={() =>
                                openVendor(vendor.vendor_id, 'deactivate')
                              }
                            >
                              <i className="bi bi-person-dash" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}

                    {visible.length === 0 && (
                      <tr>
                        <td colSpan={6} className="text-center py-5">
                          <i className="bi bi-search fs-3 text-secondary" />
                          <p className="text-secondary mt-2 mb-0">
                            No matching vendors found.
                          </p>
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <div className="d-flex justify-content-between align-items-center flex-wrap gap-3">
                <small className="text-secondary">
                  Showing {visible.length} of {filtered.length} matching vendors
                </small>

                <div className="d-flex align-items-center gap-2">
                  <button
                    className="btn btn-sm btn-light border"
                    disabled={currentPage <= 1}
                    onClick={() => setPage(currentPage - 1)}
                  >
                    Previous
                  </button>

                  <small>
                    Page {currentPage} of {totalPages}
                  </small>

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