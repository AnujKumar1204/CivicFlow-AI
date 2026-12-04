// import { useState } from "react";
// import { useNavigate } from "react-router-dom";
// import { AlertTriangle, Bot, CheckCircle2, ClipboardList, GitMerge, Timer, Users, Wrench } from "lucide-react";
// import { apiRequest } from "../../services/api";
// import CampusMap from "../../components/CampusMap";
// import {
//   Card, Empty, Flash, Page, PRIORITY_COLORS, PriorityBadge, Spinner, Stat, StatusBadge, timeAgo, useApi,
// } from "../../components/ui";

// export default function AdminOverview() {
//   const navigate = useNavigate();
//   const { data: summary, reload: reloadSummary } = useApi("/incidents/dashboard/summary", { interval: 10000 });
//   const { data: mapData, reload: reloadMap } = useApi("/incidents/map", { interval: 15000 });
//   const { data: taskData, reload: reloadTasks } = useApi("/tasks/all", { interval: 10000 });
//   const { data: reviews } = useApi("/admin/incident-reviews/", { interval: 20000 });
//   const { data: users } = useApi("/admin/users/");
//   const [flash, setFlash] = useState(null);

//   const runAgent = async () => {
//     try {
//       const result = await apiRequest("/tasks/agent/run", { method: "POST" });
//       setFlash({ type: "info", text: result.events.length ? `Agent: ${result.events.join("; ")}` : "Agent cycle ran - nothing needed attention." });
//       reloadSummary(); reloadMap(); reloadTasks();
//     } catch (err) {
//       setFlash({ type: "error", text: err.message });
//     }
//   };

//   if (!summary) return <Page title="Campus overview"><Spinner /></Page>;
//   const tasks = taskData?.tasks || [];
//   const attention = tasks.filter((t) => t.overdue || t.status === "blocked" || t.needs_admin || t.status === "pending_verification"
//     || (t.status === "open" && !t.staff_name));
//   const open = (mapData || []).filter((i) => !["resolved", "closed"].includes(i.status));
//   const staffCount = users?.users.filter((u) => u.role === "staff" && u.is_active).length;

//   return (
//     <Page title="Campus overview" subtitle="Live state of complaints, incidents and the maintenance workforce."
//       actions={<button className="btn secondary" onClick={runAgent}><Bot size={16} /> Run agent cycle now</button>}>
//       <Flash flash={flash} onClose={() => setFlash(null)} />
//       <div className="grid g4 mb">
//         <Stat icon={ClipboardList} label="Open incidents" value={summary.incidents.total - summary.incidents.resolved - summary.incidents.closed}
//           hint={`${summary.incidents.total} total`} />
//         <Stat icon={Wrench} label="Active tasks" value={summary.maintenance.active_tasks} hint={`${summary.maintenance.total_tasks} total`} />
//         <Stat icon={Timer} label="Overdue tasks" value={summary.maintenance.overdue_tasks} tone={summary.maintenance.overdue_tasks ? "critical" : undefined} />
//         <Stat icon={CheckCircle2} label="Resolved" value={summary.incidents.resolved + summary.incidents.closed} tone="low" />
//       </div>
//       <div className="grid g4 mb">
//         <Stat icon={GitMerge} label="Duplicate reviews" value={reviews?.total_pending ?? "-"} tone={reviews?.total_pending ? "medium" : undefined} />
//         <Stat icon={AlertTriangle} label="Need attention" value={attention.length} tone={attention.length ? "high" : undefined} />
//         <Stat icon={Users} label="Active staff" value={staffCount ?? "-"} />
//         <Stat icon={CheckCircle2} label="Awaiting verification" value={tasks.filter((t) => t.status === "pending_verification").length} />
//       </div>

