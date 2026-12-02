import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Clock,
  CreditCard,
  Landmark,
  LayoutDashboard,
  Loader2,
  PlusCircle,
  Scale,
  Search,
  ShieldCheck,
  Store,
  Users,
  XCircle,
} from 'lucide-react';
import AlertBanner from '../components/AlertBanner';
import ConfirmModal from '../components/ConfirmModal';
import DashboardLayout from '../components/DashboardLayout';
import EmptyState from '../components/EmptyState';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import { adminApi, extractApiError } from '../services/api';
import { formatDateParts, formatMoney } from '../services/formatters';

export default function AdminDashboard() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [stats, setStats] = useState(null);
  const [pendingPayments, setPendingPayments] = useState([]);
  const [allPayments, setAllPayments] = useState([]);
  const [paymentStatusFilter, setPaymentStatusFilter] = useState('');
  const [paymentCategoryFilter, setPaymentCategoryFilter] = useState('');
  const [paymentSearch, setPaymentSearch] = useState('');

  const [ledgerData, setLedgerData] = useState({ entries: [], summary: {} });
  const [ledgerSearch, setLedgerSearch] = useState('');

  const [eligibleData, setEligibleData] = useState({ eligible_payments: [], merchants: [] });
  const [selectedSettlementMerchant, setSelectedSettlementMerchant] = useState('');
  const [batches, setBatches] = useState([]);
  const [accountsData, setAccountsData] = useState({ customers: [], merchants: [] });
  const [accountSearch, setAccountSearch] = useState('');
  const [accountTypeFilter, setAccountTypeFilter] = useState('ALL');
  const [accountStatusFilter, setAccountStatusFilter] = useState('');
  const [rechargesData, setRechargesData] = useState({ recharges: [], summary: {} });
  const [rechargeSearch, setRechargeSearch] = useState('');
  const [rechargeStatusFilter, setRechargeStatusFilter] = useState('');
  const [reconciliation, setReconciliation] = useState(null);
  const [savingRecon, setSavingRecon] = useState(false);

  const [processingId, setProcessingId] = useState(null);
  const [failureReasons, setFailureReasons] = useState({});
  const [selectedPaymentIds, setSelectedPaymentIds] = useState([]);
  const [settlementNotes, setSettlementNotes] = useState('');
  const [creatingBatch, setCreatingBatch] = useState(false);
  const [confirmState, setConfirmState] = useState({ open: false, type: '', payload: null });
  const [alert, setAlert] = useState({ type: '', message: '' });

  const loadAll = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    }

    try {
      const [dashRes, pendingRes, allPayRes, ledgerRes, eligRes, batchRes, reconRes, accRes, rchRes] =
        await Promise.all([
          adminApi.getDashboard(),
          adminApi.getPayments('PROVIDER_PENDING'),
          adminApi.getPayments(''),
          adminApi.getLedger(),
          adminApi.getEligibleSettlements(),
          adminApi.getSettlements(),
          adminApi.getReconciliation(),
          adminApi.getAccounts(),
          adminApi.getRecharges(),
        ]);

      setStats(dashRes.data.stats);
      setPendingPayments(pendingRes.data.payments || []);
      setAllPayments(allPayRes.data.payments || []);
      setLedgerData(ledgerRes.data);
      setEligibleData(eligRes.data);
      setSelectedSettlementMerchant((prev) => {
        const merchants = eligRes.data.merchants || [];
        if (prev && merchants.some((m) => m.merchant_id === prev)) {
          return prev;
        }
        const firstEligibleMerchant = eligRes.data.eligible_payments?.[0]?.merchant_id;
        return firstEligibleMerchant || merchants[0]?.merchant_id || '';
      });
      setBatches(batchRes.data.batches || []);
      setReconciliation(reconRes.data.reconciliation);
      setAccountsData({
        customers: accRes.data.customers || [],
        merchants: accRes.data.merchants || [],
      });
      setRechargesData({
        recharges: rchRes.data.recharges || [],
        summary: rchRes.data.summary || {},
      });
      setSelectedPaymentIds([]);
    } catch (err) {
      setAlert({
        type: 'error',
        message: extractApiError(err, 'Failed to load operations dashboard data.'),
      });
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadAll(false);
  }, [loadAll]);

  useEffect(() => {
    const handleFocusRefresh = () => {
      if (document.visibilityState === 'visible') {
        void loadAll(true);
      }
    };
    window.addEventListener('focus', handleFocusRefresh);
    return () => window.removeEventListener('focus', handleFocusRefresh);
  }, [loadAll]);

  function openPaymentConfirm(payment, outcome) {
    setConfirmState({
      open: true,
      type: 'PROCESS_PAYMENT',
      payload: { payment, outcome },
    });
  }

  function openSettlementConfirm(e) {
    e.preventDefault();
    setAlert({ type: '', message: '' });

    if (selectedPaymentIds.length === 0) {
      setAlert({
        type: 'error',
        message: 'Select at least one eligible LEDGER_POSTED payment to include in the settlement batch.',
      });
      return;
    }

    setConfirmState({
      open: true,
      type: 'CREATE_SETTLEMENT',
      payload: { paymentIds: selectedPaymentIds },
    });
  }

  async function handleModalConfirm() {
    if (confirmState.type === 'PROCESS_PAYMENT') {
      const { payment, outcome } = confirmState.payload;
      setAlert({ type: '', message: '' });
      setProcessingId(payment.id);

      try {
        const res = await adminApi.processPayment(payment.id, {
          outcome,
          failure_reason: outcome === 'FAILED' ? failureReasons[payment.id] || '' : '',
        });
        setAlert({
          type: outcome === 'SUCCESS' ? 'success' : 'info',
          message: res.data.message,
        });
        setConfirmState({ open: false, type: '', payload: null });
        await loadAll(true);
      } catch (err) {
        setConfirmState({ open: false, type: '', payload: null });
        setAlert({
          type: 'error',
          message: extractApiError(err, 'Could not process payment.'),
        });
      } finally {
        setProcessingId(null);
      }
      return;
    }

    if (confirmState.type === 'CREATE_SETTLEMENT') {
      setCreatingBatch(true);
      try {
        const res = await adminApi.createSettlement({
          merchant_id: selectedSettlementMerchant,
          payment_ids: selectedPaymentIds,
          notes: settlementNotes.trim(),
        });
        setAlert({
          type: 'success',
          message: res.data.message,
        });
        setSettlementNotes('');
        setSelectedPaymentIds([]);
        setConfirmState({ open: false, type: '', payload: null });
        await loadAll(true);
      } catch (err) {
        setConfirmState({ open: false, type: '', payload: null });
        setAlert({
          type: 'error',
          message: extractApiError(err, 'Failed to create settlement batch.'),
        });
      } finally {
        setCreatingBatch(false);
      }
    }
  }

  async function handleRunAndRecordReconciliation() {
    setSavingRecon(true);
    setAlert({ type: '', message: '' });
    try {
      const res = await adminApi.runReconciliation();
      setReconciliation(res.data.reconciliation);
      setAlert({
        type: res.data.reconciliation.all_checks_passed ? 'success' : 'error',
        message: res.data.message,
      });
    } catch (err) {
      setAlert({
        type: 'error',
        message: extractApiError(err, 'Failed to run reconciliation.'),
      });
    } finally {
      setSavingRecon(false);
    }
  }

  const merchantEligiblePayments = selectedSettlementMerchant
    ? eligibleData.eligible_payments.filter((p) => p.merchant_id === selectedSettlementMerchant)
    : [];

  function handleSettlementMerchantChange(nextMerchantId) {
    setSelectedSettlementMerchant(nextMerchantId);
    setSelectedPaymentIds([]);
  }

  function togglePaymentSelection(id) {
    const target = merchantEligiblePayments.find((p) => p.id === id);
    if (!target) return;
    setSelectedPaymentIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  }

  function toggleSelectAllEligible() {
    const allIds = merchantEligiblePayments.map((p) => p.id);
    if (allIds.length > 0 && selectedPaymentIds.length === allIds.length) {
      setSelectedPaymentIds([]);
    } else {
      setSelectedPaymentIds(allIds);
    }
  }

  const navItems = [
    {
      id: 'dashboard',
      label: 'Dashboard',
      description: 'Real-time customers, merchants, wallet, ledger, and settlement metrics',
      icon: LayoutDashboard,
    },
    {
      id: 'pending',
      label: 'Pending Payments',
      description: 'Simulate SUCCESS or FAILED callbacks for PROVIDER_PENDING payments',
      icon: Clock,
      badge: pendingPayments.length,
    },
    {
      id: 'payments',
      label: 'All Payments',
      description: 'Search and filter transaction logs across all statuses',
      icon: CreditCard,
    },
    {
      id: 'ledger',
      label: 'Ledger Inspector',
      description: 'Double-entry debit & credit journal and balance verification',
      icon: BookOpen,
    },
    {
      id: 'settlements',
      label: 'Settlements',
      description: 'Create simulated settlement batches & view history',
      icon: Landmark,
      badge: eligibleData.eligible_payments.length,
    },
    {
      id: 'reconciliation',
      label: 'Reconciliation',
      description: 'Verify and record accounting & settlement consistency',
      icon: Scale,
    },
    {
      id: 'accounts',
      label: 'Customers & Merchants',
      description: 'Monitor registered customer wallets and merchant payable accounts',
      icon: Users,
      badge: accountsData.customers.length + accountsData.merchants.length,
    },
    {
      id: 'recharges',
      label: 'Wallet Recharges',
      description: 'Audit customer wallet recharge orders and gateway verification status',
      icon: PlusCircle,
      badge: rechargesData.recharges.length,
    },
  ];

  const filteredPayments = allPayments.filter((p) => {
    const matchesStatus = !paymentStatusFilter || p.status === paymentStatusFilter;
    const matchesCategory = !paymentCategoryFilter || p.category === paymentCategoryFilter;
    const q = paymentSearch.trim().toLowerCase();
    const matchesQuery =
      !q ||
      p.reference.toLowerCase().includes(q) ||
      (p.customer_phone || '').toLowerCase().includes(q) ||
      (p.customer_name || '').toLowerCase().includes(q) ||
      p.merchant_name.toLowerCase().includes(q) ||
      p.merchant_id.toLowerCase().includes(q);
    return matchesStatus && matchesCategory && matchesQuery;
  });

  const filteredLedgerEntries = ledgerData.entries.filter((entry) => {
    const q = ledgerSearch.trim().toLowerCase();
    if (!q) return true;
    return (
      entry.payment_reference.toLowerCase().includes(q) ||
      entry.account_type.toLowerCase().includes(q) ||
      entry.account_reference.toLowerCase().includes(q) ||
      entry.description.toLowerCase().includes(q)
    );
  });

  const selectedTotal = merchantEligiblePayments
    .filter((p) => selectedPaymentIds.includes(p.id))
    .reduce((sum, p) => sum + Number(p.amount), 0);

  const filteredCustomers = accountsData.customers.filter((c) => {
    const matchesStatus = !accountStatusFilter || c.status === accountStatusFilter;
    const q = accountSearch.trim().toLowerCase();
    const matchesQuery =
      !q ||
      c.username.toLowerCase().includes(q) ||
      c.full_name.toLowerCase().includes(q) ||
      (c.phone || '').toLowerCase().includes(q);
    return matchesStatus && matchesQuery;
  });

  const filteredMerchants = accountsData.merchants.filter((m) => {
    const matchesStatus = !accountStatusFilter || m.status === accountStatusFilter;
    const q = accountSearch.trim().toLowerCase();
    const matchesQuery =
      !q ||
      m.merchant_name.toLowerCase().includes(q) ||
      m.merchant_id.toLowerCase().includes(q) ||
      m.username.toLowerCase().includes(q);
    return matchesStatus && matchesQuery;
  });

  const filteredRecharges = rechargesData.recharges.filter((r) => {
    const matchesStatus = !rechargeStatusFilter || r.status === rechargeStatusFilter;
    const q = rechargeSearch.trim().toLowerCase();
    const matchesQuery =
      !q ||
      r.reference.toLowerCase().includes(q) ||
      r.gateway_order_id.toLowerCase().includes(q) ||
      (r.gateway_payment_id || '').toLowerCase().includes(q) ||
      (r.customer_phone || '').toLowerCase().includes(q) ||
      (r.customer_name || '').toLowerCase().includes(q);
    return matchesStatus && matchesQuery;
  });

  function renderPendingTable() {
    if (pendingPayments.length === 0) {
      return (
        <EmptyState
          title="No pending payments"
          description="All customer payments have been processed."
          icon={CheckCircle2}
        />
      );
    }

    return (
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Transaction ID</th>
              <th>Customer</th>
              <th>Merchant</th>
              <th>Category</th>
              <th>Amount</th>
              <th>Created</th>
              <th>Failure Note (if failing)</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {pendingPayments.map((p) => {
              const { date, time } = formatDateParts(p.created_at);
              const isBusy = processingId === p.id;
              return (
                <tr key={p.id}>
                  <td className="mono">{p.reference}</td>
                  <td>{p.customer_phone || p.customer_name}</td>
                  <td>{p.merchant_id}</td>
                  <td>{p.category}</td>
                  <td className="tabular-nums" style={{ fontWeight: 700 }}>
                    {formatMoney(p.amount)}
                  </td>
                  <td className="tabular-nums">
                    <div>{date}</div>
                    <div style={{ fontSize: '0.76rem', color: '#64748b' }}>{time}</div>
                  </td>
                  <td>
                    <input
                      type="text"
                      className="form-control"
                      style={{ minWidth: 160, padding: '6px 10px', fontSize: '0.82rem' }}
                      placeholder="Optional failure reason"
                      value={failureReasons[p.id] || ''}
                      onChange={(e) =>
                        setFailureReasons((prev) => ({ ...prev, [p.id]: e.target.value }))
                      }
                      disabled={isBusy}
                    />
                  </td>
                  <td>
                    <div className="inline-actions">
                      <button
                        type="button"
                        className="btn btn-success btn-sm"
                        disabled={isBusy}
                        onClick={() => openPaymentConfirm(p, 'SUCCESS')}
                      >
                        <CheckCircle2 size={14} />
                        {isBusy ? 'Working...' : 'Simulate Success'}
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        disabled={isBusy}
                        onClick={() => openPaymentConfirm(p, 'FAILED')}
                      >
                        <XCircle size={14} />
                        Simulate Fail
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    );
  }

  const modalProps = (() => {
    if (!confirmState.open) return {};
    if (confirmState.type === 'PROCESS_PAYMENT') {
      const { payment, outcome } = confirmState.payload;
      const isSuccess = outcome === 'SUCCESS';
      return {
        title: isSuccess ? 'Confirm Payment Success Simulation' : 'Confirm Payment Failure Simulation',
        message: isSuccess
          ? 'Approving will mark the payment LEDGER_POSTED, debit the customer wallet, credit the merchant payable balance, and create balanced DEBIT/CREDIT ledger entries.'
          : 'Failing will mark the payment FAILED with zero wallet debit, zero merchant credit, and no ledger postings.',
        details: [
          { label: 'Transaction ID', value: payment.reference },
          { label: 'Customer', value: payment.customer_phone || payment.customer_name },
          { label: 'Merchant', value: payment.merchant_name },
          { label: 'Amount', value: formatMoney(payment.amount) },
        ],
        confirmLabel: isSuccess ? 'Post to Ledger (SUCCESS)' : 'Mark as FAILED',
        confirmVariant: isSuccess ? 'success' : 'danger',
        busy: processingId === payment.id,
      };
    }
    return {
      title: 'Confirm Simulated Settlement Batch',
      message:
        'This creates a SETTLEMENT_SIMULATED_ONLY batch in PostgreSQL. No real bank transfer will be performed.',
      details: [
        { label: 'Merchant', value: selectedSettlementMerchant || '—' },
        { label: 'Selected Transactions', value: String(selectedPaymentIds.length) },
        { label: 'Total Settlement Amount', value: formatMoney(selectedTotal) },
        { label: 'Batch Status', value: 'SETTLEMENT_SIMULATED_ONLY' },
      ],
      confirmLabel: 'Create Simulated Batch',
      confirmVariant: 'primary',
      busy: creatingBatch,
    };
  })();

  return (
    <DashboardLayout
      portalTitle="Admin & Operations"
      portalSubtitle="Settlement Simulator"
      navItems={navItems}
      activeTab={activeTab}
      onTabChange={setActiveTab}
      onRefresh={() => loadAll(true)}
      refreshing={refreshing}
    >
      <AlertBanner
        type={alert.type}
        message={alert.message}
        onClose={() => setAlert({ type: '', message: '' })}
      />

      {loading ? (
        <div className="loading-screen">
          <Loader2 size={28} className="spin" />
          <span>Loading operations console...</span>
        </div>
      ) : (
        <>
          {activeTab === 'dashboard' && stats && (
            <>
              <div className="hero-banner">
                <div>
                  <div className="hero-banner-kicker">Operations &amp; Clearing Console</div>
                  <h2 className="hero-banner-title">Platform Settlement &amp; Ledger Overview</h2>
                  <p className="hero-banner-meta">
                    {stats.total_customers} Customer(s) · {stats.total_merchants} Merchant(s) ·{' '}
                    {stats.pending_count} Pending Approval(s)
                  </p>
                </div>
                <div className="hero-balance-box">
                  <div className="hero-balance-label">Total Payment Volume</div>
                  <div className="hero-balance-value tabular-nums">
                    {formatMoney(stats.total_payment_volume)}
                  </div>
                </div>
              </div>

              <div className="stats-grid">
                <StatCard
                  label="Total Customers"
                  value={String(stats.total_customers)}
                  subtitle={`Wallets Total: ${formatMoney(stats.total_wallet_balance)}`}
                  icon={Users}
                  iconBg="#eff6ff"
                  iconColor="#2563eb"
                  accent="blue"
                />
                <StatCard
                  label="Total Merchants"
                  value={String(stats.total_merchants)}
                  subtitle={`Payable Total: ${formatMoney(stats.total_merchant_payable)}`}
                  icon={Store}
                  iconBg="#ecfdf5"
                  iconColor="#059669"
                  accent="green"
                />
                <StatCard
                  label="Total Transactions"
                  value={String(stats.total_transactions)}
                  subtitle={`Total Volume: ${formatMoney(stats.total_payment_volume)}`}
                  icon={CreditCard}
                  iconBg="#eef2ff"
                  iconColor="#4f46e5"
                  accent="indigo"
                />
                <StatCard
                  label="Ledger Status"
                  value={stats.ledger_status}
                  subtitle={`Debits ${formatMoney(stats.total_debits)} / Credits ${formatMoney(stats.total_credits)}`}
                  icon={Scale}
                  iconBg={stats.is_ledger_balanced ? '#ecfdf5' : '#fef2f2'}
                  iconColor={stats.is_ledger_balanced ? '#059669' : '#dc2626'}
                  accent={stats.is_ledger_balanced ? 'green' : 'rose'}
                />
              </div>

              <div className="stats-grid">
                <StatCard
                  label="Successful Transactions"
                  value={String(stats.successful_payment_count ?? stats.posted_count ?? 0)}
                  subtitle={`${formatMoney(stats.posted_amount)} LEDGER_POSTED`}
                  icon={CheckCircle2}
                  iconBg="#ecfdf5"
                  iconColor="#059669"
                  accent="green"
                />
                <StatCard
                  label="Pending Transactions"
                  value={String(stats.pending_count)}
                  subtitle={`${formatMoney(stats.pending_amount)} PROVIDER_PENDING`}
                  icon={Clock}
                  iconBg="#fffbeb"
                  iconColor="#d97706"
                  accent="amber"
                />
                <StatCard
                  label="Failed Transactions"
                  value={String(stats.failed_count)}
                  subtitle={`${formatMoney(stats.failed_amount)} FAILED`}
                  icon={AlertCircle}
                  iconBg="#fef2f2"
                  iconColor="#dc2626"
                  accent="rose"
                />
                <StatCard
                  label="Settlement Summary"
                  value={formatMoney(stats.total_settled_amount)}
                  subtitle={`${stats.settlement_batch_count} batch(es) · Unsettled: ${formatMoney(stats.unsettled_amount)}`}
                  icon={Landmark}
                  iconBg="#eff6ff"
                  iconColor="#2563eb"
                  accent="blue"
                />
              </div>

              {stats.total_transactions > 0 && (
                <div className="panel-card">
                  <div className="panel-header">
                    <div>
                      <h2 className="panel-title">Transaction Lifecycle Distribution</h2>
                      <p className="panel-subtitle">
                        Live split across LEDGER_POSTED, PROVIDER_PENDING, and FAILED payments
                      </p>
                    </div>
                    <span className="badge badge-neutral tabular-nums">
                      {stats.total_transactions} Total
                    </span>
                  </div>
                  <div className="panel-body">
                    <div className="mix-bar">
                      <div
                        className="mix-seg-success"
                        style={{ width: `${(stats.posted_count / stats.total_transactions) * 100}%` }}
                        title={`Posted: ${stats.posted_count}`}
                      />
                      <div
                        className="mix-seg-pending"
                        style={{ width: `${(stats.pending_count / stats.total_transactions) * 100}%` }}
                        title={`Pending: ${stats.pending_count}`}
                      />
                      <div
                        className="mix-seg-failed"
                        style={{ width: `${(stats.failed_count / stats.total_transactions) * 100}%` }}
                        title={`Failed: ${stats.failed_count}`}
                      />
                    </div>
                    <div className="mix-legend">
                      <span>
                        <span className="mix-dot" style={{ background: '#059669' }} />
                        LEDGER_POSTED ({stats.posted_count})
                      </span>
                      <span>
                        <span className="mix-dot" style={{ background: '#d97706' }} />
                        PROVIDER_PENDING ({stats.pending_count})
                      </span>
                      <span>
                        <span className="mix-dot" style={{ background: '#dc2626' }} />
                        FAILED ({stats.failed_count})
                      </span>
                    </div>
                  </div>
                </div>
              )}

              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Pending Payments Queue</h2>
                    <p className="panel-subtitle">
                      Simulate payment callback as SUCCESS (LEDGER_POSTED) or FAILED
                    </p>
                  </div>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={() => setActiveTab('pending')}
                  >
                    Open Full Queue
                  </button>
                </div>
                {renderPendingTable()}
              </div>
            </>
          )}

          {activeTab === 'pending' && (
            <div className="panel-card">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Pending Payments ({pendingPayments.length})</h2>
                  <p className="panel-subtitle">
                    Payments in PROVIDER_PENDING status can be processed once as SUCCESS or FAILED
                  </p>
                </div>
              </div>
              {renderPendingTable()}
            </div>
          )}

          {activeTab === 'payments' && (
            <div className="panel-card">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Transaction Management ({filteredPayments.length})</h2>
                  <p className="panel-subtitle">Search and filter all customer transactions</p>
                </div>
                <div className="filter-bar">
                  <div className="search-input-wrap">
                    <Search size={15} />
                    <input
                      type="text"
                      className="form-control"
                      placeholder="Search ID, customer, merchant..."
                      value={paymentSearch}
                      onChange={(e) => setPaymentSearch(e.target.value)}
                    />
                  </div>
                  <select
                    className="form-control"
                    style={{ width: 150 }}
                    value={paymentCategoryFilter}
                    onChange={(e) => setPaymentCategoryFilter(e.target.value)}
                  >
                    <option value="">All Categories</option>
                    <option value="FOOD">FOOD</option>
                    <option value="WATER">WATER</option>
                  </select>
                  <select
                    className="form-control"
                    style={{ width: 190 }}
                    value={paymentStatusFilter}
                    onChange={(e) => setPaymentStatusFilter(e.target.value)}
                  >
                    <option value="">All Statuses</option>
                    <option value="PROVIDER_PENDING">PROVIDER_PENDING</option>
                    <option value="LEDGER_POSTED">LEDGER_POSTED</option>
                    <option value="FAILED">FAILED</option>
                  </select>
                </div>
              </div>
              {filteredPayments.length === 0 ? (
                <EmptyState title="No payments match filter" description="Try changing your search or filters." />
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Transaction ID</th>
                        <th>Customer</th>
                        <th>Merchant</th>
                        <th>Category</th>
                        <th>Amount</th>
                        <th>Status</th>
                        <th>Settlement Batch</th>
                        <th>Date &amp; Time</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredPayments.map((p) => {
                        const { date, time } = formatDateParts(p.created_at);
                        return (
                          <tr key={p.id}>
                            <td className="mono">{p.reference}</td>
                            <td>
                              <div>{p.customer_name}</div>
                              <div className="mono" style={{ fontSize: '0.76rem', color: '#64748b' }}>
                                {p.customer_phone}
                              </div>
                            </td>
                            <td>{p.merchant_name}</td>
                            <td>{p.category}</td>
                            <td className="tabular-nums" style={{ fontWeight: 600 }}>
                              {formatMoney(p.amount)}
                            </td>
                            <td>
                              <StatusBadge status={p.status} />
                            </td>
                            <td className="mono">{p.settlement_batch_reference || '—'}</td>
                            <td className="tabular-nums">
                              {date} {time}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {activeTab === 'ledger' && (
            <div className="panel-card">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Double-Entry Ledger Inspector</h2>
                  <p className="panel-subtitle">
                    Balanced DEBIT and CREDIT postings for every LEDGER_POSTED payment
                  </p>
                </div>
                <div className="filter-bar">
                  <div className="search-input-wrap">
                    <Search size={15} />
                    <input
                      type="text"
                      className="form-control"
                      placeholder="Search ref or account..."
                      value={ledgerSearch}
                      onChange={(e) => setLedgerSearch(e.target.value)}
                    />
                  </div>
                  <span className="badge badge-neutral tabular-nums">
                    Debits: {formatMoney(ledgerData.summary?.total_debits)}
                  </span>
                  <span className="badge badge-neutral tabular-nums">
                    Credits: {formatMoney(ledgerData.summary?.total_credits)}
                  </span>
                  <StatusBadge status={ledgerData.summary?.is_balanced ? 'BALANCED' : 'UNBALANCED'} />
                </div>
              </div>
              {filteredLedgerEntries.length === 0 ? (
                <EmptyState
                  title="No ledger entries found"
                  description="Approve a pending payment to generate double-entry debit and credit postings."
                  icon={BookOpen}
                />
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Ledger ID</th>
                        <th>Transaction Ref</th>
                        <th>Account Information</th>
                        <th>Debit Amount</th>
                        <th>Credit Amount</th>
                        <th>Date &amp; Time</th>
                        <th>Description</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredLedgerEntries.map((entry) => {
                        const { date, time } = formatDateParts(entry.created_at);
                        const isDebit = entry.entry_type === 'DEBIT';
                        return (
                          <tr key={entry.id}>
                            <td className="mono">LED-{String(entry.id).padStart(4, '0')}</td>
                            <td className="mono">{entry.payment_reference}</td>
                            <td>
                              <div className="mono">{entry.account_type}</div>
                              <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                                {entry.account_reference}
                              </div>
                            </td>
                            <td className="tabular-nums" style={{ fontWeight: 700, color: isDebit ? '#dc2626' : '#94a3b8' }}>
                              {isDebit ? formatMoney(entry.amount) : '—'}
                            </td>
                            <td className="tabular-nums" style={{ fontWeight: 700, color: !isDebit ? '#059669' : '#94a3b8' }}>
                              {!isDebit ? formatMoney(entry.amount) : '—'}
                            </td>
                            <td className="tabular-nums">
                              {date} {time}
                            </td>
                            <td>{entry.description}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {activeTab === 'settlements' && (
            <>
              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Create Simulated Settlement Batch</h2>
                    <p className="panel-subtitle">
                      Select one merchant at a time. Only unsettled LEDGER_POSTED payments for that merchant are eligible (SETTLEMENT_SIMULATED_ONLY).
                    </p>
                  </div>
                  <div className="filter-bar">
                    <select
                      aria-label="Select merchant for settlement batch"
                      className="form-control"
                      style={{ width: 250 }}
                      value={selectedSettlementMerchant}
                      onChange={(e) => handleSettlementMerchantChange(e.target.value)}
                    >
                      {(eligibleData.merchants || []).map((m) => {
                        const count = eligibleData.eligible_payments.filter(
                          (p) => p.merchant_id === m.merchant_id
                        ).length;
                        return (
                          <option key={m.merchant_id} value={m.merchant_id}>
                            {m.business_name} ({m.merchant_id}) — {count} eligible
                          </option>
                        );
                      })}
                    </select>
                    {merchantEligiblePayments.length > 0 && (
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        onClick={toggleSelectAllEligible}
                      >
                        {selectedPaymentIds.length === merchantEligiblePayments.length
                          ? 'Deselect All'
                          : 'Select All Eligible'}
                      </button>
                    )}
                  </div>
                </div>

                {merchantEligiblePayments.length === 0 ? (
                  <EmptyState
                    title="No unsettled LEDGER_POSTED payments for this merchant"
                    description="Approve pending payments or switch merchants above."
                    icon={Landmark}
                  />
                ) : (
                  <form onSubmit={openSettlementConfirm}>
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th style={{ width: 42 }}>Select</th>
                            <th>Transaction ID</th>
                            <th>Merchant</th>
                            <th>Customer</th>
                            <th>Category</th>
                            <th>Amount</th>
                            <th>Date</th>
                          </tr>
                        </thead>
                        <tbody>
                          {merchantEligiblePayments.map((p) => {
                            const { date } = formatDateParts(p.created_at);
                            const checked = selectedPaymentIds.includes(p.id);
                            return (
                              <tr key={p.id}>
                                <td>
                                  <input
                                    type="checkbox"
                                    checked={checked}
                                    onChange={() => togglePaymentSelection(p.id)}
                                  />
                                </td>
                                <td className="mono">{p.reference}</td>
                                <td className="mono">{p.merchant_id}</td>
                                <td>{p.customer_phone || p.customer_name}</td>
                                <td>{p.category}</td>
                                <td className="tabular-nums" style={{ fontWeight: 600 }}>
                                  {formatMoney(p.amount)}
                                </td>
                                <td className="tabular-nums">{date}</td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>

                    <div
                      className="panel-body"
                      style={{
                        borderTop: '1px solid #e2e8f0',
                        display: 'flex',
                        flexWrap: 'wrap',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: 12,
                      }}
                    >
                      <div style={{ flex: '1 1 280px' }}>
                        <input
                          type="text"
                          className="form-control"
                          placeholder="Optional batch notes (e.g. End-of-day simulated batch)"
                          value={settlementNotes}
                          onChange={(e) => setSettlementNotes(e.target.value)}
                        />
                      </div>
                      <div className="inline-actions">
                        <span className="tabular-nums" style={{ fontWeight: 700 }}>
                          Selected: {selectedPaymentIds.length} tx · {formatMoney(selectedTotal)}
                        </span>
                        <button
                          type="submit"
                          className="btn btn-primary"
                          disabled={creatingBatch || selectedPaymentIds.length === 0}
                        >
                          <Landmark size={16} />
                          Create Settlement Batch
                        </button>
                      </div>
                    </div>
                  </form>
                )}
              </div>

              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Settlement Batch History ({batches.length})</h2>
                    <p className="panel-subtitle">Simulated settlement batches and included transactions</p>
                  </div>
                </div>
                {batches.length === 0 ? (
                  <EmptyState
                    title="No settlement batches created yet"
                    description="Create a simulated settlement batch from eligible transactions above."
                    icon={Landmark}
                  />
                ) : (
                  <div className="panel-body" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                    {batches.map((batch) => {
                      const { date, time } = formatDateParts(batch.created_at);
                      return (
                        <div
                          key={batch.id}
                          style={{
                            border: '1px solid #e2e8f0',
                            borderRadius: 10,
                            overflow: 'hidden',
                          }}
                        >
                          <div
                            style={{
                              padding: '14px 16px',
                              background: '#f8fafc',
                              borderBottom: '1px solid #e2e8f0',
                              display: 'flex',
                              justifyContent: 'space-between',
                              alignItems: 'center',
                              flexWrap: 'wrap',
                              gap: 10,
                            }}
                          >
                            <div>
                              <div className="inline-actions">
                                <span className="mono" style={{ fontWeight: 700 }}>
                                  {batch.batch_reference}
                                </span>
                                <StatusBadge status={batch.status} />
                              </div>
                              <div style={{ fontSize: '0.8rem', color: '#64748b', marginTop: 4 }}>
                                Merchant: {batch.merchant_name} ({batch.merchant_id}) · {date} {time} ·{' '}
                                {batch.transaction_count} transaction(s)
                              </div>
                            </div>
                            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 700, color: '#059669' }}>
                              {formatMoney(batch.total_amount)}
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
                                </tr>
                              </thead>
                              <tbody>
                                {batch.transactions.map((tx) => (
                                  <tr key={tx.id}>
                                    <td className="mono">{tx.payment_reference}</td>
                                    <td>{tx.customer_phone || 'Customer'}</td>
                                    <td>{tx.category}</td>
                                    <td className="tabular-nums">{formatMoney(tx.amount)}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </>
          )}

          {activeTab === 'reconciliation' && reconciliation && (
            <>
              <AlertBanner
                type={reconciliation.all_checks_passed ? 'success' : 'error'}
                message={
                  reconciliation.all_checks_passed
                    ? 'Reconciliation Status: MATCHED & BALANCED (SIMULATED_ONLY). All transactions, ledger entries, payables, and settlements match.'
                    : `Reconciliation Mismatch Detected: ${reconciliation.issues?.join(' | ')}`
                }
              />

              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Financial Reconciliation Summary</h2>
                    <p className="panel-subtitle">
                      Compares posted transactions, double-entry ledger totals, merchant payables, and simulated settlements
                    </p>
                  </div>
                  <div className="inline-actions">
                    <StatusBadge status={reconciliation.overall_status} />
                    <StatusBadge status={reconciliation.ledger_status} />
                    <StatusBadge status={reconciliation.settlement_status} />
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={savingRecon}
                      onClick={handleRunAndRecordReconciliation}
                    >
                      {savingRecon ? (
                        <>
                          <Loader2 size={14} className="spin" />
                          Recording...
                        </>
                      ) : (
                        <>
                          <Scale size={14} />
                          Run &amp; Save Reconciliation
                        </>
                      )}
                    </button>
                  </div>
                </div>
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Reconciliation Check</th>
                        <th>Expected</th>
                        <th>Actual</th>
                        <th>Status</th>
                        <th>Issue Details</th>
                      </tr>
                    </thead>
                    <tbody>
                      {reconciliation.checks.map((chk) => (
                        <tr key={chk.name}>
                          <td style={{ fontWeight: 600 }}>{chk.name}</td>
                          <td className="tabular-nums">{chk.expected}</td>
                          <td className="tabular-nums">{chk.actual}</td>
                          <td>
                            <StatusBadge status={chk.status} />
                          </td>
                          <td style={{ color: chk.issue ? '#b91c1c' : '#64748b', fontSize: '0.82rem' }}>
                            {chk.issue || 'No discrepancy'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="stats-grid">
                <StatCard
                  label="Customer Wallets Total"
                  value={formatMoney(reconciliation.totals.total_customer_wallet_balance)}
                  icon={CreditCard}
                />
                <StatCard
                  label="Merchant Payable Total"
                  value={formatMoney(reconciliation.totals.total_merchant_payable_balance)}
                  icon={Landmark}
                />
                <StatCard
                  label="Settled (Simulated)"
                  value={formatMoney(reconciliation.totals.total_settled_simulated)}
                  icon={ShieldCheck}
                />
                <StatCard
                  label="Unsettled Posted"
                  value={formatMoney(reconciliation.totals.total_unsettled_posted)}
                  icon={Clock}
                />
              </div>

              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Saved Reconciliation Audit Records</h2>
                    <p className="panel-subtitle">Persisted reconciliation snapshots stored in PostgreSQL</p>
                  </div>
                </div>
                {!reconciliation.history || reconciliation.history.length === 0 ? (
                  <EmptyState
                    title="No saved reconciliation snapshots yet"
                    description="Click 'Run & Save Reconciliation' above to store an audit record in PostgreSQL."
                    icon={Scale}
                  />
                ) : (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Reference</th>
                          <th>Status</th>
                          <th>Ledger</th>
                          <th>Settlement</th>
                          <th>Posted Payments</th>
                          <th>Debits / Credits</th>
                          <th>Settled</th>
                          <th>Performed By</th>
                          <th>Timestamp</th>
                        </tr>
                      </thead>
                      <tbody>
                        {reconciliation.history.map((rec) => {
                          const { date, time } = formatDateParts(rec.created_at);
                          return (
                            <tr key={rec.id}>
                              <td className="mono">{rec.reference}</td>
                              <td>
                                <StatusBadge status={rec.status} />
                              </td>
                              <td>
                                <StatusBadge status={rec.ledger_status} />
                              </td>
                              <td>
                                <StatusBadge status={rec.settlement_status} />
                              </td>
                              <td className="tabular-nums">{formatMoney(rec.total_posted_payments)}</td>
                              <td className="tabular-nums">
                                {formatMoney(rec.total_ledger_debits)} / {formatMoney(rec.total_ledger_credits)}
                              </td>
                              <td className="tabular-nums">{formatMoney(rec.total_settled_simulated)}</td>
                              <td>{rec.performed_by}</td>
                              <td className="tabular-nums">
                                {date} {time}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}

          {activeTab === 'accounts' && (
            <>
              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Accounts Monitoring</h2>
                    <p className="panel-subtitle">
                      Search and inspect registered customers and merchants in PostgreSQL
                    </p>
                  </div>
                  <div className="filter-bar">
                    <div className="search-input-wrap">
                      <Search size={15} />
                      <input
                        type="text"
                        className="form-control"
                        placeholder="Search username, phone, merchant ID..."
                        value={accountSearch}
                        onChange={(e) => setAccountSearch(e.target.value)}
                      />
                    </div>
                    <select
                      aria-label="Filter account type"
                      className="form-control"
                      style={{ width: 170 }}
                      value={accountTypeFilter}
                      onChange={(e) => setAccountTypeFilter(e.target.value)}
                    >
                      <option value="ALL">Customers &amp; Merchants</option>
                      <option value="CUSTOMERS">Customers Only</option>
                      <option value="MERCHANTS">Merchants Only</option>
                    </select>
                    <select
                      aria-label="Filter account status"
                      className="form-control"
                      style={{ width: 150 }}
                      value={accountStatusFilter}
                      onChange={(e) => setAccountStatusFilter(e.target.value)}
                    >
                      <option value="">All Statuses</option>
                      <option value="ACTIVE">ACTIVE</option>
                      <option value="INACTIVE">INACTIVE</option>
                    </select>
                  </div>
                </div>
              </div>

              {(accountTypeFilter === 'ALL' || accountTypeFilter === 'CUSTOMERS') && (
                <div className="panel-card">
                  <div className="panel-header">
                    <div>
                      <h2 className="panel-title">Customers ({filteredCustomers.length})</h2>
                      <p className="panel-subtitle">Registered customer accounts and wallet balances</p>
                    </div>
                  </div>
                  {filteredCustomers.length === 0 ? (
                    <EmptyState
                      title="No matching customer accounts"
                      description="Try adjusting your search or status filter."
                      icon={Users}
                    />
                  ) : (
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Customer Username</th>
                            <th>Full Name</th>
                            <th>Mobile Number</th>
                            <th>Wallet Balance</th>
                            <th>Account Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {filteredCustomers.map((c) => (
                            <tr key={c.id}>
                              <td className="mono">{c.username}</td>
                              <td style={{ fontWeight: 600 }}>{c.full_name}</td>
                              <td className="mono">{c.phone}</td>
                              <td className="tabular-nums" style={{ fontWeight: 700 }}>
                                {formatMoney(c.wallet_balance, c.currency)}
                              </td>
                              <td>
                                <StatusBadge status={c.status} />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}

              {(accountTypeFilter === 'ALL' || accountTypeFilter === 'MERCHANTS') && (
                <div className="panel-card">
                  <div className="panel-header">
                    <div>
                      <h2 className="panel-title">Merchants ({filteredMerchants.length})</h2>
                      <p className="panel-subtitle">Registered merchant accounts and payable balances</p>
                    </div>
                  </div>
                  {filteredMerchants.length === 0 ? (
                    <EmptyState
                      title="No matching merchant accounts"
                      description="Try adjusting your search or status filter."
                      icon={Store}
                    />
                  ) : (
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Merchant Name</th>
                            <th>Merchant ID</th>
                            <th>Username</th>
                            <th>Payable Balance</th>
                            <th>Account Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {filteredMerchants.map((m) => (
                            <tr key={m.id}>
                              <td style={{ fontWeight: 600 }}>{m.merchant_name}</td>
                              <td className="mono">{m.merchant_id}</td>
                              <td className="mono">{m.username}</td>
                              <td className="tabular-nums" style={{ fontWeight: 700, color: '#059669' }}>
                                {formatMoney(m.payable_balance, m.currency)}
                              </td>
                              <td>
                                <StatusBadge status={m.status} />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}
            </>
          )}

          {activeTab === 'recharges' && (
            <>
              <div className="stats-grid">
                <StatCard
                  label="Completed Recharges"
                  value={formatMoney(rechargesData.summary?.completed_amount)}
                  subtitle={`${rechargesData.summary?.completed_count ?? 0} verified credit(s)`}
                  icon={CheckCircle2}
                  iconBg="#ecfdf5"
                  iconColor="#059669"
                  accent="green"
                />
                <StatCard
                  label="Failed Recharges"
                  value={String(rechargesData.summary?.failed_count ?? 0)}
                  subtitle="Zero wallet balance impact"
                  icon={AlertCircle}
                  iconBg="#fef2f2"
                  iconColor="#dc2626"
                  accent="rose"
                />
                <StatCard
                  label="Pending Gateway Orders"
                  value={String(rechargesData.summary?.created_count ?? 0)}
                  subtitle="Awaiting gateway verification"
                  icon={Clock}
                  iconBg="#fffbeb"
                  iconColor="#d97706"
                  accent="amber"
                />
              </div>

              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Wallet Recharge Audit Log ({filteredRecharges.length})</h2>
                    <p className="panel-subtitle">
                      Read-only audit of gateway-verified customer wallet recharges (manual credits disabled)
                    </p>
                  </div>
                  <div className="filter-bar">
                    <div className="search-input-wrap">
                      <Search size={15} />
                      <input
                        type="text"
                        className="form-control"
                        placeholder="Search ref, order ID, customer..."
                        value={rechargeSearch}
                        onChange={(e) => setRechargeSearch(e.target.value)}
                      />
                    </div>
                    <select
                      aria-label="Filter recharge status"
                      className="form-control"
                      style={{ width: 170 }}
                      value={rechargeStatusFilter}
                      onChange={(e) => setRechargeStatusFilter(e.target.value)}
                    >
                      <option value="">All Statuses</option>
                      <option value="COMPLETED">COMPLETED</option>
                      <option value="CREATED">CREATED</option>
                      <option value="FAILED">FAILED</option>
                    </select>
                  </div>
                </div>
                {filteredRecharges.length === 0 ? (
                  <EmptyState
                    title="No wallet recharge records found"
                    description="Customer gateway recharge transactions will appear here."
                    icon={PlusCircle}
                  />
                ) : (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Recharge Ref</th>
                          <th>Customer</th>
                          <th>Gateway Order / Payment ID</th>
                          <th>Gateway</th>
                          <th>Amount</th>
                          <th>Status</th>
                          <th>Created</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredRecharges.map((r) => {
                          const { date, time } = formatDateParts(r.created_at);
                          return (
                            <tr key={r.id}>
                              <td className="mono">{r.reference}</td>
                              <td>
                                <div style={{ fontWeight: 600 }}>{r.customer_name}</div>
                                <div className="mono" style={{ fontSize: '0.76rem', color: '#64748b' }}>
                                  {r.customer_phone || r.customer_username}
                                </div>
                              </td>
                              <td>
                                <div className="mono">{r.gateway_order_id}</div>
                                <div className="mono" style={{ fontSize: '0.76rem', color: '#64748b' }}>
                                  {r.gateway_payment_id || 'Pending verification'}
                                </div>
                              </td>
                              <td>{r.gateway}</td>
                              <td className="tabular-nums" style={{ fontWeight: 700 }}>
                                {formatMoney(r.amount, r.currency)}
                              </td>
                              <td>
                                <StatusBadge status={r.status} />
                              </td>
                              <td className="tabular-nums">
                                {date} {time}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}
        </>
      )}

      <ConfirmModal
        open={confirmState.open}
        title={modalProps.title}
        message={modalProps.message}
        details={modalProps.details}
        confirmLabel={modalProps.confirmLabel}
        confirmVariant={modalProps.confirmVariant}
        busy={modalProps.busy}
        onConfirm={handleModalConfirm}
        onCancel={() => setConfirmState({ open: false, type: '', payload: null })}
      />
    </DashboardLayout>
  );
}
