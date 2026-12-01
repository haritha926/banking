import React, { useCallback, useEffect, useState } from 'react';
import {
  Clock,
  Droplets,
  History,
  Landmark,
  LayoutDashboard,
  Loader2,
  Radio,
  Receipt,
  Search,
  Utensils,
  Wallet,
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

  const loadOverview = useCallback(async (isRefresh = false, silent = false) => {
    if (isRefresh && !silent) {
      setRefreshing(true);
    }

    try {
      const res = await merchantApi.getOverview();
      setData(res.data);
      setError('');
    } catch (err) {
      if (!silent) {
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

  // Automatic polling every 5s so Admin payment updates appear live
  useEffect(() => {
    const timer = setInterval(() => {
      void loadOverview(true, true);
    }, 5000);
    return () => clearInterval(timer);
  }, [loadOverview]);

  const merchant = data?.merchant || {};
  const incomingPayments = data?.incoming_payments || [];
  const paymentHistory = data?.payment_history || [];
  const settlementHistory = data?.settlement_history || [];

  const filteredHistory = paymentHistory.filter((p) => {
    const matchesStatus = !statusFilter || p.status === statusFilter;
    const q = searchTerm.trim().toLowerCase();
    const matchesQuery =
      !q ||
      p.reference.toLowerCase().includes(q) ||
      (p.customer_phone || '').toLowerCase().includes(q) ||
      p.category.toLowerCase().includes(q);
    return matchesStatus && matchesQuery;
  });

  const navItems = [
    {
      id: 'overview',
      label: 'Merchant Dashboard',
      description: 'POS status, payable balance, and recent incoming payments',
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
      description: 'Search and filter all incoming payments',
      icon: History,
    },
    {
      id: 'settlements',
      label: 'Settlement History',
      description: 'Simulated settlement batches and payment settlement status',
      icon: Landmark,
      badge: settlementHistory.length,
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
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => {
              const { date, time } = formatDateParts(p.created_at);
              return (
                <tr key={p.id}>
                  <td className="mono">{p.reference}</td>
                  <td>{p.customer_phone || p.customer_name}</td>
                  <td>
                    <span className={`cat-pill ${p.category === 'FOOD' ? 'food' : 'water'}`}>
                      {p.category === 'FOOD' ? <Utensils size={14} /> : <Droplets size={14} />}
                      {p.category}
                    </span>
                  </td>
                  <td className="tabular-nums" style={{ fontWeight: 600 }}>
                    {formatMoney(p.amount)}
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
                {formatMoney(batch.total_amount)}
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
                        {formatMoney(tx.amount)}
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
      ) : (
        <>
          <div className="hero-banner">
            <div>
              <div className="hero-banner-kicker">Merchant Account &amp; POS</div>
              <h2 className="hero-banner-title">{merchant.business_name}</h2>
              <div className="hero-banner-meta inline-actions" style={{ marginTop: 8 }}>
                <span>
                  Merchant ID: <span className="mono">{merchant.merchant_id}</span>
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
              <div className="hero-balance-label">Total Payable Balance</div>
              <div className="hero-balance-value tabular-nums">
                {formatMoney(merchant.payable_balance)}
              </div>
            </div>
          </div>

          <div className="stats-grid">
            <StatCard
              label="Total Payable Balance"
              value={formatMoney(merchant.payable_balance)}
              subtitle="Increases only on LEDGER_POSTED"
              icon={Wallet}
              iconBg="#ecfdf5"
              iconColor="#059669"
              accent="green"
            />
            <StatCard
              label="Total Incoming Payments"
              value={String(merchant.total_incoming_count ?? paymentHistory.length)}
              subtitle={`${merchant.posted_count ?? 0} successful / ${merchant.failed_count ?? 0} failed`}
              icon={Receipt}
              iconBg="#eff6ff"
              iconColor="#2563eb"
              accent="blue"
            />
            <StatCard
              label="Pending Payments"
              value={String(merchant.pending_count ?? 0)}
              subtitle={`${formatMoney(merchant.pending_incoming_amount)} awaiting admin`}
              icon={Clock}
              iconBg="#fffbeb"
              iconColor="#d97706"
              accent="amber"
            />
            <StatCard
              label="Simulated Settled"
              value={formatMoney(merchant.settled_simulated_total)}
              subtitle={`${merchant.settlement_batch_count ?? 0} batch(es) · Unsettled: ${formatMoney(merchant.unsettled_payable_balance)}`}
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
                    <p className="panel-subtitle">Latest customer transactions for your merchant account</p>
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
                      placeholder="Search ID, customer, category..."
                      value={searchTerm}
                      onChange={(e) => setSearchTerm(e.target.value)}
                    />
                  </div>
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
                'Adjust your search or status filter.'
              )}
            </div>
          )}

          {activeTab === 'settlements' && renderSettlements()}
        </>
      )}
    </DashboardLayout>
  );
}
