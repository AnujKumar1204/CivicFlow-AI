import { useState } from "react";
import { apiRequest } from "../../services/api";
import { Card, Empty, ErrorBox, Flash, Page, Spinner, fmtDate, runAction, useApi } from "../../components/ui";

export default function Reviews() {
  const { data, error, loading, reload } = useApi("/admin/incident-reviews/", { interval: 15000 });
  const [flash, setFlash] = useState(null);

  const decide = (review, decision) =>
    runAction(
      () => apiRequest(`/admin/incident-reviews/${review.complaint_id}/${decision}`, { method: "POST" }),
      setFlash,
      decision === "approve" ? "Linked to the existing incident." : "Kept separate - a new incident and task were created.",
      reload
    );

  return (
    <Page title="Duplicate review"
      subtitle="The AI found these complaints similar to an open incident, but not similar enough to merge automatically. You decide.">
      <Flash flash={flash} onClose={() => setFlash(null)} />
      {loading && <Spinner />}
      <ErrorBox error={error} />
      {data?.reviews.length === 0 && <Card><Empty>No uncertain duplicates to review.</Empty></Card>}
      <div className="stack">
        {data?.reviews.map((r) => (
          <Card key={r.complaint_id}
            title={<h2>Similarity {r.similarity_score != null ? Math.round(r.similarity_score * 100) : "?"}%</h2>}
            actions={<div className="row">
              <button className="btn" onClick={() => decide(r, "approve")}>Same problem - link</button>
              <button className="btn secondary" onClick={() => decide(r, "reject")}>Different - keep separate</button>
            </div>}>
            <div className="grid g2">
              <div className="stack-sm">
                <span className="small muted">New complaint · {r.category} · {fmtDate(r.created_at)}</span>
                <strong>{r.title}</strong>
                <div className="quote">{r.description}</div>
              </div>
              <div className="stack-sm">
                <span className="small muted">Suggested existing incident</span>
                <strong>{r.candidate_incident_title || "(incident no longer available)"}</strong>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </Page>
  );
}