//       <div className="split">
//         <Card title="Open incidents on campus">
//           <CampusMap className="tall"
//             markers={open.map((i) => ({
//               id: i.incident_id, latitude: i.latitude, longitude: i.longitude, color: PRIORITY_COLORS[i.priority],
//               radius: 7 + Math.min(i.report_count, 8) * 2, label: `${i.priority} · ${i.title} (${i.report_count} reports)`,
//               onClick: () => navigate(`/admin/incidents/${i.incident_id}`),
//             }))} />
//           <div className="legend mt">
//             {Object.entries(PRIORITY_COLORS).map(([k, c]) => <span key={k} style={{ textTransform: "capitalize" }}><i style={{ background: c }} />{k}</span>)}
//             <span className="muted">Circle size = number of student reports. Click a circle to open it.</span>
//           </div>
//         </Card>
//         <Card title="Needs attention" pad={false}>
//           {!taskData && <Spinner />}
//           {taskData && attention.length === 0 && <Empty>Nothing overdue, blocked or waiting.</Empty>}
//           {attention.slice(0, 12).map((t) => (
//             <div key={t.task_id} className="notice-item" style={{ cursor: "pointer" }} onClick={() => navigate(`/admin/incidents/${t.incident_id}`)}>
//               <div>
//                 <div className="row">
//                   <PriorityBadge value={t.priority} />
//                   <StatusBadge value={t.status} />
//                   {t.overdue && <span className="badge b-critical">overdue</span>}
//                   {t.needs_admin && <span className="badge b-high">declined 3x</span>}
//                 </div>
//                 <div style={{ marginTop: 6 }}>{t.title}</div>
//                 <div className="small muted">{t.staff_name || "Unassigned"} · {t.location_name || "-"}</div>
//               </div>
//               <span className="small muted">{timeAgo(t.created_at)}</span>
//             </div>
//           ))}
//         </Card>
//       </div>
//     </Page>
//   );
// }








// import { useMemo, useState } from "react";
// import { useNavigate } from "react-router-dom";
// import {
//   Activity, ArrowUpRight, Bot, CheckCircle2, Clock3, MapPin,
//   RefreshCw, ShieldAlert, Users, Wrench, ClipboardList, Zap,
// } from "lucide-react";
// import { apiRequest } from "../../services/api";
// import CampusMap from "../../components/CampusMap";
// import { ErrorBox, Flash, Page, Spinner, StatusBadge, PRIORITY_COLORS, useApi, timeAgo } from "../../components/ui";
// import "./AdminOverview.css";

// const PRIORITY_ORDER = ["critical", "high", "medium", "low"];

// const number = (value) => Number(value || 0).toLocaleString("en-IN");

// function shortLocation(item) {
//   return item.location_name || item.location || item.building_name || "Campus";
// }

// export default function AdminOverview() {
//   const navigate = useNavigate();
//   const { data: summary, reload: reloadSummary } = useApi("/incidents/dashboard/summary", { interval: 10000 });
//   const { data: mapData, reload: reloadMap } = useApi("/incidents/map", { interval: 15000 });
//   const { data: taskData, reload: reloadTasks } = useApi("/tasks/all", { interval: 10000 });
//   const { data: reviews } = useApi("/admin/incident-reviews/", { interval: 20000 });
//   const { data: users } = useApi("/admin/users/");
//   const { data: analytics } = useApi("/analytics/overview", { interval: 30000 });
//   const [flash, setFlash] = useState(null);
//   const [running, setRunning] = useState(false);

//   const tasks = taskData?.tasks || [];
//   const incidents = Array.isArray(mapData) ? mapData : [];
//   const openIncidents = incidents.filter((i) => !["resolved", "closed"].includes(i.status));
//   const activeStaff = users?.users?.filter((u) => u.role === "staff" && u.is_active).length ?? 0;
//   const activeTasks = summary?.maintenance?.active_tasks ?? tasks.filter((t) => ["assigned", "accepted", "in_progress"].includes(t.status)).length;
//   const awaiting = tasks.filter((t) => t.status === "pending_verification").length;
//   const unassigned = tasks.filter((t) => !t.staff_name && ["open", "pending", "blocked"].includes(t.status));
//   const attention = tasks.filter((t) => t.overdue || t.status === "blocked" || t.needs_admin || t.status === "pending_verification"
//     || (["open", "pending"].includes(t.status) && !t.staff_name));

//   const recent = useMemo(
//     () => [...incidents].sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0)).slice(0, 5),
//     [incidents],
//   );

