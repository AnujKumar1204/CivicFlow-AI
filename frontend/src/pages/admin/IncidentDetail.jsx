import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, UserCog, XCircle } from "lucide-react";
import { apiRequest } from "../../services/api";
import CampusMap from "../../components/CampusMap";
import {
  AgentTrace, Card, Confidence, ErrorBox, Flash, Modal, Page, PRIORITY_COLORS, PriorityBadge, Spinner, StatusBadge,
  assetUrl, fmtDate, label, pct, runAction, useApi,
} from "../../components/ui";

const NEXT_STATUS = { open: "under_review", under_review: "acknowledged", acknowledged: "in_progress", in_progress: "resolved", resolved: "closed" };

export default function IncidentDetail() {
  const { incidentId } = useParams();
  const { data: inc, error, reload } = useApi(`/incidents/${incidentId}`, { interval: 10000 });
  const [flash, setFlash] = useState(null);
  const [modal, setModal] = useState(null);

  if (error) return <Page title="Incident"><ErrorBox error={error} /></Page>;
  if (!inc) return <Page title="Incident"><Spinner /></Page>;

  const act = (fn, message) => runAction(fn, setFlash, message, () => { setModal(null); reload(); });
  const send = (path, method, body) => apiRequest(path, { method, body: body ? JSON.stringify(body) : undefined });
  const next = NEXT_STATUS[inc.status];

  return (
    <Page title={inc.title} subtitle={`${inc.category} · ${inc.location_name || "pinned location"} · reported ${fmtDate(inc.created_at)}`}
      actions={<Link className="btn secondary" to="/admin/incidents"><ArrowLeft size={16} /> All incidents</Link>}>
      <Flash flash={flash} onClose={() => setFlash(null)} />
      <div className="split">
        <div className="stack">
          <Card title="Incident" actions={next && (
            <button className="btn secondary sm" onClick={() => act(() => send(`/incidents/${inc.incident_id}/status`, "PATCH", { status: next }), `Status changed to ${label(next)}.`)}>
              Mark {label(next)}
            </button>)}>
            <dl className="kv">
              <dt>Status</dt><dd className="row"><StatusBadge value={inc.status} />{inc.escalated && <span className="badge b-critical">escalated by agent</span>}</dd>
              <dt>Priority</dt>
              <dd className="row">
                <PriorityBadge value={inc.priority} />
                <span className="small muted">{inc.priority_overridden ? "set by admin" : "set by AI"}</span>
                <button className="btn ghost sm" onClick={() => setModal({ type: "priority" })}>Override</button>
              </dd>
              <dt>AI reasoning</dt><dd className="small">{inc.ai_priority_reason || "-"}</dd>
              <dt>Reports</dt><dd>{inc.complaints.length} student complaint(s)</dd>
            </dl>
          </Card>

          {inc.tasks.map((task) => (
            <Card key={task.task_id} title="Maintenance task" actions={<div className="row"><PriorityBadge value={task.priority} /><StatusBadge value={task.status} /></div>}>
              <dl className="kv">
                <dt>Due</dt><dd>{fmtDate(task.due_at)}</dd>
                <dt>Declined</dt><dd>{task.rejection_count} time(s){task.rejection_count >= 3 ? " - agent stopped, assign manually" : ""}</dd>
                {task.blocked_reason && <><dt>Blocked</dt><dd>{task.blocked_reason}</dd></>}
                {task.completion_notes && <><dt>Completion notes</dt><dd>{task.completion_notes}</dd></>}
              </dl>
              {(task.before_image_url || task.after_image_url) && (
                <div className="photos mt">
                  {task.before_image_url && <figure><figcaption className="small muted">Before</figcaption><img className="photo" src={assetUrl(task.before_image_url)} alt="Before" /></figure>}
                  {task.after_image_url && <figure><figcaption className="small muted">After</figcaption><img className="photo" src={assetUrl(task.after_image_url)} alt="After" /></figure>}
                </div>
              )}
              {task.status === "pending_verification" && (
                <div className="row mt">
                  <button className="btn success" onClick={() => act(() => send(`/tasks/${task.task_id}/verify-completion`, "POST"), "Verified - incident resolved and students notified.")}>
                    <CheckCircle2 size={16} /> Verify completion
                  </button>
                  <button className="btn secondary" onClick={() => setModal({ type: "rejectCompletion", task })}><XCircle size={16} /> Send back</button>
                </div>
              )}
              {!["completed", "cancelled", "pending_verification"].includes(task.status) && (
                <div className="row mt">
                  <button className="btn secondary sm" onClick={() => setModal({ type: "reassign", task })}><UserCog size={15} /> Assign / reassign</button>
                </div>
              )}

              <h3 className="mt mb">Assignment history</h3>
              {task.assignments.length === 0 && <p className="small muted">No assignments yet.</p>}
              <ul className="timeline">
                {task.assignments.map((a) => (
                  <li key={a.assignment_id}>
                    <div className="row"><strong>{a.staff_name}</strong><span className="small muted">{a.department}</span><StatusBadge value={a.status} />
                      {!a.is_current && a.status !== "rejected" && <span className="badge">withdrawn</span>}</div>
                    <div className="small muted">{fmtDate(a.assigned_at)}{a.reason ? ` · ${a.reason}` : ""}</div>
                  </li>
                ))}
              </ul>

              <h3 className="mt mb">Agent & admin decisions</h3>
              <ul className="timeline">
                {task.decisions.map((d, i) => (
                  <li key={i}>
                    <div className="node">{label(d.action)}</div>
                    <div className="small muted">{fmtDate(d.created_at)} · {d.actor_type}</div>
                    {d.details?.explanation && <div className="small">{d.details.explanation}</div>}
                    {d.details?.reason && <div className="small">{d.details.reason}</div>}
                  </li>
                ))}
              </ul>
            </Card>
          ))}
        </div>

        <div className="stack">
          <Card title="Location">
            <CampusMap center={inc.latitude ? [inc.latitude, inc.longitude] : undefined} zoom={18}
              markers={[
                { id: "incident", latitude: inc.latitude, longitude: inc.longitude, color: PRIORITY_COLORS[inc.priority], radius: 13, label: "Incident" },
                ...inc.complaints.map((c) => ({ id: c.complaint_id, latitude: c.latitude, longitude: c.longitude, color: "#3757d6", radius: 5, label: c.reporter })),
              ]} />
          </Card>
          <Card title={`Student complaints (${inc.complaints.length})`}>
            <div className="stack">{inc.complaints.map((c) => <ComplaintPanel key={c.complaint_id} c={c} />)}</div>
          </Card>
        </div>
      </div>

      {modal?.type === "priority" && (
        <PriorityModal current={inc.priority} onClose={() => setModal(null)}
          onSave={(priority) => act(() => send(`/incidents/${inc.incident_id}/priority`, "PATCH", { priority }), `Priority set to ${priority}.`)} />
      )}
      {modal?.type === "reassign" && (
        <ReassignModal task={modal.task} onClose={() => setModal(null)}
          onSave={(staffId) => act(() => send(`/tasks/${modal.task.task_id}/reassign`, "POST", { staff_id: staffId }), "Task assigned.")} />
      )}
      {modal?.type === "rejectCompletion" && (
        <SendBackModal onClose={() => setModal(null)}
          onSave={(reason) => act(() => send(`/tasks/${modal.task.task_id}/reject-completion`, "POST", { reason }), "Sent back to the worker.")} />
      )}
    </Page>
  );
}

