import axios from 'axios';

const DEFAULT_API_BASE_URL = import.meta.env.PROD
  ? 'https://digital-wallet-api-x47j.onrender.com/api'
  : 'http://localhost:8000/api';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL;

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('wallet_token');
  if (token) {
    config.headers.Authorization = `Token ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const requestUrl = error?.config?.url || '';
    const isAuthAttempt =
      requestUrl.includes('/auth/login/') || requestUrl.includes('/auth/register/');
    if (error.response?.status === 401 && !isAuthAttempt) {
      localStorage.removeItem('wallet_token');
      window.dispatchEvent(new CustomEvent('auth:unauthorized'));
    }
    return Promise.reject(error);
  }
);

export function extractApiError(error, fallback = 'Something went wrong. Please try again.') {
  const data = error?.response?.data;
  if (!data) {
    return error?.message || fallback;
  }
  if (typeof data === 'string') {
    return data;
  }
  if (data.detail) {
    return Array.isArray(data.detail) ? data.detail.join(' ') : String(data.detail);
  }
  if (data.non_field_errors) {
    return Array.isArray(data.non_field_errors)
      ? data.non_field_errors.join(' ')
      : String(data.non_field_errors);
  }
  const firstKey = Object.keys(data)[0];
  if (firstKey) {
    const val = data[firstKey];
    return Array.isArray(val) ? val.join(' ') : String(val);
  }
  return fallback;
}

export const authApi = {
  register: (payload) => api.post('/auth/register/', payload),
  login: (payload) => api.post('/auth/login/', payload),
  logout: () => api.post('/auth/logout/'),
  getMe: () => api.get('/auth/me/'),
};

export const customerApi = {
  getWallet: () => api.get('/wallet/'),
  getPayments: () => api.get('/customer/payments/'),
  createPayment: (payload) => api.post('/customer/payments/', payload),
  getRecharges: () => api.get('/wallet/recharge/'),
  createRechargeOrder: (payload) => api.post('/wallet/recharge/orders/', payload),
  verifyRecharge: (payload) => api.post('/wallet/recharge/verify/', payload),
  sandboxRechargeCallback: (payload) => api.post('/wallet/recharge/sandbox-callback/', payload),
};

export const merchantApi = {
  getOverview: () => api.get('/merchant/overview/'),
  getProfile: () => api.get('/merchant/profile/'),
  getTransactions: (params = {}) => api.get('/merchant/transactions/', { params }),
};

export const adminApi = {
  getDashboard: () => api.get('/operations/dashboard/'),
  getAccounts: () => api.get('/operations/accounts/'),
  getRecharges: (statusFilter = '') =>
    api.get('/operations/recharges/', {
      params: statusFilter ? { status: statusFilter } : {},
    }),
  getPayments: (statusFilter = '') =>
    api.get('/operations/payments/', {
      params: statusFilter ? { status: statusFilter } : {},
    }),
  processPayment: (paymentId, payload) =>
    api.post(`/operations/payments/${paymentId}/process/`, payload),
  getLedger: () => api.get('/operations/ledger/'),
  getEligibleSettlements: () => api.get('/operations/settlements/eligible/'),
  getSettlements: () => api.get('/operations/settlements/'),
  createSettlement: (payload) => api.post('/operations/settlements/', payload),
  getReconciliation: () => api.get('/operations/reconciliation/'),
  runReconciliation: () => api.post('/operations/reconciliation/', {}),
};

export default api;