//   const categoryRows = (analytics?.incidents_by_category || []).slice(0, 6);
//   const maxCategory = Math.max(1, ...categoryRows.map((r) => Number(r.count || 0)));
//   const locations = (analytics?.top_locations || []).slice(0, 5);
//   const priorityCounts = analytics?.incidents_by_priority || [];

//   const runAgent = async () => {
//     setRunning(true);
//     try {
//       const result = await apiRequest("/tasks/agent/run", { method: "POST" });
//       setFlash({
//         type: "info",
//         text: result.events?.length ? `Agent cycle: ${result.events.join(" · ")}` : "Agent cycle completed. No action was needed.",
//       });
//       reloadSummary();
//       reloadMap();
//       reloadTasks();
//     } catch (err) {
//       setFlash({ type: "error", text: err.message || "Could not run the agent cycle." });
//     } finally {
//       setRunning(false);
//     }
//   };

//   if (!summary) return <Page title="Operations center"><Spinner /></Page>;

//   const totalComplaints = summary.incidents?.total ?? analytics?.summary?.total_complaints ?? 0;
//   const totalIncidents = analytics?.summary?.total_incidents ?? summary.incidents?.total ?? 0;
//   const resolved = (summary.incidents?.resolved ?? 0) + (summary.incidents?.closed ?? 0);
//   const overdue = summary.maintenance?.overdue_tasks ?? tasks.filter((t) => t.overdue).length;

//   return (
//     <Page title="Operations center" subtitle="Campus service health, incident response and workforce activity.">
//       <div className="cf-dashboard">
//         <Flash flash={flash} onClose={() => setFlash(null)} />

//         <section className="cf-hero">
//           <div className="cf-hero-copy">
//             <div className="cf-eyebrow"><span className="cf-live-dot" /> CAMPUS OPERATIONS · LIVE</div>
//             <h2>Keep the campus<br /><span>running smoothly.</span></h2>
//             <p>Monitor reports, coordinate maintenance, and let the agent handle the next best action.</p>
//             <div className="cf-hero-actions">
//               <button className="cf-primary-btn" onClick={runAgent} disabled={running}>
//                 {running ? <RefreshCw size={16} className="cf-spin" /> : <Bot size={16} />}
//                 {running ? "Running agent..." : "Run agent cycle"}
//               </button>
//               <button className="cf-quiet-btn" onClick={() => navigate("/admin/tasks")}>Open task board <ArrowUpRight size={15} /></button>
//             </div>
//           </div>
//           <div className="cf-agent-orbit" aria-hidden="true">
//             <div className="cf-orbit-ring cf-ring-one" />
//             <div className="cf-orbit-ring cf-ring-two" />
//             <div className="cf-orbit-core"><Bot size={34} /></div>
//             <span className="cf-orbit-chip cf-chip-a"><Zap size={13} /> Triage</span>
//             <span className="cf-orbit-chip cf-chip-b"><CheckCircle2 size={13} /> Assign</span>
//             <span className="cf-orbit-chip cf-chip-c"><Activity size={13} /> Monitor</span>
//           </div>
//         </section>

//         <section className="cf-metrics">
//           <Metric icon={ClipboardList} label="Student complaints" value={number(totalComplaints)} note={`${number(totalIncidents)} grouped incidents`} tone="violet" />
//           <Metric icon={Wrench} label="Active maintenance" value={number(activeTasks)} note={`${number(tasks.length)} total tasks`} tone="blue" />
//           <Metric icon={ShieldAlert} label="Needs attention" value={number(attention.length)} note={`${number(overdue)} overdue`} tone="amber" />
//           <Metric icon={Users} label="Active staff" value={number(activeStaff)} note={`${number(awaiting)} awaiting verification`} tone="mint" />
//         </section>

