import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Card, Empty, ErrorBox, Page, PriorityBadge, Spinner, StatusBadge, timeAgo, useApi } from "../../components/ui";

const STATUSES = ["open", "under_review", "acknowledged", "in_progress", "resolved", "closed"];

export default function Incidents() {
  const navigate = useNavigate();
  const { data: categories } = useApi("/campus/categories");
  const [filters, setFilters] = useState({ search: "", status_filter: "", priority: "", category: "" });
  const [page, setPage] = useState(0);
  const query = new URLSearchParams(
    Object.entries({ ...filters, skip: page * 20, limit: 20 }).filter(([, v]) => v !== "")
  ).toString();
  const { data, error, loading } = useApi(`/incidents/dashboard/incidents?${query}`, { interval: 15000 });
  const set = (key) => (event) => { setPage(0); setFilters({ ...filters, [key]: event.target.value }); };

  return (
    <Page title="Incidents" subtitle="Each incident groups every student complaint about the same real-world problem.">
      <Card pad={false}>
        <div className="card-head">
          <div className="row" style={{ flex: 1 }}>
            <input placeholder="Search title or description" value={filters.search} onChange={set("search")} style={{ maxWidth: 260 }} />
            <select value={filters.status_filter} onChange={set("status_filter")} style={{ maxWidth: 170 }}>
              <option value="">All statuses</option>
              {STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
            </select>
            <select value={filters.priority} onChange={set("priority")} style={{ maxWidth: 150 }}>
              <option value="">All priorities</option>
              {["critical", "high", "medium", "low"].map((p) => <option key={p}>{p}</option>)}
            </select>
            <select value={filters.category} onChange={set("category")} style={{ maxWidth: 220 }}>
              <option value="">All categories</option>
              {categories?.map((c) => <option key={c.name}>{c.name}</option>)}
            </select>
          </div>
          <span className="small muted">{data?.total ?? 0} incidents</span>
        </div>
        {loading && <Spinner />}
        <ErrorBox error={error} />
        {data?.incidents.length === 0 && <Empty>No incidents match these filters.</Empty>}
        {data?.incidents.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Incident</th><th>Category</th><th>Priority</th><th>Status</th><th>Reports</th><th>Task</th><th>Reported</th></tr></thead>
              <tbody>
                {data.incidents.map((i) => (
                  <tr key={i.incident_id} className="clickable" onClick={() => navigate(`/admin/incidents/${i.incident_id}`)}>
                    <td><strong>{i.title}</strong><div className="small muted">{i.description.slice(0, 90)}</div></td>
                    <td className="small">{i.category}</td>
                    <td>
                      <PriorityBadge value={i.priority} />
                      {i.ai_predicted_priority && i.ai_predicted_priority !== i.priority && <div className="small muted">AI: {i.ai_predicted_priority}</div>}
                    </td>
                    <td><StatusBadge value={i.status} /></td>
                    <td>{i.complaint_count}</td>
                    <td>{i.maintenance_tasks[0] ? <StatusBadge value={i.maintenance_tasks[0].status} /> : <span className="muted small">none</span>}</td>
                    <td className="small muted">{timeAgo(i.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && data.total > 20 && (
          <div className="card-head">
            <button className="btn secondary sm" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
            <span className="small muted">Page {page + 1} of {Math.ceil(data.total / 20)}</span>
            <button className="btn secondary sm" disabled={(page + 1) * 20 >= data.total} onClick={() => setPage(page + 1)}>Next</button>
          </div>
        )}
      </Card>
    </Page>
  );
}
