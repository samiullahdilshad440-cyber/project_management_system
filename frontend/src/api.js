import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  withCredentials: true,
});

// FastAPI sends { detail: "..." }
export const errMsg = (err, fallback = 'Something went wrong') => {
  const d = err?.response?.data?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d) && d[0]?.msg) return d[0].msg;
  return fallback;
};

export const apiUrl = (path) => `${api.defaults.baseURL}${path}`;

export const wsUrl = () => {
  const base = api.defaults.baseURL;
  if (/^https?:/.test(base)) return `${base.replace(/^http/, 'ws')}/ws`;
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
  return `${proto}://${window.location.host}${base}/ws`;
};

export default api;
