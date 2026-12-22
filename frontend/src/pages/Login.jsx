import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import api, { errMsg } from '../api';
import { useAuth } from '../context/AuthContext';
import Line from '../components/Line';
import { gsap, useGSAP, useHeadingReveal } from '../lib/gsap';

export default function Login() {
  const { login, register, loginWithGoogle } = useAuth();
  const [params] = useSearchParams();
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ name: '', email: '', password: '' });
  const [error, setError] = useState(params.get('error') ? 'Google sign-in failed. Please try again.' : '');
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState([]);
  const [google, setGoogle] = useState(true);
  const root = useRef(null);

  // On the public demo the server lists ready-made accounts for one-click sign-in.
  useEffect(() => {
    api.get('/demo').then(({ data }) => {
      setDemo(data.enabled ? data.accounts : []);
      setGoogle(data.google !== false);
    }).catch(() => {});
  }, []);

  const tryDemo = async (account) => {
    setError('');
    setBusy(true);
    try {
      await login(account.email, account.password);
    } catch (err) {
      setError(errMsg(err, 'The demo server is waking up. Please try again in a few seconds.'));
    } finally {
      setBusy(false);
    }
  };

  useHeadingReveal(root);

  useGSAP(() => {
    gsap.from('[data-fade]', { opacity: 0, y: 24, duration: 0.8, stagger: 0.12, delay: 0.5, ease: 'power3.out' });
    gsap.to('[data-blob]', { x: 80, y: -50, duration: 6, repeat: -1, yoyo: true, ease: 'sine.inOut' });
  }, { scope: root });

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      mode === 'login'
        ? await login(form.email, form.password)
        : await register(form.name, form.email, form.password);
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <main ref={root} className="grid min-h-screen overflow-hidden lg:grid-cols-2">
      <section className="relative flex flex-col justify-between p-8 lg:p-14">
        <div data-blob className="pointer-events-none absolute -left-20 top-1/3 h-96 w-96 rounded-full bg-lime/20 blur-3xl" />
        <p data-fade className="label relative">Final year projects · 2026</p>
        <h1 className="display relative text-[22vw] lg:text-[11vw]">
          <Line>FYP</Line>
          <Line className="text-lime">Portal</Line>
        </h1>
        <div data-fade className="relative max-w-md space-y-3 text-neutral-400">
          <p>Register your team, pick a supervisor, chat in real time and hand in every report in one place.</p>
          <p className="label">Computer Science · AI · Software Eng · Civil · Mechanical · Machine Learning</p>
        </div>
      </section>

      <section className="flex items-center justify-center border-line p-8 lg:border-l">
        <div data-fade className="w-full max-w-sm space-y-4">
          <h2 className="display text-5xl">{mode === 'login' ? 'Sign in' : 'Create account'}</h2>

          {demo.length > 0 && (
            <div className="space-y-3 rounded-2xl border border-lime/40 p-4">
              <p className="label text-lime">Live demo: try it with sample data</p>
              <div className="grid grid-cols-2 gap-2">
                {demo.map((a) => (
                  <button key={a.role} type="button" disabled={busy} onClick={() => tryDemo(a)}
                    className="btn-ghost py-2 text-xs">
                    Try as {a.role}
                  </button>
                ))}
              </div>
              <p className="text-xs text-neutral-500">Demo data resets whenever the server restarts.</p>
            </div>
          )}

          {google && (
            <>
            <button type="button" onClick={loginWithGoogle} className="btn flex w-full items-center justify-center gap-2 py-2.5">
              <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden="true">
                <path fill="currentColor" d="M21.35 11.1H12v2.9h5.35c-.5 2.4-2.6 3.9-5.35 3.9a6 6 0 1 1 0-12c1.5 0 2.8.5 3.9 1.4l2.1-2.1A9 9 0 1 0 21 12c0-.3 0-.6-.05-.9z" />
              </svg>
              Continue with Google
            </button>
            <p className="label text-center !normal-case !tracking-normal">
              Teachers: sign in with the Gmail address the department registered for you.
            </p>

            <div className="flex items-center gap-3">
              <span className="h-px flex-1 bg-line" /><span className="label">or students with email</span><span className="h-px flex-1 bg-line" />
            </div>
            </>
          )}

          <form onSubmit={submit} className="space-y-3">
            {mode === 'register' && (
              <input className="input" placeholder="Full name" value={form.name} onChange={set('name')} required />
            )}
            <input className="input" type="email" placeholder="Email" value={form.email} onChange={set('email')} required />
            <input className="input" type="password" placeholder="Password (6+ chars)" value={form.password} onChange={set('password')} required minLength={6} />

            {error && <p className="text-sm text-red-400">{error}</p>}
            <button className="btn-ghost w-full py-2.5" disabled={busy}>
              {busy ? 'Please wait…' : mode === 'login' ? 'Sign in with email' : 'Create student account'}
            </button>
          </form>

          <p className="label text-center">
            {mode === 'login' ? 'New student?' : 'Already registered?'}{' '}
            <button type="button" className="cursor-pointer text-lime"
              onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(''); }}>
              {mode === 'login' ? 'Register' : 'Sign in'}
            </button>
          </p>
        </div>
      </section>
    </main>
  );
}
