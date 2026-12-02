import { useEffect, useMemo, useState } from "react";
import { Link, Navigate, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { api } from "./api";

function Shell({ children }) {
  return (
    <div className="app">
      <header className="top">
        <div className="brand">
          <span className="brand-mark">AW</span>
          <div>
            <p className="brand-name">ApplyWizz</p>
            <p className="brand-sub">Education Verification</p>
          </div>
        </div>
        <nav>
          <Link to="/">Dashboard</Link>
          <Link to="/verify">Quick verify</Link>
          <Link to="/candidates">Candidates</Link>
          <Link to="/candidates/new">New candidate</Link>
          <Link to="/jobs">Verifications</Link>
          <Link to="/universities">Universities</Link>
          <Link to="/email">Email</Link>
          <Link to="/audit">Audit</Link>
        </nav>
        <div className="userbox">
          <span>Open access</span>
        </div>
      </header>
      <main>{children}</main>
    </div>
  );
}

function StatusPill({ status, simulated }) {
  return (
    <>
      <span className={`pill status-${status}`}>{status}</span>
      {simulated ? <span className="pill status-SIMULATED_VERIFIED">simulated</span> : null}
    </>
  );
}

function DashboardPage() {
  const [jobs, setJobs] = useState([]);
  const [candidates, setCandidates] = useState([]);
  useEffect(() => {
    api("/verifications/").then((d) => setJobs(d.results || d)).catch(() => setJobs([]));
    api("/candidates/").then((d) => setCandidates(d.results || d)).catch(() => setCandidates([]));
  }, []);
  const stats = useMemo(() => {
    const count = (s) => jobs.filter((j) => j.status === s).length;
    return {
      candidates: candidates.length,
      jobs: jobs.length,
      pending: count("PENDING"),
      running: count("RUNNING"),
      verified: count("VERIFIED"),
      simulated: count("SIMULATED_VERIFIED"),
      mismatch: count("MISMATCH"),
      notFound: count("NEEDS_INSTITUTION_CONTACT") + count("NOT_FOUND"),
      portalErrors: count("PORTAL_ERROR"),
    };
  }, [jobs, candidates]);
  return (
    <section>
      <h1>Dashboard</h1>
      <p className="lede">Open console — no login. Start with Quick verify for hall-ticket checks.</p>
      <div className="stat-grid">
        {[
          ["Candidates", stats.candidates],
          ["Jobs", stats.jobs],
          ["Pending", stats.pending],
          ["Running", stats.running],
          ["Verified", stats.verified],
          ["Simulated match", stats.simulated],
          ["Mismatch", stats.mismatch],
          ["Not found / contact", stats.notFound],
          ["Portal errors", stats.portalErrors],
        ].map(([label, value]) => (
          <div className="stat" key={label}><p>{label}</p><strong>{value}</strong></div>
        ))}
      </div>
      <p><Link className="button-link" to="/verify">Run autonomous verify</Link></p>
      <h2>Recent jobs</h2>
      <JobTable jobs={jobs.slice(0, 8)} />
    </section>
  );
}

function QuickVerifyPage() {
  const [form, setForm] = useState({
    university: "Osmania University",
    hall_ticket: "",
    full_name: "",
    passed_out_year: "",
    degree: "",
    branch: "",
    consent: true,
  });
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  function update(k, v) { setForm((f) => ({ ...f, [k]: v })); }

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const body = {
        university: form.university,
        hall_ticket: form.hall_ticket,
        full_name: form.full_name,
        consent: form.consent,
      };
      if (form.passed_out_year) body.passed_out_year = Number(form.passed_out_year);
      if (form.degree) body.degree = form.degree;
      if (form.branch) body.branch = form.branch;
      const data = await api("/agent/verify/", { method: "POST", body: JSON.stringify(body) });
      setResult(data);
    } catch (err) {
      setError(err.message || "Verify failed");
      if (err.data) setResult(err.data);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h1>Quick verify</h1>
      <p className="lede">Autonomous agent: discovers university form, fills hall ticket, extracts CGPA/marks.</p>
      <form className="form-grid" onSubmit={submit}>
        <label>University<input value={form.university} onChange={(e) => update("university", e.target.value)} required /></label>
        <label>Hall ticket<input value={form.hall_ticket} onChange={(e) => update("hall_ticket", e.target.value)} required /></label>
        <label>Full name<input value={form.full_name} onChange={(e) => update("full_name", e.target.value)} /></label>
        <label>Passing year<input value={form.passed_out_year} onChange={(e) => update("passed_out_year", e.target.value)} /></label>
        <label>Degree (if required)<input value={form.degree} onChange={(e) => update("degree", e.target.value)} /></label>
        <label>Branch (if required)<input value={form.branch} onChange={(e) => update("branch", e.target.value)} /></label>
        <label className="check">
          <input type="checkbox" checked={form.consent} onChange={(e) => update("consent", e.target.checked)} />
          Consent to verify
        </label>
        <button type="submit" disabled={busy}>{busy ? "Running…" : "Verify"}</button>
      </form>
      {error && <p className="error">{error}</p>}
      {result && (
        <>
          <h2>Result</h2>
          <pre className="codeblock">{JSON.stringify(result, null, 2)}</pre>
        </>
      )}
    </section>
  );
}

