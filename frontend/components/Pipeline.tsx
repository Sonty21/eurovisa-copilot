import { Badges } from "./Signals";
import { LiquidButton } from "./Motion";
import { spotlight } from "../lib/motion";
import { Count, Meter } from "./Motion";
import { useEffect, useState } from "react";
import {
  BellRing,
  RefreshCw,
  Trash2,
  Sparkles,
  Plus,
  ArrowUpRight,
} from "lucide-react";
import { extra, Company, Role, Job, Stats, Reason, reasons } from "../lib/api";
import { message, Popup } from "./Popup";
import { Brand } from "./Board";

export function Reject({
  job,
  finish,
}: {
  job: Job;
  finish: (reason: Reason | null) => void;
}) {
  return (
    <Popup close={() => finish(null)}>
      <h2 id="heading">Why was it rejected?</h2>
      <p className="my-3">
        {job.results.scout.title} · {job.results.scout.company}
      </p>
      <div className="grid grid-cols-2 gap-2">
        {reasons.map((x) => (
          <LiquidButton className="secondary" key={x} onClick={() => finish(x)}>
            {x}
          </LiquidButton>
        ))}
      </div>
      <LiquidButton className="mt-4" onClick={() => finish(null)}>
        Skip
      </LiquidButton>
    </Popup>
  );
}

