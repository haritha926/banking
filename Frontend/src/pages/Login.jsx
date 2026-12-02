import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BookOpen, Eye, EyeOff, Landmark, Loader2, Lock, ShieldCheck, Store, User, UserPlus, Wallet } from 'lucide-react';
import AlertBanner from '../components/AlertBanner';
import { useAuth } from '../context/useAuth';
import { extractApiError } from '../services/api';
import { getPortalPath } from '../services/formatters';

const PORTAL_CONFIG = {
  CUSTOMER: {
    label: 'Customer',
    identifierLabel: 'Mobile Number',
    identifierPlaceholder: 'Enter mobile number',
    secretLabel: 'PIN',
    secretPlaceholder: 'Enter PIN',
    Icon: User,
  },
  MERCHANT: {
    label: 'Merchant',
    identifierLabel: 'Merchant ID',
    identifierPlaceholder: 'Enter merchant ID',
    secretLabel: 'PIN / Password',
    secretPlaceholder: 'Enter merchant PIN or password',
    Icon: Store,
  },
  ADMIN: {
    label: 'Admin',
    identifierLabel: 'Admin Username',
    identifierPlaceholder: 'Enter admin username',
    secretLabel: 'Password',
    secretPlaceholder: 'Enter password',
    Icon: ShieldCheck,
  },
};

