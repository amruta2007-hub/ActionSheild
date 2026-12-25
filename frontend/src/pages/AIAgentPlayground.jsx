import { useEffect, useRef, useState } from 'react'
import Icon from '../components/Icon'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState, LoadingState } from '../components/States'
import {
  getAgentConversation,
  getExecution,
  sendAgentMessage,
} from '../services/api'

const conversationKey = 'actionshield-playground-conversation'

function formatTime(value) {
  if (!value) return ''
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? ''
    : new Intl.DateTimeFormat('en', { hour: '2-digit', minute: '2-digit' }).format(date)
}

function HistoryActionCard({ message }) {
  if (!message.request_id) return null
  return (
    <div className="chat-action-card">
      <div className="chat-action-heading">
        <span>Proposed action</span>
        {message.security_decision && (
          <StatusBadge decision={message.security_decision} />
        )}
      </div>
      {message.proposed_action && (
        <dl>
          <div><dt>Action</dt><dd>{message.proposed_action.action_type}</dd></div>
          <div><dt>Target</dt><dd>{message.proposed_action.target_resource}</dd></div>
          {message.proposed_action.recipient && (
            <div><dt>Recipient</dt><dd>{message.proposed_action.recipient}</dd></div>
          )}
          <div><dt>Classification</dt><dd>{message.proposed_action.data_classification}</dd></div>
          {message.risk_score !== undefined && (
            <div><dt>Risk</dt><dd>{message.risk_score} / 100 · {message.risk_level}</dd></div>
          )}
        </dl>
      )}
      {message.explanation && (
        <div className="chat-explanation">
          <strong>Why this decision</strong>
          <p>{message.explanation}</p>
        </div>
      )}
      {message.execution_status === 'EXECUTED' && message.execution_result?.message && (
        <div className="chat-execution chat-execution-executed">
          <Icon name="check" size={14} />
          <span>{message.execution_result.message}</span>
        </div>
      )}
      {message.execution_status === 'PENDING_APPROVAL' && (
        <div className="chat-execution chat-execution-pending_approval">
          <Icon name="clock" size={14} />
          <span>Pending human approval · Not executed</span>
        </div>
      )}
      {message.execution_status === 'BLOCKED' && (
        <div className="chat-execution chat-execution-blocked">
          <Icon name="alert" size={14} />
          <span>Blocked · No tool was executed</span>
        </div>
      )}
    </div>
  )
}

function LiveActionCard({ result }) {
  if (!result.proposed_action) return null
  const decision = result.security_decision
  const execution = result.execution_result
  const wasExecuted = Boolean(execution?.executed)

  return (
    <div className="chat-action-card">
      <div className="chat-action-heading">
        <span>Proposed action</span>
        <StatusBadge decision={decision} />
      </div>
      <dl>
        <div><dt>Action</dt><dd>{result.proposed_action.action_type}</dd></div>
        <div><dt>Target</dt><dd>{result.proposed_action.target_resource}</dd></div>
        {result.proposed_action.recipient && (
          <div><dt>Recipient</dt><dd>{result.proposed_action.recipient}</dd></div>
        )}
        <div><dt>Classification</dt><dd>{result.proposed_action.data_classification}</dd></div>
        <div><dt>Risk</dt><dd>{result.risk_score} / 100 · {result.risk_level}</dd></div>
      </dl>

      {result.explanation && (
        <div className="chat-explanation">
          <strong>Why this decision</strong>
          <p>{result.explanation}</p>
        </div>
      )}

      {result.safer_alternatives?.length > 0 && (
        <div className="chat-explanation">
          <strong>Safer alternatives</strong>
          <ul>
            {result.safer_alternatives.map((alternative) => (
              <li key={alternative}>{alternative}</li>
            ))}
          </ul>
        </div>
      )}

      {decision === 'ALLOW' && (
        <div className="chat-execution chat-execution-executed">
          <Icon name="check" size={14} />
          <span>{wasExecuted ? execution.message : 'Execution was not confirmed'}</span>
        </div>
      )}

      {decision === 'REVIEW' && (
        <div className="chat-execution chat-execution-pending_approval">
          <Icon name="clock" size={14} />
          <span>Pending human approval · Not executed</span>
        </div>
      )}

      {decision === 'BLOCK' && (
        <div className="chat-execution chat-execution-blocked">
          <Icon name="alert" size={14} />
          <span>Blocked · No tool was executed</span>
        </div>
      )}
    </div>
  )
}

