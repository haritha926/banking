import React from 'react';
import { AlertTriangle, CheckCircle2, Loader2, X } from 'lucide-react';

export default function ConfirmModal({
  open,
  title,
  message,
  details = [],
  confirmLabel = 'Confirm',
  confirmVariant = 'primary',
  busy = false,
  onConfirm,
  onCancel,
}) {
  if (!open) return null;

  const btnClass =
    confirmVariant === 'danger'
      ? 'btn btn-danger'
      : confirmVariant === 'success'
        ? 'btn btn-success'
        : 'btn btn-primary';

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="confirm-modal-title">
      <div className="modal-card">
        <div className="modal-header">
          <div className="inline-actions">
            {confirmVariant === 'danger' ? (
              <AlertTriangle size={20} color="#dc2626" />
            ) : (
              <CheckCircle2 size={20} color="#2563eb" />
            )}
            <h3 id="confirm-modal-title" style={{ margin: 0, fontSize: '1.05rem' }}>
              {title}
            </h3>
          </div>
          <button
            type="button"
            className="alert-close"
            onClick={onCancel}
            disabled={busy}
            aria-label="Close confirmation dialog"
          >
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          <p style={{ margin: '0 0 12px', color: '#475569', fontSize: '0.92rem' }}>{message}</p>
          {details.length > 0 && (
            <div className="modal-details">
              {details.map((item) => (
                <div key={item.label} className="modal-detail-row">
                  <span style={{ color: '#64748b' }}>{item.label}</span>
                  <span style={{ fontWeight: 600 }} className="tabular-nums">
                    {item.value}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="modal-footer">
          <button type="button" className="btn btn-outline" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button type="button" className={btnClass} onClick={onConfirm} disabled={busy}>
            {busy ? (
              <>
                <Loader2 size={15} className="spin" />
                Processing...
              </>
            ) : (
              confirmLabel
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
