import { apiRequest } from "../services/api";
import { Card, Empty, ErrorBox, Page, Spinner, timeAgo, useApi } from "../components/ui";

export default function Notifications() {
  const { data, error, loading, reload } = useApi("/notifications", { interval: 10000 });

  const markRead = async () => {
    await apiRequest("/notifications/read", { method: "POST" });
    reload();
  };

  return (
    <Page
      title="Notifications"
      subtitle="Updates from the CivicFlow agent about complaints and tasks."
      actions={<button className="btn secondary" onClick={markRead}>Mark all as read</button>}
    >
      <Card pad={false}>
        {loading && <Spinner />}
        <ErrorBox error={error} />
        {data?.items.length === 0 && <Empty>No notifications yet.</Empty>}
        {data?.items.map((n) => (
          <div key={n.id} className={`notice-item ${n.is_read ? "" : "unread"}`}>
            <div>
              <strong>{n.title}</strong>
              <div className="small">{n.message}</div>
            </div>
            <span className="muted small" style={{ whiteSpace: "nowrap" }}>{timeAgo(n.created_at)}</span>
          </div>
        ))}
      </Card>
    </Page>
  );
}
