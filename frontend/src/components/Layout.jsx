import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity, BarChart3, Bell, ClipboardList, FilePlus2, GitMerge, LayoutDashboard, ListChecks,
  LogOut, ScrollText, ShieldCheck, User, Users, Wrench,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useApi } from "./ui";

const NAV = {
  student: [
    { to: "/student", label: "Home", icon: LayoutDashboard, end: true },
    { to: "/student/submit", label: "Report a problem", icon: FilePlus2 },
    { to: "/student/complaints", label: "My complaints", icon: ClipboardList },
  ],
  staff: [
    { to: "/staff", label: "My tasks", icon: Wrench, end: true },
    { to: "/staff/profile", label: "Profile & shifts", icon: User },
  ],
  admin: [
    { section: "Operations" },
    { to: "/admin", label: "Overview", icon: LayoutDashboard, end: true },
    { to: "/admin/incidents", label: "Incidents", icon: Activity },
    { to: "/admin/tasks", label: "Tasks & assignments", icon: ListChecks },
    { to: "/admin/reviews", label: "Duplicate review", icon: GitMerge, badge: "reviews" },
    { section: "Insights" },
    { to: "/admin/analytics", label: "Analytics & hotspots", icon: BarChart3 },
    { to: "/admin/audit", label: "Audit log", icon: ScrollText },
    { section: "Manage" },
    { to: "/admin/users", label: "Users & staff", icon: Users },
  ],
};

const SUBTITLE = { student: "Student portal", staff: "Staff workspace", admin: "Administrator" };

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { data: notes } = useApi("/notifications", { interval: 10000 });
  const { data: reviews } = useApi(user.role === "admin" ? "/admin/incident-reviews/" : null, { interval: 20000 });
  const counts = { reviews: reviews?.total_pending || 0 };

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><ShieldCheck size={20} /></div>
          <div>
            <strong>CivicFlow AI</strong>
            <small>{SUBTITLE[user.role]}</small>
          </div>
        </div>
        <nav className="nav">
          {NAV[user.role].map((item, index) =>
            item.section ? (
              <div className="nav-label" key={index}>{item.section}</div>
            ) : (
              <NavLink key={item.to} to={item.to} end={item.end}>
                <item.icon size={17} />
                {item.label}
                {item.badge && counts[item.badge] > 0 && <span className="count">{counts[item.badge]}</span>}
              </NavLink>
            )
          )}
          <NavLink to={`/${user.role}/notifications`}>
            <Bell size={17} />
            Notifications
            {notes?.unread > 0 && <span className="count">{notes.unread}</span>}
          </NavLink>
        </nav>
        <div className="sidebar-user">
          <div>
            <strong>{user.full_name}</strong>
            <span>{user.role}</span>
          </div>
          <button
            onClick={() => {
              logout();
              navigate("/login");
            }}
          >
            <LogOut size={15} /> Sign out
          </button>
        </div>
      </aside>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
