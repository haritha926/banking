import React from 'react';
import {
  Activity,
  AlertCircle,
  ArrowDownLeft,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Scale,
  ShieldCheck,
} from 'lucide-react';

const STATUS_MAP = {
  PROVIDER_PENDING: { label: 'PROVIDER_PENDING', className: 'badge-pending', Icon: Clock },
  CREATED: { label: 'CREATED', className: 'badge-pending', Icon: Clock },
  LEDGER_POSTED: { label: 'LEDGER_POSTED', className: 'badge-success', Icon: CheckCircle2 },
  COMPLETED: { label: 'COMPLETED', className: 'badge-success', Icon: CheckCircle2 },
  FAILED: { label: 'FAILED', className: 'badge-danger', Icon: AlertCircle },
  SETTLEMENT_SIMULATED_ONLY: { label: 'SETTLEMENT_SIMULATED_ONLY', className: 'badge-info', Icon: ShieldCheck },
  SIMULATED_ONLY: { label: 'SIMULATED_ONLY', className: 'badge-info', Icon: ShieldCheck },
  MATCHED: { label: 'MATCHED', className: 'badge-success', Icon: CheckCircle2 },
  BALANCED: { label: 'BALANCED', className: 'badge-success', Icon: Scale },
  MISMATCH: { label: 'MISMATCH', className: 'badge-danger', Icon: AlertCircle },
  UNBALANCED: { label: 'UNBALANCED', className: 'badge-danger', Icon: AlertCircle },
  ACTIVE: { label: 'ACTIVE', className: 'badge-success', Icon: Activity },
  INACTIVE: { label: 'INACTIVE', className: 'badge-danger', Icon: AlertCircle },
  DEBIT: { label: 'DEBIT', className: 'badge-danger', Icon: ArrowUpRight },
  CREDIT: { label: 'CREDIT', className: 'badge-success', Icon: ArrowDownLeft },
};

export default function StatusBadge({ status }) {
  const config = STATUS_MAP[status] || {
    label: status || 'UNKNOWN',
    className: 'badge-neutral',
    Icon: null,
  };
  const Icon = config.Icon;

  return (
    <span className={`badge ${config.className}`}>
      {Icon && <Icon size={12} />}
      {config.label}
    </span>
  );
}