//         <section className="cf-main-grid">
//           <div className="cf-panel cf-category-panel">
//             <PanelHeading icon={Activity} eyebrow="INTELLIGENCE" title="Complaint signals" description="Most reported categories across campus." />
//             {categoryRows.length ? (
//               <div className="cf-category-list">
//                 {categoryRows.map((row, index) => (
//                   <div className="cf-category-row" key={row.category || row.name || index}>
//                     <div className="cf-category-label">
//                       <span>{row.category || row.name}</span><strong>{number(row.count)}</strong>
//                     </div>
//                     <div className="cf-track"><span style={{ width: `${Math.min(100, (Number(row.count || 0) / maxCategory) * 100)}%` }} /></div>
//                   </div>
//                 ))}
//               </div>
//             ) : <div className="cf-empty">Category analytics will appear when available.</div>}
//             <div className="cf-panel-footer">
//               <span>{number(totalIncidents)} incidents analyzed</span>
//               <button onClick={() => navigate("/admin/analytics")}>View analytics <ArrowUpRight size={14} /></button>
//             </div>
//           </div>

//           <div className="cf-panel cf-map-panel">
//             <PanelHeading icon={MapPin} eyebrow="CAMPUS PULSE" title="Incident hotspots" description="Open reports by location and priority." />
//             <div className="cf-map-wrap">
//               <CampusMap className="tall"
//                 markers={openIncidents.map((i) => ({
//                   id: i.incident_id,
//                   latitude: i.latitude,
//                   longitude: i.longitude,
//                   color: PRIORITY_COLORS[i.priority] || "#6656d9",
//                   radius: 7 + Math.min(Number(i.report_count || 1), 8) * 1.7,
//                   label: `${i.priority || "open"} · ${i.title || "Incident"} (${i.report_count || 1} reports)`,
//                   onClick: () => navigate(`/admin/incidents/${i.incident_id}`),
//                 }))} />
//             </div>
//             <div className="cf-map-legend">
//               {PRIORITY_ORDER.map((priority) => (
//                 <span key={priority}><i style={{ background: PRIORITY_COLORS[priority] }} />{priority}</span>
//               ))}
//               <span className="cf-legend-note">Click a marker to inspect</span>
//             </div>
//           </div>
//         </section>

//         <section className="cf-lower-grid">
//           <div className="cf-panel cf-recent-panel">
//             <PanelHeading icon={ClipboardList} eyebrow="LATEST ACTIVITY" title="Recent incidents" description="The newest reports from around campus." />
//             {recent.length ? (
//               <div className="cf-recent-list">
//                 {recent.map((incident) => (
//                   <button className="cf-incident-row" key={incident.incident_id} onClick={() => navigate(`/admin/incidents/${incident.incident_id}`)}>
//                     <span className="cf-incident-icon" style={{ color: PRIORITY_COLORS[incident.priority] || "#6656d9" }}><ClipboardList size={17} /></span>
//                     <span className="cf-incident-info">
//                       <strong>{incident.title || "Campus incident"}</strong>
//                       <small>{incident.category || "Uncategorized"} · {shortLocation(incident)}</small>
//                     </span>
//                     <span className="cf-incident-state"><StatusBadge value={incident.status} /><small>{timeAgo(incident.created_at)}</small></span>
//                     <ArrowUpRight size={15} className="cf-row-arrow" />
//                   </button>
//                 ))}
//               </div>
//             ) : <div className="cf-empty">No incidents to display yet.</div>}
//             <div className="cf-panel-footer">
//               <span>{number(openIncidents.length)} currently open</span>
//               <button onClick={() => navigate("/admin/incidents")}>All incidents <ArrowUpRight size={14} /></button>
//             </div>
//           </div>

//           <div className="cf-panel cf-queue-panel">
//             <PanelHeading icon={Clock3} eyebrow="WORKFORCE" title="Task queue" description="Tasks that may need a human decision." />
//             <div className="cf-queue-summary">
//               <div><strong>{number(unassigned.length)}</strong><span>Unassigned</span></div>
//               <div><strong>{number(awaiting)}</strong><span>For verification</span></div>
//               <div><strong>{number(reviews?.total_pending ?? 0)}</strong><span>Duplicate reviews</span></div>
//             </div>
//             {tasks.length ? (
//               <div className="cf-queue-list">
//                 {tasks.filter((t) => !["completed", "cancelled"].includes(t.status)).slice(0, 4).map((task) => (
//                   <button key={task.task_id} className="cf-queue-item" onClick={() => navigate(`/admin/incidents/${task.incident_id}`)}>
//                     <span className="cf-queue-priority" style={{ background: PRIORITY_COLORS[task.priority] || "#8792a6" }} />
//                     <span className="cf-queue-text"><strong>{task.title}</strong><small>{task.staff_name || "Awaiting assignment"} · {shortLocation(task)}</small></span>
//                     <StatusBadge value={task.status} />
//                   </button>
//                 ))}
//               </div>
//             ) : <div className="cf-empty">No maintenance tasks created yet.</div>}
//             <div className="cf-panel-footer">
//               <span>{number(attention.length)} items flagged</span>
//               <button onClick={() => navigate("/admin/tasks")}>Manage tasks <ArrowUpRight size={14} /></button>
//             </div>
//           </div>
//         </section>

