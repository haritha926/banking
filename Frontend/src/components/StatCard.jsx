import React from 'react';

export default function StatCard({ label, value, subtitle, icon: Icon, iconBg = '#eff6ff', iconColor = '#2563eb' }) {
  return (
    <div className="stat-card">
      <div>
        <div className="stat-label">{label}</div>
        <div className="stat-value tabular-nums">{value}</div>
        {subtitle && <div className="stat-sub">{subtitle}</div>}
      </div>
      {Icon && (
        <div className="stat-icon" style={{ backgroundColor: iconBg, color: iconColor }}>
          <Icon size={20} />
        </div>
      )}
    </div>
  );
}
