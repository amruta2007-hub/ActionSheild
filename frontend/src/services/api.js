const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api'

async function request(path) {
  const response = await fetch(`${API_BASE_URL}${path}`)

  if (!response.ok) {
    throw new Error(`API request failed with status ${response.status}`)
  }

  return response.json()
}

async function mutation(path, options) {
  const response = await fetch(`${API_BASE_URL}${path}`, options)
  const data = await response.json().catch(() => null)

  if (!response.ok) {
    throw new Error(data?.detail || `API request failed with status ${response.status}`)
  }

  return data
}

export function getHealth() {
  return request('/health')
}

export function getAuditLogs() {
  return request('/gateway/audit')
}

export function getExecutions() {
  return request('/gateway/executions')
}

export function getPendingApprovals() {
  return request('/gateway/approvals/pending')
}

export function sendAgentMessage(message, conversationId = null) {
  return mutation('/agent/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      conversation_id: conversationId,
      message,
    }),
  })
}

export function getAgentConversation(conversationId) {
  return request(`/agent/conversations/${encodeURIComponent(conversationId)}`)
}

export function getExecution(requestId) {
  return request(`/gateway/executions/${encodeURIComponent(requestId)}`)
}

export function executeAction(actionRequest) {
  return mutation('/gateway/execute', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(actionRequest),
  })
}

export function evaluateAction(actionRequest) {
  return mutation('/security/evaluate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(actionRequest),
  })
}

export function approveExecution(requestId, approverIdentity, approverKey) {
  return mutation(`/gateway/approve/${encodeURIComponent(requestId)}`, {
    method: 'POST',
    headers: {
      'X-ActionShield-Approver-Identity': approverIdentity,
      'X-ActionShield-Approver-Key': approverKey,
    },
  })
}

export function rejectExecution(requestId, approverIdentity, approverKey) {
  return mutation(`/gateway/reject/${encodeURIComponent(requestId)}`, {
    method: 'POST',
    headers: {
      'X-ActionShield-Approver-Identity': approverIdentity,
      'X-ActionShield-Approver-Key': approverKey,
    },
  })
}
