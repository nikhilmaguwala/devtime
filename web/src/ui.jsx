import { useState } from "react";

export function Spinner({ size = 18 }) {
  return <span className="spinner" style={{ width: size, height: size }} aria-hidden="true" />;
}

export function Loading({ children = "Loading…", hint }) {
  return (
    <div className="loading" role="status">
      <Spinner size={28} />
      <div>{children}</div>
      {hint && <div className="muted small">{hint}</div>}
    </div>
  );
}

export function Btn({ busy, children, className = "", ...p }) {
  return (
    <button className={className} disabled={busy || p.disabled} {...p}>
      {busy && <Spinner size={14} />}{children}
    </button>
  );
}

export function CopyBtn({ text, label = "Copy", primary }) {
  const [done, setDone] = useState(false);
  const go = () => {
    navigator.clipboard.writeText(text);
    setDone(true);
    setTimeout(() => setDone(false), 1500);
  };
  return <button className={primary ? "primary" : ""} onClick={go}>{done ? "✓ Copied" : label}</button>;
}

const P = {
  dashboard: "M3 3h8v10H3zM13 3h8v6h-8zM13 11h8v10h-8zM3 15h8v6H3z",
  github: "M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71",
  setup: "M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6",
  import: "M12 3v12m0 0l-4-4m4 4l4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2",
  logout: "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9",
};

export function Icon({ name }) {
  const fill = false;
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill={fill ? "currentColor" : "none"} stroke={fill ? "none" : "currentColor"}
      strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={P[name]} /></svg>
  );
}
