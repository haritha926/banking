import React, { useState } from 'react';
import { LogOut, Menu, RefreshCw, Shield, X } from 'lucide-react';
import { useAuth } from '../context/useAuth';

export default function DashboardLayout({
  portalTitle,
  portalSubtitle,
  navItems,
  activeTab,
  onTabChange,
  onRefresh,
  refreshing = false,
  children,
}) {
  const { user, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const activeNav = navItems.find((item) => item.id === activeTab) || navItems[0];
  const displayName = user?.business_name || user?.full_name || user?.username || 'User';
  const initials = displayName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || '')
    .join('') || 'U';

  function handleSelectTab(tabId) {
    onTabChange(tabId);
    setSidebarOpen(false);
  }

  return (
    <div className="app-shell">
      <div
        className={`sidebar-backdrop ${sidebarOpen ? 'open' : ''}`}
        onClick={() => setSidebarOpen(false)}
      />

      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <div className="sidebar-brand-icon">
            <Shield size={20} />
          </div>
          <div style={{ flex: 1 }}>
            <div className="sidebar-brand-title">{portalTitle}</div>
            <div className="sidebar-brand-sub">{portalSubtitle}</div>
          </div>
          <button
            type="button"
            className="mobile-menu-btn btn btn-outline btn-sm"
            style={{ background: 'transparent', borderColor: 'rgba(148,163,184,0.3)', color: '#fff' }}
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X size={16} />
          </button>
        </div>

        <nav className="sidebar-nav">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-item ${activeTab === item.id ? 'active' : ''}`}
                onClick={() => handleSelectTab(item.id)}
              >
                {Icon && <Icon size={18} />}
                <span style={{ flex: 1 }}>{item.label}</span>
                {typeof item.badge === 'number' && item.badge > 0 && (
                  <span
                    className="badge"
                    style={{
                      background: activeTab === item.id ? 'rgba(255,255,255,0.2)' : '#1e293b',
                      color: '#fff',
                      padding: '2px 8px',
                    }}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="user-chip">
            <div className="user-avatar">{initials}</div>
            <div style={{ minWidth: 0 }}>
              <div className="user-chip-name">{displayName}</div>
              <div className="user-chip-meta">
                {user?.role} · {user?.phone || user?.merchant_id || user?.username}
              </div>
            </div>
          </div>
          <button
            type="button"
            className="btn btn-outline btn-block btn-sm"
            style={{
              background: 'rgba(255,255,255,0.06)',
              borderColor: 'rgba(148,163,184,0.28)',
              color: '#f8fafc',
            }}
            onClick={logout}
          >
            <LogOut size={15} />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn btn btn-outline btn-sm"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={18} />
            </button>
            <div>
              <h1 className="topbar-title">{activeNav?.label || portalTitle}</h1>
              <p className="topbar-subtitle">{activeNav?.description || portalSubtitle}</p>
            </div>
          </div>

          {onRefresh && (
            <button
              type="button"
              className="btn btn-outline btn-sm"
              onClick={onRefresh}
              disabled={refreshing}
            >
              <RefreshCw size={15} className={refreshing ? 'spin' : ''} />
              {refreshing ? 'Refreshing...' : 'Refresh'}
            </button>
          )}
        </header>

        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
