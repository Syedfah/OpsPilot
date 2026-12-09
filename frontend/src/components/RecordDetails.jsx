export function StatusLabel({ value }) {
  const status = String(value ?? 'unknown').toLowerCase()

  const success = ['verified', 'completed', 'valid', 'registered', 'approved', 'active']
  const warning = ['pending', 'needs_review', 'processing', 'uploaded', 'awaiting_approval', 'needs_reconciliation']
  const danger = ['failed', 'rejected', 'invalid']

  const color = success.includes(status)
    ? 'success'
    : warning.includes(status)
      ? 'warning'
      : danger.includes(status)
        ? 'danger'
        : 'secondary'

  return (
    <span className={`badge text-bg-${color} text-capitalize`}>
      {status.replaceAll('_', ' ')}
    </span>
  )
}

export default function RecordDetails({ fields }) {
  return (
    <div className="row g-3">
      {fields.map(([label, value]) => (
        <div className="col-md-6" key={label}>
          <div className="record-detail">
            <small className="text-secondary">{label}</small>
            <div className="fw-medium mt-1">
              {value ?? 'Not provided'}
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}