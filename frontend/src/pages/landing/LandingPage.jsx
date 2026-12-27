import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight, ArrowUpRight, ShieldCheck,
  Menu, X, Check, RotateCcw,
} from "lucide-react";
import "./LandingPage.css";

/* Sample data for the hero demo. These are illustrations, not live results. */
const samples = [
  {
    id: "water", chip: "Water leak",
    text: "Water is leaking near the second floor washroom in the hostel. The floor is slippery.",
    place: "Hostel", pin: [118, 128],
    category: "Plumbing", duplicate: "2 similar reports merged",
    priority: "High", worker: "Plumber on duty",
  },
  {
    id: "light", chip: "Broken light",
    text: "The tube light in the library reading room has been flickering since morning.",
    place: "Library", pin: [340, 92],
    category: "Electrical", duplicate: "No duplicates found",
    priority: "Medium", worker: "Electrician, next slot",
  },
  {
    id: "wifi", chip: "Wi-Fi down",
    text: "Wi-Fi is not working in the academic block labs and our practical is about to start.",
    place: "Academic block", pin: [372, 232],
    category: "Network", duplicate: "5 similar reports merged",
    priority: "Critical", worker: "IT support, now",
  },
];

const DEPOT = [230, 268];

const prefersReducedMotion = () =>
  typeof window !== "undefined" &&
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/* ---------- Hero demo: one complaint travelling through the pipeline ---------- */
function Building({ x, y, w, h, d, label, active }) {
  return (
    <g className={`cf-building ${active ? "is-active" : ""}`}>
      <polygon className="cf-b-top" points={`${x},${y} ${x + d},${y - d / 2} ${x + w + d},${y - d / 2} ${x + w},${y}`} />
      <polygon className="cf-b-side" points={`${x + w},${y} ${x + w + d},${y - d / 2} ${x + w + d},${y + h - d / 2} ${x + w},${y + h}`} />
      <rect className="cf-b-front" x={x} y={y} width={w} height={h} />
      {[0, 1, 2, 3].map((i) => (
        <rect key={i} className="cf-window" x={x + 10 + i * ((w - 20) / 4)} y={y + 11} width="8" height="10" rx="1" />
      ))}
      <text x={x + w / 2} y={y + h + 17} textAnchor="middle">{label}</text>
    </g>
  );
}

