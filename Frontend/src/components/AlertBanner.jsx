import React from 'react';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';

export default function AlertBanner({ type = 'info', message, onClose }) {
  if (!message) return null;

  const Icon = type === 'success' ? CheckCircle2 : type === 'error' ? AlertCircle : Info;
  const className =
    type === 'success' ? 'alert-success' : type === 'error' ? 'alert-error' : 'alert-info';

  return (
    <div className={`alert ${className}`} role="alert">
      <div className="alert-content">
        <Icon size={18} />
        <span>{message}</span>
      </div>
      {onClose && (
        <button type="button" className="alert-close" onClick={onClose} aria-label="Dismiss notification">
          <X size={16} />
        </button>
      )}
    </div>
  );
}
