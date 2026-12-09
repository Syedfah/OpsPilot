import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { approvalApi } from '../api/approvals'
import PageHeader from '../components/PageHeader'
import RecordDetails from '../components/RecordDetails'
import { formatMoney, formatDateTime } from '../utils/formatters'
import '../styles/audit.css'

const demoWorkflow =
  'approval-95b05327-1140-4e1b-bfd7-3e0af9051631'

const eventTypes = {
  approval_requested: {
    label: 'Approval requested',
    icon: 'clipboard-plus',
    color: 'warning',
  },
  approval_approved: {
    label: 'Approval approved',
    icon: 'check-circle',
    color: 'success',
  },
  approval_rejected: {
    label: 'Approval rejected',
    icon: 'x-circle',
    color: 'danger',
  },
}

function readable(value) {
  return String(value ?? 'Not recorded').replaceAll('_', ' ')
}

function EventBadge({ value }) {
  const colors = {
    pending: 'warning',
    approved: 'success',
    rejected: 'danger',
  }

  return (
    <span
      className={`badge text-bg-${colors[value] || 'secondary'} text-capitalize`}
    >
      {readable(value)}
    </span>
  )
}

function AuditMetric({ label, value, icon, color }) {
  return (
    <div className="audit-metric">
      <div className={`audit-metric-icon text-${color}`}>
        <i className={`bi bi-${icon}`} />
      </div>
      <div>
        <small className="text-secondary">{label}</small>
        <div className="fs-3 fw-semibold">{value}</div>
      </div>
    </div>
  )
}

function AuditEvent({ event }) {
  const config = eventTypes[event.event_type] || {
    label: readable(event.event_type),
    icon: 'clock-history',
    color: 'secondary',
  }

  const details = event.details || {}

  return (
    <article className="audit-event">
      <div className={`audit-event-icon text-${config.color}`}>
        <i className={`bi bi-${config.icon}`} />
      </div>

      <div className="audit-event-content">
        <div className="d-flex flex-wrap justify-content-between gap-2">
          <div>
            <h5 className="mb-1">{config.label}</h5>
            <small className="text-secondary">
              Event #{event.event_id} | Approval #{event.approval_id}
            </small>
          </div>
          <EventBadge value={event.new_status} />
        </div>

        <div className="audit-event-time mt-2">
          <i className="bi bi-clock me-2" />
          {formatDateTime(event.created_at)}
        </div>

        <div className="mt-3">
          <RecordDetails
            fields={[
              ['Actor ID', event.actor_id],
              ['Actor role', readable(event.actor_role)],
              [
                'Invoice amount',
                formatMoney(details.invoice_amount, details.currency),
              ],
              [
                'Required reviewer',
                details.required_role
                  ? readable(details.required_role)
                  : 'Not recorded',
              ],
            ]}
          />
        </div>

        <div className="audit-transition mt-3">
          <small className="text-secondary">Status transition</small>

          <div className="d-flex align-items-center flex-wrap gap-2 mt-1">
            <EventBadge
              value={event.previous_status || 'Initial request'}
            />
            <i className="bi bi-arrow-right text-secondary" />
            <EventBadge value={event.new_status} />
          </div>
        </div>

        {details.comments && (
          <div className="audit-comments mt-3">
            <small className="fw-semibold">Reviewer comments</small>
            <div className="mt-1">{details.comments}</div>
          </div>
        )}

        {typeof details.payment_authorized === 'boolean' && (
          <div className="mt-3">
            <i className="bi bi-shield-check me-2" />
            Payment authorized:
            <strong className="ms-2">
              {details.payment_authorized ? 'Yes' : 'No'}
            </strong>
          </div>
        )}

        <details className="mt-3">
          <summary className="audit-summary">
            View recorded event details
          </summary>
          <pre className="audit-json mt-2">
            {JSON.stringify(event, null, 2)}
          </pre>
        </details>
      </div>
    </article>
  )
}

