import ActivityTable from '../components/ActivityTable'
import StatCard from '../components/StatCard'
import { EmptyState } from '../components/States'

function uniqueActions(executions) {
  return [...new Map(executions.map((item) => [item.request_id, item])).values()]
}

export default function Dashboard({ auditData, executionData, pendingData }) {
  const auditLogs = auditData?.audit_logs || []
  const executions = executionData?.executions || []
  const pendingApprovals = pendingData?.pending_approvals || []

  const uniqueExecutions = uniqueActions(executions)
  const latestAuditByRequest = [...auditLogs]
    .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
    .filter((item, index, all) => all.findIndex((entry) => entry.request_id === item.request_id) === index)

  const total = uniqueExecutions.length || latestAuditByRequest.length
  const allowed = latestAuditByRequest.filter((item) => item.security_decision === 'ALLOW').length
  const blocked = latestAuditByRequest.filter((item) => item.security_decision === 'BLOCK').length
  const pending = pendingApprovals.length

  const riskCounts = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].reduce((counts, level) => {
    counts[level] = latestAuditByRequest.filter(
      (item) => item.risk_level === level,
    ).length
    return counts
  }, {})

  const riskTotal = Object.values(riskCounts).reduce((sum, count) => sum + count, 0)

  return (
    <div className="dashboard">
      <section className="stats-grid" aria-label="Security overview">
        <StatCard label="Total actions" value={total} detail="Evaluated requests" icon="shield" />
        <StatCard label="Allowed" value={allowed} detail="Authorized decisions" tone="allow" icon="check" />
        <StatCard label="Blocked" value={blocked} detail="Security restrictions" tone="block" icon="alert" />
        <StatCard label="Pending approval" value={pending} detail="Awaiting human review" tone="review" icon="clock" />
      </section>

      <section className="dashboard-grid">
        <article className="panel risk-panel">
          <div className="panel-header">
            <div>
              <p className="panel-kicker">Risk overview</p>
              <h2>Risk distribution</h2>
            </div>
          </div>
          {riskTotal === 0 ? (
            <EmptyState title="No risk data" message="Risk levels will appear after actions are evaluated." />
          ) : (
            <div className="risk-content">
              <div className="risk-stack" aria-label="Risk distribution chart">
                {['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map((level) => (
                  <div
                    key={level}
                    className={`risk-segment risk-segment-${level.toLowerCase()}`}
                    style={{ width: `${(riskCounts[level] / riskTotal) * 100}%` }}
                    title={`${level}: ${riskCounts[level]}`}
                  />
                ))}
              </div>
              <div className="risk-list">
                {['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map((level) => (
                  <div className="risk-row" key={level}>
                    <span className={`risk-dot risk-dot-${level.toLowerCase()}`} />
                    <span>{level}</span>
                    <strong>{riskCounts[level]}</strong>
                  </div>
                ))}
              </div>
            </div>
          )}
        </article>

        <article className="panel posture-panel">
          <div className="panel-header">
            <div>
              <p className="panel-kicker">Security posture</p>
              <h2>Decision summary</h2>
            </div>
          </div>
          {total === 0 ? (
            <EmptyState title="No decisions recorded" message="Run an action through the gateway to begin monitoring." />
          ) : (
            <div className="decision-summary">
              {[
                ['Allow', allowed, 'allow'],
                ['Review', latestAuditByRequest.filter((item) => item.security_decision === 'REVIEW').length, 'review'],
                ['Block', blocked, 'block'],
              ].map(([label, value, tone]) => (
                <div className="decision-row" key={label}>
                  <span className={`decision-dot decision-dot-${tone}`} />
                  <span>{label}</span>
                  <strong>{value}</strong>
                </div>
              ))}
            </div>
          )}
        </article>
      </section>

      <section className="panel activity-panel">
        <div className="panel-header">
          <div>
            <p className="panel-kicker">Live security feed</p>
            <h2>Recent activity</h2>
          </div>
          <span className="record-count">{auditLogs.length} records</span>
        </div>
        <ActivityTable activities={auditLogs.slice(0, 8)} />
      </section>
    </div>
  )
}
