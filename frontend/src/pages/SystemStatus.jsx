import PageHeader from '../components/PageHeader'
import useBackendHealth from '../hooks/useBackendHealth'

export default function SystemStatus() {
  const status = useBackendHealth()

  return (
    <>
      <PageHeader
        title="System Status"
        description="Monitor application connectivity."
      />

      <div className="card panel-card">
        <div className="card-body">
          <h2 className="panel-title">Backend connectivity</h2>

          <div className="d-flex justify-content-between align-items-center py-3">
            <span>FastAPI health endpoint</span>

            <span className={`connection-status ${status}`}>
              <span className="status-dot" />
              {status}
            </span>
          </div>

          <hr />

          <p className="small text-secondary mb-0">
            This check verifies the API endpoint only.
            Individual database, worker and infrastructure health
            require separate diagnostic endpoints.
          </p>
        </div>
      </div>
    </>
  )
}