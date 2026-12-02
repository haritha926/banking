export function getPortalPath(role) {
  switch (role) {
    case 'CUSTOMER':
      return '/customer/dashboard';
    case 'MERCHANT':
      return '/merchant/dashboard';
    case 'ADMIN':
      return '/admin/dashboard';
    default:
      return '/login';
  }
}

export function formatMoney(value, currency = 'LRD') {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) {
    if (currency === 'INR') return '₹0.00';
    if (currency === 'USD') return '$0.00';
    return `0.00 ${currency}`;
  }
  const formatted = num.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  if (currency === 'INR') return `₹${formatted}`;
  if (currency === 'USD') return `$${formatted}`;
  return `${formatted} ${currency}`;
}

export function formatDateParts(isoString) {
  if (!isoString) {
    return { date: '—', time: '—' };
  }
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) {
    return { date: '—', time: '—' };
  }
  return {
    date: dt.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: '2-digit',
    }),
    time: dt.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }),
  };
}