function ComplaintPanel({ c }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="card flat">
      <div className="card-body stack-sm">
        <div className="row between"><strong>{c.title}</strong><span className="small muted">{c.reporter} · {fmtDate(c.created_at)}</span></div>
        <p className="small">{c.description}</p>
        {c.image_url && <img className="photo" src={assetUrl(c.image_url)} alt="Complaint" />}
        <div className="small">
          <span className="badge b-ai">AI: {c.ai_category} {pct(c.ai_category_confidence)}</span>{" "}
          {c.category_source === "student" && <span className="badge">student chose {c.category}</span>}
          {c.duplicate_score != null && <span className="badge b-info">similarity {c.duplicate_score}</span>}
        </div>
        <Confidence value={c.ai_category_confidence} />
        <button className="btn ghost sm" style={{ alignSelf: "flex-start" }} onClick={() => setOpen(!open)}>{open ? "Hide" : "Show"} agent trace</button>
        {open && <AgentTrace trace={c.agent_trace} />}
      </div>
    </div>
  );
}

function PriorityModal({ current, onClose, onSave }) {
  const [priority, setPriority] = useState(current);
  return (
    <Modal title="Override priority" onClose={onClose} footer={<>
      <button className="btn secondary" onClick={onClose}>Cancel</button>
      <button className="btn" onClick={() => onSave(priority)}>Save</button>
    </>}>
      <p className="small muted">After an override the agent never changes this incident's priority again. The decision is recorded in the audit log.</p>
      <label className="field">Priority
        <select value={priority} onChange={(e) => setPriority(e.target.value)}>
          {["critical", "high", "medium", "low"].map((p) => <option key={p}>{p}</option>)}
        </select>
      </label>
    </Modal>
  );
}

export function ReassignModal({ task, onClose, onSave }) {
  const { data } = useApi(`/tasks/${task.task_id}/candidates`);
  const [staffId, setStaffId] = useState("");
  const qualified = data?.filter((c) => c.matched_skills.length > 0) || [];
  return (
    <Modal title="Assign task" onClose={onClose} footer={<>
      <button className="btn secondary" onClick={onClose}>Cancel</button>
      <button className="btn" disabled={!staffId} onClick={() => onSave(staffId)}>Assign</button>
    </>}>
      <p className="small muted">Only workers with the required skills are listed. Workers outside their shift or at capacity are shown with the reason - you can still assign them.</p>
      {!data ? <Spinner /> : qualified.length === 0 ? <div className="alert warn">No worker has the skills for this category.</div> : (
        <div className="stack-sm">
          {qualified.map((c) => (
            <label key={c.staff_id} className="card flat" style={{ padding: 10, cursor: "pointer", borderColor: staffId === c.staff_id ? "var(--primary)" : undefined }}>
              <div className="row">
                <input type="radio" name="staff" checked={staffId === c.staff_id} onChange={() => setStaffId(c.staff_id)} />
                <strong>{c.name}</strong><span className="small muted">{c.department} · {c.active_tasks}/{c.max_active_tasks} tasks</span>
                {c.eligible ? <span className="badge b-low">eligible</span> : <span className="small" style={{ color: "var(--high)" }}>{c.reasons.join(" ")}</span>}
              </div>
            </label>
          ))}
        </div>
      )}
    </Modal>
  );
}

function SendBackModal({ onClose, onSave }) {
  const [reason, setReason] = useState("");
  return (
    <Modal title="Send completion back" onClose={onClose} footer={<>
      <button className="btn secondary" onClick={onClose}>Cancel</button>
      <button className="btn" disabled={reason.trim().length < 5} onClick={() => onSave(reason.trim())}>Send back</button>
    </>}>
      <label className="field">What still needs to be done?<textarea value={reason} onChange={(e) => setReason(e.target.value)} autoFocus /></label>
    </Modal>
  );
}
