import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip,
  ResponsiveContainer, CartesianGrid
} from 'recharts'
import { api } from '../api/client'
import MetricCard from '../components/MetricCard'
import PageHeader from '../components/PageHeader'
import LoadingState from '../components/LoadingState'

function readCount(data) {
  if (Array.isArray(data)) {
    return { count: data.length, note: 'Records returned' }
  }

  if (Number.isInteger(data?.total) && data.total >= 0) {
    return { count: data.total, note: 'Total records' }
  }

  if (Array.isArray(data?.items)) {
    return { count: data.items.length, note: 'Records returned' }
  }

  throw new Error('Unexpected API response format')
}

export default function Dashboard() {
  const [metrics, setMetrics] = useState(null)
  const [loading, setLoading] = useState(true)
  const [errors, setErrors] = useState([])
  const [updated, setUpdated] = useState(null)

  const fetchDashboard = useCallback(async (options = {}) => {

    const results = await Promise.allSettled([
      api.vendors().then(readCount),
      api.purchaseOrders().then(readCount),
      api.invoices().then(readCount),
      api.health(),
    ])

    if (options.signal?.aborted) return

    const names = ['Vendors', 'Purchase orders', 'Invoices', 'Backend']
    const failures = []

    results.forEach((result, index) => {
      if (result.status === 'rejected') {
        failures.push(`${names[index]}: ${result.reason.message}`)
      }
    })

    setMetrics({
      vendors: results[0].status === 'fulfilled' ? results[0].value : null,
      orders: results[1].status === 'fulfilled' ? results[1].value : null,
      invoices: results[2].status === 'fulfilled' ? results[2].value : null,
      health: results[3].status === 'fulfilled'
        ? results[3].value.status
        : 'unavailable',
    })

    setErrors(failures)
    setUpdated(new Date())
    setLoading(false)
  }, [])

  const load = useCallback(async () => {
    setLoading(true)
    setErrors([])
    return fetchDashboard()
  }, [fetchDashboard])

  useEffect(() => {
    const controller = new AbortController()

    fetchDashboard({ signal: controller.signal })

    return () => controller.abort()
  }, [fetchDashboard])

  const chartData = [
    { name: 'Vendors', count: metrics?.vendors?.count },
    { name: 'Orders', count: metrics?.orders?.count },
    { name: 'Invoices', count: metrics?.invoices?.count },
  ].filter(item => Number.isInteger(item.count))

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Your procurement operations at a glance."
      >
        <button
          className="btn btn-outline-primary"
          onClick={() => load()}
          disabled={loading}
        >
          <i className="bi bi-arrow-clockwise me-2" />
          Refresh
        </button>
      </PageHeader>

      {loading && !metrics ? <LoadingState /> : (
        <>
          {errors.length > 0 && (
            <div className="alert alert-warning" role="alert">
              Some information is unavailable.
              <ul className="mb-0 mt-2">
                {errors.map(error => <li key={error}>{error}</li>)}
              </ul>
            </div>
          )}

          <div className="row g-3 mb-4">
            <div className="col-6 col-xl-3">
              <MetricCard
                label="Vendors"
                value={metrics?.vendors?.count ?? 'Unavailable'}
                icon="people"
                note={metrics?.vendors?.note}
              />
            </div>

            <div className="col-6 col-xl-3">
              <MetricCard
                label="Purchase Orders"
                value={metrics?.orders?.count ?? 'Unavailable'}
                icon="cart-check"
                color="info"
                note={metrics?.orders?.note}
              />
            </div>

            <div className="col-6 col-xl-3">
              <MetricCard
                label="Invoices"
                value={metrics?.invoices?.count ?? 'Unavailable'}
                icon="receipt"
                color="warning"
                note={metrics?.invoices?.note}
              />
            </div>

            <div className="col-6 col-xl-3">
              <MetricCard
                label="Backend API"
                value={metrics?.health === 'healthy' ? 'Online' : 'Unavailable'}
                icon="activity"
                color={metrics?.health === 'healthy' ? 'success' : 'danger'}
                note="FastAPI health endpoint"
              />
            </div>
          </div>

          <div className="row g-3 mb-4">
            <div className="col-lg-8">
              <div className="card panel-card h-100">
                <div className="card-body">
                  <h2 className="panel-title">Business records</h2>
                  <p className="small text-secondary">
                    Counts available from the current API responses.
                  </p>

                  {chartData.length ? (
                    <ResponsiveContainer width="100%" height={240}>
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="name" />
                        <YAxis allowDecimals={false} />
                        <Tooltip />
                        <Bar dataKey="count" fill="#4f46e5" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  ) : (
                    <p className="text-secondary py-4">
                      No record counts available.
                    </p>
                  )}
                </div>
              </div>
            </div>

            <div className="col-lg-4">
              <div className="card panel-card h-100">
                <div className="card-body">
                  <h2 className="panel-title mb-3">Quick actions</h2>

                  {[
                    ['/vendors', 'people', 'Manage vendors'],
                    ['/purchase-orders', 'cart-check', 'Purchase orders'],
                    ['/documents', 'cloud-upload', 'Document library'],
                    ['/policy-assistant', 'chat-dots', 'Policy assistant'],
                  ].map(([path, icon, label]) => (
                    <Link key={path} to={path} className="quick-action">
                      <i className={`bi bi-${icon}`} />
                      <span>{label}</span>
                      <i className="bi bi-chevron-right ms-auto" />
                    </Link>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="card panel-card">
            <div className="card-body">
              <h2 className="panel-title">AI operations</h2>
              <p className="text-secondary small">
                Explore the stages of the procurement intelligence workflow.
              </p>

              <div className="workflow-stages">
                {[
                  ['file-earmark-pdf', 'Documents', '/documents'],
                  ['diagram-3', 'AI extraction', '/workflows'],
                  ['clipboard-check', 'Validation', '/invoices'],
                  ['search', 'Policy retrieval', '/policy-assistant'],
                  ['person-check', 'Human approval', '/approvals'],
                ].map(([icon, label, path]) => (
                  <Link key={label} to={path} className="workflow-stage">
                    <i className={`bi bi-${icon}`} />
                    <span>{label}</span>
                  </Link>
                ))}
              </div>
            </div>
          </div>

          {updated && (
            <div className="text-secondary small mt-3">
              Last refreshed: {updated.toLocaleString()}
            </div>
          )}
        </>
      )}
    </>
  )
}