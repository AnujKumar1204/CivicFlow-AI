import { useState } from "react";
import { CheckCircle2, Clock, Navigation, PauseCircle, PlayCircle, XCircle } from "lucide-react";
import { apiRequest } from "../../services/api";
import CampusMap from "../../components/CampusMap";
import {
  Card, Empty, ErrorBox, Flash, Modal, Page, PRIORITY_COLORS, PriorityBadge, Spinner, StatusBadge,
  assetUrl, fmtDate, runAction, timeAgo, useApi,
} from "../../components/ui";

const post = (path, body) =>
  apiRequest(path, { method: "POST", body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined });

export default function StaffTasks() {
  const { data, error, loading, reload } = useApi("/staff/my-tasks", { interval: 8000 });
  const [flash, setFlash] = useState(null);
  const [modal, setModal] = useState(null);

  const act = (fn, message) => runAction(fn, setFlash, message, () => { setModal(null); reload(); });
  const tasks = data?.tasks || [];
  const offers = tasks.filter((t) => t.is_current && t.assignment_status === "assigned");
  const active = tasks.filter((t) => t.is_current && ["accepted", "in_progress"].includes(t.assignment_status));
  const history = tasks.filter((t) => !offers.includes(t) && !active.includes(t));

  return (
    <Page title="My tasks" subtitle="Tasks are assigned to you by the CivicFlow agent. This page refreshes automatically.">
      <Flash flash={flash} onClose={() => setFlash(null)} />
      {loading && <Spinner />}
      <ErrorBox error={error} />

      <div className="stack">
        <Card title={`New assignments (${offers.length})`}>
          {offers.length === 0 && <Empty>No new assignments. You will get a notification when the agent assigns you one.</Empty>}
          <div className="stack">
            {offers.map((t) => (
              <TaskCard key={t.assignment_id} t={t}>
                {t.explanation && <div className="alert info small">Why you: {t.explanation}</div>}
                <div className="row">
                  <button className="btn success" onClick={() => act(() => post(`/staff/assignments/${t.assignment_id}/accept`), "Task accepted.")}>
                    <CheckCircle2 size={16} /> Accept
                  </button>
                  <button className="btn secondary" onClick={() => setModal({ type: "reject", t })}><XCircle size={16} /> Decline</button>
                </div>
              </TaskCard>
            ))}
          </div>
        </Card>

        <Card title={`Active (${active.length})`}>
          {active.length === 0 && <Empty>Nothing in progress.</Empty>}
          <div className="stack">
            {active.map((t) => (
              <TaskCard key={t.assignment_id} t={t} showMap>
                {t.task_status === "blocked" && <div className="alert warn">Blocked: {t.blocked_reason}</div>}
                <div className="row">
                  {t.assignment_status === "accepted" && (
                    <button className="btn" onClick={() => act(() => post(`/staff/assignments/${t.assignment_id}/start`), "Work started.")}>
                      <PlayCircle size={16} /> Start work
                    </button>
                  )}
                  {t.task_status === "in_progress" && (
                    <>
                      <button className="btn success" onClick={() => setModal({ type: "complete", t })}><CheckCircle2 size={16} /> Complete with evidence</button>
                      <button className="btn secondary" onClick={() => setModal({ type: "block", t })}><PauseCircle size={16} /> Report blocked</button>
                    </>
                  )}
                  {t.task_status === "blocked" && (
                    <button className="btn" onClick={() => act(() => post(`/staff/assignments/${t.assignment_id}/resume`), "Work resumed.")}>
                      <PlayCircle size={16} /> Resume work
                    </button>
                  )}
                  {t.latitude && (
                    <a className="btn secondary" target="_blank" rel="noreferrer"
                      href={`https://www.google.com/maps/dir/?api=1&destination=${t.latitude},${t.longitude}`}>
                      <Navigation size={16} /> Directions
                    </a>
                  )}
                </div>
              </TaskCard>
            ))}
          </div>
        </Card>

        <Card title="History" pad={false}>
          {history.length === 0 ? <Empty>No past assignments.</Empty> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Task</th><th>Priority</th><th>Outcome</th><th>Assigned</th><th>Notes</th></tr></thead>
                <tbody>
                  {history.map((t) => (
                    <tr key={t.assignment_id}>
                      <td>{t.title}<div className="small muted">{t.location_name}</div></td>
                      <td><PriorityBadge value={t.priority} /></td>
                      <td>
                        <StatusBadge value={t.assignment_status} />
                        {t.task_status === "pending_verification" && <div className="small muted">awaiting admin check</div>}
                      </td>
                      <td className="small">{fmtDate(t.assigned_at)}</td>
                      <td className="small">{t.completion_notes || t.reassignment_reason || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {modal?.type === "reject" && (
        <ReasonModal title="Decline assignment" label="Why are you declining? The agent will pick another worker."
          onClose={() => setModal(null)}
          onSubmit={(reason) => act(() => post(`/staff/assignments/${modal.t.assignment_id}/reject`, { reason }))} />
      )}
      {modal?.type === "block" && (
        <ReasonModal title="Report task blocked" label="What is stopping you? Administrators will be alerted."
          onClose={() => setModal(null)}
          onSubmit={(reason) => act(() => post(`/staff/assignments/${modal.t.assignment_id}/block`, { reason }))} />
      )}
      {modal?.type === "complete" && <CompleteModal t={modal.t} onClose={() => setModal(null)} act={act} />}
    </Page>
  );
}

function TaskCard({ t, children, showMap }) {
  const overdue = t.due_at && new Date(t.due_at) < new Date();
  return (
    <div className="card flat">
      <div className="card-body stack-sm">
        <div className="row between">
          <div className="row">
            <PriorityBadge value={t.priority} />
            <StatusBadge value={t.task_status} />
            <span className="chip">{t.category}</span>
            {t.report_count > 1 && <span className="badge b-info">{t.report_count} student reports</span>}
          </div>
          <span className="row small" style={overdue ? { color: "var(--critical)", fontWeight: 600 } : { color: "var(--muted)" }}>
            <Clock size={14} /> {overdue ? "Overdue" : "Due"} {timeAgo(t.due_at)}
          </span>
        </div>
        <h3>{t.title}</h3>
        <div className="small muted">📍 {t.location_name || "Pinned location"} · about {t.estimated_duration_minutes} min</div>
        {t.complaint_descriptions?.slice(0, 3).map((text, i) => <div key={i} className="quote">"{text}"</div>)}
        {t.complaint_images?.length > 0 && (
          <div className="photos">{t.complaint_images.map((src) => <img key={src} className="photo" src={assetUrl(src)} alt="Reported problem" />)}</div>
        )}
        {showMap && t.latitude && (
          <CampusMap className="short" center={[t.latitude, t.longitude]} zoom={18}
            markers={[{ id: t.task_id, latitude: t.latitude, longitude: t.longitude, color: PRIORITY_COLORS[t.priority], radius: 11, label: t.location_name }]} />
        )}
        {children}
      </div>
    </div>
  );
}

function ReasonModal({ title, label, onClose, onSubmit }) {
  const [reason, setReason] = useState("");
  return (
    <Modal title={title} onClose={onClose} footer={<>
      <button className="btn secondary" onClick={onClose}>Cancel</button>
      <button className="btn" disabled={reason.trim().length < 3} onClick={() => onSubmit(reason.trim())}>Submit</button>
    </>}>
      <label className="field">{label}<textarea value={reason} onChange={(e) => setReason(e.target.value)} autoFocus /></label>
    </Modal>
  );
}

function CompleteModal({ t, onClose, act }) {
  const [notes, setNotes] = useState("");
  const [before, setBefore] = useState(null);
  const [after, setAfter] = useState(null);
  const submit = () => {
    const form = new FormData();
    form.append("completion_notes", notes.trim());
    if (before) form.append("before_image", before);
    if (after) form.append("after_image", after);
    act(() => post(`/staff/assignments/${t.assignment_id}/complete`, form), "Submitted - an administrator will verify it.");
  };
  return (
    <Modal title="Complete task" onClose={onClose} footer={<>
      <button className="btn secondary" onClick={onClose}>Cancel</button>
      <button className="btn success" disabled={!after || notes.trim().length < 5} onClick={submit}>Submit for verification</button>
    </>}>
      <p className="small muted">An "after" photo and notes are required. An administrator checks them before the incident is closed.</p>
      <label className="field">Before photo (optional)<input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setBefore(e.target.files[0])} /></label>
      <label className="field">After photo *<input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setAfter(e.target.files[0])} /></label>
      <label className="field">What did you do? *<textarea value={notes} onChange={(e) => setNotes(e.target.value)} /></label>
    </Modal>
  );
}
