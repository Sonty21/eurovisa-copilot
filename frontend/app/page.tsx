"use client";
import { LiquidButton } from "../components/Motion";
import { Radar, Analytics, Reject } from "../components/Pipeline";
import { Reason } from "../lib/api";
import { LayoutGroup, AnimatePresence } from "framer-motion";
import { Indicator } from "../components/Motion";
import { ChartNoAxesColumn, Radio, BellRing } from "lucide-react";
import { Settings } from "../components/Tools";
import { useState, useEffect, useRef } from "react";
import {
  Plus,
  Search,
  RotateCcw,
  ShieldCheck,
  BriefcaseBusiness,
  MessagesSquare,
  ChevronDown,
  Columns3,
  Send,
} from "lucide-react";
import Board from "../components/Board";
import { message } from "../components/Popup";
import { Add, Drawer } from "../components/Details";
import { api, Job, Stage, Config, Step } from "../lib/api";

export default function Home() {
  const [config, setConfig] = useState<Config>(),
    [demo, setDemo] = useState(true),
    [jobs, setJobs] = useState<Job[]>([]),
    [loading, setLoading] = useState(true),
    [error, setError] = useState("");
  const [q, search] = useState(""),
    [country, setCountry] = useState("All"),
    [filter, setFilter] = useState("All sponsors"),
    [min, setMin] = useState(0);
  const [selected, select] = useState<number>(),
    [adding, add] = useState<Stage>(),
    [resumes, setResumes] = useState<Record<number, string>>({});
  const [runs, setRuns] = useState<
    Record<number, { busy: boolean; trace: Step[]; error: string }>
  >({});
  const [tab, go] = useState(0),
    [due, filterDue] = useState(false),
    [pending, reject] = useState<Job>();
  const moving = useRef(new Set<number>());
  function reset() {
    search("");
    setCountry("All");
    setFilter("All sponsors");
    setMin(0);
    filterDue(false);
  }
  useEffect(() => {
    let current = true;
    api
      .config()
      .then(async (c) => {
        const list = await api.jobs(c.default_demo);
        if (current) {
          setConfig(c);
          setDemo(c.default_demo);
          setJobs(list);
        }
      })
      .catch((e) => {
        if (current) setError(message(e));
      })
      .finally(() => {
        if (current) setLoading(false);
      });
    return () => {
      current = false;
    };
  }, []);
  async function toggle() {
    if (!config?.live_available || moving.current.size) return;
    setLoading(true);
    try {
      setJobs(await api.jobs(!demo));
      setDemo(!demo);
      reset();
      setError("");
    } catch (e) {
      setError(message(e));
    } finally {
      setLoading(false);
    }
  }
  function patch(id: number, fields: Partial<Job>) {
    setJobs((list) => list.map((j) => (j.id === id ? { ...j, ...fields } : j)));
  }
  async function move(j: Job, stage: Stage, reason?: Reason | null) {
    if (stage === "Rejected" && reason === undefined && j.stage !== stage) {
      reject(j);
      return;
    }
    if (j.stage === stage || moving.current.has(j.id)) return;
    moving.current.add(j.id);
    patch(j.id, { stage });
    setError("");
    try {
      const {
        stage_updated_at,
        days_in_stage,
        follow_up_due,
        rejection_reason,
      } = await api.move(j.id, stage, reason);
      patch(j.id, {
        stage_updated_at,
        days_in_stage,
        follow_up_due,
        rejection_reason,
      });
    } catch (e) {
      patch(j.id, { stage: j.stage });
      setError("Move reverted. " + message(e));
    } finally {
      moving.current.delete(j.id);
    }
  }
  async function run(id: number, resume: string, young = false) {
    const trace: Step[] = [];
    function update(busy: boolean, error = "") {
      setRuns((prev) => ({
        ...prev,
        [id]: { trace: [...trace], busy, error },
      }));
    }
    update(true);
    try {
      const j = await api.run(id, resume, young, (step) => {
        trace.push(step);
        update(true);
      });
      patch(id, { trace: j.trace, results: j.results });
      update(false);
    } catch (e) {
      update(false, message(e));
    }
  }
  const verified = (j: Job) =>
    j.results.visa?.sponsor_status === "Verified Sponsor";
  const visible = jobs.filter((j) => {
    const { scout: s, visa: v, tailor: t } = j.results;
    return (
      (!due || j.follow_up_due) &&
      (country === "All" || s.country === country) &&
      [s.title, s.company, ...s.tech_stack]
        .join(" ")
        .toLowerCase()
        .includes(q.trim().toLowerCase()) &&
      (filter === "All sponsors" ||
        (filter === "Verified Sponsor Only"
          ? verified(j)
          : v?.salary_threshold_met)) &&
      (t?.match_score ?? 0) >= min
    );
  });
  const job = jobs.find((j) => j.id === selected),
    state = job && runs[job.id];
  return (
    <>
      <header>
        <div className="wrap flex items-center gap-4">
          <div className="flex items-center gap-2 font-semibold tracking-tight text-lg mr-auto">
            <span className="logo">
              <Send size={21} />
            </span>
            <span>
              EuroVisa{" "}
              <span className="font-medium text-slate-500">Career Copilot</span>
            </span>
          </div>
          <LayoutGroup id="navigation">
            <nav className="navigation liquid-pill">
              {["Kanban Board", "ATS Radar", "Analytics"].map((x, i) => {
                const Icon = [Columns3, Radio, ChartNoAxesColumn][i];
                return (
                  <LiquidButton
                    key={x}
                    aria-pressed={tab === i}
                    onClick={() => go(i)}
                  >
                    {tab === i && <Indicator />}
                    <Icon size={16} />
                    {x}
                  </LiquidButton>
                );
              })}
            </nav>
          </LayoutGroup>
          <Settings />
          <LiquidButton
            className="mode"
            disabled={
              !config?.live_available ||
              loading ||
              Object.values(runs).some((r) => r.busy)
            }
            title={
              !config?.live_available
                ? "Set OPENAI_API_KEY on the server to enable live mode"
                : "Switch mode"
            }
            onClick={toggle}
          >
            <i />
            {!config ? "Offline" : demo ? "Demo Mode" : "Live OpenAI Mode"}
            {config?.live_available && <ChevronDown size={14} />}
          </LiquidButton>
          <LiquidButton
            className="primary"
            disabled={!config || loading}
            onClick={() => add("Discovered")}
          >
            <Plus size={18} />
            Add Job
          </LiquidButton>
        </div>
      </header>
      <main className="wrap">
        <div className="hero">
          <h1>
            {
              [
                "Application pipeline",
                "Direct-apply radar",
                "Application analytics",
              ][tab]
            }
          </h1>
          <div className="flex flex-wrap items-center gap-5 text-slate-600 text-[13px]">
            <span>
              <BriefcaseBusiness />
              {jobs.length} jobs
            </span>
            <span>
              <ShieldCheck />
              {jobs.filter(verified).length} verified sponsors
            </span>
            <span>
              <MessagesSquare />
              {jobs.filter((j) => j.stage === "Interviewing").length}{" "}
              interviewing
            </span>
          </div>
        </div>
        {error && (
          <p role="alert">
            {error}{" "}
            <LiquidButton
              onClick={() => (config ? setError("") : location.reload())}
            >
              {config ? "Dismiss" : "Retry"}
            </LiquidButton>
          </p>
        )}
        {tab === 1 && config && (
          <Radar
            key={String(demo)}
            demo={demo}
            jobs={jobs}
            save={(j) => {
              setJobs((old) => [j, ...old]);
              reset();
            }}
          />
        )}
        {tab === 2 && config && <Analytics key={String(demo)} demo={demo} />}
        {tab === 0 && (
          <>
            <div className="filters liquid-glass">
              <label className="flex items-center gap-2 flex-1">
                <Search size={18} className="text-slate-400" />
                <input
                  type="search"
                  aria-label="Search jobs"
                  placeholder="Search role, company, or tech…"
                  value={q}
                  onChange={(e) => search(e.target.value)}
                />
              </label>
              <LayoutGroup id="country">
                <div className="group">
                  {["All", "UK", "NL"].map((x) => (
                    <LiquidButton
                      key={x}
                      aria-pressed={country === x}
                      onClick={() => setCountry(x)}
                    >
                      {country === x && <Indicator />}
                      {x}
                    </LiquidButton>
                  ))}
                </div>
              </LayoutGroup>
              <select
                value={filter}
                aria-label="Visa sponsor"
                onChange={(e) => setFilter(e.target.value)}
              >
                <option>All sponsors</option>
                <option>Verified Sponsor Only</option>
                <option>Salary Threshold Met</option>
              </select>
              <label className="flex items-center gap-3">
                Min match{" "}
                <input
                  type="range"
                  value={min}
                  min="0"
                  max="100"
                  onChange={(e) => setMin(+e.target.value)}
                />
                <b className="text-blue-700 w-9">{min}%</b>
              </label>
              <LiquidButton
                className="flex gap-2 items-center text-slate-500"
                onClick={reset}
              >
                <RotateCcw size={14} />
                Reset Filters
              </LiquidButton>
            </div>
            <div className="flex items-center gap-2 my-5 text-slate-500 text-[13px]">
              <LiquidButton
                className="due-filter pill ml-auto order-last"
                aria-pressed={due}
                onClick={() => filterDue(!due)}
              >
                <BellRing size={14} />
                Follow-Up Due Only ·{" "}
                {jobs.filter((j) => j.follow_up_due).length}
              </LiquidButton>
              <Columns3 size={16} />
              <strong className="text-slate-800">Board</strong>
              <span className="mx-1 text-slate-300">|</span>
              {loading
                ? "Loading…"
                : visible.length + " of " + jobs.length + " jobs"}
            </div>
            {!loading && config && (
              <Board
                jobs={visible}
                move={move}
                add={add}
                open={(j) => select(j.id)}
              />
            )}
          </>
        )}
      </main>
      <AnimatePresence>
        {adding && (
          <Add
            stage={adding}
            demo={demo}
            close={() => add(undefined)}
            save={(j, resume, auto) => {
              add(undefined);
              go(0);
              reset();
              setJobs((old) => [j, ...old]);
              setResumes((r) => ({ ...r, [j.id]: resume }));
              void move(j, adding);
              if (auto) {
                select(j.id);
                void run(j.id, resume);
              }
            }}
          />
        )}
      </AnimatePresence>
      <AnimatePresence>
        {job && (
          <Drawer
            update={(j) =>
              patch(j.id, {
                last_followed_up_at: j.last_followed_up_at,
                follow_up_due: j.follow_up_due,
              })
            }
            job={job}
            move={(s) => move(job, s)}
            close={() => select(undefined)}
            resume={resumes[job.id] ?? ""}
            setResume={(text) =>
              setResumes((old) => ({ ...old, [job.id]: text }))
            }
            busy={!!state?.busy}
            trace={state?.trace ?? job.trace}
            error={state?.error || ""}
            run={(young) => run(job.id, resumes[job.id] ?? "", young)}
          />
        )}
      </AnimatePresence>
      <AnimatePresence>
        {pending && (
          <Reject
            job={pending}
            finish={(reason) => {
              reject(undefined);
              void move(pending, "Rejected", reason);
            }}
          />
        )}
      </AnimatePresence>
    </>
  );
}
