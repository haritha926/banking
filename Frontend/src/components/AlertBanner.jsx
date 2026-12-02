import React from 'react';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';

export default function AlertBanner({
  type = 'info',
  title = '',
  message,
  details = [],
  actionLabel = '',
  onAction,
  onClose,
}) {
  if (!message && !title) return null;

  const Icon = type === 'success' ? CheckCircle2 : type === 'error' ? AlertCircle : Info;
  const className =
    type === 'success' ? 'alert-success' : type === 'error' ? 'alert-error' : 'alert-info';

  return (
    <div className={`alert ${className}`} role="alert">
      <div className="alert-content" style={{ alignItems: title || details.length > 0 ? 'flex-start' : 'center', flex: 1 }}>
        <Icon size={19} style={{ flexShrink: 0, marginTop: title || details.length > 0 ? 2 : 0 }} />
        <div style={{ flex: 1 }}>
          {title && <div className="alert-title">{title}</div>}
          {message && <div>{message}</div>}
          {details.length > 0 && (
            <div className="alert-metrics">
              {details.map((item) => (
                <div key={item.label} className="alert-metric-chip">
                  <span className="alert-metric-label">{item.label}</span>
                  <span className="alert-metric-value tabular-nums">{item.value}</span>
                </div>
              ))}
            </div>
          )}
          {actionLabel && onAction && (
            <div style={{ marginTop: 10 }}>
              <button type="button" className="btn btn-primary btn-sm" onClick={onAction}>
                {actionLabel}
              </button>
            </div>
          )}
        </div>
      </div>
      {onClose && (
        <button type="button" className="alert-close" onClick={onClose} aria-label="Dismiss notification">
          <X size={16} />
        </button>
      )}
    </div>
  );
}
