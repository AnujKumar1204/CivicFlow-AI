import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { apiRequest } from "../../services/api";
import { ErrorBox } from "../../components/ui";
import { RoleChoice } from "./RoleChoice";
import { AuthHero } from "./Login";

export default function Register() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (key) => (event) => setForm({ ...form, [key]: event.target.value });

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiRequest("/auth/register", { method: "POST", body: JSON.stringify(form) });
      await login(form.email, form.password, "student");
      navigate("/student");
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
          <form className="card-body stack" onSubmit={submit}>
            <RoleChoice
              selected="student"
              busy={busy}
              onChoose={(id) => {
                if (id !== "student") navigate(`/login?role=${id}`);
              }}
            />
            <div>
              <h1>Student registration</h1>
              <p className="muted">Create an account to report campus problems.</p>
            </div>
            <label className="field">Full name<input value={form.full_name} onChange={set("full_name")} required minLength={2} /></label>
            <label className="field">University email<input type="email" value={form.email} onChange={set("email")} required /></label>
            <label className="field">Password (8+ characters)
              <input type="password" value={form.password} onChange={set("password")} required minLength={8} />
            </label>
            <ErrorBox error={error} />
            <button className="btn block" disabled={busy}>{busy ? "Creating account..." : "Create account"}</button>
            <p className="small muted">Already registered? <Link to="/login">Sign in</Link></p>
          </form>
        </div>
      </div>
    </div>
  );
}