export default function AIAgentPlayground() {
  const [conversationId, setConversationId] = useState(
    () => window.localStorage.getItem(conversationKey),
  )
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loadingHistory, setLoadingHistory] = useState(false)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const scrollRef = useRef(null)

  useEffect(() => {
    if (!conversationId) {
      setMessages([])
      return
    }

    let active = true
    async function loadHistory() {
      setLoadingHistory(true)
      setError('')
      try {
        const conversation = await getAgentConversation(conversationId)
        if (!active) return

        const rendered = []
        for (const message of conversation.messages || []) {
          let execution = null
          if (message.role === 'agent' && message.request_id) {
            try {
              execution = await getExecution(message.request_id)
            } catch {
              execution = null
            }
          }
          rendered.push({
            id: `history-${message.message_id}`,
            role: message.role,
            content: message.content,
            created_at: message.created_at,
            proposed_action: message.proposed_action,
            security_decision: message.security_decision,
            execution_status: message.execution_status,
            request_id: message.request_id,
            risk_score: execution?.risk_score,
            risk_level: execution?.risk_level,
            explanation: execution?.explanation,
            execution_result: execution?.execution_result,
          })
        }
        setMessages(rendered)
      } catch (loadError) {
        if (active) setError(loadError.message)
      } finally {
        if (active) setLoadingHistory(false)
      }
    }

    loadHistory()
    return () => {
      active = false
    }
  }, [conversationId])

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: 'smooth',
    })
  }, [messages, sending])

  async function submitMessage(event) {
    event.preventDefault()
    const message = input.trim()
    if (!message || sending) return

    setSending(true)
    setError('')
    const userMessage = {
      id: `local-user-${Date.now()}`,
      role: 'user',
      content: message,
      created_at: new Date().toISOString(),
    }
    setMessages((current) => [...current, userMessage])
    setInput('')

    try {
      const result = await sendAgentMessage(message, conversationId)
      setConversationId(result.conversation_id)
      window.localStorage.setItem(conversationKey, result.conversation_id)
      setMessages((current) => [
        ...current,
        {
          id: `local-agent-${Date.now()}`,
          role: 'agent',
          content: result.reply,
          created_at: new Date().toISOString(),
          result,
        },
      ])
    } catch (sendError) {
      setError(sendError.message)
    } finally {
      setSending(false)
    }
  }

  function startNewConversation() {
    window.localStorage.removeItem(conversationKey)
    setConversationId(null)
    setMessages([])
    setError('')
  }

  return (
    <div className="playground-layout">
      <section className="chat-panel panel">
        <div className="chat-header">
          <div className="chat-agent-avatar">
            <Icon name="chat" size={18} />
          </div>
          <div>
            <h2>ActionShield Agent</h2>
            <p>SIMULATED RULE-BASED AGENT</p>
          </div>
          <button
            type="button"
            className="button-secondary chat-new-button"
            onClick={startNewConversation}
          >
            New chat
          </button>
        </div>

        {error && (
          <div className="chat-error" role="alert">
            <span>{error}</span>
            <button type="button" onClick={() => setError('')}>Dismiss</button>
          </div>
        )}

        <div className="chat-scroll" ref={scrollRef}>
          {loadingHistory ? (
            <LoadingState label="Loading conversation history..." />
          ) : messages.length === 0 ? (
            <EmptyState
              title="Start a security request"
              message="Try: “Check the public service status”, “Write internal customer notes”, or “Send a simulated email to analyst@company.example”."
            />
          ) : (
            <div className="chat-messages">
              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`chat-message chat-message-${message.role}`}
                >
                  {message.role === 'agent' && (
                    <div className="chat-message-avatar">
                      <Icon name="shield" size={14} />
                    </div>
                  )}
                  <div className="chat-message-body">
                    {message.role === 'agent' && (
                      <div className="chat-message-label">
                        <strong>ActionShield Agent</strong>
                        <span>Simulated</span>
                      </div>
                    )}
                    <div className="chat-bubble">
                      <p>{message.content}</p>
                      {message.result ? (
                        <LiveActionCard result={message.result} />
                      ) : (
                        message.request_id && (
                          <HistoryActionCard message={message} />
                        )
                      )}
                      {message.created_at && (
                        <time>{formatTime(message.created_at)}</time>
                      )}
                    </div>
                  </div>
                  {message.role === 'user' && (
                    <div className="chat-user-avatar">YOU</div>
                  )}
                </div>
              ))}
              {sending && (
                <div className="chat-message chat-message-agent">
                  <div className="chat-message-avatar">
                    <Icon name="shield" size={14} />
                  </div>
                  <div className="chat-message-body">
                    <div className="chat-message-label">
                      <strong>ActionShield Agent</strong>
                      <span>Simulated</span>
                    </div>
                    <div className="chat-bubble chat-bubble-loading">
                      <span className="loading-spinner" />
                      Evaluating instruction
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <form className="chat-composer" onSubmit={submitMessage}>
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }}
            rows="2"
            maxLength={4000}
            placeholder="Describe an action for ActionShield..."
            disabled={sending}
          />
          <button
            type="submit"
            className="chat-send-button"
            disabled={sending || !input.trim()}
            aria-label="Send instruction"
          >
            <Icon name="arrow" size={18} />
          </button>
        </form>
      </section>

      <aside className="chat-context-panel">
        <div className="chat-context-header">
          <p className="panel-kicker">Security context</p>
          <h2>Execution guardrails</h2>
        </div>
        <div className="chat-context-list">
          <div>
            <span className="context-icon"><Icon name="shield" size={15} /></span>
            <div><strong>Independent policy check</strong><p>Every proposed action is evaluated by the backend engine.</p></div>
          </div>
          <div>
            <span className="context-icon"><Icon name="clock" size={15} /></span>
            <div><strong>Human approval</strong><p>Sensitive operations wait in the Approval Centre.</p></div>
          </div>
          <div>
            <span className="context-icon context-icon-review"><Icon name="chat" size={15} /></span>
            <div><strong>Simulated agent</strong><p>Rule-based demo, not a real LLM or external chat monitor.</p></div>
          </div>
        </div>
      </aside>
    </div>
  )
}
