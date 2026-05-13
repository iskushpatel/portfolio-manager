import React, { useEffect, useMemo, useState } from "https://esm.sh/react@18.3.1";
import { createRoot } from "https://esm.sh/react-dom@18.3.1/client";
import htm from "https://esm.sh/htm@3.1.1";

const html = htm.bind(React.createElement);
const API_BASE = "http://127.0.0.1:8000";

const factorLabels = {
  days_in_arrears: "Days in arrears",
  par_ratio: "PAR ratio",
  seasoning_risk: "Seasoning",
  missed_installments: "Missed installments",
  repayment_completion_gap: "Repayment gap",
  collateral_coverage_gap: "Coverage gap",
};

async function jsonFetch(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail || `HTTP ${response.status}`);
  }
  return response.json();
}

function topFactors(explanations) {
  return Object.entries(explanations)
    .sort((a, b) => b[1].weighted_contribution - a[1].weighted_contribution)
    .slice(0, 2);
}

function DemoCard({ title, decision, assessment, onReview }) {
  const factors = topFactors(assessment.explanations);
  const isPending = decision.requires_human_approval && decision.status === "pending_approval";

  return html`
    <article className=${`demo-card ${decision.risk_tier}`}>
      <div className="demo-card-top">
        <div>
          <div className="demo-card-label">${title}</div>
          <h3>${decision.borrower_name}</h3>
        </div>
        <span className=${`tier-badge ${decision.risk_tier}`}>${decision.risk_tier}</span>
      </div>

      <div className="demo-score-row">
        <strong>${decision.risk_score.toFixed(2)}</strong>
        <span>Score</span>
        <span>${(assessment.par_ratio * 100).toFixed(1)}% PAR</span>
      </div>

      <p className="demo-body">${decision.recommended_action}</p>

      <div className="factor-strip">
        ${factors.map(([key, value]) => html`
          <div className="mini-factor" key=${key}>
            <span>${factorLabels[key]}</span>
            <strong>${value.weighted_contribution.toFixed(2)}</strong>
          </div>
        `)}
      </div>

      ${isPending
        ? html`
            <div className="card-actions">
              <button className="primary-button small" onClick=${() => onReview(decision.loan_id, "approve")}>Approve</button>
              <button className="ghost-button small" onClick=${() => onReview(decision.loan_id, "reject")}>Reject</button>
            </div>
          `
        : html`<div className="status-pill">${decision.executed_action || decision.status}</div>`}
    </article>
  `;
}

