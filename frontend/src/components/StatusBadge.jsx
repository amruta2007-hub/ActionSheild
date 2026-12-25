export function StatusBadge({ decision, status }) {
  const value = decision || status || 'UNKNOWN'
  const normalized = value.toUpperCase().replace('_', '-')
  let tone = 'neutral'

  if (normalized === 'ALLOW' || normalized === 'EXECUTED' || normalized === 'APPROVED') {
    tone = 'allow'
  } else if (normalized === 'BLOCK' || normalized === 'BLOCKED' || normalized === 'REJECTED') {
    tone = 'block'
  } else if (normalized === 'REVIEW' || normalized.includes('PENDING') || normalized === 'APPROVAL') {
    tone = 'review'
  }

  return <span className={`status-badge status-${tone}`}>{normalized}</span>
}
