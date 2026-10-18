import { useEffect, useState } from "react";
import { API, api, getToken, setToken } from "./api.js";
import Auth from "./Auth.jsx";
import Dashboard from "./Dashboard.jsx";
import Github from "./Github.jsx";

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
        <span className="brand">CodeClock</span>
        {["dashboard", "github", "setup", "import"].map((t) => (
          <button key={t} className={t === tab ? "tab on" : "tab"} onClick={() => setTab(t)}>{t}</button>
        ))}
        <button onClick={logout}>Log out</button>
      </nav>
      {tab === "dashboard" && <Dashboard />}
      {tab === "github" && <Github />}`n      {tab === "setup" && <Setup />}
      {tab === "import" && <Import />}
    </div>
  );
}
