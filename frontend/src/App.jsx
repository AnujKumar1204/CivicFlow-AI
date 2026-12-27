import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import Layout from "./components/Layout";
import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";
import Notifications from "./pages/Notifications";
import StudentHome from "./pages/student/StudentHome";
import SubmitComplaint from "./pages/student/SubmitComplaint";
import MyComplaints from "./pages/student/MyComplaints";
import ComplaintDetails from "./pages/student/ComplaintDetails";
import StaffTasks from "./pages/staff/StaffTasks";
import StaffProfile from "./pages/staff/StaffProfile";
import AdminOverview from "./pages/admin/AdminOverview";
import Incidents from "./pages/admin/Incidents";
import IncidentDetail from "./pages/admin/IncidentDetail";
import TaskBoard from "./pages/admin/TaskBoard";
import Reviews from "./pages/admin/Reviews";
import Analytics from "./pages/admin/Analytics";
import AuditLog from "./pages/admin/AuditLog";
import Users from "./pages/admin/Users";


import LandingPage from "./pages/landing/LandingPage";



function RoleLayout({ role }) {
  return (
    <ProtectedRoute allowedRoles={[role]}>
      <Layout />
    </ProtectedRoute>
  );
}

function AppRoutes() {
  const { user, loading } = useAuth();
  if (loading) return <div className="app-loading">Loading CivicFlow AI...</div>;
  const home = user ? `/${user.role}` : "/login";

  return (
    <Routes>
      <Route path="/" element={user ? <Navigate to={home} replace /> : <LandingPage/>} />
      <Route path="/login" element={user ? <Navigate to={home} replace /> : <Login />} />
      <Route path="/register" element={user ? <Navigate to={home} replace /> : <Register />} />

      <Route path="/student" element={<RoleLayout role="student" />}>
        <Route index element={<StudentHome />} />
        <Route path="submit" element={<SubmitComplaint />} />
        <Route path="complaints" element={<MyComplaints />} />
        <Route path="complaints/:complaintId" element={<ComplaintDetails />} />
        <Route path="notifications" element={<Notifications />} />
      </Route>

      <Route path="/staff" element={<RoleLayout role="staff" />}>
        <Route index element={<StaffTasks />} />
        <Route path="profile" element={<StaffProfile />} />
        <Route path="notifications" element={<Notifications />} />
      </Route>

      <Route path="/admin" element={<RoleLayout role="admin" />}>
        <Route index element={<AdminOverview />} />
        <Route path="incidents" element={<Incidents />} />
        <Route path="incidents/:incidentId" element={<IncidentDetail />} />
        <Route path="tasks" element={<TaskBoard />} />
        <Route path="reviews" element={<Reviews />} />
        <Route path="analytics" element={<Analytics />} />
        <Route path="audit" element={<AuditLog />} />
        <Route path="users" element={<Users />} />
        <Route path="notifications" element={<Notifications />} />
      </Route>

      <Route path="*" element={<Navigate to={home} replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}