export function Follow({
  job,
  update,
}: {
  job: Job;
  update: (j: Job) => void;
}) {
  const [channel, set] = useState("email"),
    [expanded, expand] = useState(job.follow_up_due),
    [text, edit] = useState<string>(),
    [busy, wait] = useState(false),
    [status, say] = useState("");
  async function act(type: string) {
    wait(true);
    say("");
    try {
      if (type === "draft") edit((await extra.draft(job.id, channel)).message);
      if (type === "copy") {
        await navigator.clipboard.writeText(text ?? "");
        say("Copied");
      }
      if (type === "mark") {
        update(await extra.mark(job.id));
        say("Follow-up recorded");
      }
    } catch (e) {
      say(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <details
      open={expanded}
      onToggle={(e) => expand(e.currentTarget.open)}
      className="panel my-3 text-sm"
    >
      <summary className="font-semibold">
        <BellRing size={15} className="inline mr-2 text-amber-600" />
        Follow-Up Agent{" "}
        {job.follow_up_due && (
          <span className="pill amber">Due · {job.days_in_stage}d</span>
        )}
      </summary>
      <div className="flex gap-2 flex-wrap my-3">
        <div className="group">
          {["email", "linkedin"].map((c) => (
            <LiquidButton
              key={c}
              disabled={busy}
              aria-pressed={channel === c}
              onClick={() => {
                set(c);
                edit(undefined);
                say("");
              }}
            >
              {c === "email" ? "Email" : "LinkedIn"}
            </LiquidButton>
          ))}
        </div>
        <LiquidButton
          disabled={busy}
          className="secondary"
          onClick={() => act("draft")}
        >
          {busy ? "Working…" : "Generate message"}
        </LiquidButton>
      </div>
      {text !== undefined && (
        <textarea
          aria-label="Follow-up message"
          rows={6}
          value={text}
          onChange={(e) => edit(e.target.value)}
        />
      )}
      <div className="flex gap-3 my-3">
        <LiquidButton
          disabled={busy || !text}
          onClick={() => act("copy")}
          className="secondary"
        >
          Copy
        </LiquidButton>
        <LiquidButton
          className="primary"
          disabled={busy}
          onClick={() => act("mark")}
        >
          Mark as Followed Up
        </LiquidButton>
      </div>
      <small role="status">
        {status ||
          (job.last_followed_up_at
            ? "Last recorded " + job.last_followed_up_at.slice(0, 10)
            : "Send the message yourself before marking it.")}
      </small>
    </details>
  );
}
export function Radar({
  demo,
  save,
  jobs,
}: {
  demo: boolean;
  save: (job: Job) => void;
  jobs: Job[];
}) {
  const [companies, list] = useState<Company[]>([]),
    [roles, show] = useState<Role[]>([]),
    [busy, wait] = useState(true),
    [error, warn] = useState(""),
    [synced, setSynced] = useState(false),
    [q, find] = useState("");
  useEffect(() => {
    let current = true;
    extra
      .watch()
      .then((c) => {
        if (current) list(c);
      })
      .catch((e) => warn(message(e)))
      .finally(() => wait(false));
    return () => {
      current = false;
    };
  }, []);
  async function act(fn: () => Promise<void>) {
    wait(true);
    warn("");
    try {
      await fn();
    } catch (e) {
      warn(message(e));
    } finally {
      wait(false);
    }
  }
  function sync(id?: number) {
    return act(async () => {
      const data = await extra.sync(demo, id);
      show(id ? [...data, ...roles.filter((r) => r.company_id !== id)] : data);
      find("");
      setSynced(true);
      list(await extra.watch());
    });
  }
  const byId = new Map(companies.map((c) => [c.id, c]));
  const filtered = roles.filter((r) =>
    [r.title, r.location, byId.get(r.company_id)?.name]
      .join(" ")
      .toLowerCase()
      .includes(q.toLowerCase()),
  );
  return (
    <div className="grid gap-5 lg:grid-cols-[330px_1fr] pb-10">
      <section className="panel self-start">
        <h2>Watchlist · {companies.length}</h2>
        {companies.map((c) => (
          <div
            onPointerMove={spotlight}
            className="spot watch flex items-center gap-2 py-3 border-b border-slate-100"
            key={c.id}
          >
            <Brand name={c.name} />
            <div className="flex-1 min-w-0 break-words">
              <b>{c.name}</b>
              <p className="text-xs text-slate-500">
                {c.country} · {c.ats_type} ·{" "}
                {c.last_synced_at?.slice(0, 10) || "Not synced"}
              </p>
            </div>
            <LiquidButton
              aria-label={"Sync " + c.name}
              disabled={busy}
              onClick={() => sync(c.id)}
            >
              <RefreshCw size={15} />
            </LiquidButton>
            <LiquidButton
              aria-label={"Remove " + c.name}
              disabled={busy}
              onClick={() =>
                act(async () => {
                  await extra.remove(c.id);
                  list(companies.filter((x) => x.id !== c.id));
                  show(roles.filter((r) => r.company_id !== c.id));
                })
              }
            >
              <Trash2 size={15} />
            </LiquidButton>
          </div>
        ))}
        <form
          className="grid gap-2 mt-4"
          onSubmit={(e) => {
            e.preventDefault();
            const f = e.currentTarget;
            void act(async () => {
              const c = await extra.add(new FormData(f));
              list([...companies, c]);
              f.reset();
            });
          }}
        >
          <input
            required
            name="name"
            aria-label="Company"
            placeholder="Company name"
          />
          <div className="flex gap-2">
            <select name="country" aria-label="Country">
              <option>UK</option>
              <option>NL</option>
            </select>
            <select name="ats_type" className="flex-1" aria-label="ATS">
              {["greenhouse", "lever", "ashby"].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </div>
          <input
            required
            name="board_slug"
            aria-label="Board slug"
            pattern="[a-zA-Z0-9_\-]+"
            placeholder="Board slug, e.g. monzo"
          />
          <LiquidButton className="secondary" disabled={busy}>
            Add company
          </LiquidButton>
        </form>
      </section>
      <section className="min-w-0">
        <div className="panel flex items-center gap-3 flex-wrap">
          <h2>Fresh roles · {filtered.length}</h2>
          <input
            className="min-w-0 flex-1"
            type="search"
            value={q}
            placeholder="Search listings"
            onChange={(e) => find(e.target.value)}
          />
          <LiquidButton
            className="primary"
            disabled={busy || !companies.length}
            onClick={() => sync()}
          >
            <RefreshCw size={15} className={busy ? "animate-spin" : ""} />
            Sync Fresh Roles
          </LiquidButton>
        </div>
        {error && <p role="alert">{error}</p>}
        {!busy && !filtered.length && (
          <p className="panel mt-3">
            {synced
              ? "No matching UK or Netherlands roles."
              : "Sync your watchlist to see " +
                (demo ? "sample roles." : "jobs from public hiring boards.")}
          </p>
        )}
        <div className="grid xl:grid-cols-2 gap-3 mt-3">
          {filtered.map((r, i) => {
            const c = byId.get(r.company_id)!;
            const added = jobs.some((j) =>
              r.url
                ? j.url === r.url
                : j.results.scout.title === r.title &&
                  j.results.scout.company === c.name,
            );
            return (
              <article
                onPointerMove={spotlight}
                className="spot panel flex flex-col gap-3"
                key={i}
              >
                <div className="flex items-center gap-2">
                  <Brand name={c.name} />
                  {c.name}
                  <span className="pill bg-slate-100 ml-auto">
                    {c.ats_type}
                  </span>
                </div>
                <h2>{r.title}</h2>
                {r.signals && (
                  <Badges signals={r.signals} country={r.country} />
                )}
                <p className="text-slate-500">
                  {r.country === "UK" ? "🇬🇧" : "🇳🇱"} {r.location}
                </p>
                <div className="flex items-center gap-2 flex-wrap mt-auto">
                  {r.url ? (
                    <a
                      className="text-blue-700"
                      target="_blank"
                      rel="noreferrer"
                      href={r.url}
                    >
                      Direct apply <ArrowUpRight className="inline" size={16} />
                    </a>
                  ) : (
                    <span className="pill amber">
                      {r.source === "demo" ? "Demo listing" : "Offline sample"}
                    </span>
                  )}
                  <LiquidButton
                    className="secondary ml-auto"
                    disabled={busy || added}
                    onClick={() =>
                      act(async () => save(await extra.import(demo, r)))
                    }
                  >
                    {!added && <Plus size={14} />}
                    {added ? "On board" : "Add to Board"}
                  </LiquidButton>
                </div>
              </article>
            );
          })}
        </div>
      </section>
    </div>
  );
}
export function Analytics({ demo }: { demo: boolean }) {
  const [data, set] = useState<Stats>(),
    [tips, report] = useState<string[]>([]),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  useEffect(() => {
    extra
      .stats(demo)
      .then(set)
      .catch((e) => warn(message(e)));
  }, [demo]);
  if (!data) return <p>{error || "Loading analytics…"}</p>;
  const total = Object.values(data.rejections).reduce((a, b) => a + b, 0);
  return (
    <div className="grid gap-4 pb-10">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {data.funnel.map((f, i) => (
          <article
            key={f.stage}
            onPointerMove={spotlight}
            className="spot panel kpi"
          >
            <h2>{f.stage}</h2>
            <p className="text-3xl font-semibold my-3">
              <Count value={f.count} />
            </p>
            <Meter label={f.stage} value={f.rate} />
            <small>
              {i
                ? f.rate + "% from " + data.funnel[i - 1].stage
                : "All tracked roles"}
            </small>
          </article>
        ))}
      </div>
      <div className="grid md:grid-cols-2 gap-4">
        <section className="panel">
          <h2>Rejection reasons · {total}</h2>
          {Object.entries(data.rejections).map(([name, n]) => (
            <div className="mt-4" key={name}>
              <span className="float-right">{n}</span>
              {name}
              <Meter label={name} value={(n / total) * 100} />
            </div>
          ))}
        </section>
        <section className="panel">
          <h2>UK vs. Netherlands</h2>
          <table className="w-full text-left mt-3">
            <thead>
              <tr>
                <th>Stage reached</th>
                <th>🇬🇧 UK</th>
                <th>🇳🇱 NL</th>
              </tr>
            </thead>
            <tbody>
              {data.funnel.map((f, i) => (
                <tr key={i} className="border-t border-slate-100">
                  <td className="py-3">{f.stage}</td>
                  {[data.countries.UK[i], data.countries.NL[i]].map((x, k) => (
                    <td key={k}>
                      {x.count} · {x.rate}%
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
      <section className="panel">
        <LiquidButton
          className="primary"
          disabled={busy}
          onClick={async () => {
            wait(true);
            warn("");
            try {
              report((await extra.insights(demo)).insights);
            } catch (e) {
              warn(message(e));
            } finally {
              wait(false);
            }
          }}
        >
          <Sparkles size={16} />
          {busy ? "Reviewing…" : "Run Rejection Pattern Agent"}
        </LiquidButton>
        {error && <p role="alert">{error}</p>}
        <ol className="list-decimal pl-5">
          {tips.map((x) => (
            <li key={x} className="mt-3">
              {x}
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
