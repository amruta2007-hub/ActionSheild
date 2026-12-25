import { useCallback, useEffect, useState } from 'react'
import './App.css'
import Header from './components/Header'
import Sidebar from './components/Sidebar'
import { ErrorState, LoadingState } from './components/States'
import Dashboard from './pages/Dashboard'
import PlaceholderPage from './pages/PlaceholderPage'
import ApprovalCentre from './pages/ApprovalCentre'
import ActionInspector from './pages/ActionInspector'
import AuditLogs from './pages/AuditLogs'
import AIAgentPlayground from './pages/AIAgentPlayground'
import { getAuditLogs, getExecutions, getHealth, getPendingApprovals } from './services/api'

const pageCopy = {
  playground: {
    title: 'AI Agent Playground',
    subtitle: 'Chat with the simulated ActionShield rule-based agent.',
  },
  dashboard: {
    title: 'Security overview',
    subtitle: 'Monitor authorization decisions and agent activity.',
  },
  inspector: {
    title: 'Action Inspector',
    subtitle: 'Inspect individual agent requests and security outcomes.',
  },
  approvals: {
    title: 'Approval Centre',
    subtitle: 'Human review queue for sensitive actions.',
  },
  audit: {
    title: 'Audit Logs',
    subtitle: 'Immutable security and execution activity.',
  },
  settings: {
    title: 'Settings',
    subtitle: 'Configure the ActionShield workspace.',
  },
}

function getInitialPage() {
  const page = window.location.hash.replace('#/', '')
  return pageCopy[page] ? page : 'playground'
}

function App() {
  const [activePage, setActivePage] = useState(getInitialPage)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [backendStatus, setBackendStatus] = useState('Checking')
  const [auditData, setAuditData] = useState(null)
  const [executionData, setExecutionData] = useState(null)
  const [pendingData, setPendingData] = useState(null)

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [health, audit, executions, pending] = await Promise.all([
        getHealth(),
        getAuditLogs(),
        getExecutions(),
        getPendingApprovals(),
      ])
      setBackendStatus(health.status === 'healthy' ? 'Operational' : 'Degraded')
      setAuditData(audit)
      setExecutionData(executions)
      setPendingData(pending)
    } catch (loadError) {
      setBackendStatus('Unavailable')
      setError(loadError.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadDashboard()
  }, [loadDashboard])

  useEffect(() => {
    const handleHashChange = () => setActivePage(getInitialPage())
    window.addEventListener('hashchange', handleHashChange)
    return () => window.removeEventListener('hashchange', handleHashChange)
  }, [])

  const navigate = (page) => {
    window.location.hash = `/${page}`
    setActivePage(page)
    setSidebarOpen(false)
  }

  const copy = pageCopy[activePage]

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onNavigate={navigate}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        pendingCount={pendingData?.count || 0}
      />
      <div className="workspace">
        <Header
          title={copy.title}
          subtitle={copy.subtitle}
          backendStatus={backendStatus}
          onMenu={() => setSidebarOpen(true)}
        />
        <main className="main-content">
          {activePage === 'playground' && (
            <AIAgentPlayground />
          )}
          {activePage === 'dashboard' && (
            <>
              {loading && <LoadingState />}
              {!loading && error && <ErrorState message={error} onRetry={loadDashboard} />}
              {!loading && !error && (
                <Dashboard
                  auditData={auditData}
                  executionData={executionData}
                  pendingData={pendingData}
                />
              )}
            </>
          )}
          {activePage === 'inspector' && (
            <ActionInspector />
          )}
          {activePage === 'approvals' && (
            <ApprovalCentre />
          )}
          {activePage === 'audit' && (
            <AuditLogs />
          )}
          {activePage === 'settings' && (
            <PlaceholderPage
              title="Settings"
              description="Workspace and policy configuration will be available here."
              icon="settings"
            />
          )}
        </main>
      </div>
    </div>
  )
}

export default App
