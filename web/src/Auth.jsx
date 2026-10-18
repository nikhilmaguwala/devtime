import { useState } from "react";
import { api, setToken } from "./api.js";

const Eye = ({ off }) => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z" />
    <circle cx="12" cy="12" r="3" />
    {off && <line x1="3" y1="3" x2="21" y2="21" />}
  </svg>
);

export default function Auth({ onDone }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const login = mode === "login";

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const r = await api(`/auth/${mode}`, { method: "POST", body: { email: email.trim(), password } });
      setToken(r.token);
      onDone();
    } catch (e) {
      setErr(
        e.message === "Failed to fetch"
          ? "Can't reach the server. It may be waking up, try again in 30 seconds."
          : e.message === "bad credentials"
          ? "Wrong email or password."
          : e.message
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="authpage">
      <aside className="hero">
        <div className="logo"><span className="dot" />CodeClock</div>
        <h1>Know where your<br />coding time goes.</h1>
        <p>Coding time and AI token usage in one place. Import your WakaTime history, keep your editor plugins.</p>
        <ul>
          <li>Full WakaTime history import</li>
          <li>Works with every WakaTime editor plugin</li>
          <li>AI token usage and GitHub profile stats</li>
        </ul>
      </aside>
      <main className="panel">
        <form onSubmit={submit} className="authform">
          <h2>{login ? "Welcome back" : "Create your account"}</h2>
          <p className="muted">{login ? "Log in to see your dashboard." : "Start tracking in a minute."}</p>

          <label>Email
            <input type="email" autoComplete="email" placeholder="you@example.com" value={email}
              onChange={(e) => setEmail(e.target.value)} required autoFocus />
          </label>
          <label>Password
            <span className="pw">
              <input type={show ? "text" : "password"} autoComplete={login ? "current-password" : "new-password"}
                placeholder={login ? "Your password" : "At least 8 characters"} value={password}
                onChange={(e) => setPassword(e.target.value)} required minLength={login ? 1 : 8} />
              <button type="button" className="eye" aria-label={show ? "Hide password" : "Show password"}
                onClick={() => setShow(!show)}><Eye off={show} /></button>
            </span>
          </label>

          {err && <div className="alert">{err}</div>}
          <button className="primary big-btn" disabled={busy}>
            {busy ? "Please wait…" : login ? "Log in" : "Create account"}
          </button>
          <p className="switch">
            {login ? "New here? " : "Already have an account? "}
            <a href="#" onClick={(e) => { e.preventDefault(); setErr(""); setMode(login ? "register" : "login"); }}>
              {login ? "Create an account" : "Log in"}
            </a>
          </p>
        </form>
      </main>
    </div>
  );
}
