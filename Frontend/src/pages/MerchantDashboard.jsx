import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Droplets,
  History,
  Landmark,
  LayoutDashboard,
  Loader2,
  Radio,
  Search,
  Store,
  Utensils,
  Wallet,
  XCircle,
} from 'lucide-react';
import AlertBanner from '../components/AlertBanner';
import DashboardLayout from '../components/DashboardLayout';
import EmptyState from '../components/EmptyState';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import { extractApiError, merchantApi } from '../services/api';
import { formatDateParts, formatMoney } from '../services/formatters';

export default function MerchantDashboard() {
  const [activeTab, setActiveTab] = useState('overview');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');

  const loadOverview = useCallback(async (isRefresh = false, silent = false) => {
    if (isRefresh && !silent) {
      setRefreshing(true);
    }

    try {
      const res = await merchantApi.getOverview();
      setData(res.data);
      setError('');
    } catch (err) {
      const httpStatus = err?.response?.status;
      if (!silent || httpStatus === 401 || httpStatus === 403 || httpStatus === 404) {
        setError(extractApiError(err, 'Failed to load merchant portal data.'));
      }
    } finally {
      setLoading(false);
      if (!silent) {
        setRefreshing(false);
      }
    }
  }, []);

  useEffect(() => {
    void loadOverview(false);
  }, [loadOverview]);

  // Automatic polling every 5s and focus refresh so Admin payment updates appear live
  useEffect(() => {
    const timer = setInterval(() => {
      void loadOverview(true, true);
    }, 5000);

    const handleFocusRefresh = () => {
      if (document.visibilityState === 'visible') {
        void loadOverview(true, true);
      }
    };

    window.addEventListener('focus', handleFocusRefresh);
    document.addEventListener('visibilitychange', handleFocusRefresh);
    return () => {
      clearInterval(timer);
      window.removeEventListener('focus', handleFocusRefresh);
      document.removeEventListener('visibilitychange', handleFocusRefresh);
    };
  }, [loadOverview]);

  const merchant = data?.merchant || {};
  const currency = merchant.currency || 'LRD';
  const incomingPayments = data?.incoming_payments || [];
  const paymentHistory = data?.payment_history || [];
  const settlementHistory = data?.settlement_history || [];

  const filteredHistory = paymentHistory.filter((p) => {
    const matchesStatus = !statusFilter || p.status === statusFilter;
    const matchesCategory = !categoryFilter || p.category === categoryFilter;
    const q = searchTerm.trim().toLowerCase();
    const matchesQuery =
      !q ||
      (p.reference || '').toLowerCase().includes(q) ||
      (p.customer_phone || '').toLowerCase().includes(q) ||
      (p.customer_name || '').toLowerCase().includes(q) ||
      (p.category || '').toLowerCase().includes(q) ||
      (p.description || '').toLowerCase().includes(q);
    return matchesStatus && matchesCategory && matchesQuery;
  });

  const navItems = [
    {
      id: 'overview',
      label: 'Merchant Dashboard',
      description: 'POS status, received amount, and recent incoming payments',
      icon: LayoutDashboard,
    },
    {
      id: 'incoming',
      label: 'Incoming Payments',
      description: 'Customer payments awaiting operations confirmation',
      icon: Clock,
      badge: incomingPayments.length,
    },
    {
      id: 'payments',
      label: 'Payment History',
      description: 'Search and filter all incoming merchant payments',
      icon: History,
    },
    {
      id: 'settlements',
      label: 'Settlement History',
      description: 'Simulated settlement batches and payment settlement status',
      icon: Landmark,
      badge: settlementHistory.length,
    },
    {
      id: 'profile',
      label: 'Merchant Profile',
      description: 'Verified merchant identity, business name, and account balances',
      icon: Store,
    },
  ];

  function renderPaymentsTable(rows, emptyTitle, emptyDesc) {
    if (rows.length === 0) {
      return <EmptyState title={emptyTitle} description={emptyDesc} />;
    }

    return (
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Transaction ID</th>
              <th>Customer</th>
              <th>Category</th>
              <th>Amount</th>
              <th>Date</th>
              <th>Time</th>
              <th>Payment Status</th>
              <th>Settlement Status</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => {
              const { date, time } = formatDateParts(p.created_at);
              return (
                <tr key={p.id}>
                  <td className="mono">{p.reference}</td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{p.customer_name || p.customer_phone || 'Customer'}</div>
                    {p.customer_phone && p.customer_phone !== p.customer_name && (
                      <div className="mono" style={{ fontSize: '0.75rem', color: '#64748b' }}>
                        {p.customer_phone}
                      </div>
                    )}
                  </td>
                  <td>
                    <span className={`cat-pill ${p.category === 'FOOD' ? 'food' : 'water'}`}>
                      {p.category === 'FOOD' ? <Utensils size={14} /> : <Droplets size={14} />}
                      {p.category}
                    </span>
                  </td>
                  <td className="tabular-nums" style={{ fontWeight: 600 }}>
                    {formatMoney(p.amount, currency)}
                  </td>
                  <td className="tabular-nums">{date}</td>
                  <td className="tabular-nums">{time}</td>
                  <td>
                    <StatusBadge status={p.status} />
                  </td>
                  <td className="mono">
                    {p.settlement_batch_reference
                      ? p.settlement_batch_reference
                      : p.status === 'LEDGER_POSTED'
                        ? 'Pending Settlement'
                        : 'Not Eligible'}
                  </td>
                  <td style={{ color: p.status === 'FAILED' ? '#b91c1c' : '#475569', fontSize: '0.82rem' }}>
                    {p.status === 'FAILED' && p.failure_reason ? p.failure_reason : p.description || '—'}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    );
  }

  function renderSettlements() {
    if (settlementHistory.length === 0) {
      return (
        <div className="panel-card">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Settlement Batches</h2>
              <p className="panel-subtitle">Simulated merchant payouts</p>
            </div>
          </div>
          <EmptyState
            title="No settlement batches yet"
            description="Operations can create simulated settlement batches for your LEDGER_POSTED payments."
            icon={Landmark}
          />
        </div>
      );
    }

    return settlementHistory.map((batch) => {
      const { date, time } = formatDateParts(batch.created_at);
      return (
        <div key={batch.id} className="panel-card">
          <div className="panel-header">
            <div>
              <div className="inline-actions">
                <h2 className="panel-title mono">{batch.batch_reference}</h2>
                <StatusBadge status={batch.status} />
              </div>
              <p className="panel-subtitle">
                Created {date} at {time} · {batch.transaction_count} transaction(s) · {batch.notes}
              </p>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '0.76rem', color: '#64748b', fontWeight: 600 }}>BATCH AMOUNT</div>
              <div className="tabular-nums" style={{ fontSize: '1.25rem', fontWeight: 700, color: '#059669' }}>
                {formatMoney(batch.total_amount, currency)}
              </div>
            </div>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Payment Reference</th>
                  <th>Customer</th>
                  <th>Category</th>
                  <th>Amount</th>
                  <th>Payment Date</th>
                </tr>
              </thead>
              <tbody>
                {batch.transactions.map((tx) => {
                  const txDt = formatDateParts(tx.payment_created_at);
                  return (
                    <tr key={tx.id}>
                      <td className="mono">{tx.payment_reference}</td>
                      <td>{tx.customer_phone || 'Customer'}</td>
                      <td>{tx.category}</td>
                      <td className="tabular-nums" style={{ fontWeight: 600 }}>
                        {formatMoney(tx.amount, currency)}
                      </td>
                      <td className="tabular-nums">{txDt.date}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      );
    });
  }

  function renderProfile() {
    const joined = formatDateParts(merchant.created_at);
    const items = [
      { label: 'Business Name', value: merchant.business_name || '—' },
      { label: 'Merchant ID', value: merchant.merchant_id || '—', mono: true },
      { label: 'Account Username', value: merchant.username || '—', mono: true },
      { label: 'Account Owner / Contact', value: merchant.owner_name || '—' },
      { label: 'Account Status', value: merchant.account_status || merchant.pos_status || '—', badge: true },
      { label: 'Account Currency', value: currency },
      { label: 'Registered On', value: `${joined.date} ${joined.time}` },
      {
        label: 'Total Amount Received',
        value: formatMoney(merchant.total_received_amount ?? merchant.payable_balance, currency),
      },
      { label: 'Payable Balance', value: formatMoney(merchant.payable_balance, currency) },
      { label: 'Unsettled Payable Balance', value: formatMoney(merchant.unsettled_payable_balance, currency) },
    ];

    return (
      <div className="panel-card">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Merchant Profile &amp; Account Summary</h2>
            <p className="panel-subtitle">
              Authenticated merchant identity and live PostgreSQL financial totals
            </p>
          </div>
          <StatusBadge status={merchant.account_status || merchant.pos_status || 'ACTIVE'} />
        </div>
        <div className="panel-body">
          <div className="profile-grid">
            {items.map((item) => (
              <div key={item.label} className="profile-item">
                <div className="profile-item-label">{item.label}</div>
                <div className={`profile-item-value ${item.mono ? 'mono' : ''}`}>
                  {item.badge ? <StatusBadge status={item.value} /> : item.value}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <DashboardLayout
      portalTitle="Merchant Portal"
      portalSubtitle={merchant.business_name || 'Merchant Account'}
      navItems={navItems}
      activeTab={activeTab}
      onTabChange={setActiveTab}
      onRefresh={() => loadOverview(true)}
      refreshing={refreshing}
    >
      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      {loading ? (
        <div className="loading-screen">
          <Loader2 size={28} className="spin" />
          <span>Loading merchant dashboard...</span>
        </div>
      ) : !data && error ? (
        <div className="panel-card">
          <div className="panel-body">
            <EmptyState
              title="Unable to load Merchant Portal"
              description={error}
              icon={AlertCircle}
            />
            <div style={{ textAlign: 'center', marginBottom: 12 }}>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => {
                  setLoading(true);
                  void loadOverview(true);
                }}
              >
                Retry Loading Dashboard
              </button>
            </div>
          </div>
        </div>
      ) : (
        <>
          <div className="hero-banner">
            <div>
              <div className="hero-banner-kicker">Merchant Account &amp; POS</div>
              <h2 className="hero-banner-title">{merchant.business_name || 'Merchant Business'}</h2>
              <div className="hero-banner-meta inline-actions" style={{ marginTop: 8 }}>
                <span>
                  Merchant ID: <span className="mono">{merchant.merchant_id || '—'}</span>
                </span>
                <StatusBadge status={merchant.pos_status || 'ACTIVE'} />
                <span
                  className="badge"
                  style={{
                    background: 'rgba(255,255,255,0.12)',
                    color: '#e2e8f0',
                    borderColor: 'rgba(255,255,255,0.18)',
                  }}
                >
                  <Radio size={12} />
                  Auto-sync: 5s
                </span>
              </div>
            </div>
            <div className="hero-balance-box">
              <div className="hero-balance-label">Total Amount Received</div>
              <div className="hero-balance-value tabular-nums">
                {formatMoney(merchant.total_received_amount ?? merchant.payable_balance, currency)}
              </div>
              <div style={{ fontSize: '0.76rem', color: '#cbd5e1', marginTop: 4 }}>
                Payable Balance: {formatMoney(merchant.payable_balance, currency)}
              </div>
            </div>
          </div>

          <div className="stats-grid">
            <StatCard
              label="Total Amount Received"
              value={formatMoney(merchant.total_received_amount ?? merchant.payable_balance, currency)}
              subtitle={`Payable balance: ${formatMoney(merchant.payable_balance, currency)}`}
              icon={Wallet}
              iconBg="#ecfdf5"
              iconColor="#059669"
              accent="green"
            />
            <StatCard
              label="Successful Payments"
              value={String(merchant.successful_payment_count ?? merchant.posted_count ?? 0)}
              subtitle={`${merchant.total_incoming_count ?? paymentHistory.length} total transactions`}
              icon={CheckCircle2}
              iconBg="#eff6ff"
              iconColor="#2563eb"
              accent="blue"
            />
            <StatCard
              label="Pending Payments"
              value={String(merchant.pending_count ?? 0)}
              subtitle={`${formatMoney(merchant.pending_incoming_amount, currency)} awaiting admin`}
              icon={Clock}
              iconBg="#fffbeb"
              iconColor="#d97706"
              accent="amber"
            />
            <StatCard
              label="Failed Payments"
              value={String(merchant.failed_count ?? 0)}
              subtitle={`${formatMoney(merchant.failed_amount, currency)} not credited`}
              icon={XCircle}
              iconBg="#fef2f2"
              iconColor="#dc2626"
              accent="rose"
            />
            <StatCard
              label="Simulated Settled"
              value={formatMoney(merchant.settled_simulated_total, currency)}
              subtitle={`${merchant.settlement_batch_count ?? 0} batch(es) · Unsettled: ${formatMoney(merchant.unsettled_payable_balance, currency)}`}
              icon={Landmark}
              iconBg="#eef2ff"
              iconColor="#4f46e5"
              accent="indigo"
            />
          </div>

          {activeTab === 'overview' && (
            <>
              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Incoming Customer Payments (Pending Confirmation)</h2>
                    <p className="panel-subtitle">
                      Auto-refreshes every 5 seconds when Admin processes payment results
                    </p>
                  </div>
                </div>
                {renderPaymentsTable(
                  incomingPayments,
                  'No incoming pending payments',
                  'New customer payments appear here before Operations processes them.'
                )}
              </div>

              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Recent Transactions</h2>
                    <p className="panel-subtitle">Latest customer transactions for {merchant.business_name}</p>
                  </div>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={() => setActiveTab('payments')}
                  >
                    View All ({paymentHistory.length})
                  </button>
                </div>
                {renderPaymentsTable(
                  paymentHistory.slice(0, 6),
                  'No payment history yet',
                  'Customer payments will appear here.'
                )}
              </div>
            </>
          )}

          {activeTab === 'incoming' && (
            <div className="panel-card">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Incoming Customer Payments</h2>
                  <p className="panel-subtitle">Payments currently in PROVIDER_PENDING status</p>
                </div>
              </div>
              {renderPaymentsTable(
                incomingPayments,
                'No pending incoming payments',
                'All incoming customer payments have been processed.'
              )}
            </div>
          )}

          {activeTab === 'payments' && (
            <div className="panel-card">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Complete Payment History</h2>
                  <p className="panel-subtitle">All payments received by {merchant.business_name}</p>
                </div>
                <div className="filter-bar">
                  <div className="search-input-wrap">
                    <Search size={15} />
                    <input
                      type="text"
                      className="form-control"
                      placeholder="Search ID, customer, notes..."
                      value={searchTerm}
                      onChange={(e) => setSearchTerm(e.target.value)}
                    />
                  </div>
                  <select
                    className="form-control"
                    style={{ width: 150 }}
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                  >
                    <option value="">All Categories</option>
                    <option value="FOOD">FOOD</option>
                    <option value="WATER">WATER</option>
                  </select>
                  <select
                    className="form-control"
                    style={{ width: 190 }}
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                  >
                    <option value="">All Statuses</option>
                    <option value="PROVIDER_PENDING">PROVIDER_PENDING</option>
                    <option value="LEDGER_POSTED">LEDGER_POSTED</option>
                    <option value="FAILED">FAILED</option>
                  </select>
                </div>
              </div>
              {renderPaymentsTable(
                filteredHistory,
                'No matching payment records',
                'Adjust your search, category, or status filter.'
              )}
            </div>
          )}

          {activeTab === 'settlements' && renderSettlements()}
          {activeTab === 'profile' && renderProfile()}
        </>
      )}
    </DashboardLayout>
  );
}
