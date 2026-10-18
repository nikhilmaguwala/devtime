import { useEffect, useMemo, useState } from "react";
import { API, api } from "./api.js";
import { Btn, CopyBtn, Loading, Spinner } from "./ui.jsx";

const CARDS = [
  ["heatmap", "Coding activity", "Contribution-style heatmap, always the last year"],
  ["summary", "Coding stats", "Total coding time and AI tokens"],
  ["dayparts", "Early bird or night owl", "Morning, daytime, evening and night split"],
  ["weekdays", "Most productive day", "Time per weekday"],
  ["languages", "Languages", "Your top languages"],
];

function PreviewImg({ src, alt }) {
  const [state, setState] = useState("loading");
  useEffect(() => setState("loading"), [src]);
  return (
    <div className="imgwrap">
      {state === "loading" && <div className="imgload"><Spinner size={22} /><span>Rendering chart…</span></div>}
      {state === "error" && <div className="imgload">Could not load. The server may be waking up, reload in a moment.</div>}
      <img src={src} alt={alt} onLoad={() => setState("ok")} onError={() => setState("error")} style={{ display: state === "ok" ? "block" : "none" }} />
    </div>
  );
}

export default function Github() {
  const [token, setToken] = useState(undefined);
  const [theme, setTheme] = useState("dark");
  const [days, setDays] = useState(0);
  const [tz, setTz] = useState(Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC");
  const [busy, setBusy] = useState(false);

  useEffect(() => { api("/profile/token").then((r) => setToken(r.token)).catch(() => setToken(null)); }, []);

  const make = async () => {
    if (token && !confirm("Rotating invalidates the old links. Every README using them breaks until you paste the new ones. Continue?")) return;
    setBusy(true);
    try { setToken((await api("/profile/token", { method: "POST" })).token); } finally { setBusy(false); }
  };
  const revoke = async () => {
    if (!confirm("Revoke the link? Every README using it will show broken images.")) return;
    await api("/profile/token", { method: "DELETE" });
    setToken(null);
  };

  const url = (kind) => `${API}/public/${token}/card/${kind}.svg?days=${days}&tz=${encodeURIComponent(tz)}&theme=${theme}`;
  const section = useMemo(() => token
    ? `<h2>Here is My Stats..</h2>\n\n` + CARDS.map(([k, , ]) => `<p><img src="${url(k)}" alt="DevTime ${k}" /></p>`).join("\n")
    : "", [token, theme, days, tz]); // eslint-disable-line

  if (token === undefined) return <Loading hint="First load can take up to 30 seconds if the server was asleep.">Loading your links…</Loading>;

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>GitHub profile</h1>
          <p className="muted">Copy a link, paste it into your profile README. The images refresh by themselves, no setup.</p>
        </div>
      </div>

      {!token ? (
        <div className="card">
          <h3>Create your share link</h3>
          <p className="muted">This makes a private, read-only link. Anyone who has it can see these charts, never your project names or login. You can revoke it any time.</p>
          <Btn className="primary" busy={busy} onClick={make}>Create links</Btn>
        </div>
      ) : (
        <>
          <div className="card opts">
            <label>Theme
              <select value={theme} onChange={(e) => setTheme(e.target.value)}><option value="dark">Dark</option><option value="light">Light</option></select>
            </label>
            <label>Period
              <select value={days} onChange={(e) => setDays(+e.target.value)}>
                <option value={0}>All time</option><option value={365}>Last year</option><option value={90}>Last 90 days</option><option value={30}>Last 30 days</option><option value={7}>Last 7 days</option>
              </select>
            </label>
            <label>Time zone
              <input value={tz} onChange={(e) => setTz(e.target.value)} placeholder="Europe/Berlin" />
            </label>
          </div>

          <div className="card">
            <div className="cardhead"><h3>Whole section for your README</h3><CopyBtn primary label="Copy section" text={section} /></div>
            <p className="muted">Paste this into <code>github.com/&lt;you&gt;/&lt;you&gt;/README.md</code>. Five charts, one paste.</p>
          </div>

          {CARDS.map(([kind, title, desc]) => (
            <div className="card" key={kind}>
              <div className="cardhead"><h3>{title}</h3></div>
              <p className="muted">{desc}</p>
              <div className="preview" style={{ background: theme === "light" ? "#fff" : "#0d1117" }}>
                <PreviewImg src={url(kind)} alt={title} />
              </div>
              <input className="urlbox" readOnly value={url(kind)} onFocus={(e) => e.target.select()} />
              <div className="btnrow">
                <CopyBtn primary label="Copy URL" text={url(kind)} />
                <CopyBtn label="Copy Markdown" text={`![${title}](${url(kind)})`} />
                <CopyBtn label="Copy HTML" text={`<img src="${url(kind)}" alt="${title}" />`} />
              </div>
            </div>
          ))}

          <div className="card">
            <h3>Link security</h3>
            <p className="muted">The token is inside every link, so treat the links like a password you share on purpose. Rotate it if it leaks, then paste the new links.</p>
            <div className="btnrow"><button onClick={make} disabled={busy}>Rotate link</button><button onClick={revoke}>Revoke</button></div>
          </div>
        </>
      )}
    </>
  );
}
