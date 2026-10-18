import { useEffect, useMemo, useState } from "react";
import { api } from "./api.js";
import { Loading } from "./ui.jsx";

const COLORS = ["#6ea8fe", "#a78bfa", "#34d399", "#fbbf24", "#f472b6", "#22d3ee", "#fb923c"];

export const fmt = (s) => {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  return h ? `${h}h ${m}m` : `${m}m`;
};
const fmtN = (n) => (n >= 1e9 ? (n / 1e9).toFixed(1) + "B" : n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : n >= 1e3 ? (n / 1e3).toFixed(1) + "k" : String(n));
const dayLabel = (d) => new Date(d + "T00:00:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });

// every calendar day in the range, zero-filled, so gaps are visible
function fillDays(days, n) {
  const out = [];
  const end = new Date();
  for (let i = n - 1; i >= 0; i--) {
    const d = new Date(end);
    d.setUTCDate(d.getUTCDate() - i);
    const k = d.toISOString().slice(0, 10);
    out.push([k, days[k] || 0]);
  }
  return out;
}

// chart series: daily up to 100 days, weekly buckets beyond; range 0 = all time
function chartSeries(days, range) {
  let n = range;
  if (range === 0) {
    const first = Object.keys(days).sort()[0];
    n = first ? Math.max(30, Math.round((Date.now() - new Date(first + "T00:00:00Z")) / 864e5) + 1) : 30;
  }
  const daily = fillDays(days, n);
  if (n <= 100) return { daily, chart: daily.map(([d, v]) => [d, v, false]) };
  const chart = [];
  for (let i = 0; i < daily.length; i += 7) {
    const chunk = daily.slice(i, i + 7);
    chart.push([chunk[0][0], chunk.reduce((a, c) => a + c[1], 0), true]);
  }
  return { daily, chart };
}

function Stat({ label, value, sub }) {
  return (
    <div className="card stat">
      <div className="label">{label}</div>
      <div className="value">{value}</div>
      {sub && <div className="sub">{sub}</div>}
    </div>
  );
}

function BarChart({ data }) {
  const [hover, setHover] = useState(null);
  const max = Math.max(1, ...data.map((d) => d[1]));
  const ticks = [1, 0.5, 0].map((f) => f * max);
  const h = hover != null ? data[hover] : null;
  return (
    <div className="card">
      <div className="cardhead">
        <h3>Coding time per {data[0]?.[2] ? "week" : "day"}</h3>
        <span className="hint">{h ? `${h[2] ? "Week of " : ""}${dayLabel(h[0])}: ${fmt(h[1])}` : "Hover a bar"}</span>
      </div>
      <div className="chart">
        <div className="yaxis">{ticks.map((t, i) => <span key={i}>{fmt(t)}</span>)}</div>
        <div className="bars" onMouseLeave={() => setHover(null)}>
          {data.map(([d, v], i) => (
            <div key={d} className={"col" + (hover === i ? " on" : "")} onMouseEnter={() => setHover(i)}>
              <i style={{ height: `${(v / max) * 100}%` }} />
            </div>
          ))}
        </div>
      </div>
      <div className="xaxis"><span>{dayLabel(data[0][0])}</span><span>{dayLabel(data[data.length - 1][0])}</span></div>
    </div>
  );
}

function Donut({ title, data }) {
  const entries = Object.entries(data).filter(([k]) => k !== "unknown").sort((a, b) => b[1] - a[1]);
  const top = entries.slice(0, 6);
  const rest = entries.slice(6).reduce((a, [, v]) => a + v, 0);
  if (rest > 0) top.push(["Other", rest]);
  const total = top.reduce((a, [, v]) => a + v, 0) || 1;
  const R = 52, C = 2 * Math.PI * R;
  let off = 0;
  return (
    <div className="card">
      <h3>{title}</h3>
      {top.length === 0 ? <div className="muted">No data</div> : (
        <div className="donutwrap">
          <svg viewBox="0 0 140 140" width="150" height="150">
            <circle cx="70" cy="70" r={R} fill="none" stroke="var(--line)" strokeWidth="18" />
            {top.map(([k, v], i) => {
              const len = (v / total) * C;
              const el = (
                <circle key={k} cx="70" cy="70" r={R} fill="none" stroke={COLORS[i % COLORS.length]} strokeWidth="18"
                  strokeDasharray={`${len} ${C - len}`} strokeDashoffset={-off} transform="rotate(-90 70 70)" />
              );
              off += len;
              return el;
            })}
            <text x="70" y="66" textAnchor="middle" className="dtotal">{fmt(total)}</text>
            <text x="70" y="84" textAnchor="middle" className="dsub">total</text>
          </svg>
          <ul className="legend">
            {top.map(([k, v], i) => (
              <li key={k}><i style={{ background: COLORS[i % COLORS.length] }} /><span className="n">{k}</span>
                <span className="p">{Math.round((v / total) * 100)}%</span></li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function Projects({ data }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]).slice(0, 8);
  const max = entries[0]?.[1] || 1;
  return (
    <div className="card">
      <h3>Top projects</h3>
      {entries.length === 0 && <div className="muted">No data</div>}
      {entries.map(([k, v], i) => (
        <div className="row" key={k}>
          <span className="name" title={k}>{k}</span>
          <span className="bar"><i style={{ width: `${(v / max) * 100}%`, background: COLORS[i % COLORS.length] }} /></span>
          <span className="val">{fmt(v)}</span>
        </div>
      ))}
    </div>
  );
}

function Heatmap({ days }) {
  const cells = useMemo(() => {
    const all = fillDays(days, 26 * 7);
    const lead = new Date(all[0][0] + "T00:00:00").getDay(); // pad so rows are weekdays
    const vals = all.map((d) => d[1]).filter(Boolean).sort((a, b) => a - b);
    const q = (p) => vals[Math.floor(p * (vals.length - 1))] || 1;
    const cuts = [q(0.25), q(0.5), q(0.75)];
    const lvl = (v) => (v === 0 ? 0 : v <= cuts[0] ? 1 : v <= cuts[1] ? 2 : v <= cuts[2] ? 3 : 4);
    return [...Array(lead).fill(null), ...all.map(([d, v]) => ({ d, v, l: lvl(v) }))];
  }, [days]);
  return (
    <div className="card">
      <div className="cardhead"><h3>Activity, last 6 months</h3>
        <span className="hint legendscale">Less {[0, 1, 2, 3, 4].map((l) => <i key={l} className={`hm l${l}`} />)} More</span></div>
      <div className="heat">
        {cells.map((c, i) => c ? <i key={i} className={`hm l${c.l}`} title={`${dayLabel(c.d)}: ${c.v ? fmt(c.v) : "no activity"}`} /> : <i key={i} className="hm empty" />)}
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [range, setRange] = useState(7);
  const [s, setS] = useState(null);
  const [year, setYear] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    let live = true;
    setS(null);
    api(`/stats/summary?days=${range}`).then((r) => live && setS(r)).catch((e) => live && setErr(e.message));
    return () => { live = false; };
  }, [range]);
  useEffect(() => { api("/stats/summary?days=365").then(setYear).catch(() => {}); }, []);

  const { daily, chart: data } = useMemo(() => (s ? chartSeries(s.days, range) : { daily: [], chart: [] }), [s, range]);
  const active = daily.filter((d) => d[1] > 0);
  const best = active.reduce((a, d) => (d[1] > (a?.[1] || 0) ? d : a), null);
  const aiIn = s?.ai.reduce((a, x) => a + x.input, 0) || 0;
  const aiOut = s?.ai.reduce((a, x) => a + x.output, 0) || 0;
  const hour = new Date().getHours();
  const greet = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";

  return (
    <>
      <div className="pagehead">
        <div><h1>{greet}</h1><p className="muted">Here is your coding activity.</p></div>
        <div className="pills">
          {[[7, "7 days"], [30, "30 days"], [90, "90 days"], [365, "1 year"], [0, "All time"]].map(([d, l]) => (
            <button key={d} className={d === range ? "tab on" : "tab"} onClick={() => setRange(d)}>{l}</button>
          ))}
        </div>
      </div>
      {err && <div className="alert">{err}</div>}
      {!s && !err && <Loading hint="First load can take up to 30 seconds if the server was asleep.">Loading your stats…</Loading>}
      {s && (
        <>
          <div className="stats">
            <Stat label="Total time" value={fmt(s.total_seconds)} sub={`${active.length} active days`} />
            <Stat label="Daily average" value={active.length ? fmt(s.total_seconds / active.length) : "0m"} sub="on active days" />
            <Stat label="Best day" value={best ? fmt(best[1]) : "-"} sub={best ? dayLabel(best[0]) : "no data"} />
            <Stat label="AI tokens" value={fmtN(aiIn + aiOut)} sub={`${fmtN(aiIn)} in, ${fmtN(aiOut)} out`} />
          </div>
          <BarChart data={data} />
          <div className="grid">
            <Donut title="Languages" data={s.languages} />
            <Projects data={s.projects} />
          </div>
          {year ? <Heatmap days={year.days} /> : null}
          {s.ai.length > 0 && (
            <div className="card">
              <h3>AI usage by model</h3>
              {[...s.ai].sort((a, b) => b.input + b.output - (a.input + a.output)).map((x) => (
                <div className="row" key={x.model}>
                  <span className="name" title={x.model}>{x.model}</span>
                  <span className="val wide">{fmtN(x.input)} in / {fmtN(x.output)} out</span>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </>
  );
}
