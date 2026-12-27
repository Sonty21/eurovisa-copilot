import { Badges } from "./Signals";
import { DownloadPDF } from "./Documents";
import { LiquidButton } from "./Motion";
import { AnimatePresence, motion } from "framer-motion";
import { Indicator, NeuralPipeline } from "./Motion";
import { EASE_APPLE } from "../lib/motion";
import { Follow } from "./Pipeline";
import { Pay, Prep, ExportResume } from "./Tools";
import { useState } from "react";
import { Copy, Sparkles } from "lucide-react";
import { api, Job, Stage, stages, Step } from "../lib/api";
import { Brand, salary } from "./Board";
import { Popup, message } from "./Popup";
export function Add({
  master,
  demo,
  stage,
  close,
  save,
}: {
  master: string;
  demo: boolean;
  stage: Stage;
  close: () => void;
  save: (job: Job, resume: string, run: boolean) => void;
}) {
  const [url, setUrl] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [run, setRun] = useState(true);
  return (
    <Popup
      close={() => {
        if (!busy) close();
      }}
    >
      <h2 id="heading">Add job</h2>
      <p className="text-slate-500 mt-1">Add to {stage}</p>
      <form
        className="grid gap-4 mt-5"
        onSubmit={async (e) => {
          e.preventDefault();
          const data = new FormData(e.currentTarget),
            text = String(data.get("source")).trim();
          setBusy(true);
          setError("");
          try {
            const job = await api.create(
              url ? { demo, url: text } : { demo, description: text },
            );
            save(job, String(data.get("resume")), run);
          } catch (e) {
            setError(message(e));
            setBusy(false);
          }
        }}
      >
        <div className="group">
          {["Job description", "Job URL"].map((name, i) => (
            <LiquidButton
              type="button"
              key={name}
              aria-pressed={url === !!i}
              onClick={() => setUrl(!!i)}
            >
              {name}
            </LiquidButton>
          ))}
        </div>
        {url ? (
          <input
            name="source"
            type="url"
            required
            aria-label="Job URL"
            placeholder="https://…"
          />
        ) : (
          <textarea
            name="source"
            required
            maxLength={30000}
            rows={6}
            aria-label="Job description"
            placeholder={
              "Backend Engineer at Monzo\nLondon UK £70,000 annually\nPython, AWS, PostgreSQL…"
            }
          />
        )}
        <label>
          Base resume {demo || !run ? "(optional)" : ""}
          <textarea
            name="resume"
            defaultValue={master}
            required={!demo && run}
            maxLength={25000}
            rows={4}
            placeholder={
              demo
                ? "Leave blank to use the demo resume"
                : "Paste your experience here"
            }
          />
        </label>
        <label>
          <input
            type="checkbox"
            checked={run}
            onChange={(e) => setRun(e.target.checked)}
          />{" "}
          Open and run Copilot immediately
        </label>
        {!demo && (
          <p>
            Live analysis sends the job and any resume used to the configured AI
            provider.
          </p>
        )}
        {error && <p role="alert">{error}</p>}
        <LiquidButton className="primary" disabled={busy}>
          {busy ? "Adding…" : "Add Job"}
        </LiquidButton>
      </form>
    </Popup>
  );
}
const tabs = [
  "Visa & Overview",
  "Company Research",
  "Tailored Resume",
  "Cover Letter",
  "QA Audit",
  "Relocation & Net Pay",
  "Outreach & Prep",
];
function Results({
  job,
  resume,
  young,
}: {
  job: Job;
  resume: string;
  young: boolean;
}) {
  const [tab, setTab] = useState(0),
    [copy, setCopy] = useState("Copy");
  const {
    scout: s,
    visa: v,
    tailor: t,
    letter: l,
    research: r,
    audit: a,
  } = job.results;
  return (
    <>
      <nav className="flex flex-wrap gap-1 border-b border-slate-200 py-3 mb-4">
        {tabs.map((x, i) => (
          <LiquidButton
            key={x}
            aria-pressed={tab === i}
            onClick={() => {
              setTab(i);
              setCopy("Copy");
            }}
          >
            {tab === i && <Indicator drawer />}
            {x}
          </LiquidButton>
        ))}
      </nav>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={tab}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.16, ease: EASE_APPLE }}
          className="results"
        >
          {(tab === 2 || tab === 3) && job.results.sample_resume && (
            <p className="pill amber">
              Sample CV · rerun with your CV before applying
            </p>
          )}
          {tab === 5 && <Pay job={job} young={young} />}
          {tab === 6 && <Prep job={job} resume={resume} />}
          {tab > 0 &&
            tab < 5 &&
            ![v, r, t, l, a][tab] &&
            "Run Copilot to generate this report."}
          {tab === 0 && (
            <>
              <h3>{v?.sponsor_status ?? "Awaiting visa check"}</h3>
              <Badges signals={job.signals} country={s.country} />
              {job.signals.quote && (
                <blockquote className="my-3 text-sm text-slate-300">
                  “{job.signals.quote}”
                </blockquote>
              )}
              {v && (
                <>
                  <p>
                    {v.visa_route} · {v.matched_company ?? "No register match"}
                  </p>
                  <p>{v.source} · Confirm with the official register.</p>
                  <p
                    className={
                      v.salary_threshold_met
                        ? "text-emerald-700"
                        : "text-amber-700"
                    }
                  >
                    {v.salary_threshold_met
                      ? "Threshold met"
                      : "Threshold not confirmed"}{" "}
                    ·{" "}
                    {s.country === "UK"
                      ? "£" + v.threshold.toLocaleString("en-GB") + "/yr"
                      : "€" + v.threshold.toLocaleString("en-GB") + "/mo"}
                  </p>
                </>
              )}
              <p>
                {salary(job)} · Visa{" "}
                {s.visa_mentioned ? "mentioned" : "not mentioned"}
              </p>
              <div className="flex flex-wrap gap-2 my-4">
                {s.tech_stack.map((x) => (
                  <span className="pill bg-slate-100" key={x}>
                    {x}
                  </span>
                ))}
              </div>
              {job.url && (
                <a
                  href={job.url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-blue-700"
                >
                  View posting ↗
                </a>
              )}
              <details>
                <summary>Original job description</summary>
                <p className="whitespace-pre-wrap">{job.description}</p>
              </details>
            </>
          )}
          {tab === 1 && r?.profile}
          {tab === 2 && t && (
            <>
              <h3>{t.match_score}% match</h3>
              <ExportResume job={job} resume={resume} />
              <h3>Missing skills</h3>
              {t.missing_skills.join(", ") || "None identified"}
            </>
          )}
          {tab === 3 && l && (
            <>
              <DownloadPDF job={job} letter />
              <LiquidButton
                className="secondary mb-4"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(l.cover_letter);
                    setCopy("Copied");
                  } catch {
                    setCopy("Select and copy manually");
                  }
                }}
              >
                <Copy size={14} />
                {copy}
              </LiquidButton>
              <p className="whitespace-pre-wrap">{l.cover_letter}</p>
            </>
          )}
          {tab === 4 &&
            a &&
            (a.unverified_claims.length ? (
              <>
                <h3 className="text-red-700">Unverified claims</h3>
                <ul>
                  {a.unverified_claims.map((x, i) => (
                    <li key={i}>{x}</li>
                  ))}
                </ul>
              </>
            ) : (
              "No unsupported claims detected. Review before sending."
            ))}
        </motion.div>
      </AnimatePresence>
    </>
  );
}
export function Drawer({
  job,
  close,
  resume,
  setResume,
  update,
  move,
  run,
  busy,
  trace,
  error,
}: {
  job: Job;
  close: () => void;
  resume: string;
  setResume: (s: string) => void;
  update: (j: Job) => void;
  move: (stage: Stage) => void;
  run: (young: boolean) => void;
  busy: boolean;
  trace: Step[];
  error: string;
}) {
  const [young, setYoung] = useState(job.results.visa?.threshold === 4357);
  const s = job.results.scout;
  return (
    <Popup drawer close={close}>
      <div className="flex items-center gap-2 font-semibold">
        <Brand name={s.company} />
        {s.company}
      </div>
      <h2 id="heading" className="mt-3">
        {s.title}
      </h2>
      <div className="flex justify-between items-center my-3">
        {[s.city, s.country].filter(Boolean).join(", ")}
        <select
          aria-label="Stage"
          value={job.stage}
          onChange={(e) => move(e.target.value as Stage)}
        >
          {stages.map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </div>
      {job.results.ats_source === "fallback" && (
        <p className="pill amber">Offline sample · not a verified vacancy</p>
      )}
      {job.rejection_reason && (
        <p className="pill red">{job.rejection_reason}</p>
      )}
      <Follow key={job.stage} job={job} update={update} />
      <details open={!job.demo && !resume}>
        <summary>
          Base resume {job.demo ? "(optional)" : "· required for live analysis"}
        </summary>
        <textarea
          aria-label="Base resume"
          value={resume}
          maxLength={25000}
          rows={4}
          onChange={(e) => setResume(e.target.value)}
        />
      </details>
      {s.country === "NL" && (
        <label className="block my-2">
          <input
            type="checkbox"
            checked={young}
            onChange={(e) => setYoung(e.target.checked)}
          />{" "}
          Use under-30 salary threshold
        </label>
      )}
      <LiquidButton
        className="primary w-full my-4"
        disabled={busy || (!job.demo && !resume.trim())}
        onClick={() => run(young)}
      >
        <Sparkles size={17} />
        {busy ? "Running Copilot…" : "Run 6-Agent Copilot"}
      </LiquidButton>
      <NeuralPipeline trace={trace} busy={busy} />{" "}
      {error && <p role="alert">{error}</p>}
      {busy ? (
        <p className="py-5 text-slate-500">Updating reports…</p>
      ) : (
        <Results job={job} resume={resume} young={young} />
      )}
    </Popup>
  );
}
