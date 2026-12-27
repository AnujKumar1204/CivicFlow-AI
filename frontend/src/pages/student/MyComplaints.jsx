import { Link, useNavigate } from "react-router-dom";
import { FilePlus2 } from "lucide-react";
import { Card, Empty, ErrorBox, Page, PriorityBadge, Spinner, StatusBadge, timeAgo, useApi } from "../../components/ui";

const STEPS = ["submitted", "assigned", "in_progress", "resolved"];
export const stepIndex = (status) =>
  status === "closed" ? 3 : status === "under_review" ? 0 : Math.max(0, STEPS.indexOf(status));

export function ProgressSteps({ status }) {
  const at = stepIndex(status);
  return (
    <>
      <div className="progress-steps">{STEPS.map((s, i) => <div key={s} className={i <= at ? "on" : ""} />)}</div>
      <div className="progress-labels"><span>Submitted</span><span>Assigned</span><span>In progress</span><span>Resolved</span></div>
    </>
  );
}

export function ComplaintRow({ c }) {
  const navigate = useNavigate();
  return (
    <div className="card flat" style={{ cursor: "pointer" }} onClick={() => navigate(`/student/complaints/${c.id}`)}>
      <div className="card-body">
        <div className="row between">
          <div className="row">
            <strong>{c.title}</strong>
            <PriorityBadge value={c.priority} />
            <StatusBadge value={c.status} />
            {c.report_count > 1 && <span className="badge b-info">{c.report_count} reports</span>}
          </div>
          <span className="small muted">{timeAgo(c.created_at)}</span>
        </div>
        <div className="row small muted mt">
          <span>{c.category || "Classifying..."}{c.department ? ` - ${c.department}` : ""}</span>
          {c.location_name && <span>📍 {c.location_name}</span>}
          {c.assigned_worker && <span>👷 {c.assigned_worker.name}</span>}
        </div>
        <ProgressSteps status={c.status} />
      </div>
    </div>
  );
}

export default function MyComplaints() {
  const { data, error, loading } = useApi("/complaints/my", { interval: 10000 });
  return (
    <Page title="My complaints" subtitle="Updates automatically as the agent and staff act on your reports."
      actions={<Link className="btn" to="/student/submit"><FilePlus2 size={16} /> New complaint</Link>}>
      {loading && <Spinner />}
      <ErrorBox error={error} />
      {data?.length === 0 && <Card><Empty>You haven't reported anything yet.</Empty></Card>}
      <div className="stack">{data?.map((c) => <ComplaintRow key={c.id} c={c} />)}</div>
    </Page>
  );
}
