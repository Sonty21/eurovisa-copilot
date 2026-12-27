import { useEffect, useRef, useState } from "react";
import { Send, Sparkles, Plus, ArrowUpRight, RefreshCw } from "lucide-react";
import { Job, Turn, Listing, Profile, career, discovery } from "../lib/api";
import { Badges } from "./Signals";
import { Brand } from "./Board";
import { Popup, message } from "./Popup";
import { LiquidButton } from "./Motion";
import { spotlight } from "../lib/motion";

const starters = [
  "Check UK New Entrant eligibility",
  "Roast my resume for a role",
  "Draft a LinkedIn DM to a recruiter",
  "Compare UK Skilled Worker vs NL HSM salary rules",
];
export function Chat({
  jobs,
  demo,
  master,
  close,
}: {
  jobs: Job[];
  demo: boolean;
  master: string;
  close: () => void;
}) {
  const [job, setJob] = useState<number | undefined>(jobs[0]?.id),
    [thread, set] = useState<Turn[]>([]),
    [input, edit] = useState(""),
    [busy, wait] = useState(false),
    [error, warn] = useState(""),
    [include, share] = useState(false);
  const log = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [thread, busy]);
  async function ask(content: string) {
    if (!content.trim() || busy) return;
    const messages: Turn[] = [
      ...thread,
      { role: "user", content: content.trim() },
    ];
    set(messages);
    edit("");
    wait(true);
    warn("");
    try {
      const result = await career.chat(
        demo,
        messages,
        job,
        include || content === starters[1] ? master : "",
      );
      set([...messages, { role: "assistant", content: result.answer }]);
    } catch (e) {
      warn(message(e));
      edit(content);
      set(thread);
    } finally {
      wait(false);
    }
  }
  return (
    <Popup drawer close={close}>
      <h2 id="heading" className="flex items-center gap-2">
        <Sparkles color="#8bdafa" />
        Ask Copilot
      </h2>
      <div className="chat">
        <p className="text-slate-400 text-xs">
          {demo
            ? "Demo · guided replies"
            : "Live AI · sends conversation and selected role to your provider"}{" "}
          · Check visa guidance with GOV.UK or IND.
        </p>
        <select
          aria-label="Role context"
          value={job ?? ""}
          disabled={busy}
          onChange={(e) => {
            setJob(Number(e.target.value) || undefined);
            set([]);
          }}
        >
          <option value="">General advice</option>
          {jobs.map((j) => (
            <option key={j.id} value={j.id}>
              {j.results.scout.title} · {j.results.scout.company}
            </option>
          ))}
        </select>
        {master && (
          <label>
            <input
              type="checkbox"
              checked={include}
              onChange={(e) => share(e.target.checked)}
            />{" "}
            Include my CV in every reply. The resume review prompt always uses
            it.
          </label>
        )}
        <div ref={log} className="messages" role="log">
          {!thread.length && (
            <p className="text-xl tracking-tight my-4 font-semibold">
              What would you like to work on?
            </p>
          )}
          {thread.map((m, i) => (
            <p className={"bubble " + m.role} key={i}>
              {m.content}
            </p>
          ))}
          {busy && <p>Thinking…</p>}
          {error && <p role="alert">{error}</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          {starters.map((x) => (
            <LiquidButton
              className="secondary"
              key={x}
              disabled={busy}
              onClick={() => void ask(x)}
            >
              {x}
            </LiquidButton>
          ))}
        </div>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void ask(input);
          }}
        >
          <input
            className="min-w-0 flex-1"
            value={input}
            maxLength={6000}
            placeholder="Ask about your next move…"
            aria-label="Chat message"
            onChange={(e) => edit(e.target.value)}
          />
          <LiquidButton
            disabled={busy || !input.trim()}
            className="primary"
            aria-label="Send"
          >
            <Send size={17} />
          </LiquidButton>
        </form>
      </div>
    </Popup>
  );
}

