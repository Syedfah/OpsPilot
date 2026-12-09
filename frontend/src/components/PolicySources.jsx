function formatScore(value) {
  return typeof value === 'number' && Number.isFinite(value)
    ? value.toFixed(4)
    : 'Not available'
}

export default function PolicySources({ sources = [] }) {
  if (!Array.isArray(sources)) {
    return (
      <div className="alert alert-warning">
        Unexpected source response.
      </div>
    )
  }

  if (sources.length === 0) {
    return (
      <p className="small text-secondary mb-0">
        No source chunks returned.
      </p>
    )
  }

  return (
    <div className="policy-sources">
      <h3 className="h6 mb-3">
        <i className="bi bi-journal-text me-2" />
        Retrieved Sources ({sources.length})
      </h3>

      {sources.map((source, index) => (
        <details
          className="policy-source"
          key={`${source.source_id}-${index}`}
        >
          <summary>
            <div className="d-flex align-items-start gap-3">
              <span className="policy-source-number">
                {index + 1}
              </span>

              <div className="flex-grow-1">
                <div className="fw-semibold policy-filename">
                  {source.filename}
                </div>

                <div className="small text-secondary mt-1">
                  Document #{source.document_id}
                  {' | '}
                  Page {source.page_number}
                  {' | '}
                  Chunk {source.chunk_index}
                </div>

                <div className="small mt-2">
                  Similarity: {formatScore(source.similarity)}
                </div>
              </div>

              <i className="bi bi-chevron-down text-secondary" />
            </div>
          </summary>

          <div className="policy-source-body">
            <div className="small text-secondary mb-2">
              Source ID: {source.source_id}
            </div>

            <div className="small text-secondary mb-3">
              Vector distance: {formatScore(source.distance)}
            </div>

            <div className="policy-source-text">
              {source.content}
            </div>
          </div>
        </details>
      ))}

      <p className="small text-secondary mt-3 mb-0">
        Similarity is a retrieval score, not a probability
        that the AI answer is correct.
      </p>
    </div>
  )
}