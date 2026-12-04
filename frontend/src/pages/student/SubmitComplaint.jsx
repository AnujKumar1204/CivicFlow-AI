import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Brain, CheckCircle2, LocateFixed, Send } from "lucide-react";
import { apiRequest } from "../../services/api";
import CampusMap, { CAMPUS_CENTER } from "../../components/CampusMap";
import {
  AgentTrace, Card, Confidence, ErrorBox, Page, PriorityBadge, StatusBadge, pct, useApi,
} from "../../components/ui";

const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];

function distanceKm(a, b) {
  const rad = (d) => (d * Math.PI) / 180;
  const dLat = rad(b[0] - a[0]);
  const dLng = rad(b[1] - a[1]);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a[0])) * Math.cos(rad(b[0])) * Math.sin(dLng / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

export default function SubmitComplaint() {
  const { data: locations } = useApi("/campus/locations");
  const { data: categories } = useApi("/campus/categories");

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("");
  const [locationId, setLocationId] = useState("");
  const [point, setPoint] = useState(null);
  const [image, setImage] = useState(null);
  const [gpsMessage, setGpsMessage] = useState("");
  const [preview, setPreview] = useState(null);
  const [previewing, setPreviewing] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);

  const imageUrl = useMemo(() => (image ? URL.createObjectURL(image) : ""), [image]);
  useEffect(() => () => imageUrl && URL.revokeObjectURL(imageUrl), [imageUrl]);

  // live AI preview while typing
  useEffect(() => {
    if (description.trim().length < 10) {
      setPreview(null);
      setPreviewing(false);
      return undefined;
    }
    let cancelled = false;
    setPreviewing(true);
    const id = setTimeout(async () => {
      try {
        const nextPreview = await apiRequest("/ai/preview", { method: "POST", body: JSON.stringify({ title, description }) });
        if (!cancelled) setPreview(nextPreview);
      } catch {
        if (!cancelled) setPreview(null);
      } finally {
        if (!cancelled) setPreviewing(false);
      }
    }, 600);
    return () => { cancelled = true; clearTimeout(id); };
  }, [title, description]);

  const chooseBuilding = (id) => {
    setLocationId(id);
    const building = locations?.find((l) => l.id === id);
    if (building) setPoint({ latitude: building.latitude, longitude: building.longitude });
  };

  const useGps = () => {
    if (!navigator.geolocation) return setGpsMessage("Your browser does not support location services.");
    setGpsMessage("Getting your location...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const here = { latitude: pos.coords.latitude, longitude: pos.coords.longitude };
        setPoint(here);
        setLocationId("");
        const far = distanceKm(CAMPUS_CENTER, [here.latitude, here.longitude]) > 2;
        setGpsMessage(far
          ? "You seem to be off campus - pick the building or click the map instead."
          : `Location found (accurate to about ${Math.round(pos.coords.accuracy)} m). Drag the map or click to adjust.`);
      },
      (err) => setGpsMessage(
        err.code === 1 ? "Location permission was denied. Pick a building or click the map instead."
          : "Could not get your location. Pick a building or click the map instead."),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
  };

  const pickImage = (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    if (!ALLOWED_TYPES.includes(file.type)) return setError("Only JPEG, PNG and WEBP images are allowed.");
    if (file.size > 5 * 1024 * 1024) return setError("Image size must not exceed 5 MB.");
    setError("");
    setImage(file);
  };

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    if (!point && !locationId) return setError("Choose a building, use GPS, or click the map to set the location.");
    const form = new FormData();
    form.append("title", title.trim());
    form.append("description", description.trim());
    if (category) form.append("category", category);
    if (locationId) form.append("location_id", locationId);
    if (point) {
      form.append("latitude", String(point.latitude));
      form.append("longitude", String(point.longitude));
    }
    if (image) form.append("image", image);
    setSubmitting(true);
    try {
      setResult(await apiRequest("/complaints", { method: "POST", body: form }));
      setTitle("");
      setDescription("");
      setCategory("");
      setImage(null);
      setPreview(null);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const buildingMarkers = (locations || []).map((l) => ({
    id: l.id, latitude: l.latitude, longitude: l.longitude, radius: 6, color: "#8792a8", opacity: 0.7,
    label: `${l.name} (${l.building_code})`, onClick: () => chooseBuilding(l.id),
  }));

  return (
    <Page title="Report a campus problem" subtitle="Describe the issue in your own words. The AI works out the category, urgency and who should fix it.">
      {result && <SubmissionResult result={result} onClose={() => setResult(null)} />}

      <form className="split" onSubmit={submit}>
        <div className="stack">
          <Card title="What is the problem?">
            <div className="stack">
              <label className="field">Short title
                <input value={title} onChange={(e) => setTitle(e.target.value)} required minLength={5} maxLength={200}
                  placeholder="e.g. Water leaking in AB1 washroom" />
              </label>
              <label className="field">Describe your problem
                <textarea value={description} onChange={(e) => setDescription(e.target.value)} required minLength={10}
                  placeholder="What is wrong, where exactly, and since when?" />
              </label>
              <label className="field">Category
                <select value={category} onChange={(e) => setCategory(e.target.value)}>
                  <option value="">Let the AI decide (recommended)</option>
                  {categories?.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}
                </select>
              </label>
              <label className="field">Photo (optional)
                <input type="file" accept="image/jpeg,image/png,image/webp" onChange={pickImage} />
              </label>
              {imageUrl && <img className="photo" src={imageUrl} alt="Selected upload" />}
            </div>
          </Card>

          <Card title="Where is it?" actions={<button type="button" className="btn secondary sm" onClick={useGps}><LocateFixed size={15} /> Use my location</button>}>
            <div className="stack">
              <label className="field">Building
                <select value={locationId} onChange={(e) => chooseBuilding(e.target.value)}>
                  <option value="">- choose a building, or click the map -</option>
                  {locations?.map((l) => <option key={l.id} value={l.id}>{l.name} ({l.building_code})</option>)}
                </select>
              </label>
              {gpsMessage && <div className="alert info">{gpsMessage}</div>}
              <CampusMap markers={buildingMarkers} picked={point} onPick={(p) => { setPoint(p); }} />
              <p className="small muted">
                {point ? `Pinned at ${point.latitude.toFixed(5)}, ${point.longitude.toFixed(5)}. Click the map to move the pin.`
                  : "Grey dots are campus buildings - click one, or click anywhere to drop a pin."}
              </p>
            </div>
          </Card>

          <ErrorBox error={error} />
          <button className="btn" disabled={submitting}>
            <Send size={16} /> {submitting ? "Submitting - the AI is analysing..." : "Submit complaint"}
          </button>
        </div>

        <AiPreview preview={preview} loading={previewing} chosen={category} />
      </form>
    </Page>
  );
}

function AiPreview({ preview, loading, chosen }) {
  return (
    <Card className="ai-panel" title={<h2 className="row"><Brain size={17} color="#6b3fd4" /> AI analysis (live)</h2>}
      actions={<span className="badge b-ai">.</span>}>
      {!preview ? (
        <p className="muted">{loading ? "Analysing..." : "Start describing the problem to see how the AI understands it."}</p>
      ) : (
        <div className="stack">
          <div>
            <div className="small muted">Predicted category</div>
            <div className="row between">
              <strong style={{ fontSize: 16 }}>{preview.category}</strong>
              <span className="small">{pct(preview.confidence)}</span>
            </div>
            <Confidence value={preview.confidence} />
            {chosen && chosen !== preview.category && (
              <p className="small muted mt">You picked {chosen}; your choice will be used.</p>
            )}
          </div>
          <dl className="kv">
            <dt>Department</dt><dd>{preview.department}</dd>
            <dt>Priority</dt><dd><PriorityBadge value={preview.priority} /></dd>
            <dt>Why</dt><dd className="small">{preview.priority_reason}</dd>
            <dt>Other guesses</dt>
            <dd>{preview.alternatives.map((a) => <span key={a.category} className="chip">{a.category} {pct(a.confidence)}</span>)}</dd>
          </dl>
          <p className="small muted">Final priority can rise if other students report the same problem.</p>
        </div>
      )}
    </Card>
  );
}

function SubmissionResult({ result, onClose }) {
  const decision = result.duplicate?.decision;
  return (
    <Card className="mb"
      title={<h2 className="row"><CheckCircle2 size={18} color="#138a4a" /> Complaint submitted</h2>}
      actions={<button className="btn ghost sm" onClick={onClose}>Dismiss</button>}>
      <div className="grid g2">
        <dl className="kv">
          <dt>Tracking ID</dt><dd className="mono">{result.id.slice(0, 8).toUpperCase()}</dd>
          <dt>Category</dt>
          <dd>{result.category} <span className="muted small">({result.category_source === "ai" ? `AI, ${pct(result.ai_category_confidence)}` : "your choice"})</span></dd>
          <dt>Department</dt><dd>{result.department}</dd>
          <dt>Priority</dt><dd><PriorityBadge value={result.priority} /></dd>
          <dt>Status</dt><dd><StatusBadge value={result.status} /></dd>
          <dt>Duplicate check</dt>
          <dd>
            {decision === "linked" && `Already reported - linked to the existing incident (${result.report_count} reports).`}
            {decision === "review" && "Looks similar to another report - an administrator will confirm."}
            {decision === "new" && "New issue."}
          </dd>
          {result.assigned_worker && <><dt>Assigned to</dt><dd>{result.assigned_worker.name} ({result.assigned_worker.department})</dd></>}
        </dl>
        <div>
          <h3 className="mb">What the agent did</h3>
          <AgentTrace trace={result.agent_trace} />
        </div>
      </div>
      <div className="row mt">
        <Link className="btn secondary sm" to={`/student/complaints/${result.id}`}>Track this complaint</Link>
      </div>
    </Card>
  );
}