function JobTable({ jobs }) {
  return (
    <table>
      <thead>
        <tr><th>ID</th><th>Status</th><th>Mode</th><th>Created</th><th></th></tr>
      </thead>
      <tbody>
        {jobs.map((j) => (
          <tr key={j.id}>
            <td><code>{j.id.slice(0, 8)}</code></td>
            <td><StatusPill status={j.status} simulated={j.is_simulated} /></td>
            <td>{j.execution_mode || "—"}</td>
            <td>{new Date(j.created_at).toLocaleString()}</td>
            <td><Link to={`/jobs/${j.id}`}>Open</Link></td>
          </tr>
        ))}
        {!jobs.length && <tr><td colSpan={5}>No jobs yet.</td></tr>}
      </tbody>
    </table>
  );
}

function CandidatesPage() {
  const [rows, setRows] = useState([]);
  useEffect(() => {
    api("/candidates/").then((d) => setRows(d.results || d)).catch(() => setRows([]));
  }, []);
  return (
    <section>
      <h1>Candidates</h1>
      <p className="lede">Open mode stores candidate fields in plaintext.</p>
      <p><Link className="button-link" to="/candidates/new">Create candidate</Link></p>
      <table>
        <thead><tr><th>ID</th><th>External ref</th><th>Consent</th><th></th></tr></thead>
        <tbody>
          {rows.map((c) => (
            <tr key={c.id}>
              <td><code>{c.id.slice(0, 8)}</code></td>
              <td>{c.external_ref || "—"}</td>
              <td>{c.has_consent ? "Granted" : "Missing"}</td>
              <td><Link to={`/candidates/${c.id}`}>Details</Link></td>
            </tr>
          ))}
          {!rows.length && <tr><td colSpan={4}>No candidates.</td></tr>}
        </tbody>
      </table>
    </section>
  );
}

