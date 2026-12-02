import React, { useEffect, useState } from 'react';
import { CheckCircle2, CreditCard, Loader2, PlusCircle, ShieldCheck, X, XCircle } from 'lucide-react';
import { customerApi, extractApiError } from '../services/api';
import { formatMoney } from '../services/formatters';
import AlertBanner from './AlertBanner';

const PRESET_AMOUNTS = [100, 500, 1000, 2000];

function loadRazorpayScript() {
  if (window.Razorpay) {
    return Promise.resolve(true);
  }
  return new Promise((resolve) => {
    const script = document.createElement('script');
    script.src = 'https://checkout.razorpay.com/v1/checkout.js';
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

export default function AddMoneyModal({
  open,
  currentBalance = '0.00',
  currency = 'LRD',
  initialAmount = '',
  pendingPaymentNote = '',
  onSuccess,
  onFailure,
  onClose,
}) {
  const [step, setStep] = useState('amount'); // 'amount' | 'gateway'
  const [amount, setAmount] = useState('');
  const [orderInfo, setOrderInfo] = useState(null);
  const [busy, setBusy] = useState(false);
  const [localError, setLocalError] = useState('');

  useEffect(() => {
    if (open) {
      setStep('amount');
      setAmount(initialAmount ? String(initialAmount) : '');
      setOrderInfo(null);
      setLocalError('');
      setBusy(false);
    }
  }, [open, initialAmount]);

  if (!open) return null;

  const numericAmount = Number(amount);
  const isValidAmount = Boolean(amount) && !Number.isNaN(numericAmount) && numericAmount > 0;
  const projectedBalance = Number(currentBalance || 0) + (isValidAmount ? numericAmount : 0);

  async function handleCreateOrder(e) {
    e.preventDefault();
    setLocalError('');

    if (!isValidAmount) {
      setLocalError('Please enter a valid recharge amount greater than zero.');
      return;
    }

    setBusy(true);
    try {
      const res = await customerApi.createRechargeOrder({
        amount: numericAmount.toFixed(2),
      });
      const data = res.data;
      setOrderInfo(data);

      if (data.gateway_mode === 'RAZORPAY') {
        const loaded = await loadRazorpayScript();
        if (!loaded || !window.Razorpay) {
          setLocalError('Unable to load Razorpay Checkout script. Please check your internet connection.');
          setBusy(false);
          return;
        }
        const rzp = new window.Razorpay({
          key: data.razorpay_key_id,
          amount: data.amount_minor_units,
          currency: data.recharge.currency,
          name: 'Digital Wallet',
          description: `Wallet Recharge (${data.recharge.reference})`,
          order_id: data.recharge.gateway_order_id,
          handler: async (response) => {
            setBusy(true);
            try {
              const verifyRes = await customerApi.verifyRecharge({
                razorpay_order_id: response.razorpay_order_id,
                razorpay_payment_id: response.razorpay_payment_id,
                razorpay_signature: response.razorpay_signature,
              });
              onSuccess(verifyRes.data);
            } catch (err) {
              const msg = extractApiError(err, 'Payment signature verification failed.');
              setLocalError(msg);
              onFailure?.(msg);
            } finally {
              setBusy(false);
            }
          },
          modal: {
            ondismiss: () => {
              setBusy(false);
              setLocalError('Payment window was closed before completion.');
            },
          },
        });
        rzp.open();
        return;
      }

      setStep('gateway');
    } catch (err) {
      setLocalError(extractApiError(err, 'Failed to create recharge order.'));
    } finally {
      setBusy(false);
    }
  }

  async function handleSandboxAction(outcome) {
    if (!orderInfo?.recharge?.gateway_order_id) return;
    setLocalError('');
    setBusy(true);

    try {
      const res = await customerApi.sandboxRechargeCallback({
        order_id: orderInfo.recharge.gateway_order_id,
        outcome,
      });
      onSuccess(res.data);
    } catch (err) {
      const msg = extractApiError(err, 'Wallet recharge failed. Balance was not modified.');
      setLocalError(msg);
      if (outcome === 'FAILED') {
        onFailure?.(msg);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="add-money-title">
      <div className="modal-card" style={{ maxWidth: 500 }}>
        <div className="modal-header">
          <div className="inline-actions">
            <PlusCircle size={20} color="#2563eb" />
            <h3 id="add-money-title" style={{ margin: 0, fontSize: '1.05rem' }}>
              {step === 'amount' ? 'Add Money to Wallet' : 'Payment Gateway Verification'}
            </h3>
          </div>
          <button
            type="button"
            className="alert-close"
            onClick={onClose}
            disabled={busy}
            aria-label="Close Add Money modal"
          >
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          <AlertBanner type="error" message={localError} onClose={() => setLocalError('')} />

          {pendingPaymentNote && (
            <AlertBanner type="info" message={pendingPaymentNote} />
          )}

          {step === 'amount' ? (
            <form onSubmit={handleCreateOrder}>
              <div className="modal-details" style={{ marginBottom: 16 }}>
                <div className="modal-detail-row">
                  <span style={{ color: '#64748b' }}>Current Wallet Balance</span>
                  <span className="tabular-nums" style={{ fontWeight: 700 }}>
                    {formatMoney(currentBalance, currency)}
                  </span>
                </div>
                {isValidAmount && (
                  <div className="modal-detail-row">
                    <span style={{ color: '#64748b' }}>Balance After Recharge</span>
                    <span className="tabular-nums" style={{ fontWeight: 700, color: '#059669' }}>
                      {formatMoney(projectedBalance, currency)}
                    </span>
                  </div>
                )}
              </div>

              <div className="form-label">Quick Select Amount</div>
              <div className="preset-grid">
                {PRESET_AMOUNTS.map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    className={`preset-btn tabular-nums ${Number(amount) === preset ? 'active' : ''}`}
                    onClick={() => {
                      setAmount(preset.toFixed(2));
                      setLocalError('');
                    }}
                  >
                    +{formatMoney(preset, currency)}
                  </button>
                ))}
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="recharge-amount">
                  Recharge Amount ({currency})
                </label>
                <input
                  id="recharge-amount"
                  className="form-control tabular-nums"
                  type="number"
                  step="0.01"
                  min="0.01"
                  placeholder="Enter amount"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  required
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 18 }}>
                <button type="button" className="btn btn-outline" onClick={onClose} disabled={busy}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={busy || !isValidAmount}>
                  {busy ? (
                    <>
                      <Loader2 size={16} className="spin" />
                      Creating Order...
                    </>
                  ) : (
                    <>
                      <CreditCard size={16} />
                      Confirm &amp; Continue
                    </>
                  )}
                </button>
              </div>
            </form>
          ) : (
            <div>
              <p style={{ margin: '0 0 14px', fontSize: '0.88rem', color: '#475569' }}>
                Backend order created. Complete payment gateway verification to credit your wallet securely via server-side HMAC signature check.
              </p>

              <div className="modal-details" style={{ marginBottom: 18 }}>
                <div className="modal-detail-row">
                  <span style={{ color: '#64748b' }}>Recharge Reference</span>
                  <span className="mono">{orderInfo?.recharge?.reference}</span>
                </div>
                <div className="modal-detail-row">
                  <span style={{ color: '#64748b' }}>Gateway Order ID</span>
                  <span className="mono">{orderInfo?.recharge?.gateway_order_id}</span>
                </div>
                <div className="modal-detail-row">
                  <span style={{ color: '#64748b' }}>Recharge Amount</span>
                  <span className="tabular-nums" style={{ fontWeight: 700 }}>
                    {formatMoney(orderInfo?.recharge?.amount, currency)}
                  </span>
                </div>
                <div className="modal-detail-row">
                  <span style={{ color: '#64748b' }}>Gateway Mode</span>
                  <span className="badge badge-info">
                    <ShieldCheck size={12} />
                    {orderInfo?.gateway_mode}
                  </span>
                </div>
              </div>

              <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'flex-end', gap: 10 }}>
                <button
                  type="button"
                  className="btn btn-danger"
                  disabled={busy}
                  onClick={() => handleSandboxAction('FAILED')}
                >
                  <XCircle size={16} />
                  Simulate Failure
                </button>
                <button
                  type="button"
                  className="btn btn-success"
                  disabled={busy}
                  onClick={() => handleSandboxAction('SUCCESS')}
                >
                  {busy ? (
                    <>
                      <Loader2 size={16} className="spin" />
                      Verifying Signature...
                    </>
                  ) : (
                    <>
                      <CheckCircle2 size={16} />
                      Verify &amp; Credit Wallet
                    </>
                  )}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
