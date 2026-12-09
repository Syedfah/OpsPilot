import FormattedAnswer from '../components/FormattedAnswer'
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import PolicySources from '../components/PolicySources'
import { StatusLabel } from '../components/RecordDetails'
import { documentApi } from '../api/documents'
import { ragApi } from '../api/rag'
import '../styles/policy.css'

const suggestedQuestions = [
  'Who should approve an invoice of INR 75,000?',
  'What are the purchase order validation requirements?',
  'How should duplicate invoices be handled?',
  'What are the vendor compliance requirements?',
]

function positiveId(value) {
  const id = Number(value)

  return Number.isSafeInteger(id) && id > 0
    ? id
    : null
}

function validateSources(sources, documentId) {
  if (!Array.isArray(sources)) {
    throw new Error('Unexpected policy source response.')
  }

  for (const source of sources) {
    if (
      source.document_id !== documentId ||
      typeof source.content !== 'string' ||
      typeof source.filename !== 'string' ||
      !Number.isInteger(source.page_number)
    ) {
      throw new Error('Unexpected source identity or content.')
    }
  }

  return sources
}

export default function PolicyAssistant() {
  const [documentId, setDocumentId] = useState('1')
  const [policy, setPolicy] = useState(null)
  const [indexResult, setIndexResult] = useState(null)
  const [question, setQuestion] = useState('')
  const [topK, setTopK] = useState(5)
  const [mode, setMode] = useState('ask')
  const [messages, setMessages] = useState([])
  const [busy, setBusy] = useState(false)
  const [operation, setOperation] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const lock = useRef(false)
  const messageCounter = useRef(0)

  const policyReady =
    policy?.document_type === 'policy' &&
    policy?.processing_status === 'completed' &&
    policy?.document_id === positiveId(documentId)

  const aiAnswers = messages.filter(
    message => message.mode === 'ask' &&
      message.status === 'answered'
  ).length

  async function execute(label, action) {
    if (lock.current) return

    lock.current = true
    setBusy(true)
    setOperation(label)
    setError('')
    setNotice('')

    try {
      await action()
    } catch (err) {
      setError(err.message || 'Operation failed.')
    } finally {
      setOperation('')
      setBusy(false)
      lock.current = false
    }
  }

  async function loadPolicy(event) {
    event.preventDefault()

    const id = positiveId(documentId)

    if (!id) {
      setError('Enter a valid positive document ID.')
      return
    }

    await execute('Loading policy document', async () => {
      setPolicy(null)
      setIndexResult(null)

      const result = await documentApi.get(id)

      if (result.document_id !== id) {
        throw new Error('Document ID mismatch.')
      }

      if (result.document_type !== 'policy') {
        throw new Error('Selected document is not a policy PDF.')
      }

      setPolicy(result)

      if (result.processing_status !== 'completed') {
        setNotice(
          'Process this PDF in Document Library before indexing.'
        )
      } else {
        setNotice(`Policy document #${id} loaded successfully.`)
      }
    })
  }

  async function indexPolicy() {
    if (!policyReady || busy) return

    if (!window.confirm(
      'Index this policy document? This may create or update vector records and initialize the embedding model.'
    )) return

    await execute('Indexing policy document', async () => {
      setIndexResult(null)

      const result = await ragApi.index(policy.document_id)

      if (
        result.document_id !== policy.document_id ||
        !['indexed', 'already_indexed'].includes(result.status) ||
        !Number.isInteger(result.chunks_indexed) ||
        result.chunks_indexed < 0
      ) {
        throw new Error('Unexpected indexing response.')
      }

      setIndexResult(result)

      setNotice(
        result.status === 'already_indexed'
          ? 'Backend reports that this policy is already indexed.'
          : 'Policy document indexed successfully.'
      )
    })
  }

  async function submitQuestion(event) {
    event.preventDefault()

    if (busy || !policyReady) return

    const query = question.trim()
    const k = Number(topK)

    if (query.length < 1 || query.length > 2000) {
      setError('Enter a question between 1 and 2,000 characters.')
      return
    }

    if (!Number.isInteger(k) || k < 1 || k > 20) {
      setError('Top-K must be an integer between 1 and 20.')
      return
    }

    const selectedMode = mode
    const selectedDocument = policy.document_id

    const payload = {
      question: query,
      top_k: k,
      document_id: selectedDocument,
    }

    await execute(
      selectedMode === 'ask'
        ? 'Retrieving policy evidence and generating answer'
        : 'Searching policy document',
      async () => {
        const started = performance.now()

        const result = selectedMode === 'ask'
          ? await ragApi.ask(payload)
          : await ragApi.search(payload)

        if (result.question !== query) {
          throw new Error('Unexpected question response.')
        }

        const sources = validateSources(
          result.sources ?? [],
          selectedDocument
        )

        if (selectedMode === 'ask') {
          if (
            typeof result.answer !== 'string' ||
            !['answered', 'insufficient_evidence'].includes(
              result.status
            )
          ) {
            throw new Error('Unexpected AI answer response.')
          }
        } else if (
          !Number.isInteger(result.total_results) ||
          result.total_results < 0
        ) {
          throw new Error('Unexpected semantic search response.')
        }

        const duration = (
          (performance.now() - started) / 1000
        ).toFixed(2)

        messageCounter.current += 1

        const entry = {
          id: messageCounter.current,
          question: query,
          documentId: selectedDocument,
          filename: policy.original_filename,
          topK: k,
          mode: selectedMode,
          answer: result.answer,
          status: result.status,
          totalResults: result.total_results,
          sources,
          duration,
          createdAt: new Date().toLocaleTimeString(),
        }

        setMessages(previous => [
          ...previous,
          entry,
        ].slice(-50))

        setQuestion('')
      }
    )
  }

  function clearHistory() {
    if (busy) return

    if (!window.confirm('Clear this page session history?')) {
      return
    }

    setMessages([])
    setError('')
    setNotice('')
  }

  return (
    <>
      <PageHeader
        title="Policy Assistant"
        description="Search procurement policies and ask evidence-based AI questions."
      >
        <button
          className="btn btn-outline-secondary"
          disabled={busy || messages.length === 0}
          onClick={clearHistory}
        >
          <i className="bi bi-trash me-2" />
          Clear History
        </button>
      </PageHeader>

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

      <div className="row g-3 mb-4">
        {[
          ['Policy selected', policyReady ? `#${policy.document_id}` : '--', 'file-earmark-text'],
          ['Session requests', messages.length, 'chat-dots'],
          ['AI answers', aiAnswers, 'stars'],
        ].map(([label, value, icon]) => (
          <div className="col-md-4" key={label}>
            <div className="policy-metric">
              <i className={`bi bi-${icon} text-primary fs-4`} />

              <div>
                <div className="small text-secondary">{label}</div>
                <div className="fs-4 fw-semibold">{value}</div>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="row g-4">
        <aside className="col-xl-4">
          <section className="card panel-card mb-3">
            <div className="card-body">
              <h2 className="panel-title mb-3">
                <i className="bi bi-book me-2" />
                Policy Configuration
              </h2>

              <form onSubmit={loadPolicy}>
                <label
                  className="form-label"
                  htmlFor="policy-document-id"
                >
                  Policy document ID
                </label>

                <div className="input-group">
                  <input
                    id="policy-document-id"
                    className="form-control"
                    type="number"
                    min="1"
                    step="1"
                    required
                    disabled={busy}
                    value={documentId}
                    onChange={event => {
                      setDocumentId(event.target.value)
                      setPolicy(null)
                      setIndexResult(null)
                    }}
                  />

                  <button
                    className="btn btn-primary"
                    type="submit"
                    disabled={busy}
                  >
                    Load
                  </button>
                </div>
              </form>

              <div className="form-text">
                Document 1 is the existing local sample policy.
              </div>

              {policy && (
                <div className="policy-document mt-3">
                  <div className="d-flex gap-2 align-items-start">
                    <i className="bi bi-file-earmark-pdf text-danger fs-4" />

                    <div>
                      <strong className="policy-filename">
                        {policy.original_filename}
                      </strong>

                      <div className="small text-secondary mt-1">
                        Document #{policy.document_id}
                      </div>

                      <div className="mt-2">
                        <StatusLabel value={policy.processing_status} />
                      </div>
                    </div>
                  </div>

                  <button
                    className="btn btn-outline-primary w-100 mt-3"
                    disabled={busy || !policyReady}
                    onClick={indexPolicy}
                  >
                    <i className="bi bi-database me-2" />
                    Index Document
                  </button>

                  {indexResult && (
                    <div className="small mt-3">
                      <StatusLabel value={indexResult.status} />

                      <div className="mt-2">
                        Chunks reported: {indexResult.chunks_indexed}
                      </div>
                    </div>
                  )}
                </div>
              )}

              <Link
                to="/documents"
                className="btn btn-light border w-100 mt-3"
              >
                <i className="bi bi-folder2-open me-2" />
                Open Document Library
              </Link>
            </div>
          </section>

          <section className="card panel-card mb-3">
            <div className="card-body">
              <h2 className="panel-title mb-3">
                Retrieval Settings
              </h2>

              <label className="form-label" htmlFor="rag-mode">
                Request mode
              </label>

              <select
                id="rag-mode"
                className="form-select mb-3"
                disabled={busy}
                value={mode}
                onChange={event => setMode(event.target.value)}
              >
                <option value="ask">AI Answer</option>
                <option value="search">Semantic Search</option>
              </select>

              <p className="small text-secondary">
                {mode === 'ask'
                  ? 'Retrieves policy evidence and uses the configured LLM to generate an answer.'
                  : 'Retrieves relevant document chunks without LLM answer generation.'}
              </p>

              <label
                className="form-label d-flex justify-content-between"
                htmlFor="rag-top-k"
              >
                Top-K
                <strong>{topK}</strong>
              </label>

              <input
                id="rag-top-k"
                type="range"
                className="form-range"
                min="1"
                max="20"
                step="1"
                value={topK}
                disabled={busy}
                onChange={event =>
                  setTopK(Number(event.target.value))
                }
              />

              <div className="d-flex justify-content-between small text-secondary">
                <span>1</span>
                <span>20</span>
              </div>

              <p className="small text-secondary mt-2 mb-0">
                Maximum number of relevant chunks requested
                from the retrieval service.
              </p>
            </div>
          </section>

          <section className="card panel-card">
            <div className="card-body">
              <h2 className="panel-title mb-3">
                Suggested Questions
              </h2>

              {suggestedQuestions.map(item => (
                <button
                  key={item}
                  className="policy-suggestion"
                  disabled={busy}
                  onClick={() => setQuestion(item)}
                >
                  <i className="bi bi-chat-left-text me-2" />
                  {item}
                </button>
              ))}
            </div>
          </section>
        </aside>

        <div className="col-xl-8">
          <section className="card panel-card policy-chat">
            <div className="policy-chat-header">
              <div className="policy-avatar">
                <i className="bi bi-robot" />
              </div>

              <div>
                <h2 className="h5 mb-1">OpsPilot AI</h2>
                <div className="small text-secondary">
                  Retrieval-Augmented Generation
                </div>
              </div>
            </div>

            <div className="policy-conversation">
              {messages.length === 0 && !busy && (
                <div className="policy-welcome">
                  <div className="policy-welcome-icon">
                    <i className="bi bi-chat-dots" />
                  </div>

                  <h3 className="h5">Ask about company policies</h3>

                  <p className="text-secondary">
                    Load a processed policy document, choose a
                    retrieval mode and enter your question.
                  </p>

                  <div className="policy-feature-row">
                    <span>Semantic retrieval</span>
                    <span>Source citations</span>
                    <span>AI answers</span>
                  </div>
                </div>
              )}

              {messages.map(message => (
                <article
                  className="policy-exchange"
                  key={message.id}
                >
                  <div className="policy-user-message">
                    <div className="small fw-semibold mb-1">
                      You
                    </div>

                    <div className="policy-answer-text">
                      {message.question}
                    </div>

                    <div className="small text-secondary mt-2">
                      {message.createdAt}
                    </div>
                  </div>

                  <div className="policy-assistant-message">
                    <div className="d-flex align-items-center gap-2 flex-wrap mb-3">
                      <i className="bi bi-robot text-primary fs-5" />

                      <strong>
                        {message.mode === 'ask'
                          ? 'OpsPilot AI'
                          : 'Semantic Search'}
                      </strong>

                      {message.status && (
                        <StatusLabel value={message.status} />
                      )}
                    </div>

                    {message.mode === 'ask' ? (
                      <>
                        {message.status === 'insufficient_evidence' && (
                          <div className="alert alert-warning py-2">
                            Insufficient policy evidence.
                            Do not treat this as a verified decision.
                          </div>
                        )}

                        {message.status === 'answered' &&
                          message.sources.length === 0 && (
                            <div className="alert alert-warning py-2">
                              The answer has no returned source chunks.
                              Independent verification is required.
                            </div>
                          )}

                        <div className="policy-answer-text">
                          <FormattedAnswer value={message.answer} />
                        </div>
                      </>
                    ) : (
                      <div>
                        {message.totalResults} results reported
                        by the retrieval service.
                      </div>
                    )}

                    <div className="policy-response-meta">
                      <span>
                        <i className="bi bi-stopwatch me-1" />
                        {message.duration}s
                      </span>

                      <span>Top-K: {message.topK}</span>

                      <span>
                        Document #{message.documentId}
                      </span>
                    </div>

                    <div className="small text-secondary mb-3 policy-filename">
                      {message.filename}
                    </div>

                    <PolicySources sources={message.sources} />
                  </div>
                </article>
              ))}

              {busy && (
                <div className="policy-loading" role="status">
                  <span className="spinner-border spinner-border-sm text-primary" />

                  <div>
                    <strong>{operation}</strong>

                    <div className="small text-secondary">
                      Initial embedding model loading may take longer.
                    </div>
                  </div>
                </div>
              )}
            </div>

            <form
              className="policy-composer"
              onSubmit={submitQuestion}
            >
              {!policyReady && (
                <div className="alert alert-light border py-2 small">
                  Load a completed policy document before submitting.
                </div>
              )}

              <label
                className="visually-hidden"
                htmlFor="policy-question"
              >
                Policy question
              </label>

              <textarea
                id="policy-question"
                className="form-control"
                rows="3"
                maxLength="2000"
                placeholder="Ask a question about procurement policy..."
                value={question}
                disabled={busy}
                onChange={event => setQuestion(event.target.value)}
                required
              />

              <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mt-3">
                <small className="text-secondary">
                  {question.length}/2000 characters
                </small>

                <button
                  className="btn btn-primary"
                  type="submit"
                  disabled={
                    busy ||
                    !policyReady ||
                    !question.trim()
                  }
                >
                  <i className={`bi ${
                    mode === 'ask' ? 'bi-send' : 'bi-search'
                  } me-2`} />

                  {mode === 'ask'
                    ? 'Ask Policy Assistant'
                    : 'Search Policy'}
                </button>
              </div>

              <p className="small text-secondary mt-3 mb-0">
                AI answers are advisory and may contain errors.
                They do not authorize payments. AI Answer mode may
                send questions and retrieved text to the configured
                LLM provider.
              </p>
            </form>
          </section>

          <div className="small text-secondary mt-3">
            History is limited to the latest 50 requests in this
            page session. Previous messages are not sent as
            conversational context to the backend.
          </div>
        </div>
      </div>
    </>
  )
}