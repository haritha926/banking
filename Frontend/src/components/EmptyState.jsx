import React from 'react';
import { Inbox } from 'lucide-react';

export default function EmptyState({ title = 'No records yet', description = 'Records will appear here once created.', icon: Icon = Inbox }) {
  return (
    <div className="empty-state">
      <div className="empty-state-icon">
        <Icon size={22} />
      </div>
      <div style={{ fontWeight: 600, color: '#334155', marginBottom: 4 }}>{title}</div>
      <div style={{ fontSize: '0.85rem' }}>{description}</div>
    </div>
  );
}
