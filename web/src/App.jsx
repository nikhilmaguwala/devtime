import { useEffect, useState } from "react";
import { API, api, getToken, setToken } from "./api.js";

const fmt = (s) => {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  return h ? `${h}h ${m}m` : `${m}m`;
};
const fmtN = (n) => (n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : n >= 1e3 ? (n / 1e3).toFixed(1) + "k" : String(n));

function Auth({ onDone }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    try {
      const r = await api(`/auth/${mode}`, { method: "POST", body: { email, password } });
      setToken(r.token);
      onDone();
    } catch (e) {
      setErr(e.message);
    }
  };
  return (
    <form className="card auth" onSubmit={submit}>
      <h2>DevTime</h2>
      <input placeholder="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      <input placeholder="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
      {err && <div className="err">{err}</div>}
      <button className="primary" style={{ width: "100%" }}>{mode === "login" ? "Log in" : "Create account"}</button>
      <p className="muted" style={{ cursor: "pointer" }} onClick={() => setMode(mode === "login" ? "register" : "login")}>
        {mode === "login" ? "No account? Register" : "Have an account? Log in"}
      </p>
    </form>
  );
}

function Bars({ title, data, format = fmt }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]).slice(0, 10);
  const max = entries[0]?.[1] || 1;
  return (
    <div className="card">
      <h3>{title}</h3>
      {entries.length === 0 && <div className="muted">No data</div>}
      {entries.map(([k, v]) => (
        <div className="row" key={k}>
          <span className="name" title={k}>{k}</span>
          <span className="bar"><i style={{ width: `${(v / max) * 100}%` }} /></span>
          <span className="val">{format(v)}</span>
        </div>
      ))}
    </div>
  );
}

function Dashboard() {
  const [days, setDays] = useState(7);
  const [s, setS] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    setS(null);
    api(`/stats/summary?days=${days}`).then(setS).catch((e) => setErr(e.message));
  }, [days]);
  const perDay = s ? Object.entries(s.days).sort() : [];
  const maxDay = Math.max(1, ...perDay.map((d) => d[1]));
  return (
    <>
      <div className="row">
        {[7, 30, 90, 365].map((d) => (
          <button key={d} className={d === days ? "tab on" : "tab"} onClick={() => setDays(d)}>{d}d</button>
        ))}
      </div>
      {err && <div className="err">{err}</div>}
      {!s && !err && <p className="muted">Loading…</p>}
      {s && (
        <>
          <div className="grid">
            <div className="card"><h3>Total coding time</h3><div className="big">{fmt(s.total_seconds)}</div></div>
            <div className="card">
              <h3>AI tokens</h3>
              <div className="big">{fmtN(s.ai.reduce((a, x) => a + x.input + x.output, 0))}</div>
              {s.ai.map((x) => <div key={x.model} className="muted">{x.model}: {fmtN(x.input)} in / {fmtN(x.output)} out</div>)}
            </div>
          </div>
          <div className="card">
            <h3>Per day</h3>
            <div className="days">
              {perDay.map(([d, v]) => <i key={d} title={`${d}: ${fmt(v)}`} style={{ height: `${(v / maxDay) * 100}%` }} />)}
            </div>
          </div>
          <div className="grid">
            <Bars title="Projects" data={s.projects} />
            <Bars title="Languages" data={s.languages} />
          </div>
        </>
      )}
    </>
  );
}

function Setup() {
  const [keys, setKeys] = useState([]);
  const [fresh, setFresh] = useState(null);
  const load = () => api("/keys").then(setKeys);
  useEffect(() => { load(); }, []);
  const create = async () => {
    const r = await api("/keys?name=" + encodeURIComponent("key " + (keys.length + 1)), { method: "POST" });
    setFresh(r.key);
    load();
  };
  return (
    <>
      <div className="card">
        <h3>API keys</h3>
        {keys.map((k) => (
          <div className="row" key={k.id}>
            <span className="name">{k.name}</span><span className="muted">{k.prefix}…</span>
            <span className="muted">{k.last_used_at ? "used " + new Date(k.last_used_at).toLocaleString() : "never used"}</span>
          </div>
        ))}
        <button className="primary" onClick={create}>New key</button>
        {fresh && <p>Copy now, shown once: <code>{fresh}</code></p>}
      </div>
      <div className="card">
        <h3>Use with any WakaTime editor plugin</h3>
        <p className="muted">Put this in <code>~/.wakatime.cfg</code>:</p>
        <pre>{`[settings]\napi_url = ${API}/api/v1\napi_key = ${fresh || "<your key>"}`}</pre>
      </div>
    </>
  );
}

function Import() {
  const [key, setKey] = useState("");
  const [jobs, setJobs] = useState([]);
  const [err, setErr] = useState("");
  const load = () => api("/import/status").then(setJobs).catch(() => {});
  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);
  const active = jobs[0] && ["pending", "running"].includes(jobs[0].status);
  const start = async () => {
    setErr("");
    try {
      await api("/import/wakatime", { method: "POST", body: { api_key: key } });
      setKey("");
      load();
    } catch (e) {
      setErr(e.message);
    }
  };
  return (
    <>
      <div className="card">
        <h3>Import from WakaTime</h3>
        <p className="muted">Paste your WakaTime API key (wakatime.com/settings/api-key). Full history is fetched in the background; you can close this page.</p>
        <input type="password" placeholder="waka_…" value={key} onChange={(e) => setKey(e.target.value)} />
        {err && <div className="err">{err}</div>}
        <p><button className="primary" disabled={!key || active} onClick={start}>{active ? "Import running…" : "Start import"}</button></p>
      </div>
      {jobs.map((j) => (
        <div className="card" key={j.id}>
          <h3>{new Date(j.created_at).toLocaleString()} · {j.status}</h3>
          <div>mode: {j.mode}{j.mode === "dump" && j.status === "running" && j.imported === 0 ? ` · WakaTime preparing dump ${j.dump_percent}%` : ""}</div>
          <div>{j.imported.toLocaleString()} heartbeats · at {j.cursor}</div>
          {j.error && <div className="err">{j.error}</div>}
        </div>
      ))}
    </>
  );
}

export default function App() {
  const [authed, setAuthed] = useState(!!getToken());
  const [tab, setTab] = useState("dashboard");
  if (!authed) return <Auth onDone={() => setAuthed(true)} />;
  const logout = () => { setToken(null); setAuthed(false); };
  return (
    <div className="wrap">
      <nav>
        <span className="brand">DevTime</span>
        {["dashboard", "setup", "import"].map((t) => (
          <button key={t} className={t === tab ? "tab on" : "tab"} onClick={() => setTab(t)}>{t}</button>
        ))}
        <button onClick={logout}>Log out</button>
      </nav>
      {tab === "dashboard" && <Dashboard />}
      {tab === "setup" && <Setup />}
      {tab === "import" && <Import />}
    </div>
  );
}
