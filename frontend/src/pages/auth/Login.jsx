import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { ErrorBox } from "../../components/ui";

import { RoleChoice, roles } from "./RoleChoice";

export function AuthHero() {
  return (
    <div className="auth-hero">
      <div className="brand" style={{ padding: 0 }}>
        <div className="brand-mark"><ShieldCheck size={20} /></div>
        <div><strong>CivicFlow AI</strong></div>
      </div>
      <h1>From student complaints to intelligent campus resolution.</h1>
      
    </div>
  );
}

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const role = roles.find((item) => item.id === params.get("role")) ?? roles[0];
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const chooseRole = (id) => {
    if (busy || role.id === id) return;
    setEmail("");
    setPassword("");
    setError("");
    setParams({ role: id }, { replace: true });
  };

  const submit = async (event) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const profile = await login(email.trim(), password, role.id);
      navigate(`/${profile.role}`, { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth">
      <AuthHero />
      <div className="auth-form">
        <div className="card">
          <div className="card-body stack">
            <RoleChoice selected={role.id} onChoose={chooseRole} busy={busy} />
            <div>
              <h1>{role.label} sign in</h1>
              <p className="muted">{role.hint}</p>
            </div>
            <form className="stack" onSubmit={submit}>
              <label className="field">Email
                <input type="email" autoComplete="username" disabled={busy} value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
              </label>
              <label className="field">Password
                <input type="password" autoComplete="current-password" disabled={busy} value={password} onChange={(e) => setPassword(e.target.value)} required />
              </label>
              <ErrorBox error={error} />
              <button className="btn block" disabled={busy}>{busy ? "Signing in..." : `Sign in as ${role.label}`}</button>
            </form>
            {role.id === "student" && !busy && (
              <p className="small muted">New student? <Link to="/register">Create an account</Link></p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