//         <section className="cf-bottom-strip">
//           <div className="cf-bottom-title"><span className="cf-bottom-icon"><CheckCircle2 size={17} /></span><div><strong>Resolution progress</strong><small>Resolved or closed incidents</small></div></div>
//           <div className="cf-progress-track"><span style={{ width: `${totalIncidents ? Math.min(100, (resolved / totalIncidents) * 100) : 0}%` }} /></div>
//           <strong className="cf-progress-value">{totalIncidents ? Math.round((resolved / totalIncidents) * 100) : 0}%</strong>
//           <button className="cf-quiet-btn" onClick={() => navigate("/admin/analytics")}>See performance <ArrowUpRight size={15} /></button>
//         </section>
//       </div>
//     </Page>
//   );
// }

// function Metric({ icon: Icon, label, value, note, tone }) {
//   return (
//     <article className={`cf-metric cf-tone-${tone}`}>
//       <div className="cf-metric-top"><span className="cf-metric-icon"><Icon size={18} /></span><span className="cf-metric-dot" /></div>
//       <div className="cf-metric-label">{label}</div>
//       <div className="cf-metric-value">{value}</div>
//       <div className="cf-metric-note">{note}</div>
//     </article>
//   );
// }

// function PanelHeading({ icon: Icon, eyebrow, title, description }) {
//   return (
//     <div className="cf-panel-heading">
//       <span className="cf-panel-icon"><Icon size={17} /></span>
//       <div><small>{eyebrow}</small><h3>{title}</h3><p>{description}</p></div>
//     </div>
//   );
// }








import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity, Bot, CheckCircle2, ClipboardList, Droplets, Laptop, Lightbulb,
  MapPin, Trash2, Users, Wrench, BedDouble, ArrowRight, RefreshCw,
} from "lucide-react";
import { apiRequest } from "../../services/api";
import CampusMap from "../../components/CampusMap";
import {
  ErrorBox, Flash, Page, PRIORITY_COLORS, Spinner, StatusBadge, useApi,
} from "../../components/ui";
import "./AdminOverview.css";

const CATEGORY_ICONS = {
  "sanitation & cleanliness": Trash2,
  electrical: Lightbulb,
  "plumbing & water supply": Droplets,
  "it & networking": Laptop,
  "hostel & accommodation": BedDouble,
};

const number = (value) => Number(value || 0).toLocaleString();