export default function Login() {
  const { login, register, user, isAuthenticated } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState('signin'); // 'signin' | 'signup'
  const [portal, setPortal] = useState('CUSTOMER');

  // Sign In fields
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');

  // Sign Up fields
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [businessName, setBusinessName] = useState('');
  const [merchantId, setMerchantId] = useState('');
  const [signupPin, setSignupPin] = useState('');
  const [confirmPin, setConfirmPin] = useState('');

  const [submitting, setSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showSignupPin, setShowSignupPin] = useState(false);
  const [showConfirmPin, setShowConfirmPin] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  useEffect(() => {
    if (isAuthenticated && user) {
      navigate(getPortalPath(user.role), { replace: true });
    }
  }, [isAuthenticated, user, navigate]);

  const config = PORTAL_CONFIG[portal];

  function handleModeSwitch(nextMode) {
    setMode(nextMode);
    setShowPassword(false);
    setShowSignupPin(false);
    setShowConfirmPin(false);
    setError('');
    setSuccessMsg('');
    if (nextMode === 'signup' && portal === 'ADMIN') {
      setPortal('CUSTOMER');
    }
  }

  function handlePortalSwitch(nextPortal) {
    setPortal(nextPortal);
    setIdentifier('');
    setPassword('');
    setShowPassword(false);
    setShowSignupPin(false);
    setShowConfirmPin(false);
    setError('');
    setSuccessMsg('');
  }

  async function handleSignIn(e) {
    e.preventDefault();
    setError('');
    setSuccessMsg('');
    setSubmitting(true);

    try {
      const loggedUser = await login({
        portal,
        identifier: identifier.trim(),
        password,
      });
      navigate(getPortalPath(loggedUser.role), { replace: true });
    } catch (err) {
      setError(extractApiError(err, 'Login failed. Please check your credentials.'));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSignUp(e) {
    e.preventDefault();
    setError('');
    setSuccessMsg('');

    if (signupPin.length < 4) {
      setError('PIN must be at least 4 characters.');
      return;
    }
    if (signupPin !== confirmPin) {
      setError('PIN and Confirm PIN do not match.');
      return;
    }

    setSubmitting(true);
    try {
      const isCustomer = portal === 'CUSTOMER';
      const createdIdentifier = isCustomer ? phone.trim() : merchantId.trim();
      const payload = isCustomer
        ? {
            account_type: 'CUSTOMER',
            full_name: fullName.trim(),
            phone: createdIdentifier,
            password: signupPin,
          }
        : {
            account_type: 'MERCHANT',
            business_name: businessName.trim(),
            merchant_id: createdIdentifier,
            password: signupPin,
          };

      await register(payload);
      setFullName('');
      setPhone('');
      setBusinessName('');
      setMerchantId('');
      setSignupPin('');
      setConfirmPin('');
      setIdentifier(createdIdentifier);
      setPassword('');
      setMode('signin');
      setSuccessMsg('Account created successfully! Please sign in with your PIN.');
    } catch (err) {
      setError(extractApiError(err, 'Registration failed. Please check your details.'));
    } finally {
      setSubmitting(false);
    }
  }

  const portalKeys = mode === 'signup' ? ['CUSTOMER', 'MERCHANT'] : ['CUSTOMER', 'MERCHANT', 'ADMIN'];

  return (
    <div className="auth-page">
      <section className="auth-showcase">
        <div className="auth-showcase-inner">
          <div className="auth-pill">
            <ShieldCheck size={14} />
            Role-Based Financial Platform
          </div>
          <h2>Digital Wallet, Double-Entry Ledger &amp; Settlement Simulator</h2>
          <p className="auth-showcase-lead">
            A unified three-portal banking simulator backed by PostgreSQL atomic transactions,
            balanced accounting entries, and simulated settlement batching.
          </p>

          <div className="auth-features">
            <div className="auth-feature-item">
              <div className="auth-feature-icon">
                <Wallet size={18} />
              </div>
              <div>
                <div className="auth-feature-title">Customer &amp; Merchant Portals</div>
                <div className="auth-feature-desc">
                  Initiate Food &amp; Water wallet payments and monitor live incoming merchant payables.
                </div>
              </div>
            </div>
            <div className="auth-feature-item">
              <div className="auth-feature-icon">
                <BookOpen size={18} />
              </div>
              <div>
                <div className="auth-feature-title">Balanced Double-Entry Ledger</div>
                <div className="auth-feature-desc">
                  Every approved payment atomically posts matching DEBIT and CREDIT journal records.
                </div>
              </div>
            </div>
            <div className="auth-feature-item">
              <div className="auth-feature-icon">
                <Landmark size={18} />
              </div>
              <div>
                <div className="auth-feature-title">Simulated Settlements &amp; Reconciliation</div>
                <div className="auth-feature-desc">
                  Group eligible transactions into duplicate-protected batches with automated audit checks.
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="auth-showcase-footer">
          <Lock size={14} />
          <span>PostgreSQL Persistence · Server-Enforced Role Permissions</span>
        </div>
      </section>

      <div className="auth-form-pane">
        <div className="auth-card">
          <div className="auth-header">
            <div className="auth-logo">
              <Wallet size={26} />
            </div>
            <h1>{mode === 'signin' ? 'Welcome Back' : 'Create Account'}</h1>
            <p>
              {mode === 'signin'
                ? 'Sign in to access your banking portal'
                : 'Register a new Customer or Merchant account'}
            </p>
          </div>

        <div className="portal-tabs" style={{ gridTemplateColumns: '1fr 1fr', marginBottom: 12 }}>
          <button
            type="button"
            className={`portal-tab ${mode === 'signin' ? 'active' : ''}`}
            onClick={() => handleModeSwitch('signin')}
          >
            Sign In
          </button>
          <button
            type="button"
            className={`portal-tab ${mode === 'signup' ? 'active' : ''}`}
            onClick={() => handleModeSwitch('signup')}
          >
            Sign Up
          </button>
        </div>

        <div
          className="portal-tabs"
          style={{ gridTemplateColumns: `repeat(${portalKeys.length}, 1fr)` }}
          role="tablist"
          aria-label="Select portal"
        >
          {portalKeys.map((key) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={portal === key}
              className={`portal-tab ${portal === key ? 'active' : ''}`}
              onClick={() => handlePortalSwitch(key)}
            >
              {PORTAL_CONFIG[key].label}
            </button>
          ))}
        </div>

        <AlertBanner type="success" message={successMsg} onClose={() => setSuccessMsg('')} />
        <AlertBanner type="error" message={error} onClose={() => setError('')} />

        {mode === 'signin' ? (
          <form onSubmit={handleSignIn}>
            <div className="form-group">
              <label className="form-label" htmlFor="login-identifier">
                {config.identifierLabel}
              </label>
              <input
                id="login-identifier"
                className="form-control"
                type="text"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder={config.identifierPlaceholder}
                autoComplete="username"
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="login-password">
                {config.secretLabel}
              </label>
              <div className="password-input-wrap">
                <input
                  id="login-password"
                  className="form-control"
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={config.secretPlaceholder}
                  autoComplete="current-password"
                  required
                />
                <button
                  type="button"
                  className="password-toggle-btn"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? `Hide ${config.secretLabel}` : `Show ${config.secretLabel}`}
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </div>

            <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 size={16} className="spin" />
                  Signing In...
                </>
              ) : (
                <>
                  <Lock size={16} />
                  Sign In to {config.label} Portal
                </>
              )}
            </button>
          </form>
        ) : (
          <form onSubmit={handleSignUp}>
            {portal === 'CUSTOMER' ? (
              <>
                <div className="form-group">
                  <label className="form-label" htmlFor="reg-fullname">
                    Full Name
                  </label>
                  <input
                    id="reg-fullname"
                    className="form-control"
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Enter your full name"
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="reg-phone">
                    Mobile Number
                  </label>
                  <input
                    id="reg-phone"
                    className="form-control"
                    type="text"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="e.g. +231770000002"
                    required
                  />
                </div>
              </>
            ) : (
              <>
                <div className="form-group">
                  <label className="form-label" htmlFor="reg-bizname">
                    Business Name
                  </label>
                  <input
                    id="reg-bizname"
                    className="form-control"
                    type="text"
                    value={businessName}
                    onChange={(e) => setBusinessName(e.target.value)}
                    placeholder="e.g. Fresh Market Utility"
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="reg-merid">
                    Merchant ID
                  </label>
                  <input
                    id="reg-merid"
                    className="form-control"
                    type="text"
                    value={merchantId}
                    onChange={(e) => setMerchantId(e.target.value)}
                    placeholder="e.g. mer_fresh_01"
                    required
                  />
                </div>
              </>
            )}

            <div className="form-group">
              <label className="form-label" htmlFor="reg-pin">
                Create PIN
              </label>
              <div className="password-input-wrap">
                <input
                  id="reg-pin"
                  className="form-control"
                  type={showSignupPin ? 'text' : 'password'}
                  value={signupPin}
                  onChange={(e) => setSignupPin(e.target.value)}
                  placeholder="Minimum 4 characters"
                  minLength={4}
                  required
                />
                <button
                  type="button"
                  className="password-toggle-btn"
                  onClick={() => setShowSignupPin((prev) => !prev)}
                  aria-label={showSignupPin ? 'Hide PIN' : 'Show PIN'}
                >
                  {showSignupPin ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="reg-confirm-pin">
                Confirm PIN
              </label>
              <div className="password-input-wrap">
                <input
                  id="reg-confirm-pin"
                  className="form-control"
                  type={showConfirmPin ? 'text' : 'password'}
                  value={confirmPin}
                  onChange={(e) => setConfirmPin(e.target.value)}
                  placeholder="Re-enter PIN"
                  minLength={4}
                  required
                />
                <button
                  type="button"
                  className="password-toggle-btn"
                  onClick={() => setShowConfirmPin((prev) => !prev)}
                  aria-label={showConfirmPin ? 'Hide confirm PIN' : 'Show confirm PIN'}
                >
                  {showConfirmPin ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </div>

            <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 size={16} className="spin" />
                  Creating Account...
                </>
              ) : (
                <>
                  <UserPlus size={16} />
                  Create {config.label} Account
                </>
              )}
            </button>

            <p style={{ margin: '12px 0 0', fontSize: '0.78rem', color: '#64748b', textAlign: 'center' }}>
              {portal === 'CUSTOMER'
                ? 'New customer wallets start with a 500.00 LRD simulated balance for payment testing.'
                : 'New merchants appear immediately in the Customer payment merchant list.'}
            </p>
          </form>
        )}
        </div>
      </div>
    </div>
  );
}
