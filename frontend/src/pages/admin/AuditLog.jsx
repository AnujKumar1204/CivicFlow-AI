import { useState } from "react";
import { Card, Empty, ErrorBox, Page, Spinner, fmtDate, label, useApi } from "../../components/ui";

function summarize(details) {
  if (!details) return "";
  if (details.trace) return details.trace.map((s) => s.summary).join(" → ");
  const keys = ["explanation", "reason", "staff_name", "new_priority", "new_status", "task_title", "similarity_score"];
  return keys.filter((k) => details[k] != null).map((k) => `${label(k)}: ${details[k]}`).join(" · ");
}

export default function AuditLog() {
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const { data, error, loading } = useApi(`/admin/audit?q=${encodeURIComponent(query)}`, { interval: 15000 });

  return (
    <Page title="Audit log" subtitle="Every decision made by the agent, staff and administrators.">
      <Card pad={false}>
        <form className="card-head" onSubmit={(e) => { e.preventDefault(); setQuery(search); }}>
          <div className="row" style={{ flex: 1 }}>
            <input placeholder="Filter by action or actor (e.g. agent, rejected, priority)" value={search} onChange={(e) => setSearch(e.target.value)} />
            <button className="btn secondary">Filter</button>
          </div>
        </form>
        {loading && <Spinner />}
        <ErrorBox error={error} />
        {data?.length === 0 && <Empty>No matching entries.</Empty>}
        {data?.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Details</th></tr></thead>
              <tbody>
                {data.map((log) => (
                  <tr key={log.id}>
                    <td className="small" style={{ whiteSpace: "nowrap" }}>{fmtDate(log.created_at)}</td>
                    <td className="small">{log.actor_name || <span className="badge b-ai">{log.actor_type}</span>}</td>
                    <td className="small" style={{ textTransform: "capitalize" }}>{label(log.action)}<div className="muted">{log.entity_type}</div></td>
                    <td className="small muted" style={{ maxWidth: 520 }}>{summarize(log.details)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </Page>
  );
}