export default function AuditHistory() {
  const [workflowId, setWorkflowId] = useState('')
  const [token, setToken] = useState('')
  const [events, setEvents] = useState([])
  const [loadedWorkflow, setLoadedWorkflow] = useState('')
  const [loadedAt, setLoadedAt] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const [sort, setSort] = useState('oldest')

  function clearResults() {
    setEvents([])
    setLoadedWorkflow('')
    setLoadedAt('')
    setError('')
    setNotice('')
  }

  function clearWorkspace() {
    setToken('')
    setWorkflowId('')
    setSearch('')
    setFilter('all')
    setSort('oldest')
    clearResults()
  }

  async function loadAudit(event) {
    event.preventDefault()

    const id = workflowId.trim()

    if (!id || !token.trim()) {
      setError('Enter a workflow ID and authorized reviewer token.')
      return
    }

    clearResults()
    setLoading(true)

    try {
      const result = await approvalApi.getAudit(id, token)

      if (!Array.isArray(result)) {
        throw new Error('Unexpected audit response from the backend.')
      }

      setEvents(result)
      setLoadedWorkflow(id)
      setLoadedAt(new Date().toISOString())
      setNotice(`${result.length} audit events retrieved successfully.`)
    } catch (err) {
      setError(
        err.status === 401
          ? 'Reviewer authentication failed. Check your access token.'
          : err.status === 404
            ? 'Workflow not found or unavailable to this reviewer.'
            : err.status === 429
              ? 'Too many requests. Please wait before trying again.'
              : err.name === 'TimeoutError'
                ? 'The audit request timed out. Please try again.'
                : 'Unable to retrieve audit history. Check the backend connection.',
      )
    } finally {
      setLoading(false)
    }
  }

  const counts = useMemo(() => ({
    total: events.length,
    requested: events.filter(
      item => item.event_type === 'approval_requested',
    ).length,
    approved: events.filter(
      item => item.event_type === 'approval_approved',
    ).length,
    rejected: events.filter(
      item => item.event_type === 'approval_rejected',
    ).length,
  }), [events])

  const visibleEvents = useMemo(() => {
    const query = search.trim().toLowerCase()

    return events
      .filter(item => filter === 'all' || item.event_type === filter)
      .filter(item =>
        !query || JSON.stringify(item).toLowerCase().includes(query),
      )
      .sort((a, b) => {
        const difference =
          new Date(a.created_at).getTime() -
          new Date(b.created_at).getTime()

        const order = difference || a.event_id - b.event_id

        return sort === 'oldest' ? order : -order
      })
  }, [events, search, filter, sort])

  return (
    <div className="audit-page">
      <PageHeader
        title="Audit History"
        description="Review recorded approval events, reviewer activity and status transitions."
      />

      <div className="alert alert-light border">
        <i className="bi bi-shield-lock me-2" />
        This workspace is read-only. Audit history is retrieved
        from the backend for the authorized workflow.
      </div>

      <div className="row g-3 mb-4">
        {[
          ['Total events', counts.total, 'clock-history', 'primary'],
          ['Requested', counts.requested, 'clipboard-plus', 'warning'],
          ['Approved', counts.approved, 'check-circle', 'success'],
          ['Rejected', counts.rejected, 'x-circle', 'danger'],
        ].map(([label, value, icon, color]) => (
          <div className="col-6 col-xl-3" key={label}>
            <AuditMetric
              label={label}
              value={loadedWorkflow ? value : '-'}
              icon={icon}
              color={color}
            />
          </div>
        ))}
      </div>

      {error && (
        <div className="alert alert-danger" role="alert">
          {error}
        </div>
      )}

      {notice && (
        <div className="alert alert-info" role="status">
          {notice}
        </div>
      )}

      <div className="row g-4">
        <div className="col-xl-4">
          <section className="audit-panel">
            <h5 className="mb-3">
              <i className="bi bi-person-lock me-2" />
              Reviewer authentication
            </h5>

            <form onSubmit={loadAudit}>
              <fieldset disabled={loading}>
                <label className="form-label" htmlFor="audit-token">
                  Authorized reviewer token
                </label>

                <input
                  id="audit-token"
                  className="form-control"
                  type="password"
                  value={token}
                  autoComplete="off"
                  maxLength={512}
                  required
                  onChange={event => {
                    setToken(event.target.value)
                    clearResults()
                  }}
                />

                <div className="form-text mb-3">
                  Use the required reviewer role. Credentials
                  are not saved in browser storage.
                </div>

                <label className="form-label" htmlFor="audit-workflow">
                  Workflow ID
                </label>

                <input
                  id="audit-workflow"
                  className="form-control"
                  value={workflowId}
                  maxLength={100}
                  required
                  onChange={event => {
                    setWorkflowId(event.target.value)
                    clearResults()
                  }}
                />

                <button
                  type="button"
                  className="btn btn-outline-secondary btn-sm mt-2"
                  onClick={() => {
                    setWorkflowId(demoWorkflow)
                    clearResults()
                  }}
                >
                  Use demonstration workflow
                </button>

                <button
                  type="submit"
                  className="btn btn-primary w-100 mt-3"
                  disabled={!workflowId.trim() || !token.trim()}
                >
                  <i className="bi bi-search me-2" />
                  {loading ? 'Loading...' : 'Load Audit History'}
                </button>

                <button
                  type="button"
                  className="btn btn-outline-secondary w-100 mt-2"
                  onClick={clearWorkspace}
                >
                  Clear credentials and records
                </button>
              </fieldset>
            </form>
          </section>

          <section className="audit-panel mt-3">
            <h6>Related workspaces</h6>

            <Link
              to="/approvals"
              className="btn btn-outline-primary w-100 mt-2"
            >
              <i className="bi bi-clipboard-check me-2" />
              Open Approvals
            </Link>

            <Link
              to="/workflows"
              className="btn btn-outline-secondary w-100 mt-2"
            >
              <i className="bi bi-diagram-3 me-2" />
              Open AI Workflows
            </Link>
          </section>
        </div>

        <div className="col-xl-8">
          <section className="audit-panel">
            <h5>Activity timeline</h5>

            {loadedWorkflow && (
              <div className="audit-workflow-info mb-3">
                <small className="text-secondary">Loaded workflow</small>
                <div className="small text-break">{loadedWorkflow}</div>
                <small className="text-secondary">
                  Retrieved: {formatDateTime(loadedAt)}
                </small>
              </div>
            )}

            <div className="row g-2 mb-4">
              <div className="col-md-5">
                <input
                  className="form-control"
                  aria-label="Search audit events"
                  placeholder="Search actor, event, comments..."
                  value={search}
                  onChange={event => setSearch(event.target.value)}
                />
              </div>

              <div className="col-md-4">
                <select
                  className="form-select"
                  aria-label="Filter audit events"
                  value={filter}
                  onChange={event => setFilter(event.target.value)}
                >
                  <option value="all">All events</option>
                  <option value="approval_requested">Requested</option>
                  <option value="approval_approved">Approved</option>
                  <option value="approval_rejected">Rejected</option>
                </select>
              </div>

              <div className="col-md-3">
                <select
                  className="form-select"
                  aria-label="Sort audit events"
                  value={sort}
                  onChange={event => setSort(event.target.value)}
                >
                  <option value="oldest">Oldest first</option>
                  <option value="newest">Newest first</option>
                </select>
              </div>
            </div>

            {loading ? (
              <div className="text-center py-5" role="status">
                <div className="spinner-border text-primary" />
                <p className="mt-3 text-secondary">
                  Retrieving authorized audit history...
                </p>
              </div>
            ) : !loadedWorkflow ? (
              <div className="audit-empty">
                <i className="bi bi-clock-history" />
                <h6 className="mt-3">No workflow loaded</h6>
                <p className="text-secondary mb-0">
                  Enter your reviewer token and workflow ID to view
                  recorded approval events.
                </p>
              </div>
            ) : visibleEvents.length === 0 ? (
              <div className="audit-empty">
                <i className="bi bi-search" />
                <p className="mt-3 mb-0">
                  No audit events match the current selection.
                </p>
              </div>
            ) : (
              <>
                <div className="small text-secondary mb-3">
                  Showing {visibleEvents.length} of {events.length} events
                </div>

                <div className="audit-timeline">
                  {visibleEvents.map(item => (
                    <AuditEvent key={item.event_id} event={item} />
                  ))}
                </div>
              </>
            )}
          </section>
        </div>
      </div>
    </div>
  )
}