function CandidateCreatePage() {
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    external_ref: "",
    full_name: "",
    email: "",
    university_name: "",
    degree: "",
    branch: "",
    hall_ticket: "",
    passed_out_year: "",
    consent_granted: false,
  });
  function update(k, v) { setForm((f) => ({ ...f, [k]: v })); }

  async function submit() {
    setError("");
    if (!form.consent_granted) {
      setError("Consent is required before verification workflows.");
      return;
    }
    try {
      const payload = {
        external_ref: form.external_ref,
        full_name: form.full_name,
        email: form.email,
        consent_granted: true,
        education_claims: [{
          university_name: form.university_name,
          degree: form.degree,
          branch: form.branch,
          hall_ticket: form.hall_ticket,
          passed_out_year: form.passed_out_year ? Number(form.passed_out_year) : null,
        }],
      };
      const cand = await api("/candidates/", { method: "POST", body: JSON.stringify(payload) });
      navigate(`/candidates/${cand.id}`);
    } catch (e) {
      setError(e.message || "Create failed");
    }
  }

  return (
    <section>
      <h1>New candidate</h1>
      <p className="lede">Multi-step education verification intake.</p>
      <div className="steps">Step {step} of 4 — {["Basic", "Education", "Consent", "Review"][step - 1]}</div>
      {step === 1 && (
        <div className="form-grid">
          <label>External ref<input value={form.external_ref} onChange={(e) => update("external_ref", e.target.value)} /></label>
          <label>Full name<input value={form.full_name} onChange={(e) => update("full_name", e.target.value)} required /></label>
          <label>Email<input value={form.email} onChange={(e) => update("email", e.target.value)} /></label>
        </div>
      )}
      {step === 2 && (
        <div className="form-grid">
          <label>University<input value={form.university_name} onChange={(e) => update("university_name", e.target.value)} /></label>
          <label>Degree / course<input value={form.degree} onChange={(e) => update("degree", e.target.value)} /></label>
          <label>Branch<input value={form.branch} onChange={(e) => update("branch", e.target.value)} /></label>
          <label>Hall ticket<input value={form.hall_ticket} onChange={(e) => update("hall_ticket", e.target.value)} /></label>
          <label>Passing year<input value={form.passed_out_year} onChange={(e) => update("passed_out_year", e.target.value)} /></label>
        </div>
      )}
      {step === 3 && (
        <label className="check">
          <input type="checkbox" checked={form.consent_granted} onChange={(e) => update("consent_granted", e.target.checked)} />
          Candidate consents to education verification and permitted institutional contact.
        </label>
      )}
      {step === 4 && (
        <div className="review">
          <p><strong>Name:</strong> {form.full_name}</p>
          <p><strong>University:</strong> {form.university_name}</p>
          <p><strong>Hall ticket:</strong> {form.hall_ticket}</p>
          <p><strong>Consent:</strong> {form.consent_granted ? "Yes" : "No"}</p>
        </div>
      )}
      {error && <p className="error">{error}</p>}
      <div className="actions">
        {step > 1 && <button type="button" className="secondary" onClick={() => setStep(step - 1)}>Back</button>}
        {step < 4 && <button type="button" onClick={() => setStep(step + 1)}>Continue</button>}
        {step === 4 && <button type="button" onClick={submit}>Confirm & save</button>}
      </div>
    </section>
  );
}

function CandidateDetailPage() {
  const { id } = useParams();
  const [cand, setCand] = useState(null);
  const [msg, setMsg] = useState("");
  useEffect(() => {
    api(`/candidates/${id}/`).then(setCand).catch(() => setCand(null));
  }, [id]);
  async function startVerification() {
    setMsg("");
    try {
      const claimId = cand.education_claims?.[0]?.id;
      if (!claimId) throw new Error("No education claim");
      const job = await api("/verifications/", {
        method: "POST",
        body: JSON.stringify({ claim_id: claimId, consent_attested: true }),
      });
      setMsg(`Verification started: ${job.id} (${job.status})`);
    } catch (e) {
      setMsg(e.message || "Failed");
    }
  }
  if (!cand) return <section><p>Loading…</p></section>;
  return (
    <section>
      <h1>Candidate {cand.id.slice(0, 8)}</h1>
      <p>External ref: {cand.external_ref || "—"} · Consent: {cand.has_consent ? "Granted" : "Missing"}</p>
      <h2>Education claims</h2>
      <ul>
        {(cand.education_claims || []).map((cl) => (
          <li key={cl.id}>{cl.university_name} · {cl.degree} · {cl.branch} · {cl.passed_out_year}</li>
        ))}
      </ul>
      <button type="button" onClick={startVerification} disabled={!cand.has_consent}>Start verification</button>
      {msg && <p className="lede">{msg}</p>}
    </section>
  );
}

function JobsPage() {
  const [jobs, setJobs] = useState([]);
  useEffect(() => {
    api("/verifications/").then((d) => setJobs(d.results || d)).catch(() => setJobs([]));
  }, []);
  return (
    <section>
      <h1>Verifications</h1>
      <JobTable jobs={jobs} />
    </section>
  );
}

