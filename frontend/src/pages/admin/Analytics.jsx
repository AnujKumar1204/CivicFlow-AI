import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, CheckCircle2, ClipboardList, GitMerge, Timer, Wrench } from "lucide-react";
import CampusMap from "../../components/CampusMap";
import { Card, Empty, ErrorBox, Page, PRIORITY_COLORS, Spinner, Stat, useApi } from "../../components/ui";

const SERIES = "#2a78d6";
const AXIS = { fontSize: 12, fill: "#4a5872" };
const GRID = { stroke: "#e9edf3", vertical: false };

const Tip = ({ active, payload, label }) =>
  active && payload?.length ? (
    <div className="chart-tip"><strong>{label ?? payload[0].payload.name}</strong><div>{payload[0].name}: {payload[0].value}</div></div>
  ) : null;

const minutes = (value) => (value == null ? "-" : value >= 120 ? `${(value / 60).toFixed(1)} h` : `${Math.round(value)} min`);

export default function Analytics() {
  const { data, error } = useApi("/analytics/overview", { interval: 30000 });
  const { data: incidents } = useApi("/incidents/map", { interval: 30000 });

  if (error) return <Page title="Analytics"><ErrorBox error={error} /></Page>;
  if (!data) return <Page title="Analytics"><Spinner /></Page>;
  const s = data.summary;
  const byPriority = ["critical", "high", "medium", "low"].map((p) => ({
    name: p, value: data.incidents_by_priority.find((x) => x.priority === p)?.count || 0,
  }));

  return (
    <Page title="Analytics & hotspots" subtitle="Computed live from the database.">
      <div className="grid g3 mb">
        <Stat icon={ClipboardList} label="Complaints" value={s.total_complaints} hint={`${s.total_incidents} incidents`} />
        <Stat icon={GitMerge} label="Complaints per incident" value={s.total_incidents ? (s.total_complaints / s.total_incidents).toFixed(2) : "-"} hint="above 1 = duplicates consolidated" />
        <Stat icon={Wrench} label="Tasks completed" value={`${s.completed_tasks}/${s.total_tasks}`} tone="low" />
        <Stat icon={Timer} label="Overdue tasks" value={s.overdue_tasks} tone={s.overdue_tasks ? "critical" : undefined} />
        <Stat icon={Activity} label="Average work time" value={minutes(s.average_work_duration_minutes)} hint="start to completion" />
        <Stat icon={CheckCircle2} label="Average resolution time" value={minutes(s.average_completion_time_minutes)} hint="task created to completed" />
      </div>

      <div className="grid g2 mb">
        <Card title="Incidents by category">
          {data.incidents_by_category.length === 0 ? <Empty>No data yet.</Empty> : (
            <ResponsiveContainer width="100%" height={Math.max(220, data.incidents_by_category.length * 34)}>
              <BarChart data={data.incidents_by_category} layout="vertical" margin={{ left: 70, right: 16 }}>
                <CartesianGrid stroke="#e9edf3" horizontal={false} />
                <XAxis type="number" allowDecimals={false} tick={AXIS} />
                <YAxis type="category" dataKey="category" tick={AXIS} width={150} />
                <Tooltip content={<Tip />} cursor={{ fill: "#f1f4f8" }} />
                <Bar dataKey="count" name="Incidents" fill={SERIES} radius={[0, 4, 4, 0]} barSize={16} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>
        <Card title="Incidents by priority">
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={byPriority} margin={{ left: -10, right: 16 }}>
              <CartesianGrid {...GRID} />
              <XAxis dataKey="name" tick={AXIS} />
              <YAxis allowDecimals={false} tick={AXIS} />
              <Tooltip content={<Tip />} cursor={{ fill: "#f1f4f8" }} />
              <Bar dataKey="value" name="Incidents" barSize={36}
                shape={(p) => <rect x={p.x} y={p.y} width={p.width} height={p.height} rx={4} fill={PRIORITY_COLORS[p.name]} />} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <div className="grid g2 mb">
        <Card title="New incidents - last 7 days">
          {data.daily_incident_trends.length === 0 ? <Empty>No incidents in the last week.</Empty> : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={data.daily_incident_trends} margin={{ left: -10, right: 16, top: 8 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="date" tick={AXIS} tickFormatter={(d) => d.slice(5)} />
                <YAxis allowDecimals={false} tick={AXIS} />
                <Tooltip content={<Tip />} />
                <Line type="monotone" dataKey="count" name="Incidents" stroke={SERIES} strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Card>
        <Card title="Top locations" pad={false}>
          {data.top_locations.length === 0 ? <Empty>No location data yet.</Empty> : (
            <table>
              <thead><tr><th>Location</th><th>Code</th><th>Incidents</th></tr></thead>
              <tbody>{data.top_locations.map((l) => <tr key={l.location_id}><td>{l.name}</td><td className="mono">{l.building_code}</td><td>{l.incident_count}</td></tr>)}</tbody>
            </table>
          )}
        </Card>
      </div>

      <Card title="Complaint hotspots">
        <CampusMap className="tall"
          markers={(incidents || []).map((i) => ({
            id: i.incident_id, latitude: i.latitude, longitude: i.longitude, opacity: 0.55,
            color: ["resolved", "closed"].includes(i.status) ? "#2a78d6" : "#c92a2a",
            radius: 7 + Math.min(i.report_count, 10) * 2.5, label: `${i.title} - ${i.report_count} reports (${i.status})`,
          }))} />
        <div className="legend mt">
          <span><i style={{ background: "#c92a2a" }} />Still open</span>
          <span><i style={{ background: "#2a78d6" }} />Resolved</span>
          <span className="muted">Circle size = number of student reports</span>
        </div>
      </Card>
    </Page>
  );
}
