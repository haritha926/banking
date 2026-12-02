import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  Droplets,
  History,
  LayoutDashboard,
  Loader2,
  PlusCircle,
  Radio,
  Search,
  Send,
  Utensils,
  Wallet,
} from 'lucide-react';
import AddMoneyModal from '../components/AddMoneyModal';
import AlertBanner from '../components/AlertBanner';
import ConfirmModal from '../components/ConfirmModal';
import DashboardLayout from '../components/DashboardLayout';
import EmptyState from '../components/EmptyState';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import { customerApi, extractApiError } from '../services/api';
import { formatDateParts, formatMoney } from '../services/formatters';

export default function CustomerDashboard() {
  const [activeTab, setActiveTab] = useState('overview');
  const [wallet, setWallet] = useState(null);
  const [payments, setPayments] = useState([]);
  const [recharges, setRecharges] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [selectedMerchantId, setSelectedMerchantId] = useState('');
  const [category, setCategory] = useState('FOOD');
  const [amount, setAmount] = useState('');
  const [description, setDescription] = useState('');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [alert, setAlert] = useState({
    type: '',
    title: '',
    message: '',
    details: [],
    actionLabel: '',
    shortfallAmount: '',
  });

  const [addMoneyOpen, setAddMoneyOpen] = useState(false);
  const [addMoneyInitialAmount, setAddMoneyInitialAmount] = useState('');
  const [pendingPaymentDraft, setPendingPaymentDraft] = useState(null);

  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const loadData = useCallback(async (isRefresh = false, silent = false) => {
    if (isRefresh && !silent) {
      setRefreshing(true);
    }

    try {
      const [walletRes, paymentsRes, rechargesRes] = await Promise.all([
        customerApi.getWallet(),
        customerApi.getPayments(),
        customerApi.getRecharges(),
      ]);
      const walletData = walletRes.data;
      setWallet(walletData);
      setPayments(paymentsRes.data.payments || []);
      setRecharges(rechargesRes.data.recharges || []);
      if (walletData.merchants?.length > 0) {
        setSelectedMerchantId((prev) => prev || walletData.merchants[0].merchant_id);
      }
    } catch (err) {
      if (!silent) {
        setAlert({
          type: 'error',
          title: '',
          message: extractApiError(err, 'Failed to load wallet and transaction history.'),
          details: [],
          actionLabel: '',
          shortfallAmount: '',
        });
      }
    } finally {
      setLoading(false);
      if (!silent) {
        setRefreshing(false);
      }
    }
  }, []);

  useEffect(() => {
    void loadData(false);
  }, [loadData]);

  // Keep wallet balance and successful payment count synced with backend updates
  useEffect(() => {
    const timer = setInterval(() => {
      void loadData(true, true);
    }, 5000);

    const handleFocusRefresh = () => {
      if (document.visibilityState === 'visible') {
        void loadData(true, true);
      }
    };

    window.addEventListener('focus', handleFocusRefresh);
    document.addEventListener('visibilitychange', handleFocusRefresh);
    return () => {
      clearInterval(timer);
      window.removeEventListener('focus', handleFocusRefresh);
      document.removeEventListener('visibilitychange', handleFocusRefresh);
    };
  }, [loadData]);

  function buildInsufficientBalanceAlert(availableVal, requiredVal, curr) {
    const availNum = Number(availableVal ?? 0);
    const reqNum = Number(requiredVal ?? 0);
    const shortfallNum = Math.max(0, reqNum - availNum);
    const availFmt = formatMoney(availNum, curr);
    const reqFmt = formatMoney(reqNum, curr);
    const shortFmt = formatMoney(shortfallNum, curr);

    return {
      type: 'error',
      title: 'Insufficient Wallet Balance',
      message: `Your wallet balance is ${availFmt}, but this payment requires ${reqFmt}. Please add ${shortFmt} to your wallet to complete this payment.`,
      details: [
        { label: 'Available Balance', value: availFmt },
        { label: 'Required Amount', value: reqFmt },
        { label: 'Remaining Needed', value: shortFmt },
      ],
      actionLabel: `Add Money (${shortFmt}+)`,
      shortfallAmount: shortfallNum.toFixed(2),
    };
  }

  function openAddMoneyModal(presetAmount = '', draftToResume = null) {
    setPendingPaymentDraft(draftToResume);
    setAddMoneyInitialAmount(presetAmount);
    setAddMoneyOpen(true);
  }

  async function handleRechargeSuccess(data) {
    setAddMoneyOpen(false);
    await loadData(true);

    if (pendingPaymentDraft) {
      setSelectedMerchantId(pendingPaymentDraft.merchant_id);
      setCategory(pendingPaymentDraft.category);
      setAmount(pendingPaymentDraft.amount);
      setDescription(pendingPaymentDraft.description);
      setActiveTab('overview');
      setAlert({
        type: 'success',
        title: 'Wallet Recharged — Ready to Retry Payment',
        message: `${data.message} Your ${formatMoney(pendingPaymentDraft.amount, currency)} ${pendingPaymentDraft.category} payment is ready—click "Review & Confirm Payment" to complete it.`,
        details: [],
        actionLabel: '',
        shortfallAmount: '',
      });
      setPendingPaymentDraft(null);
      return;
    }

    setAlert({
      type: 'success',
      title: 'Wallet Recharged Successfully',
      message: data.message || `Wallet credited successfully.`,
      details: [],
      actionLabel: '',
      shortfallAmount: '',
    });
  }

  function handleRechargeFailure(msg) {
    void loadData(true);
    setAlert({
      type: 'error',
      title: 'Wallet Recharge Failed',
      message: msg,
      details: [],
      actionLabel: '',
      shortfallAmount: '',
    });
  }

  function handleReviewPayment(e) {
    e.preventDefault();
    setAlert({ type: '', title: '', message: '', details: [] });

    if (!selectedMerchantId) {
      setAlert({
        type: 'error',
        title: '',
        message: 'Please select a registered merchant.',
        details: [],
      });
      return;
    }

    const numericAmount = Number(amount);
    if (!amount || Number.isNaN(numericAmount) || numericAmount <= 0) {
      setAlert({
        type: 'error',
        title: '',
        message: 'Please enter a valid payment amount greater than zero.',
        details: [],
      });
      return;
    }

    const available = Number(wallet?.balance ?? 0);
    if (numericAmount > available) {
      setAlert(buildInsufficientBalanceAlert(available, numericAmount, wallet?.currency || 'LRD'));
      return;
    }

    setConfirmOpen(true);
  }

  async function handleConfirmPayment() {
    const numericAmount = Number(amount);
    setSubmitting(true);

    try {
      const res = await customerApi.createPayment({
        merchant_id: selectedMerchantId,
        category,
        amount: numericAmount.toFixed(2),
        description: description.trim(),
      });
      const created = res.data.payment;
      setAlert({
        type: 'success',
        title: 'Payment Submitted',
        message: `Payment ${created.reference} (${formatMoney(created.amount, wallet?.currency || 'LRD')}) submitted with status PROVIDER_PENDING. Your wallet balance will update once Operations approves it.`,
        details: [],
      });
      setAmount('');
      setDescription('');
      setConfirmOpen(false);
      await loadData(true);
    } catch (err) {
      setConfirmOpen(false);
      const errData = err?.response?.data;
      if (errData?.code === 'INSUFFICIENT_BALANCE') {
        setAlert(
          buildInsufficientBalanceAlert(
            errData.available_balance,
            errData.required_amount,
            errData.currency || wallet?.currency || 'LRD'
          )
        );
        await loadData(true);
      } else {
        setAlert({
          type: 'error',
          title: 'Payment Validation Failed',
          message: extractApiError(err, 'Unable to submit payment.'),
          details: [],
        });
      }
    } finally {
      setSubmitting(false);
    }
  }

  const navItems = [
    {
      id: 'overview',
      label: 'Wallet & Pay Bills',
      description: 'View wallet details and initiate Food or Water payments',
      icon: LayoutDashboard,
    },
    {
      id: 'history',
      label: 'Transaction History',
      description: 'Search and track your payment references, dates, and statuses',
      icon: History,
      badge: payments.length,
    },
    {
      id: 'recharges',
      label: 'Wallet Recharges',
      description: 'View gateway orders and verified wallet top-up history',
      icon: PlusCircle,
      badge: recharges.length,
    },
  ];

  const currency = wallet?.currency || 'LRD';
  const summary = wallet?.summary || {};
  const merchants = wallet?.merchants || [];
  const selectedMerchantObj = merchants.find((m) => m.merchant_id === selectedMerchantId);
  const availableBalanceNum = Number(wallet?.balance ?? 0);
  const enteredAmountNum = Number(amount);
  const hasLiveShortfall =
    Boolean(amount) && !Number.isNaN(enteredAmountNum) && enteredAmountNum > availableBalanceNum;
  const liveShortfallNum = hasLiveShortfall ? enteredAmountNum - availableBalanceNum : 0;

  const filteredPayments = payments.filter((p) => {
    const matchesStatus = !statusFilter || p.status === statusFilter;
    const q = searchTerm.trim().toLowerCase();
    const matchesQuery =
      !q ||
      p.reference.toLowerCase().includes(q) ||
      p.merchant_name.toLowerCase().includes(q) ||
      p.category.toLowerCase().includes(q);
    return matchesStatus && matchesQuery;
  });

  function renderPaymentsTable(rows) {
    if (rows.length === 0) {
      return (
        <EmptyState
          title="No matching transactions"
          description="Submit a Food or Water payment or adjust your filters."
        />
      );
    }

    return (
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Transaction ID</th>
              <th>Category</th>
              <th>Merchant</th>
              <th>Amount</th>
              <th>Date</th>
              <th>Time</th>
              <th>Status</th>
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
                    <span className={`cat-pill ${p.category === 'FOOD' ? 'food' : 'water'}`}>
                      {p.category === 'FOOD' ? <Utensils size={14} /> : <Droplets size={14} />}
                      {p.category}
                    </span>
                  </td>
                  <td>{p.merchant_name}</td>
                  <td className="tabular-nums" style={{ fontWeight: 600 }}>
                    {formatMoney(p.amount, currency)}
                  </td>
                  <td className="tabular-nums">{date}</td>
                  <td className="tabular-nums">{time}</td>
                  <td>
                    <StatusBadge status={p.status} />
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

  return (
    <DashboardLayout
      portalTitle="Customer Portal"
      portalSubtitle="Digital Wallet"
      navItems={navItems}
      activeTab={activeTab}
      onTabChange={setActiveTab}
      onRefresh={() => loadData(true)}
      refreshing={refreshing}
    >
      <AlertBanner
        type={alert.type}
        title={alert.title}
        message={alert.message}
        details={alert.details}
        actionLabel={alert.actionLabel}
        onAction={
          alert.shortfallAmount
            ? () =>
                openAddMoneyModal(alert.shortfallAmount, {
                  merchant_id: selectedMerchantId,
                  category,
                  amount,
                  description,
                })
            : undefined
        }
        onClose={() =>
          setAlert({ type: '', title: '', message: '', details: [], actionLabel: '', shortfallAmount: '' })
        }
      />

      {loading ? (
        <div className="loading-screen">
          <Loader2 size={28} className="spin" />
          <span>Loading your wallet...</span>
        </div>
      ) : (
        <>
          <div className="hero-banner">
            <div>
              <div className="hero-banner-kicker">Customer Wallet Account</div>
              <h2 className="hero-banner-title">{wallet?.full_name || wallet?.username}</h2>
              <p className="hero-banner-meta inline-actions" style={{ marginTop: 6 }}>
                <span>
                  Mobile: <span className="mono">{wallet?.phone || '—'}</span> · Wallet ID:{' '}
                  <span className="mono">WAL-{String(wallet?.id || 0).padStart(4, '0')}</span>
                </span>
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
              </p>
            </div>
            <div className="hero-balance-box">
              <div className="hero-balance-label">Available Balance</div>
              <div className="hero-balance-value tabular-nums">
                {formatMoney(wallet?.balance, currency)}
              </div>
              <div style={{ marginTop: 10 }}>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => openAddMoneyModal('', null)}
                >
                  <PlusCircle size={15} />
                  Add Money
                </button>
              </div>
            </div>
          </div>

          <div className="stats-grid">
            <StatCard
              label="Available Wallet Balance"
              value={formatMoney(wallet?.balance, currency)}
              subtitle={`Wallet ID: WAL-${String(wallet?.id || 0).padStart(4, '0')}`}
              icon={Wallet}
              iconBg="#eff6ff"
              iconColor="#2563eb"
              accent="blue"
            />
            <StatCard
              label="Total Transactions"
              value={String(summary.total_count ?? payments.length)}
              subtitle={`${summary.failed_count ?? 0} failed (0 wallet impact)`}
              icon={History}
              iconBg="#eef2ff"
              iconColor="#4f46e5"
              accent="indigo"
            />
            <StatCard
              label="Successful Payments"
              value={String(summary.successful_payment_count ?? summary.posted_count ?? 0)}
              subtitle={`${formatMoney(summary.posted_amount, currency)} ledger-posted`}
              icon={CheckCircle2}
              iconBg="#ecfdf5"
              iconColor="#059669"
              accent="green"
            />
            <StatCard
              label="Pending Payments"
              value={String(summary.pending_count ?? 0)}
              subtitle={`${formatMoney(summary.pending_amount, currency)} PROVIDER_PENDING`}
              icon={Clock}
              iconBg="#fffbeb"
              iconColor="#d97706"
              accent="amber"
            />
          </div>

          {activeTab === 'overview' && (
            <div className="two-col-grid">
              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Initiate Payment</h2>
                    <p className="panel-subtitle">Select merchant, category (Food or Water), and amount</p>
                  </div>
                </div>
                <div className="panel-body">
                  <form onSubmit={handleReviewPayment}>
                    <div className="form-group">
                      <label className="form-label" htmlFor="pay-merchant">
                        Select Merchant
                      </label>
                      <select
                        id="pay-merchant"
                        className="form-control"
                        value={selectedMerchantId}
                        onChange={(e) => setSelectedMerchantId(e.target.value)}
                        required
                      >
                        {merchants.map((m) => (
                          <option key={m.merchant_id} value={m.merchant_id}>
                            {m.business_name} ({m.merchant_id})
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="form-label">Payment Category</div>
                    <div className="quick-actions">
                      <button
                        type="button"
                        className={`category-choice ${category === 'FOOD' ? 'active' : ''}`}
                        onClick={() => setCategory('FOOD')}
                      >
                        <Utensils size={20} />
                        <span>Food</span>
                      </button>
                      <button
                        type="button"
                        className={`category-choice ${category === 'WATER' ? 'active' : ''}`}
                        onClick={() => setCategory('WATER')}
                      >
                        <Droplets size={20} />
                        <span>Water</span>
                      </button>
                    </div>

                    <div className="form-group">
                      <label className="form-label" htmlFor="pay-amount">
                        Payment Amount ({currency})
                      </label>
                      <input
                        id="pay-amount"
                        className="form-control tabular-nums"
                        type="number"
                        step="0.01"
                        min="0.01"
                        placeholder="0.00"
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                        required
                      />
                      {hasLiveShortfall && (
                        <div className="inline-shortfall-hint tabular-nums">
                          <strong>Insufficient balance:</strong> Available{' '}
                          {formatMoney(availableBalanceNum, currency)} · Required{' '}
                          {formatMoney(enteredAmountNum, currency)} · Needed{' '}
                          {formatMoney(liveShortfallNum, currency)}
                        </div>
                      )}
                    </div>

                    <div className="form-group">
                      <label className="form-label" htmlFor="pay-note">
                        Description (Optional)
                      </label>
                      <input
                        id="pay-note"
                        className="form-control"
                        type="text"
                        placeholder={category === 'FOOD' ? 'e.g. Groceries & lunch' : 'e.g. Monthly water utility'}
                        value={description}
                        onChange={(e) => setDescription(e.target.value)}
                      />
                    </div>

                    <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
                      <Send size={16} />
                      Review &amp; Confirm Payment
                    </button>
                  </form>
                </div>
              </div>

              <div className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Recent Transaction History</h2>
                    <p className="panel-subtitle">Latest wallet payment activity</p>
                  </div>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={() => setActiveTab('history')}
                  >
                    View All ({payments.length})
                  </button>
                </div>
                {renderPaymentsTable(payments.slice(0, 6))}
              </div>
            </div>
          )}

          {activeTab === 'history' && (
            <div className="panel-card">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Customer Transaction History</h2>
                  <p className="panel-subtitle">
                    Your transactions with ID, merchant, category, amount, timestamp, and status
                  </p>
                </div>
                <div className="filter-bar">
                  <div className="search-input-wrap">
                    <Search size={15} />
                    <input
                      type="text"
                      className="form-control"
                      placeholder="Search ID, merchant, category..."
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
              {renderPaymentsTable(filteredPayments)}
            </div>
          )}

          {activeTab === 'recharges' && (
            <div className="panel-card">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Wallet Recharge History ({recharges.length})</h2>
                  <p className="panel-subtitle">
                    Gateway orders and server-verified wallet credits
                  </p>
                </div>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => openAddMoneyModal('', null)}
                >
                  <PlusCircle size={15} />
                  Add Money
                </button>
              </div>
              {recharges.length === 0 ? (
                <EmptyState
                  title="No wallet recharges yet"
                  description="Click 'Add Money' to recharge your digital wallet."
                  icon={PlusCircle}
                />
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Recharge Ref</th>
                        <th>Gateway Order ID</th>
                        <th>Payment ID</th>
                        <th>Gateway</th>
                        <th>Amount</th>
                        <th>Date</th>
                        <th>Time</th>
                        <th>Status</th>
                        <th>Notes</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recharges.map((r) => {
                        const { date, time } = formatDateParts(r.created_at);
                        return (
                          <tr key={r.id}>
                            <td className="mono">{r.reference}</td>
                            <td className="mono">{r.gateway_order_id}</td>
                            <td className="mono">{r.gateway_payment_id || '—'}</td>
                            <td>{r.gateway}</td>
                            <td className="tabular-nums" style={{ fontWeight: 700, color: '#059669' }}>
                              +{formatMoney(r.amount, r.currency)}
                            </td>
                            <td className="tabular-nums">{date}</td>
                            <td className="tabular-nums">{time}</td>
                            <td>
                              <StatusBadge status={r.status} />
                            </td>
                            <td style={{ color: r.status === 'FAILED' ? '#b91c1c' : '#475569', fontSize: '0.82rem' }}>
                              {r.status === 'FAILED' && r.failure_reason ? r.failure_reason : '—'}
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
        </>
      )}

      <AddMoneyModal
        open={addMoneyOpen}
        currentBalance={wallet?.balance || '0.00'}
        currency={currency}
        initialAmount={addMoneyInitialAmount}
        pendingPaymentNote={
          pendingPaymentDraft
            ? `After adding money, you will return to your ${formatMoney(pendingPaymentDraft.amount, currency)} ${pendingPaymentDraft.category} payment.`
            : ''
        }
        onSuccess={handleRechargeSuccess}
        onFailure={handleRechargeFailure}
        onClose={() => {
          setAddMoneyOpen(false);
          setPendingPaymentDraft(null);
        }}
      />

      <ConfirmModal
        open={confirmOpen}
        title="Confirm Simulated Payment"
        message="This payment will be submitted with status PROVIDER_PENDING until Admin/Operations confirms the simulation."
        details={[
          { label: 'Merchant', value: selectedMerchantObj?.business_name || selectedMerchantId },
          { label: 'Category', value: category },
          { label: 'Amount', value: formatMoney(amount, currency) },
        ]}
        confirmLabel="Confirm & Submit Payment"
        confirmVariant="primary"
        busy={submitting}
        onConfirm={handleConfirmPayment}
        onCancel={() => setConfirmOpen(false)}
      />
    </DashboardLayout>
  );
}
