import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2, Lock, ShieldCheck, Store, User, Wallet } from 'lucide-react';
import AlertBanner from '../components/AlertBanner';
import { useAuth } from '../context/useAuth';
import { extractApiError } from '../services/api';
import { getPortalPath } from '../services/formatters';

const PORTAL_CONFIG = {
  CUSTOMER: {
    label: 'Customer',
    identifierLabel: 'Mobile Number',
    identifierPlaceholder: '+231770000001',
    secretLabel: 'PIN',
    secretPlaceholder: 'Enter 4-digit PIN',
    demoIdentifier: '+231770000001',
    demoSecret: '1234',
    Icon: User,
  },
  MERCHANT: {
    label: 'Merchant',
    identifierLabel: 'Merchant ID',
    identifierPlaceholder: 'mer_demo_001',
    secretLabel: 'PIN',
    secretPlaceholder: 'Enter Merchant PIN',
    demoIdentifier: 'mer_demo_001',
    demoSecret: '1234',
    Icon: Store,
  },
  ADMIN: {
    label: 'Admin',
    identifierLabel: 'Admin Username',
    identifierPlaceholder: 'admin',
    secretLabel: 'Password',
    secretPlaceholder: 'Enter Admin password',
    demoIdentifier: 'admin',
    demoSecret: 'admin123',
    Icon: ShieldCheck,
  },
};

export default function Login() {
  const { login, user, isAuthenticated } = useAuth();
  const navigate = useNavigate();

  const [portal, setPortal] = useState('CUSTOMER');
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (isAuthenticated && user) {
      navigate(getPortalPath(user.role), { replace: true });
    }
  }, [isAuthenticated, user, navigate]);

  const config = PORTAL_CONFIG[portal];

  function handlePortalSwitch(nextPortal) {
    setPortal(nextPortal);
    setIdentifier('');
    setPassword('');
    setError('');
  }

  function fillDemoCredentials() {
    setIdentifier(config.demoIdentifier);
    setPassword(config.demoSecret);
    setError('');
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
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

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-header">
          <div className="auth-logo">
            <Wallet size={26} />
          </div>
          <h1>Digital Wallet &amp; Settlement</h1>
          <p>Sign in to access your banking portal</p>
        </div>

        <div className="portal-tabs" role="tablist" aria-label="Select portal">
          {Object.entries(PORTAL_CONFIG).map(([key, item]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={portal === key}
              className={`portal-tab ${portal === key ? 'active' : ''}`}
              onClick={() => handlePortalSwitch(key)}
            >
              {item.label}
            </button>
          ))}
        </div>

        <AlertBanner type="error" message={error} onClose={() => setError('')} />

        <form onSubmit={handleSubmit}>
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
            <input
              id="login-password"
              className="form-control"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={config.secretPlaceholder}
              autoComplete="current-password"
              required
            />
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

        <div className="demo-box">
          <div className="demo-box-header">
            <span>Demo {config.label} Credentials</span>
            <button type="button" className="btn btn-outline btn-sm" onClick={fillDemoCredentials}>
              Auto-fill
            </button>
          </div>
          <div>
            <strong>{config.identifierLabel}:</strong> <span className="mono">{config.demoIdentifier}</span>
          </div>
          <div>
            <strong>{config.secretLabel}:</strong> <span className="mono">{config.demoSecret}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
