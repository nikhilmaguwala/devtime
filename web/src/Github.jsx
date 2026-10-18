import { useEffect, useMemo, useState } from "react";
import { API, api } from "./api.js";

const CARDS = [
  ["heatmap", "Coding activity", "Contribution-style heatmap for the last year"],
  ["summary", "Summary", "Total coding time and AI tokens"],
  ["dayparts", "Early bird or night owl", "Morning, daytime, evening, night split"],
  ["weekdays", "Most productive day", "Time per weekday"],
  ["languages", "Languages", "Top languages in the selected range"],
];

function Copy({ text }) {
  const [done, setDone] = useState(false);
  return (
    <button className="copy" onClick={() => { navigator.clipboard.writeText(text); setDone(true); setTimeout(() => setDone(false), 1500); }}>
      {done ? "Copied" : "Copy"}
    </button>
  );
}

function Snippet({ text }) {
  return (
    <div className="snippet">
      <pre>{text}</pre>
      <Copy text={text} />
    </div>
  );
}

export default function Github() {
  const [token, setToken] = useState(undefined);
  const [theme, setTheme] = useState("dark");
  const [days, setDays] = useState(7);
  const [tz, setTz] = useState(Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC");
  const [busy, setBusy] = useState(false);

  useEffect(() => { api("/profile/token").then((r) => setToken(r.token)).catch(() => setToken(null)); }, []);

  const make = async () => { setBusy(true); try { setToken((await api("/profile/token", { method: "POST" })).token); } finally { setBusy(false); } };
  const revoke = async () => {
    if (!confirm("Revoke the link? Every README using it will show broken images until you paste the new one.")) return;
    await api("/profile/token", { method: "DELETE" });
    setToken(null);
  };

  const url = (kind) => `${API}/public/${token}/card/${kind}.svg?days=${days}&tz=${encodeURIComponent(tz)}&theme=${theme}`;
  const md = (kind, alt) => `![${alt}](${url(kind)})`;
  const all = useMemo(
    () => token ? CARDS.map(([k, alt]) => md(k, alt)).join("\n\n") : "",
    [token, theme, days, tz] // eslint-disable-line
  );

  if (token === undefined) return <p className="muted">Loading…</p>;

  return (
    <>
      <div className="pagehead">
        <div><h1>GitHub profile</h1><p className="muted">Paste these images into your profile README (github.com/&lt;you&gt;/&lt;you&gt;). They update by themselves.</p></div>
      </div>

      {!token ? (
        <div className="card">
          <h3>Create your share link</h3>
          <p className="muted">This makes a private, read-only link. Anyone who has it can see these charts, never your project names or account. You can revoke it any time.</p>
          <button className="primary" disabled={busy} onClick={make}>{busy ? "Creating…" : "Create links"}</button>
        </div>
      ) : (
        <>
          <div className="card opts">
            <label>Theme
              <select value={theme} onChange={(e) => setTheme(e.target.value)}><option value="dark">Dark</option><option value="light">Light</option></select>
            </label>
            <label>Range for summary, languages
              <select value={days} onChange={(e) => setDays(+e.target.value)}>
                <option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option><option value={365}>Last year</option>
              </select>
            </label>
            <label>Time zone
              <input value={tz} onChange={(e) => setTz(e.target.value)} placeholder="Europe/Berlin" />
            </label>
          </div>

          <div className="card">
            <div className="cardhead"><h3>Everything in one go</h3><Copy text={all} /></div>
            <p className="muted">Markdown for all five cards. Paste into your README.</p>
            <Snippet text={all} />
          </div>

          {CARDS.map(([kind, title, desc]) => (
            <div className="card" key={kind}>
              <h3>{title}</h3>
              <p className="muted">{desc}</p>
              <div className="preview" style={{ background: theme === "light" ? "#fff" : "#0d1117" }}>
                <img src={url(kind)} alt={title} loading="lazy" />
              </div>
              <div className="tabs2"><span>Markdown</span></div>
              <Snippet text={md(kind, title)} />
              <div className="tabs2"><span>HTML</span></div>
              <Snippet text={`<img src="${url(kind)}" alt="${title}" />`} />
              <div className="tabs2"><span>Direct link</span></div>
              <Snippet text={url(kind)} />
            </div>
          ))}

          <div className="card">
            <h3>Text version (GitHub Action)</h3>
            <p className="muted">Prefer plain text like waka-readme-stats? The repo includes a scheduled Action that rewrites a README section. Add this to your README and use <code>github-action/example-workflow.yml</code>:</p>
            <Snippet text={"<!--DEVTIME:START-->\n<!--DEVTIME:END-->"} />
            <p className="muted">Secret <code>DEVTIME_TOKEN</code>:</p>
            <Snippet text={token} />
          </div>

          <div className="card">
            <h3>Link security</h3>
            <p className="muted">The token is inside every link, so treat the links like a password you share on purpose. Rotate it if it leaks, then paste the new links.</p>
            <button onClick={make} disabled={busy}>Rotate link</button>{" "}
            <button onClick={revoke}>Revoke</button>
          </div>
        </>
      )}
    </>
  );
}