export default function AdminOverview() {
  const navigate = useNavigate();
  const [flash, setFlash] = useState(null);
  const [running, setRunning] = useState(false);

  const { data: summary, error: summaryError, reload: reloadSummary } = useApi(
    "/incidents/dashboard/summary",
    { interval: 10000 }
  );
  const { data: analytics, error: analyticsError, reload: reloadAnalytics } = useApi(
    "/analytics/overview",
    { interval: 30000 }
  );
  const { data: mapData, error: mapError, reload: reloadMap } = useApi(
    "/incidents/map",
    { interval: 15000 }
  );
  const { data: recentData, error: recentError, reload: reloadRecent } = useApi(
    "/incidents/dashboard/incidents?skip=0&limit=5",
    { interval: 15000 }
  );
  const { data: users } = useApi("/admin/users/");

  const recentIncidents = recentData?.incidents || [];
  const categories = analytics?.incidents_by_category || [];
  const locations = analytics?.top_locations || [];
  const activeStaff = users?.users?.filter(
    (user) => user.role === "staff" && user.is_active
  ).length;

  const maxCategory = Math.max(1, ...categories.map((item) => item.count || 0));
  const maxLocation = Math.max(1, ...locations.map((item) => item.incident_count || 0));

  const mapMarkers = useMemo(
    () =>
      (mapData || [])
        .filter((incident) => incident.latitude != null && incident.longitude != null)
        .map((incident) => ({
          id: incident.incident_id,
          latitude: incident.latitude,
          longitude: incident.longitude,
          color: PRIORITY_COLORS[incident.priority] || "#3978dc",
          radius: 7 + Math.min(incident.report_count || 1, 8) * 2,
          label: `${incident.priority || "normal"} · ${incident.title} (${incident.report_count || 1} reports)`,
          onClick: () => navigate(`/admin/incidents/${incident.incident_id}`),
        })),
    [mapData, navigate]
  );

  const runAgent = async () => {
    setRunning(true);
    setFlash(null);
    try {
      const result = await apiRequest("/tasks/agent/run", { method: "POST" });
      setFlash({
        type: "success",
        text: result.events?.length
          ? `Agent cycle completed: ${result.events.join("; ")}`
          : "Agent cycle completed. Nothing needs attention right now.",
      });
      reloadSummary();
      reloadAnalytics();
      reloadMap();
      reloadRecent();
    } catch (error) {
      setFlash({ type: "error", text: error.message || "Unable to run the agent cycle." });
    } finally {
      setRunning(false);
    }
  };

  const totalIncidents = summary?.incidents?.total ?? analytics?.summary?.total_incidents ?? 0;
  const totalComplaints = analytics?.summary?.total_complaints;
  const activeTasks = summary?.maintenance?.active_tasks ?? 0;

  if (!summary && !analytics) {
    return (
      <Page title="Campus Overview" subtitle="Live campus incidents, complaint trends and location insights.">
        <ErrorBox error={summaryError || analyticsError} />
        {!summaryError && !analyticsError && <div className="civic-loading"><Spinner /></div>}
      </Page>
    );
  }

  return (
    <Page
      title="Campus Overview"
      subtitle="Live campus incidents, complaint trends and location insights."
      actions={
        <button className="civic-agent-btn" onClick={runAgent} disabled={running}>
          {running ? <RefreshCw size={17} className="civic-spin" /> : <Bot size={18} />}
          {running ? "Running agent..." : "Run agent cycle now"}
        </button>
      }
    >
      <div className="civic-overview">
        <Flash flash={flash} onClose={() => setFlash(null)} />
        <ErrorBox error={summaryError || analyticsError || mapError || recentError} />

        <section className="civic-stat-grid">
          <article className="civic-stat-card civic-stat-purple">
            <div className="civic-stat-icon"><ClipboardList size={27} /></div>
            <div className="civic-stat-copy">
              <span>Campus Incidents</span>
              <strong>{number(totalIncidents)}</strong>
              <small>{totalComplaints == null ? "Total incidents" : `${number(totalComplaints)} total complaints`}</small>
            </div>
            <div className="civic-stat-glow" />
          </article>

          <article className="civic-stat-card civic-stat-green">
            <div className="civic-stat-icon"><CheckCircle2 size={29} /></div>
            <div className="civic-stat-copy">
              <span>Active Tasks</span>
              <strong>{number(activeTasks)}</strong>
              <small>In Progress</small>
            </div>
          </article>

          <article className="civic-stat-card civic-stat-blue">
            <div className="civic-stat-icon"><Users size={29} /></div>
            <div className="civic-stat-copy">
              <span>Active Staff</span>
              <strong>{activeStaff == null ? "—" : number(activeStaff)}</strong>
              <small>Active Accounts</small>
            </div>
          </article>
        </section>

        <section className="civic-insight-grid">
          <article className="civic-panel">
            <div className="civic-panel-heading">
              <div className="civic-heading-icon civic-heading-purple"><Activity size={23} /></div>
              <div>
                <h2>Top Complaint Categories</h2>
                <p>Categories with the highest number of complaints.</p>
              </div>
            </div>
            <div className="civic-bars">
              {categories.length === 0 && <p className="civic-empty">No category data available yet.</p>}
              {categories.slice(0, 5).map((item) => {
                const Icon = CATEGORY_ICONS[item.category?.toLowerCase()] || Wrench;
                return (
                  <div className="civic-bar-row" key={item.category}>
                    <div className="civic-row-icon civic-row-icon-purple"><Icon size={19} /></div>
                    <div className="civic-bar-content">
                      <div className="civic-bar-label">
                        <strong>{item.category}</strong>
                        <b>{number(item.count)}</b>
                      </div>
                      <div className="civic-track">
                        <span
                          className="civic-fill civic-fill-purple"
                          style={{ width: `${Math.max(3, (item.count / maxCategory) * 100)}%` }}
                        />
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </article>

          <article className="civic-panel">
            <div className="civic-panel-heading">
              <div className="civic-heading-icon civic-heading-blue"><MapPin size={24} /></div>
              <div>
                <h2>Top Complaint Locations</h2>
                <p>Campus locations with the highest number of complaints.</p>
              </div>
            </div>
            <div className="civic-bars">
              {locations.length === 0 && <p className="civic-empty">No location data available yet.</p>}
              {locations.slice(0, 5).map((item) => (
                <div className="civic-bar-row" key={item.location_id}>
                  <div className="civic-row-icon civic-row-icon-blue"><MapPin size={19} fill="currentColor" /></div>
                  <div className="civic-bar-content">
                    <div className="civic-bar-label">
                      <strong>{item.name}</strong>
                      <b>{number(item.incident_count)}</b>
                    </div>
                    <div className="civic-track">
                      <span
                        className="civic-fill civic-fill-blue"
                        style={{ width: `${Math.max(3, (item.incident_count / maxLocation) * 100)}%` }}
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </article>
        </section>

        <section className="civic-bottom-grid">
          <article className="civic-panel civic-recent-panel">
            <div className="civic-panel-heading civic-recent-heading">
              <div className="civic-heading-icon civic-heading-purple"><ClipboardList size={22} /></div>
              <div>
                <h2>Recent Incidents</h2>
                <p>Latest complaints reported on campus.</p>
              </div>
              <button className="civic-view-all" onClick={() => navigate("/admin/incidents")}>
                View All Incidents <ArrowRight size={16} />
              </button>
            </div>

            {!recentData && !recentError && <div className="civic-table-loading"><Spinner /></div>}
            {recentData && recentIncidents.length === 0 && (
              <p className="civic-empty civic-table-empty">No incidents have been reported yet.</p>
            )}
            {recentIncidents.length > 0 && (
              <div className="civic-table-wrap">
                <table className="civic-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Complaint (Short)</th>
                      <th>Category</th>
                      <th>Location</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentIncidents.map((incident) => (
                      <tr
                        key={incident.incident_id}
                        onClick={() => navigate(`/admin/incidents/${incident.incident_id}`)}
                      >
                        <td className="civic-id">{String(incident.incident_id).slice(0, 9)}</td>
                        <td className="civic-complaint">{incident.title}</td>
                        <td><span className="civic-category-pill">{incident.category}</span></td>
                        <td>{incident.location_name || incident.location?.name || "—"}</td>
                        <td><StatusBadge value={incident.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </article>

          <article className="civic-panel civic-map-panel">
            <div className="civic-panel-heading">
              <div className="civic-heading-icon civic-heading-purple"><MapPin size={22} /></div>
              <div>
                <h2>Campus Map</h2>
                <p>Incident hotspots on campus.</p>
              </div>
            </div>
            {mapData ? (
              <>
                <CampusMap className="civic-campus-map" markers={mapMarkers} />
                <div className="civic-map-legend">
                  <span><i className="civic-dot civic-dot-critical" />High priority</span>
                  <span><i className="civic-dot civic-dot-medium" />Medium priority</span>
                  <span><i className="civic-dot civic-dot-low" />Low priority</span>
                </div>
              </>
            ) : !mapError && <div className="civic-map-loading"><Spinner /></div>}
          </article>
        </section>
      </div>
    </Page>
  );
}






            