import { Link } from "react-router-dom";
import { CheckCircle2, ClipboardList, FilePlus2, Loader2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { Card, Empty, Page, Spinner, Stat, useApi } from "../../components/ui";
import { ComplaintRow } from "./MyComplaints";

export default function StudentHome() {
  const { user } = useAuth();
  const { data, loading } = useApi("/complaints/my", { interval: 15000 });
  const open = data?.filter((c) => !["resolved", "closed"].includes(c.status)) || [];
  const resolved = (data?.length || 0) - open.length;

  return (
    <Page title={`Hello, ${user.full_name.split(" ")[0]}`} subtitle="See something broken on campus? Report it in under a minute."
      actions={<Link className="btn" to="/student/submit"><FilePlus2 size={16} /> Report a problem</Link>}>
      <div className="grid g3 mb">
        <Stat icon={ClipboardList} label="Total reports" value={data?.length ?? "-"} />
        <Stat icon={Loader2} label="Being worked on" value={open.length} tone="medium" />
        <Stat icon={CheckCircle2} label="Resolved" value={resolved} tone="low" />
      </div>
      <Card title="Recent complaints" actions={<Link to="/student/complaints">View all</Link>}>
        {loading && <Spinner />}
        {data?.length === 0 && <Empty>No complaints yet. <Link to="/student/submit">Report your first problem</Link>.</Empty>}
        <div className="stack">{data?.slice(0, 4).map((c) => <ComplaintRow key={c.id} c={c} />)}</div>
      </Card>
    </Page>
  );
}
