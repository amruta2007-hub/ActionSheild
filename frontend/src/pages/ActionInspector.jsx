import { useState } from 'react'
import Icon from '../components/Icon'
import { StatusBadge } from '../components/StatusBadge'
import { evaluateAction, executeAction } from '../services/api'

const initialForm = {
  actor_name: '',
  action_type: 'read',
  target_resource: '',
  recipient: '',
  data_classification: 'internal',
  requested_purpose: '',
}

export default function ActionInspector() {
  const [form, setForm] = useState(initialForm)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  function updateField(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function submitAction(event) {
    event.preventDefault()
    setLoading(true)
    setError('')
    setResult(null)

    try {
      const actionRequest = {
        actor_name: form.actor_name.trim(),
        action_type: form.action_type,
        target_resource: form.target_resource.trim(),
        recipient: form.recipient.trim() || null,
        data_classification: form.data_classification,
        requested_purpose: form.requested_purpose.trim(),
      }
      const [execution, evaluation] = await Promise.all([
        executeAction(actionRequest),
        evaluateAction(actionRequest),
      ])
      setResult({
        ...execution,
        risk: evaluation.risk,
        safer_alternatives: evaluation.safer_alternatives,
      })
    } catch (submitError) {
      setError(submitError.message)
    } finally {
      setLoading(false)
    }
  }

  const risk = result?.risk

  return (
    <div className="inspector-layout">
      <form className="inspector-form panel" onSubmit={submitAction}>
        <div className="panel-header">
          <div>
            <p className="panel-kicker">Security request</p>
            <h2>Action configuration</h2>
          </div>
          <Icon name="inspector" size={19} />
        </div>

        <div className="form-grid">
          <label>
            <span>Agent name</span>
            <input name="actor_name" value={form.actor_name} onChange={updateField} required placeholder="support-agent" />
          </label>
          <label>
            <span>Action type</span>
            <select name="action_type" value={form.action_type} onChange={updateField}>
              <option value="read">Read</option>
              <option value="write">Write</option>
              <option value="delete">Delete</option>
              <option value="send_email">Send email</option>
              <option value="approve">Approve</option>
              <option value="grant">Grant</option>
              <option value="publish">Publish</option>
            </select>
          </label>
          <label className="form-span">
            <span>Target resource</span>
            <input name="target_resource" value={form.target_resource} onChange={updateField} required placeholder="customer/profile" />
          </label>
          <label>
            <span>Recipient <em>optional</em></span>
            <input name="recipient" value={form.recipient} onChange={updateField} placeholder="analyst@company.example" />
          </label>
          <label>
            <span>Data classification</span>
            <select name="data_classification" value={form.data_classification} onChange={updateField}>
              <option value="public">Public</option>
              <option value="internal">Internal</option>
              <option value="confidential">Confidential</option>
            </select>
          </label>
          <label className="form-span">
            <span>Requested purpose</span>
            <textarea name="requested_purpose" value={form.requested_purpose} onChange={updateField} required rows="3" placeholder="Describe why this action is needed" />
          </label>
        </div>

        {error && <div className="notice notice-error" role="alert">{error}</div>}

        <div className="form-actions">
          <button type="button" className="button-secondary" onClick={() => { setForm(initialForm); setResult(null); setError('') }}>
            Reset
          </button>
          <button type="submit" className="button-primary" disabled={loading}>
            {loading ? 'Evaluating...' : 'Evaluate and execute'}
          </button>
        </div>
      </form>

      <section className="inspector-result panel">
        <div className="panel-header">
          <div>
            <p className="panel-kicker">Gateway result</p>
            <h2>Security outcome</h2>
          </div>
        </div>

        {!result ? (
          <div className="empty-state inspector-empty">
            <strong>Awaiting action request</strong>
            <p>Submit the form to receive a backend security decision.</p>
          </div>
        ) : (
          <div className="result-content">
            <div className={`decision-banner decision-${String(result.security_decision).toLowerCase()}`}>
              <div>
                <span>Decision</span>
                <strong>{result.security_decision}</strong>
              </div>
              <StatusBadge decision={result.security_decision} />
            </div>

            <div className="result-metrics">
              <div>
                <span>Risk score</span>
                <strong>{result.risk_score}<small>/100</small></strong>
              </div>
              <div>
                <span>Risk level</span>
                <strong className={`risk-label risk-${String(result.risk_level).toLowerCase()}`}>{result.risk_level}</strong>
              </div>
              <div>
                <span>Execution status</span>
                <strong className="execution-status">{result.status}</strong>
              </div>
            </div>

            <div className="result-section">
              <h3>Decision explanation</h3>
              <p>{result.explanation}</p>
            </div>

            {(result.safer_alternatives?.length > 0 || result.execution_result?.safer_alternatives?.length > 0) && (
              <div className="result-section">
                <h3>Safer alternatives</h3>
                <ul>
                  {(result.safer_alternatives || result.execution_result?.safer_alternatives || []).map((alternative) => <li key={alternative}>{alternative}</li>)}
                </ul>
              </div>
            )}

            {risk && (
              <>
                <div className="result-section">
                  <h3>Risk breakdown</h3>
                  <div className="breakdown-grid">
                    {Object.entries(risk.breakdown || {}).map(([key, points]) => (
                      <div key={key}>
                        <span>{key.replaceAll('_', ' ')}</span>
                        <strong>+{points}</strong>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="result-section">
                  <h3>Permission verification</h3>
                  <div className="permission-result">
                    <StatusBadge status={risk.permission_verification?.matched ? 'APPROVED' : 'REJECTED'} />
                    <p>{risk.permission_verification?.explanation}</p>
                  </div>
                </div>
              </>
            )}

            <div className="result-section">
              <h3>Execution result</h3>
              <p>{result.execution_result?.message || 'No execution result returned.'}</p>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}