function JobDetailPage() {
  const { id } = useParams();
  const [job, setJob] = useState(null);
  useEffect(() => {
    api(`/verifications/${id}/`).then(setJob).catch(() => setJob(null));
  }, [id]);
  if (!job) return <section><p>Loading…</p></section>;
  const run = job.runs?.[0];
  return (
    <section>
      <h1>Job {job.id.slice(0, 8)}</h1>
      <p>
        <StatusPill status={job.status} simulated={job.is_simulated} />
        {" "}· mode {job.execution_mode}
        {" "}· production verified? {job.is_production_verified ? "yes" : "no"}
      </p>
      {run && (
        <>
          <h2>Latest run</h2>
          <pre className="codeblock">{JSON.stringify(run.diagnostics || {}, null, 2)}</pre>
          <h3>Evidence</h3>
          <ul>
            {(run.evidence || []).map((e) => (
              <li key={e.id}>
                {e.kind} · checksum {e.checksum_sha256.slice(0, 12)}…
                {" "}
                <a href={`/api/v1/evidence/${e.id}/download/`}>Download</a>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function UniversitiesPage() {
  const [rows, setRows] = useState([]);
  useEffect(() => {
    api("/universities/").then((d) => setRows(d.results || d)).catch(() => setRows([]));
  }, []);
  return (
    <section>
      <h1>Universities</h1>
      <p className="lede">Discovered portals and schemas.</p>
      <table>
        <thead><tr><th>Name</th><th>Code</th><th>Entry URL</th><th>Discovered</th></tr></thead>
        <tbody>
          {rows.map((u) => (
            <tr key={u.id}>
              <td>{u.name}</td>
              <td>{u.code || "—"}</td>
              <td className="url">{u.entry_url}</td>
              <td>{new Date(u.discovered_at).toLocaleString()}</td>
            </tr>
          ))}
          {!rows.length && <tr><td colSpan={4}>No discoveries yet.</td></tr>}
        </tbody>
      </table>
    </section>
  );
}

function EmailPage() {
  return (
    <section>
      <h1>Institutional email</h1>
      <p className="lede">Outbound/inbound interfaces use mock delivery by default.</p>
      <ul>
        <li>Contacts: <code>POST /api/v1/email/contacts/</code></li>
        <li>Send: <code>POST /api/v1/email/send/</code></li>
        <li>Inbound webhook: <code>POST /api/v1/email/inbound/webhook/</code></li>
      </ul>
    </section>
  );
}

function AuditPage() {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => {
    api("/audit/events/")
      .then((d) => setRows(d.results || d))
      .catch((e) => setError(e.message || "Failed"));
  }, []);
  return (
    <section>
      <h1>Audit trail</h1>
      <p className="lede">Append-only, hash-chained events.</p>
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>Seq</th><th>Action</th><th>Actor</th><th>When</th></tr></thead>
        <tbody>
          {rows.map((e) => (
            <tr key={e.sequence}>
              <td>{e.sequence}</td>
              <td>{e.action}</td>
              <td>{e.actor_type}:{e.actor_id}</td>
              <td>{new Date(e.created_at).toLocaleString()}</td>
            </tr>
          ))}
          {!rows.length && !error && <tr><td colSpan={4}>No events.</td></tr>}
        </tbody>
      </table>
    </section>
  );
}

export default function App() {
  return (
    <Shell>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/verify" element={<QuickVerifyPage />} />
        <Route path="/candidates" element={<CandidatesPage />} />
        <Route path="/candidates/new" element={<CandidateCreatePage />} />
        <Route path="/candidates/:id" element={<CandidateDetailPage />} />
        <Route path="/jobs" element={<JobsPage />} />
        <Route path="/jobs/:id" element={<JobDetailPage />} />
        <Route path="/universities" element={<UniversitiesPage />} />
        <Route path="/email" element={<EmailPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Shell>
  );
}