export function SearchJobs({
  profile,
  licensed,
  hide,
  q,
  country,
  demo,
  jobs,
  save,
  needResume,
  resume,
}: {
  profile?: Profile;
  licensed: boolean;
  hide: boolean;
  q: string;
  country: string;
  demo: boolean;
  jobs: Job[];
  save: (j: Job) => void;
  needResume: () => void;
  resume: string;
}) {
  const [roles, list] = useState<Listing[]>([]),
    [pending, remaining] = useState(0),
    [failed, fail] = useState<string[]>([]),
    [error, warn] = useState(""),
    [busy, wait] = useState(false),
    [revision, reload] = useState(0),
    [limit, more] = useState(12);
  const refreshed = useRef(0);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(async () => {
      remaining(1);
      warn("");
      list([]);
      more(12);
      try {
        const data = await discovery.search(
          q.trim(),
          country,
          revision !== refreshed.current,
          profile,
        );
        if (current) {
          refreshed.current = revision;
          list(data.jobs);
          fail(data.unavailable);
        }
      } catch (e) {
        if (current) warn(message(e));
      } finally {
        if (current) remaining(0);
      }
    }, 350);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [q, country, revision, profile]);
  const found = roles.filter(
    (r) =>
      (country === "All" || r.country === country) &&
      (!licensed || r.signals.licensed) &&
      (!hide || r.signals.wording !== "no") &&
      q
        .toLowerCase()
        .trim()
        .split(/\s+/)
        .every((t) => (r.title + " " + r.company).toLowerCase().includes(t)),
  );
  return (
    <section className="pb-20">
      <div className="my-4 flex gap-3 flex-wrap items-center">
        <b>{found.length} live matches</b>
        <span className="text-slate-400 text-xs">
          {pending
            ? "Searching live sources…"
            : "Jobs from The Stack and public feeds · 10 min cache"}
        </span>
        {failed.length > 0 && (
          <details className="text-xs text-slate-400">
            <summary>{failed.length} feeds unavailable</summary>
            {failed.join(", ")}
          </details>
        )}
        <LiquidButton
          className="secondary ml-auto"
          disabled={!!pending}
          onClick={() => {
            list([]);
            fail([]);
            reload((n) => n + 1);
          }}
        >
          <RefreshCw size={14} />
          Refresh Live Jobs
        </LiquidButton>
      </div>
      {!demo && !resume && (
        <button className="secondary mb-3" onClick={needResume}>
          Save My Resume before running live agents
        </button>
      )}
      {error && <p role="alert">{error}</p>}
      {!pending && !found.length && (
        <p className="panel">
          No matching openings. Try a broader title or add employers in ATS
          Radar.
        </p>
      )}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {found.slice(0, limit).map(({ signals, match, ...role }) => {
          const saved = jobs.some((j) => j.url === role.url);
          return (
            <article
              key={role.company + role.title + role.url}
              onPointerMove={spotlight}
              className="panel spot flex flex-col gap-3"
            >
              <div className="flex items-center gap-2">
                <Brand name={role.company} />
                {role.company}
                <span className="pill green ml-auto">{role.provider}</span>
              </div>
              <h2>{role.title}</h2>
              <p className="text-slate-400">
                {role.country === "UK" ? "🇬🇧" : "🇳🇱"} {role.location}
              </p>
              <Badges signals={signals} country={role.country} />
              {signals.quote && (
                <details className="text-xs text-slate-300">
                  <summary>View exact wording</summary>“{signals.quote}”
                </details>
              )}
              {match && (
                <div className="text-xs space-y-1">
                  <strong className="text-cyan-300">
                    {match.score}% CV match
                  </strong>
                  <p>Matched · {match.matched.join(", ") || "None found"}</p>
                  <p>Missing · {match.missing.join(", ") || "None detected"}</p>
                </div>
              )}
              <div className="flex items-center gap-2 mt-auto flex-wrap">
                <a
                  className="text-blue-700"
                  target="_blank"
                  rel="noreferrer"
                  href={role.url!}
                >
                  Posting <ArrowUpRight size={14} className="inline" />
                </a>
                <LiquidButton
                  className="primary ml-auto"
                  disabled={busy || saved}
                  onClick={async () => {
                    if (!demo && !resume) {
                      needResume();
                      return;
                    }
                    wait(true);
                    warn("");
                    try {
                      save(await discovery.save(demo, role));
                    } catch (e) {
                      warn(message(e));
                    } finally {
                      wait(false);
                    }
                  }}
                >
                  {saved ? (
                    "Saved"
                  ) : (
                    <>
                      <Plus size={15} />
                      Save & Run 6 Agents
                    </>
                  )}
                </LiquidButton>
              </div>
            </article>
          );
        })}
      </div>
      {found.length > limit && (
        <button className="secondary mt-4" onClick={() => more(limit + 12)}>
          Show more
        </button>
      )}
    </section>
  );
}