function App() {
  const [mode, setMode] = useState("mock");
  const [autonomy, setAutonomy] = useState("medium");
  const [scan, setScan] = useState(null);
  const [audit, setAudit] = useState([]);
  const [feedback, setFeedback] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function loadActivity() {
    const [auditResponse, feedbackResponse] = await Promise.all([
      jsonFetch(`${API_BASE}/api/audit`),
      jsonFetch(`${API_BASE}/api/feedback`),
    ]);
    setAudit(auditResponse.items || []);
    setFeedback(feedbackResponse.items || []);
  }

  async function loadLatest() {
    setLoading(true);
    setError("");
    try {
      const latest = await jsonFetch(`${API_BASE}/api/scan/latest`);
      setMode(latest.mode);
      setAutonomy(latest.autonomy_level);
      setScan(latest);
      await loadActivity();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runScan() {
    setLoading(true);
    setError("");
    try {
      const nextScan = await jsonFetch(
        `${API_BASE}/api/scan?mode=${mode}&autonomy_level=${autonomy}`,
        { method: "POST" }
      );
      setScan(nextScan);
      await loadActivity();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function reviewDecision(loanId, action) {
    const comment = window.prompt(`Optional note for ${action} on loan ${loanId}:`, "") || "";
    setLoading(true);
    setError("");
    try {
      await jsonFetch(`${API_BASE}/api/decisions/${loanId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, comment }),
      });
      await loadLatest();
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  }

  useEffect(() => {
    loadLatest();
  }, []);

  const assessmentMap = useMemo(
    () => Object.fromEntries((scan?.assessments || []).map((item) => [item.loan_id, item])),
    [scan]
  );

  const featured = useMemo(() => {
    if (!scan?.decisions?.length) return [];
    const byTier = {
      low: scan.decisions.find((item) => item.risk_tier === "low"),
      high: scan.decisions.find((item) => item.risk_tier === "high"),
      critical: scan.decisions.find((item) => item.risk_tier === "critical"),
    };
    return [
      { title: "Healthy loan", decision: byTier.low },
      { title: "Auto-action loan", decision: byTier.high },
      { title: "Approval-gated loan", decision: byTier.critical },
    ].filter((item) => item.decision);
  }, [scan]);

  const pendingApprovals = (scan?.decisions || []).filter(
    (item) => item.requires_human_approval && item.status === "pending_approval"
  ).length;

  return html`
    <main className="demo-shell">
      <section className="demo-top">
        <div className="hero-panel">
          <div className="eyebrow">Mifos Initiative · one-screen reviewer demo</div>
          <h1>Portfolio Health Agent</h1>
          <p>Healthy loan, auto-action loan, and approval-gated loan in one view.</p>
        </div>

        <div className="controls-panel">
          <div className="control-block">
            <span className="section-label">Mode</span>
            <div className="chip-row">
              <button className=${mode === "mock" ? "chip active" : "chip"} onClick=${() => setMode("mock")}>Mock</button>
              <button className=${mode === "mifos" ? "chip active" : "chip"} onClick=${() => setMode("mifos")}>Mifos</button>
            </div>
          </div>

          <div className="control-block">
            <span className="section-label">Autonomy</span>
            <div className="chip-row">
              <button className=${autonomy === "low" ? "chip active" : "chip"} onClick=${() => setAutonomy("low")}>Low</button>
              <button className=${autonomy === "medium" ? "chip active" : "chip"} onClick=${() => setAutonomy("medium")}>Medium</button>
              <button className=${autonomy === "high" ? "chip active" : "chip"} onClick=${() => setAutonomy("high")}>High</button>
            </div>
          </div>

          <div className="summary-strip">
            <div><strong>${scan?.decisions?.length || 0}</strong><span> loans scanned</span></div>
            <div><strong>${pendingApprovals}</strong><span> approval gates</span></div>
            <div><strong>${autonomy}</strong><span> autonomy</span></div>
          </div>

          <button className="primary-button" onClick=${runScan} disabled=${loading}>
            ${loading ? "Running..." : "Run demo scan"}
          </button>
          ${error ? html`<div className="error-banner">${error}</div>` : null}
        </div>
      </section>

      <section className="story-grid">
        <div className="story-panel">
          <div className="panel-header compact">
            <div>
              <h2>Main demo</h2>
              <p>${scan?.summary || "Run scan to load the 3 demo cases."}</p>
            </div>
          </div>

          <div className="card-grid">
            ${featured.length
              ? featured.map(({ title, decision }) => html`
                  <${DemoCard}
                    key=${decision.loan_id}
                    title=${title}
                    decision=${decision}
                    assessment=${assessmentMap[decision.loan_id]}
                    onReview=${reviewDecision}
                  />
                `)
              : html`<div className="empty-panel">No scan loaded yet.</div>`}
          </div>
        </div>

        <div className="activity-panel">
          <div className="mini-panel">
            <div className="section-label">Latest audit</div>
            ${audit.length
              ? html`<strong>${audit[audit.length - 1].tool_used}</strong>`
              : html`<strong>No audit entry yet.</strong>`}
            <p>${audit.length ? audit[audit.length - 1].reasoning : "Run a scan to create the first log entry."}</p>
          </div>

          <div className="mini-panel">
            <div className="section-label">Latest feedback</div>
            ${feedback.length
              ? html`<strong>Loan ${feedback[feedback.length - 1].loan_id} · ${feedback[feedback.length - 1].action}</strong>`
              : html`<strong>No feedback yet.</strong>`}
            <p>${feedback.length ? (feedback[feedback.length - 1].comment || "No comment provided.") : "Approve or reject the critical card."}</p>
          </div>

          <div className="mini-panel policy-note">
            <div className="section-label">Rule</div>
            <p>Score ≥ 0.70 always escalates.</p>
          </div>
        </div>
      </section>
    </main>
  `;
}

createRoot(document.getElementById("root")).render(html`<${App} />`);
