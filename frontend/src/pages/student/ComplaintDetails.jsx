import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import CampusMap from "../../components/CampusMap";
import {
  AgentTrace, Card, Confidence, ErrorBox, Page, PriorityBadge, Spinner, StatusBadge, assetUrl, fmtDate, pct, useApi,
} from "../../components/ui";
import { ProgressSteps } from "./MyComplaints";

export default function ComplaintDetails() {
  const { complaintId } = useParams();
  const { data: c, error } = useApi(`/complaints/${complaintId}`, { interval: 10000 });

  if (error) return <Page title="Complaint"><ErrorBox error={error} /></Page>;
  if (!c) return <Page title="Complaint"><Spinner /></Page>;

  return (
    <Page title={c.title} subtitle={`Reported ${fmtDate(c.created_at)} · Tracking ID ${c.id.slice(0, 8).toUpperCase()}`}
      actions={<Link className="btn secondary" to="/student/complaints"><ArrowLeft size={16} /> All complaints</Link>}>
      <div className="split">
        <div className="stack">
          <Card title="Status">
            <div className="row"><StatusBadge value={c.status} /><PriorityBadge value={c.priority} /></div>
            <ProgressSteps status={c.status} />
            <dl className="kv mt">
              <dt>Department</dt><dd>{c.department || "-"}</dd>
              <dt>Assigned worker</dt><dd>{c.assigned_worker ? `${c.assigned_worker.name} (${c.assigned_worker.department})` : "Not yet assigned"}</dd>
              <dt>Reports</dt><dd>{c.report_count > 1 ? `${c.report_count} students reported this problem - handled as one incident` : "Only you so far"}</dd>
              <dt>Priority reason</dt><dd className="small">{c.priority_reason || "-"}</dd>
            </dl>
          </Card>
          <Card title="Your report">
            <p>{c.description}</p>
            {c.image_url && <img className="photo mt" src={assetUrl(c.image_url)} alt="Reported problem" />}
          </Card>
          <Card title="What the agent did">
            <AgentTrace trace={c.agent_trace} />
          </Card>
        </div>
        <div className="stack">
          <Card className="ai-panel" title="AI classification">
            <dl className="kv">
              <dt>Model prediction</dt><dd>{c.ai_category || "-"}</dd>
              <dt>Confidence</dt><dd>{pct(c.ai_category_confidence)}<Confidence value={c.ai_category_confidence} /></dd>
              <dt>Category used</dt><dd>{c.category} <span className="muted small">({c.category_source === "ai" ? "from AI" : "your choice"})</span></dd>
              {c.duplicate_score != null && <><dt>Duplicate similarity</dt><dd>{c.duplicate_score}</dd></>}
            </dl>
          </Card>
          <Card title="Location">
            <CampusMap className="short" center={c.latitude ? [c.latitude, c.longitude] : undefined} zoom={18}
              markers={[{ id: "c", latitude: c.latitude, longitude: c.longitude, color: "#3757d6", radius: 10, label: c.location_name || "Reported here" }]} />
            {c.location_name && <p className="small muted mt">{c.location_name}</p>}
          </Card>
        </div>
      </div>
    </Page>
  );
}
