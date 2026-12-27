import { useState } from "react";
import { CheckCircle2, ListChecks, XCircle } from "lucide-react";
import { apiRequest } from "../../services/api";
import { Card, ErrorBox, Flash, Page, Spinner, Stat, runAction, useApi } from "../../components/ui";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export default function StaffProfile() {
  const { data: me, error, reload } = useApi("/staff/me", { interval: 15000 });
  const [flash, setFlash] = useState(null);

  if (error) return <Page title="Profile"><ErrorBox error={error} /></Page>;
  if (!me) return <Page title="Profile"><Spinner /></Page>;

  const toggleDuty = () =>
    runAction(
      () => apiRequest("/staff/me/duty", { method: "PATCH", body: JSON.stringify({ is_on_duty: !me.is_on_duty }) }),
      setFlash,
      me.is_on_duty ? "You are now off duty - no new tasks will be assigned." : "You are on duty - the agent can assign you tasks.",
      reload
    );

  return (
    <Page title={me.full_name} subtitle={`${me.designation} · ${me.department} · ${me.employee_code}`}>
      <Flash flash={flash} onClose={() => setFlash(null)} />
      <div className="grid g4 mb">
        <Stat icon={ListChecks} label="Active tasks" value={`${me.active_tasks}/${me.max_active_tasks}`} hint="current / capacity" />
        <Stat icon={CheckCircle2} label="Completed" value={me.history.completed} tone="low" />
        <Stat icon={XCircle} label="Declined" value={me.history.rejected} tone="high" />
        <Stat icon={ListChecks} label="All assignments" value={me.history.total} />
      </div>
      <div className="grid g2">
        <Card title="Availability" actions={
          <button className={`btn ${me.is_on_duty ? "secondary" : ""}`} onClick={toggleDuty}>
            {me.is_on_duty ? "Go off duty" : "Go on duty"}
          </button>}>
          <p className="mb">
            You are <strong>{me.is_on_duty ? "on duty" : "off duty"}</strong>. The agent only assigns tasks to workers who are on duty,
            inside their shift, have the right skills and have free capacity.
          </p>
          <table>
            <thead><tr><th>Day</th><th>Shift</th></tr></thead>
            <tbody>
              {me.shifts.map((s) => (
                <tr key={s.day_of_week}>
                  <td>{DAYS[s.day_of_week]}</td>
                  <td>{s.is_available ? `${s.start_time} - ${s.end_time}` : "Off"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card title="Skills">
          <p className="small muted mb">Skills decide which complaint categories you can be assigned (proficiency 3/5 or higher).</p>
          <table>
            <thead><tr><th>Skill</th><th>Proficiency</th></tr></thead>
            <tbody>
              {me.skills.map((s) => (
                <tr key={s.name}><td style={{ textTransform: "capitalize" }}>{s.name}</td><td>{"★".repeat(s.proficiency)}{"☆".repeat(5 - s.proficiency)}</td></tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>
    </Page>
  );
}
