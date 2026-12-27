import { useState } from "react";
import { UserPlus } from "lucide-react";
import { apiRequest } from "../../services/api";
import { Card, ErrorBox, Flash, Modal, Page, Spinner, fmtDate, runAction, useApi } from "../../components/ui";

export default function Users() {
  const { data, error, reload } = useApi("/admin/users/");
  const [tab, setTab] = useState("staff");
  const [flash, setFlash] = useState(null);
  const [adding, setAdding] = useState(false);
  const users = data?.users.filter((u) => u.role === tab) || [];

  const toggle = (user) =>
    runAction(() => apiRequest(`/admin/users/${user.id}/status`, { method: "PATCH", body: JSON.stringify({ is_active: !user.is_active }) }),
      setFlash, user.is_active ? `${user.full_name} deactivated.` : `${user.full_name} reactivated.`, reload);

  return (
    <Page title="Users & staff" subtitle="Register staff with their skills, and activate or deactivate accounts."
      actions={<button className="btn" onClick={() => setAdding(true)}><UserPlus size={16} /> Add staff member</button>}>
      <Flash flash={flash} onClose={() => setFlash(null)} />
      <div className="tabs">
        {["staff", "student", "admin"].map((role) => (
          <button key={role} className={tab === role ? "active" : ""} onClick={() => setTab(role)} style={{ textTransform: "capitalize" }}>
            {role} ({data?.users.filter((u) => u.role === role).length ?? "-"})
          </button>
        ))}
      </div>
      <ErrorBox error={error} />
      <Card pad={false}>
        {!data ? <Spinner /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>Email</th>{tab === "staff" && <><th>Department</th><th>Designation</th></>}<th>Joined</th><th>Status</th><th /></tr></thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td><strong>{u.full_name}</strong>{u.staff_profile && <div className="small muted mono">{u.staff_profile.employee_code}</div>}</td>
                    <td className="small">{u.email}</td>
                    {tab === "staff" && <><td className="small">{u.staff_profile?.department}</td><td className="small">{u.staff_profile?.designation}</td></>}
                    <td className="small">{fmtDate(u.created_at)}</td>
                    <td>{u.is_active ? <span className="badge b-low">active</span> : <span className="badge">inactive</span>}</td>
                    <td>{u.role !== "admin" && <button className="btn secondary sm" onClick={() => toggle(u)}>{u.is_active ? "Deactivate" : "Activate"}</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {adding && <AddStaffModal onClose={() => setAdding(false)} onDone={(msg) => { setAdding(false); setFlash({ type: "success", text: msg }); reload(); }} />}
    </Page>
  );
}

function AddStaffModal({ onClose, onDone }) {
  const { data: skills } = useApi("/admin/users/skills");
  const { data: categories } = useApi("/campus/categories");
  const [form, setForm] = useState({ full_name: "", email: "", password: "", employee_code: "", department: "", designation: "", max_active_tasks: 5 });
  const [chosen, setChosen] = useState({});
  const [error, setError] = useState("");
  const set = (key) => (event) => setForm({ ...form, [key]: event.target.value });
  const departments = [...new Set((categories || []).map((c) => c.department))];

  const save = async () => {
    setError("");
    try {
      await apiRequest("/admin/users/staff", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          max_active_tasks: Number(form.max_active_tasks),
          skills: Object.entries(chosen).map(([skill_id, proficiency_level]) => ({ skill_id, proficiency_level })),
        }),
      });
      onDone(`${form.full_name} can now sign in and receive tasks.`);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <Modal title="Add staff member" onClose={onClose} footer={<>
      <button className="btn secondary" onClick={onClose}>Cancel</button>
      <button className="btn" onClick={save} disabled={!Object.keys(chosen).length}>Create account</button>
    </>}>
      <div className="grid g2">
        <label className="field">Full name<input value={form.full_name} onChange={set("full_name")} /></label>
        <label className="field">Employee code<input value={form.employee_code} onChange={set("employee_code")} /></label>
        <label className="field">Email<input type="email" value={form.email} onChange={set("email")} /></label>
        <label className="field">Password (8+)<input type="password" value={form.password} onChange={set("password")} /></label>
        <label className="field">Department
          <select value={form.department} onChange={set("department")}>
            <option value="">- choose -</option>
            {departments.map((d) => <option key={d}>{d}</option>)}
          </select>
        </label>
        <label className="field">Designation<input value={form.designation} onChange={set("designation")} /></label>
        <label className="field">Max active tasks<input type="number" min={1} max={20} value={form.max_active_tasks} onChange={set("max_active_tasks")} /></label>
      </div>
      <div>
        <div className="field mb">Skills (proficiency 3+ qualifies for a category)</div>
        <div className="grid g2">
          {skills?.map((s) => (
            <label key={s.id} className="row small" title={s.description}>
              <input type="checkbox" checked={s.id in chosen}
                onChange={(e) => {
                  const next = { ...chosen };
                  if (e.target.checked) next[s.id] = 4; else delete next[s.id];
                  setChosen(next);
                }} />
              <span style={{ textTransform: "capitalize", flex: 1 }}>{s.name}</span>
              {s.id in chosen && (
                <select style={{ width: 64 }} value={chosen[s.id]} onChange={(e) => setChosen({ ...chosen, [s.id]: Number(e.target.value) })}>
                  {[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}
                </select>
              )}
            </label>
          ))}
        </div>
      </div>
      <p className="small muted">New staff get a Monday-Saturday 09:00-17:00 shift by default.</p>
      <ErrorBox error={error} />
    </Modal>
  );
}
