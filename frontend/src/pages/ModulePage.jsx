import PageHeader from '../components/PageHeader'

export default function ModulePage({ title, description, icon }) {
  return (
    <>
      <PageHeader title={title} description={description} />

      <div className="card panel-card">
        <div className="card-body text-center py-5">
          <div className="module-icon mx-auto mb-3">
            <i className={`bi bi-${icon}`} />
          </div>

          <h2 className="h5">{title}</h2>

          <p className="text-secondary mb-3">
            This module will be connected during the upcoming implementation batch.
          </p>

          <span className="badge text-bg-light border">
            Implementation pending
          </span>
        </div>
      </div>
    </>
  )
}