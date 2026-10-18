import { useEffect, useState } from "react";
import { API, api, getToken, setToken } from "./api.js";
import Auth from "./Auth.jsx";
import Dashboard from "./Dashboard.jsx";
import Github from "./Github.jsx";
import { Btn, CopyBtn, Icon, Loading } from "./ui.jsx";

function Setup() {
  const [keys, setKeys] = useState(null);
  const [fresh, setFresh] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => api("/keys").then(setKeys).catch(() => setKeys([]));
  useEffect(() => { load(); }, []);
  const create = async () => {
    setBusy(true);
    try {
      const r = await api("/keys?name=" + encodeURIComponent("key " + ((keys?.length || 0) + 1)), { method: "POST" });
      setFresh(r.key);
      await load();
    } finally {
      setBusy(false);
    }
  };
  const cfg = `[settings]\napi_url = ${API}/api/v1\napi_key = ${fresh || "<your key>"}`;
  return (
    <>
      <div className="pagehead"><div><h1>Setup</h1><p className="muted">Connect your editors. Any WakaTime plugin works.</p></div></div>
      <div className="card">
        <div className="cardhead"><h3>API keys</h3><Btn className="primary" busy={busy} onClick={create}>New key</Btn></div>
        {keys === null ? <Loading>Loading keys…</Loading> : keys.length === 0 ? <p className="muted">No keys yet.</p> : keys.map((k) => (
          <div className="row" key={k.id}>
            <span className="name">{k.name}</span><span className="muted">{k.prefix}…</span>
            <span className="muted">{k.last_used_at ? "used " + new Date(k.last_used_at).toLocaleString() : "never used"}</span>
          </div>
        ))}
        {fresh && (
          <div className="notice">
            <b>Copy it now, it is shown only once.</b>
            <code>{fresh}</code>
            <CopyBtn primary label="Copy key" text={fresh} />
          </div>
        )}
      </div>
      <div className="card">
        <div className="cardhead"><h3>~/.wakatime.cfg</h3><CopyBtn label="Copy" text={cfg} /></div>
        <pre>{cfg}</pre>
      </div>
    </>
  );
}

function Import() {
  const [key, setKey] = useState("");
  const [jobs, setJobs] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const load = () => api("/import/status").then(setJobs).catch(() => setJobs((j) => j || []));
  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);
  const active = jobs?.[0] && ["pending", "running"].includes(jobs[0].status);
  const start = async () => {
    setErr("");
    setBusy(true);
    try {
      await api("/import/wakatime", { method: "POST", body: { api_key: key } });
      setKey("");
      await load();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <div className="pagehead"><div><h1>Import</h1><p className="muted">Bring your full WakaTime history. It runs in the background, you can close this page.</p></div></div>
      <div className="card">
        <h3>Import from WakaTime</h3>
        <p className="muted">Paste your WakaTime API key from wakatime.com/settings/api-key.</p>
        <input type="password" placeholder="waka_…" value={key} onChange={(e) => setKey(e.target.value)} />
        {err && <div className="alert">{err}</div>}
        <p><Btn className="primary" busy={busy || active} disabled={!key} onClick={start}>{active ? "Import running…" : "Start import"}</Btn></p>
      </div>
      {jobs === null && <Loading>Loading import history…</Loading>}
      {jobs?.map((j) => (
        <div className="card" key={j.id}>
          <div className="cardhead">
            <h3>{new Date(j.created_at).toLocaleString()}</h3>
            <span className={"badge " + j.status}>{["pending", "running"].includes(j.status) && <i className="spinner sm" />}{j.status}</span>
          </div>
          <div>{j.imported.toLocaleString()} heartbeats{j.cursor ? ` · at ${j.cursor}` : ""}</div>
          {j.mode === "dump" && j.status === "running" && j.imported === 0 && (
            <div className="muted">WakaTime is preparing your export, {j.dump_percent}%. This can take a while.</div>
          )}
          {j.error && <div className="alert">{j.error}</div>}
        </div>
      ))}
    </>
  );
}

const TABS = [["dashboard", "Dashboard"], ["github", "GitHub"], ["setup", "Setup"], ["import", "Import"]];

export default function App() {
  const [authed, setAuthed] = useState(!!getToken());
  const [tab, setTab] = useState("dashboard");
  if (!authed) return <Auth onDone={() => setAuthed(true)} />;
  const logout = () => { setToken(null); setAuthed(false); };
  return (
    <div className="wrap">
      <nav>
        <span className="brand">CodeClock</span>
        {TABS.map(([t, label]) => (
          <button key={t} className={"tab navbtn" + (t === tab ? " on" : "")} onClick={() => setTab(t)}>
            <Icon name={t} /><span className="lbl">{label}</span>
          </button>
        ))}
        <button className="navbtn" onClick={logout} title="Log out"><Icon name="logout" /><span className="lbl">Log out</span></button>
      </nav>
      {tab === "dashboard" && <Dashboard />}
      {tab === "github" && <Github />}
      {tab === "setup" && <Setup />}
      {tab === "import" && <Import />}
    </div>
  );
}
