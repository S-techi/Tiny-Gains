const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';
const API = import.meta.env.VITE_API_URL || '/api';

export class SupportError extends Error {}

function getCookie(name) {
  const match = document.cookie.split('; ').find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split('=')[1]) : '';
}

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Accepts 0712 345 678, +254712345678, 712345678. Returns 2547XXXXXXXX or null.
export function toApiPhone(value) {
  let digits = String(value || '').replace(/\D/g, '');
  if (digits.startsWith('254')) {
    // already international
  } else if (digits.startsWith('0')) {
    digits = `254${digits.slice(1)}`;
  } else if (digits.length === 9) {
    digits = `254${digits}`;
  }
  return /^254[17]\d{8}$/.test(digits) ? digits : null;
}

async function request(path, { method = 'GET', body } = {}) {
  const headers = { Accept: 'application/json' };
  if (method !== 'GET') {
    headers['Content-Type'] = 'application/json';
    headers['X-CSRFToken'] = getCookie('csrftoken');
  }

  let response;
  try {
    response = await fetch(`${API}${path}`, {
      method,
      headers,
      credentials: 'include',
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new SupportError('We could not reach the server. Your details are kept on this page. Try again.');
  }

  let data = {};
  try {
    data = await response.json();
  } catch {
    // no JSON body
  }
  if (!response.ok) {
    throw new SupportError(data.message || 'Something went wrong. No money was taken. Please try again.');
  }
  return data;
}

// ---- mock mode (VITE_USE_MOCK=true): pretends the payment succeeds after 6 seconds ----
let mockStartedAt = 0;

export async function getSupportConfig() {
  if (USE_MOCK) {
    await wait(300);
    return { enabled: true, defaultAmount: 10, minAmount: 10, maxAmount: 150000 };
  }
  return request('/support/mpesa/config/');
}

export async function startCoffee({ amount, phone }) {
  if (USE_MOCK) {
    await wait(300);
    mockStartedAt = Date.now();
    return { id: 'mock-payment', status: 'pending' };
  }
  return request('/support/mpesa/stk-push/', { method: 'POST', body: { amount, phone } });
}

export async function getCoffeeStatus(id) {
  if (USE_MOCK) {
    await wait(300);
    return { id, status: Date.now() - mockStartedAt > 6000 ? 'success' : 'pending' };
  }
  return request(`/support/mpesa/status/${id}/`);
}