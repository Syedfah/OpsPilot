import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { navigation } from '../utils/navigation'
import useBackendHealth from '../hooks/useBackendHealth'

export default function AppLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const location = useLocation()
  const health = useBackendHealth()

  const currentPage = navigation.find(
    item => item.path === location.pathname
  )?.label || 'Workspace'

  return (
    <div className="app-shell">
      {menuOpen && (
        <button
          className="sidebar-overlay"
          aria-label="Close navigation"
          onClick={() => setMenuOpen(false)}
        />
      )}

      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-icon">
            <i className="bi bi-box-seam" />
          </div>
          <div>
            <div className="brand-name">OpsPilot</div>
            <div className="brand-subtitle">AI Procurement Workspace</div>
          </div>
        </div>

        <div className="sidebar-caption">WORKSPACE</div>

        <nav aria-label="Main navigation">
          {navigation.map(item => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) =>
                `sidebar-link ${isActive ? 'active' : ''}`
              }
            >
              <i className={`bi bi-${item.icon}`} aria-hidden="true" />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <i className="bi bi-shield-check me-2" />
          Local development workspace
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="d-flex align-items-center gap-3">
            <button
              className="btn btn-light mobile-menu"
              aria-label="Open navigation"
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen(true)}
            >
              <i className="bi bi-list" />
            </button>

            <div className="breadcrumb-label">
              Workspace / <strong>{currentPage}</strong>
            </div>
          </div>

          <div className={`connection-status ${health}`} role="status">
            <span className="status-dot" />
            {health === 'online'
              ? 'API Online'
              : health === 'offline'
                ? 'API Offline'
                : 'Checking API'}
          </div>
        </header>

        <main className="workspace">
          <Outlet />
        </main>

        <footer className="app-footer">
          OpsPilot - Agentic AI Procurement and Invoice Automation
        </footer>
      </div>
    </div>
  )
}