function PipelineDemo() {
  const [index, setIndex] = useState(0);
  const [stage, setStage] = useState(0);
  const [run, setRun] = useState(0);
  const sample = samples[index];

  useEffect(() => {
    if (prefersReducedMotion()) {
      setStage(4);
      return undefined;
    }
    setStage(0);
    const timers = [1, 2, 3, 4].map((s) => setTimeout(() => setStage(s), s * 850));
    return () => timers.forEach(clearTimeout);
  }, [index, run]);

  const results = [
    ["Category", sample.category],
    ["Duplicates", sample.duplicate],
    ["Priority", sample.priority],
    ["Assigned to", sample.worker],
  ];

  const [px, py] = sample.pin;
  const route = `M${DEPOT[0]} ${DEPOT[1]} Q ${DEPOT[0]} ${py + 40} ${px} ${py}`;

  const tilt = (e) => {
    if (e.pointerType !== "mouse" || prefersReducedMotion()) return;
    const r = e.currentTarget.getBoundingClientRect();
    e.currentTarget.style.setProperty("--ry", `${((e.clientX - r.left) / r.width - 0.5) * 7}deg`);
    e.currentTarget.style.setProperty("--rx", `${(0.5 - (e.clientY - r.top) / r.height) * 7}deg`);
  };
  const untilt = (e) => {
    e.currentTarget.style.setProperty("--ry", "0deg");
    e.currentTarget.style.setProperty("--rx", "0deg");
  };

  return (
    <div className="cf-demo" onPointerMove={tilt} onPointerLeave={untilt}>
      <div className="cf-chips" role="group" aria-label="Choose a sample complaint">
        {samples.map((s, i) => (
          <button
            key={s.id}
            type="button"
            aria-pressed={i === index}
            onClick={() => { setIndex(i); setRun((n) => n + 1); }}
          >
            {s.chip}
          </button>
        ))}
      </div>

      <p className="cf-quote">{sample.text}</p>

      <svg className="cf-map" viewBox="0 0 460 300" role="img"
        aria-label={`Campus map with the issue marked at the ${sample.place}`}>
        <path className="cf-road" d="M0 190 H460 M230 0 V300" />
        <Building x={62} y={128} w={100} h={46} d={26} label="Hostel" active={sample.place === "Hostel"} />
        <Building x={284} y={92} w={104} h={42} d={26} label="Library" active={sample.place === "Library"} />
        <Building x={310} y={232} w={112} h={40} d={22} label="Academic block" active={sample.place === "Academic block"} />

        {stage >= 4 && (
          <g key={`${sample.id}-${run}`}>
            <path className="cf-route" d={route} />
            <circle className="cf-worker" r="7" style={{ offsetPath: `path("${route}")` }} />
          </g>
        )}
        <circle className="cf-depot" cx={DEPOT[0]} cy={DEPOT[1]} r="6" />

        <g className="cf-pin" style={{ transform: `translate(${px}px, ${py}px)` }}>
          <circle className="cf-pulse" r="12" />
          <path d="M0 0 C-4 -10 -13 -15 -13 -25 A13 13 0 1 1 13 -25 C13 -15 4 -10 0 0Z" />
          <circle className="cf-pin-dot" cy="-25" r="5" />
        </g>
      </svg>

      <ol className="cf-results" aria-live="polite">
        {results.map(([label, value], i) => (
          <li key={label} className={stage > i ? "is-done" : stage === i ? "is-busy" : ""}>
            <i>{stage > i && <Check size={11} strokeWidth={3.5} />}</i>
            <small>{label}</small>
            <b>{stage > i ? value : "Analysing"}</b>
          </li>
        ))}
      </ol>

      <button type="button" className="cf-replay" onClick={() => setRun((n) => n + 1)}>
        <RotateCcw size={13} /> Replay
      </button>
    </div>
  );
}

export default function LandingPage() {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 20);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  const [menuOpen, setMenuOpen] = useState(false);

  const brand = (
    <Link to="/" className="cf-brand">
      <span className="cf-brand-icon"><ShieldCheck size={20} /></span>
      <span>CivicFlow <b>AI</b></span>
    </Link>
  );

  return (
    <main className="cf-landing">
      <header className={`cf-navbar ${scrolled || menuOpen ? "is-scrolled" : ""}`}>
        {brand}
        <div className="cf-nav-actions" style={{ gridColumn: -2, marginLeft: "auto" }}>
          <Link to="/login" className="cf-login">Log in</Link>
          <Link to="/register" className="cf-btn cf-btn-small">Get started <ArrowUpRight size={15} /></Link>
        </div>
        <button
          type="button"
          className="cf-menu-button"
          aria-label={menuOpen ? "Close menu" : "Open menu"}
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((o) => !o)}
        >
          {menuOpen ? <X size={22} /> : <Menu size={22} />}
        </button>
        {menuOpen && (
          <div className="cf-mobile-links">
            <Link to="/login">Log in</Link>
            <Link to="/register">Get started</Link>
          </div>
        )}
      </header>

      <section className="cf-hero" id="home">
        <div className="cf-aurora" aria-hidden="true"><i /><i /><i /></div>
        <div className="cf-hero-copy">
          <h1><span>Smarter campuses.</span> <span>Faster fixes.</span></h1>
          <p>
            CivicFlow AI turns student complaints into sorted, prioritised and
            assigned maintenance work, so problems stop getting lost.
          </p>
          <div className="cf-hero-buttons">
            <Link to="/register" className="cf-btn">Get started <ArrowRight size={18} /></Link>
          </div>
        </div>
        <PipelineDemo />
      </section>
    </main>
  );
}
