import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, UserCog } from "lucide-react";
import { apiRequest } from "../../services/api";
import { Card, Empty, ErrorBox, Flash, Page, PriorityBadge, Spinner, StatusBadge, assetUrl, fmtDate, runAction, useApi } from "../../components/ui";
import { ReassignModal } from "./IncidentDetail";

const FILTERS = {
  active: (t) => !["completed", "cancelled"].includes(t.status),
  verify: (t) => t.status === "pending_verification",
  unassigned: (t) => !t.staff_name && ["open", "pending"].includes(t.status),
  overdue: (t) => t.overdue,
  blocked: (t) => t.status === "blocked",
  completed: (t) => t.status === "completed",
  all: () => true,
};
const FILTER_LABELS = { active: "Active", verify: "Awaiting verification", unassigned: "Unassigned", overdue: "Overdue", blocked: "Blocked", completed: "Completed", all: "All" };

export default function TaskBoard() {
  const { data, error, loading, reload } = useApi("/tasks/all", { interval: 10000 });
  const [filter, setFilter] = useState("active");
  const [flash, setFlash] = useState(null);
  const [assigning, setAssigning] = useState(null);
  const tasks = data?.tasks || [];
  const rows = useMemo(() => tasks.filter(FILTERS[filter]), [tasks, filter]);

  const verify = (task) =>
    runAction(() => apiRequest(`/tasks/${task.task_id}/verify-completion`, { method: "POST" }), setFlash,
      "Verified - incident resolved and students notified.", reload);

  return (
    <Page title="Tasks & assignments" subtitle="Assignments are made automatically by the agent; you can verify, reassign or override.">
      <Flash flash={flash} onClose={() => setFlash(null)} />
      <div className="tabs">
        {Object.keys(FILTERS).map((key) => (
          <button key={key} className={filter === key ? "active" : ""} onClick={() => setFilter(key)}>
            {FILTER_LABELS[key]} ({tasks.filter(FILTERS[key]).length})
          </button>
        ))}
      </div>
      <Card pad={false}>
        {loading && <Spinner />}
        <ErrorBox error={error} />
        {data && rows.length === 0 && <Empty>No tasks here.</Empty>}
        {rows.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Task</th><th>Priority</th><th>Status</th><th>Worker</th><th>Why this worker</th><th>Due</th><th /></tr></thead>
              <tbody>
                {rows.map((t) => (
                  <tr key={t.task_id}>
                    <td style={{ minWidth: 220 }}>
                      <Link to={`/admin/incidents/${t.incident_id}`}><strong>{t.title}</strong></Link>
                      <div className="small muted">{t.category} · {t.location_name || "-"}</div>
                      {t.status === "pending_verification" && t.after_image_url && (
                        <div className="photos mt"><img className="photo" style={{ maxHeight: 80 }} src={assetUrl(t.after_image_url)} alt="After" /></div>
                      )}
                    </td>
                    <td><PriorityBadge value={t.priority} /></td>
                    <td>
                      <StatusBadge value={t.status} />
                      {t.overdue && <div><span className="badge b-critical">overdue</span></div>}
                      {t.needs_admin && <div><span className="badge b-high">declined 3x</span></div>}
                      {t.blocked_reason && <div className="small muted">{t.blocked_reason}</div>}
                    </td>
                    <td className="small">{t.staff_name || <span className="muted">unassigned</span>}{t.assignment_status && <div className="muted">{t.assignment_status}</div>}</td>
                    <td className="small muted" style={{ maxWidth: 300 }}>{t.explanation || "-"}</td>
                    <td className="small">{fmtDate(t.due_at)}</td>
                    <td>
                      {t.status === "pending_verification" ? (
                        <button className="btn success sm" onClick={() => verify(t)}><CheckCircle2 size={14} /> Verify</button>
                      ) : !["completed", "cancelled"].includes(t.status) ? (
                        <button className="btn secondary sm" onClick={() => setAssigning(t)}><UserCog size={14} /> Reassign</button>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {assigning && (
        <ReassignModal task={assigning} onClose={() => setAssigning(null)}
          onSave={(staffId) => runAction(() => apiRequest(`/tasks/${assigning.task_id}/reassign`, { method: "POST", body: JSON.stringify({ staff_id: staffId }) }),
            setFlash, "Task assigned.", () => { setAssigning(null); reload(); })} />
      )}
    </Page>
  );
}
