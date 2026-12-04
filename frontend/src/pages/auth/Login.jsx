import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Brain, GitMerge, MapPin, ShieldCheck, Users } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { ErrorBox } from "../../components/ui";

// Demo accounts created by backend/seed_demo.py
const DEMO = [
  { role: "Student", email: "student@civicflow.edu", password: "Student@123", note: "Report and track problems" },
  { role: "Staff - Electrical", email: "electrical1@civicflow.edu", password: "Staff@12345", note: "Accept and complete tasks" },
  { role: "Staff - Plumbing", email: "plumbing1@civicflow.edu", password: "Staff@12345", note: "Accept and complete tasks" },
  { role: "Administrator", email: "admin@civicflow.edu", password: "Admin@12345", note: "Monitor, override, verify" },
];

export function AuthHero() {
  return (
    <div className="auth-hero">
      <div className="brand" style={{ padding: 0 }}>
        <div className="brand-mark"><ShieldCheck size={20} /></div>
        <div><strong>CivicFlow AI</strong></div>
      </div>
      <h1>From student complaints to intelligent campus resolution.</h1>
      <p>Report a campus problem in plain words. CivicFlow AI understands it, groups duplicate reports,
        predicts urgency and routes it to the right maintenance worker automatically.</p>
      {/* <ul>
        <li><Brain size={18} /> DistilBERT complaint classification (12 categories)</li>
        <li><GitMerge size={18} /> Semantic + location duplicate detection</li>
        <li><Users size={18} /> OR-Tools workforce allocation, coordinated by a LangGraph agent</li>
        <li><MapPin size={18} /> GPS and campus-map location reporting</li>
      </ul> */}
    </div>
  );
}

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event, demo) => {
    event?.preventDefault();
    setBusy(true);
    setError("");
    try {
      const profile = await login(demo?.email ?? email, demo?.password ?? password);
      navigate(`/${profile.role}`);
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
            <div>
              <h1>Sign in</h1>
              <p className="muted">Use your university account.</p>
            </div>
            <form className="stack" onSubmit={submit}>
              <label className="field">Email
                <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
              </label>
              <label className="field">Password
                <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
              </label>
              <ErrorBox error={error} />
              <button className="btn block" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>
            </form>
            <p className="small muted">New student? <Link to="/register">Create an account</Link></p>
            <div className="stack-sm demo-list">
              {/* <span className="small muted">Demo accounts (one click):</span> */}
              {/* {DEMO.map((demo) => (
                <button key={demo.email} className="btn secondary sm" disabled={busy} onClick={() => submit(null, demo)}>
                  <strong>{demo.role}</strong>&nbsp;<span className="muted">- {demo.note}</span>
                </button>
              ))} */}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
