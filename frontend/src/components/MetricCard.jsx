export default function MetricCard({ label, value, icon, color = 'primary', note }) {
  return (
    <div className="card metric-card h-100">
      <div className="card-body">
        <div className={`metric-icon text-${color} bg-${color}-subtle`}>
          <i className={`bi bi-${icon}`} aria-hidden="true" />
        </div>
        <div className="metric-label mt-3">{label}</div>
        <div className="metric-value">{value}</div>
        {note && <small className="text-secondary">{note}</small>}
      </div>
    </div>
  )
}