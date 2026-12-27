// Shared UI building blocks for all three dashboards
import { useCallback, useEffect, useState } from "react";
import { X } from "lucide-react";
import { apiRequest } from "../services/api";

// GET an endpoint, optionally re-fetching every `interval` ms (live updates)
export function useApi(path, { interval } = {}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(Boolean(path));

  const reload = useCallback(async () => {
    if (!path) return;
    try {
      setData(await apiRequest(path));
      setError("");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    reload();
    if (!interval) return undefined;
    const id = setInterval(reload, interval);
    return () => clearInterval(id);
  }, [reload, interval]);

  return { data, error, loading, reload, setData };
}

export const fmtDate = (value) =>
  value
    ? new Date(value).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
    : "-";

export function timeAgo(value) {
  if (!value) return "-";
  const seconds = (Date.now() - new Date(value).getTime()) / 1000;
  const abs = Math.abs(seconds);
  const text =
    abs < 60 ? `${Math.round(abs)}s` : abs < 3600 ? `${Math.round(abs / 60)}m` : abs < 86400 ? `${Math.round(abs / 3600)}h` : `${Math.round(abs / 86400)}d`;
  return seconds < 0 ? `in ${text}` : `${text} ago`;
}

export const pct = (value) => `${Math.round((value ?? 0) * 100)}%`;
export const label = (value) => (value ? String(value).replace(/_/g, " ") : "-");

export const PRIORITY_COLORS = { critical: "#c92a2a", high: "#e0702e", medium: "#d69a00", low: "#1f9d55" };

export function PriorityBadge({ value }) {
  if (!value) return null;
  return (
    <span className={`badge b-${value}`}>
      <span className="dot" />
      {value}
    </span>
  );
}

const STATUS_STYLE = {
  submitted: "", open: "", under_review: "b-medium", acknowledged: "b-info", assigned: "b-info",
  accepted: "b-primary", in_progress: "b-primary", blocked: "b-critical", pending_verification: "b-medium",
  completed: "b-low", resolved: "b-low", closed: "", rejected: "b-high", cancelled: "",
};

export function StatusBadge({ value }) {
  if (!value) return null;
  return <span className={`badge ${STATUS_STYLE[value] ?? ""}`}>{label(value)}</span>;
}

export const Spinner = () => <div className="spinner" role="status" aria-label="Loading" />;
export const ErrorBox = ({ error }) => (error ? <div className="alert error">{error}</div> : null);
export const Empty = ({ children }) => <div className="empty">{children}</div>;

export function Card({ title, actions, children, pad = true, className = "" }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <div className="card-head">
          {typeof title === "string" ? <h2>{title}</h2> : title}
          {actions}
        </div>
      )}
      {pad ? <div className="card-body">{children}</div> : children}
    </section>
  );
}

export function Stat({ icon: Icon, label: text, value, hint, tone }) {
  return (
    <div className="card stat">
      {Icon && (
        <div className="stat-icon" style={tone ? { background: `var(--${tone}-soft)`, color: `var(--${tone})` } : undefined}>
          <Icon size={20} />
        </div>
      )}
      <div>
        <div className="stat-label">{text}</div>
        <div className="stat-value">{value ?? "-"}</div>
        {hint && <div className="stat-hint">{hint}</div>}
      </div>
    </div>
  );
}

export function Page({ title, subtitle, actions, children }) {
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>{title}</h1>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {actions && <div className="row">{actions}</div>}
      </div>
      {children}
    </div>
  );
}

export function Modal({ title, onClose, children, footer }) {
  useEffect(() => {
    const onKey = (event) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="card-head">
          <h2>{title}</h2>
          <button className="btn ghost" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>
        <div className="card-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

// The steps the LangGraph agent took for a complaint
export function AgentTrace({ trace }) {
  if (!trace?.length) return <p className="muted small">No agent trace recorded.</p>;
  return (
    <ul className="timeline">
      {trace.map((step, index) => (
        <li key={index}>
          <div className="node">{label(step.node)}</div>
          <div>{step.summary}</div>
          {step.data?.reason && <div className="muted small">{step.data.reason}</div>}
          {step.data?.explanation && <div className="muted small">{step.data.explanation}</div>}
        </li>
      ))}
    </ul>
  );
}

export function Confidence({ value }) {
  return (
    <div className="confidence" title={pct(value)}>
      <div style={{ width: pct(value) }} />
    </div>
  );
}

// Run an API action and report the outcome through setFlash
export async function runAction(action, setFlash, successMessage, after) {
  try {
    const result = await action();
    setFlash({ type: "success", text: successMessage || result?.message || "Done." });
    after?.(result);
    return result;
  } catch (err) {
    setFlash({ type: "error", text: err.message });
    return null;
  }
}

export function Flash({ flash, onClose }) {
  if (!flash) return null;
  return (
    <div className={`alert ${flash.type} mb`} onClick={onClose} role="status">
      {flash.text}
    </div>
  );
}

export const assetUrl = (path) => (path ? `${import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"}${path}` : null);
