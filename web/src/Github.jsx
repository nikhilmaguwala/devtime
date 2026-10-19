import { useEffect, useMemo, useState } from "react";
import { API, api } from "./api.js";
import { Btn, CopyBtn, Loading, Spinner } from "./ui.jsx";
import workflowTemplate from "./codeclock.workflow.yml?raw";

const CARDS = [
  ["heatmap", "Coding activity", "Contribution-style heatmap, always the last year"],
  ["summary", "Coding stats", "Total coding time and AI tokens"],
  ["dayparts", "Early bird or night owl", "Morning, daytime, evening and night split"],
  ["weekdays", "Most productive day", "Time per weekday"],
  ["languages", "Languages", "Your top languages"],
];

const pad = (n) => String(n).padStart(2, "0");
const today = () => new Date().toISOString().slice(0, 10).replaceAll("-", "");

// UTC offset in minutes for an IANA zone at a given date (DST aware)
function utcOffsetMin(tz, date) {
  const name = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "longOffset" })
    .formatToParts(date).find((p) => p.type === "timeZoneName")?.value || "GMT";
  const m = name.match(/GMT([+-])(\d{1,2}):?(\d{2})?/);
  return m ? (m[1] === "-" ? -1 : 1) * (parseInt(m[2], 10) * 60 + parseInt(m[3] || "0", 10)) : 0;
}

// GitHub cron is UTC: schedule both the winter and the summer UTC time, the workflow gate picks the right one
function buildWorkflow(tz, hour) {
  const year = new Date().getFullYear();
  const offsets = [new Date(Date.UTC(year, 0, 15)), new Date(Date.UTC(year, 6, 15))].map((d) => utcOffsetMin(tz, d));
  const crons = [...new Set(offsets.map((off) => {
    const utc = (((hour * 60 + 17 - off) % 1440) + 1440) % 1440; // :17, off the busy top of the hour
    return `${utc % 60} ${Math.floor(utc / 60)} * * *`;
  }))];
  return workflowTemplate
    .replace("@@CRONS@@", crons.map((c) => `    - cron: "${c}"`).join("\n"))
    .replaceAll("@@TZ@@", tz)
    .replaceAll("@@HH@@", pad(hour));
}

const validTz = (tz) => { try { new Intl.DateTimeFormat("en-US", { timeZone: tz }); return true; } catch { return false; } };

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
  const [hour, setHour] = useState(2);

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

  const url = (kind, th = theme) => `${API}/public/${token}/card/${kind}.svg?days=${days}&tz=${encodeURIComponent(tz)}&theme=${th}&v=${today()}`;
  const picture = (kind, alt) =>
    `<p><picture><source media="(prefers-color-scheme: dark)" srcset="${url(kind, "dark")}"><img src="${url(kind, "light")}" alt="${alt}" /></picture></p>`;
  const section = useMemo(() => token
    ? `<h2>Here is My Stats..</h2>\n\n` + CARDS.map(([k, alt]) => picture(k, alt)).join("\n")
    : "", [token, days, tz]); // eslint-disable-line
  const tzOk = validTz(tz);
  const workflow = useMemo(() => (tzOk ? buildWorkflow(tz, hour) : ""), [tz, hour, tzOk]);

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
            <p className="muted">Paste this into <code>github.com/&lt;you&gt;/&lt;you&gt;/README.md</code>. Five charts, one paste. It follows GitHub's dark or light theme.</p>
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
            <h3>Refresh daily at a time you pick</h3>
            <p className="muted">
              Optional. GitHub keeps chart images for a few hours. A small scheduled workflow in your profile repo refreshes them once a day and wakes this server first, so the charts are always current and never broken. GitHub often starts scheduled runs late, so it runs a little after the hour you pick, and the extra runs that do nothing are normal.
            </p>
            <div className="opts two">
              <label>Time of day
                <select value={hour} onChange={(e) => setHour(+e.target.value)}>
                  {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{pad(h)}:00</option>)}
                </select>
              </label>
              <label>Time zone (from the options above)
                <input value={tz} readOnly />
              </label>
            </div>
            {!tzOk && <div className="alert">That time zone is not valid. Use a name like Europe/Berlin or America/New_York.</div>}
            <ol className="steps">
              <li>Paste the section above into your README first. The workflow only touches the chart links in it.</li>
              <li>In your profile repo (<code>github.com/&lt;you&gt;/&lt;you&gt;</code>) click <b>Add file → Create new file</b>.</li>
              <li>Name it <code>.github/workflows/codeclock.yml</code> and paste the workflow: <CopyBtn primary label="Copy workflow" text={workflow} /></li>
              <li>Commit it, open the <b>Actions</b> tab, choose <b>CodeClock refresh</b> and press <b>Run workflow</b> once to test.</li>
            </ol>
            {tzOk && <pre className="yml">{workflow}</pre>}
          </div>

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
