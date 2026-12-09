import MetricCard from './MetricCard'
import { StatusLabel } from './RecordDetails'

export default function ExtractionReport({ report }) {
  if (!report) return null

  const checks = report.checks ?? []
  const errors = report.errors ?? []
  const warnings = report.warnings ?? []

  const passed = checks.filter(
    check => check.passed === true
  ).length

  const percentage = checks.length
    ? Math.round((passed / checks.length) * 100)
    : 0

  return (
    <section className="intelligence-section mt-4">
      <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
        <h3 className="h6 mb-0">
          <i className="bi bi-shield-check me-2" />
          Business Validation Report
        </h3>

        <StatusLabel value={report.status} />
      </div>

      <div className="row g-3 mb-3">
        {[
          ['Checks passed', `${passed}/${checks.length}`, 'check-circle', 'success'],
          ['Errors', errors.length, 'x-circle', 'danger'],
          ['Warnings', warnings.length, 'exclamation-triangle', 'warning'],
        ].map(([label, value, icon, color]) => (
          <div className="col-md-4" key={label}>
            <MetricCard
              label={label}
              value={value}
              icon={icon}
              color={color}
            />
          </div>
        ))}
      </div>

      <div
        className="progress mb-3"
        role="progressbar"
        aria-label="Validation checks passed"
        aria-valuenow={percentage}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className={`progress-bar ${
            percentage === 100 ? 'bg-success' : 'bg-warning'
          }`}
          style={{ width: `${percentage}%` }}
        >
          {percentage}%
        </div>
      </div>

      <div className="small text-secondary mb-3">
        Vendor ID: {report.vendor_id ?? 'Not matched'}
        {' | '}
        Purchase order ID: {report.purchase_order_id ?? 'Not matched'}
      </div>

      <div className="intelligence-checks">
        {checks.map((check, index) => (
          <div className="intelligence-check" key={index}>
            <i className={`bi ${
              check.passed === true
                ? 'bi-check-circle-fill text-success'
                : 'bi-x-circle-fill text-danger'
            }`} />

            <div>
              <div className="fw-semibold">
                {check.field.replaceAll('_', ' ')}
              </div>

              <div className="small text-secondary">
                {check.message}
              </div>
            </div>
          </div>
        ))}

        {checks.length === 0 && (
          <p className="text-secondary mb-0">
            No individual checks returned.
          </p>
        )}
      </div>

      {errors.length > 0 && (
        <div className="alert alert-danger mt-3 mb-0">
          <strong>Validation errors</strong>

          <ul className="mb-0 mt-2">
            {errors.map((error, index) => (
              <li key={index}>{error}</li>
            ))}
          </ul>
        </div>
      )}

      {warnings.length > 0 && (
        <div className="alert alert-warning mt-3 mb-0">
          <strong>Validation warnings</strong>

          <ul className="mb-0 mt-2">
            {warnings.map((warning, index) => (
              <li key={index}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      {report.status === 'valid' &&
        checks.length > 0 &&
        passed === checks.length &&
        errors.length === 0 &&
        warnings.length === 0 && (
          <div className="alert alert-success mt-3 mb-0">
            All returned validation checks passed.
            This does not authorize payment.
          </div>
        )}
    </section>
  )
}