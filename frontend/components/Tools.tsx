import { DownloadPDF } from "./Documents";
import { LiquidButton } from "./Motion";
import { useState, useEffect } from "react";
import { Settings2, Printer, Copy } from "lucide-react";
import { Job, estimate, Estimate, prepare, Kit, upload } from "../lib/api";
import { Popup, message } from "./Popup";

const rents: Record<string, number> = {
  london: 2100,
  manchester: 1200,
  edinburgh: 1350,
  bristol: 1450,
  cambridge: 1500,
  amsterdam: 2050,
  eindhoven: 1450,
  rotterdam: 1550,
  utrecht: 1700,
  delft: 1350,
};
export function Pay({ job, young }: { job: Job; young: boolean }) {
  const { scout: s, visa: v } = job.results;
  const uk = s.country === "UK",
    currency = uk ? "GBP" : "EUR";
  const money = (n: number) =>
    n.toLocaleString("en-GB", { style: "currency", currency });
  const [gross, setGross] = useState(
    s.currency === currency && s.salary_min && s.period
      ? String(s.salary_min * (s.period === "monthly" ? 12 : 1))
      : "",
  );
  const [rent, setRent] = useState(
    String(rents[s.city?.toLowerCase() ?? ""] ?? (uk ? 1300 : 1500)),
  );
  const [ruling, setRuling] = useState(false);
  const [result, setResult] = useState<{
    key: string;
    value?: Estimate;
    error?: string;
  }>();
  const verified = v?.sponsor_status === "Verified Sponsor",
    country = s.country;
  const key = JSON.stringify([gross, rent, country, verified, young, ruling]);
  const valid = +gross > 0 && rent !== "" && +rent >= 0;
  useEffect(() => {
    if (!valid) return;
    let current = true;
    const timer = setTimeout(
      () =>
        estimate({
          annual: +gross,
          rent: +rent,
          country,
          verified,
          young,
          ruling,
        })
          .then((value) => {
            if (current) setResult({ key, value });
          })
          .catch((e) => {
            if (current) setResult({ key, error: message(e) });
          }),
      180,
    );
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [gross, rent, country, verified, young, ruling, key, valid]);
  const r = result?.key === key ? result.value : undefined;
  return (
    <>
      <div className="grid grid-cols-2 gap-3 text-xs mb-3">
        <label>
          Annual gross ({currency})
          <input
            className="block w-full mt-1"
            type="number"
            min="1"
            value={gross}
            onChange={(e) => setGross(e.target.value)}
          />
        </label>
        <label>
          Monthly rent ({currency})
          <input
            className="block w-full mt-1"
            type="number"
            min="0"
            value={rent}
            onChange={(e) => setRent(e.target.value)}
          />
        </label>
      </div>
      <p className="text-xs mb-3">
        Starts at the advertised minimum when available. Rent is illustrative
        for{" "}
        {s.city && Object.hasOwn(rents, s.city.toLowerCase())
          ? s.city
          : "this country"}
        .
      </p>
      {!uk && (
        <label>
          <input
            type="checkbox"
            checked={ruling}
            onChange={(e) => setRuling(e.target.checked)}
          />{" "}
          Apply Dutch 30% ruling
        </label>
      )}
      {!valid ? (
        "Enter gross pay and rent."
      ) : !r ? (
        (result?.key === key && result.error) || "Calculating…"
      ) : (
        <>
          <div className="grid grid-cols-2 gap-2 my-3 rounded-xl bg-blue-50 p-4 text-xs text-blue-900">
            <span>
              Monthly take-home
              <strong className="block text-xl">{money(r.net)}</strong>
            </span>
            <span>
              After rent
              <strong className="block text-xl">{money(r.left)}</strong>
            </span>
          </div>
          {!uk && (
            <p>
              Monthly benefit with ruling <b>+{money(r.delta)}</b>
              <br />
              Annual exemption applied {money(r.exempt)}. Assumes eligibility
              and general salary floor.
            </p>
          )}
          <p>
            Annual income tax {money(r.tax)}{" "}
            {uk
              ? " · NI " + money(r.ni)
              : " including social insurance, after credits"}
          </p>
          <h3>Relocation Readiness Score · {r.score}/100</h3>
          <progress
            className="w-full accent-blue-600"
            max={100}
            value={r.score}
          />
          <p className="text-xs">
            Sponsor {verified ? "verified" : "unconfirmed"} · Salary margin{" "}
            {r.margin}% · Up to 40 points for register match, 30 for pay and 30
            for income left after rent, before other expenses.
          </p>
          {r.fees && (
            <>
              <h3>Three-year Skilled Worker costs</h3>
              <p>
                Applicant · {money(r.fees.visa + r.fees.ihs)}
                <br />
                Visa {money(r.fees.visa)} + IHS {money(r.fees.ihs)}
              </p>
              <p>
                Employer · {money(r.fees.certificate + r.fees.skills)}
                <br />
                Certificate {money(r.fees.certificate)} + skills charge{" "}
                {money(r.fees.skills)}
              </p>
            </>
          )}
          <p className="text-xs mt-3">
            {uk
              ? "2026/27 England, Wales and Northern Ireland rates. April 2026 fees for one overseas adult and a large employer."
              : "2026 Dutch resident below pension age. Health premiums excluded."}{" "}
            Planning estimate only. Excludes pensions, other income and
            deductions. Confirm current rates before applying.
          </p>
        </>
      )}
    </>
  );
}
function Clip({ text }: { text: string }) {
  const [label, set] = useState("Copy");
  return (
    <LiquidButton
      className="secondary text-xs"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          set("Copied");
        } catch {
          set("Copy manually");
        }
      }}
    >
      <Copy size={13} />
      {label}
    </LiquidButton>
  );
}
export function Prep({ job, resume }: { job: Job; resume: string }) {
  const [kit, set] = useState<Kit>(),
    [status, update] = useState("");
  return (
    <>
      <p className="text-xs mb-3">
        {job.demo && !resume.trim()
          ? "Using the sample resume."
          : "Review all claims before sending."}{" "}
        {job.demo
          ? "Demo templates"
          : "The job and resume will be sent to the configured AI provider."}
      </p>
      <LiquidButton
        className="primary"
        disabled={status === "Generating…" || (!job.demo && !resume.trim())}
        onClick={async () => {
          update("Generating…");
          try {
            set(await prepare(job.id, resume));
            update("");
          } catch (e) {
            update(message(e));
          }
        }}
      >
        Generate outreach & prep
      </LiquidButton>{" "}
      {status}
      {kit && (
        <>
          {(["linkedin", "inmail", "referral"] as const).map((k, i) => (
            <article key={k} className="border-b border-slate-200 py-3">
              <h3>
                {
                  [
                    "LinkedIn · Hiring manager",
                    "Recruiter InMail",
                    "Referral request",
                  ][i]
                }
              </h3>
              <p className="mb-2">{kit[k]}</p>
              <Clip text={kit[k]} />
            </article>
          ))}
          {kit.questions.map((q, i) => (
            <article key={i}>
              <h3>
                {i + 1}. {q.question}
              </h3>
              {q.talking_point}
              {q.evidence && (
                <blockquote className="p-3 my-2 bg-slate-50 border-l-2 border-blue-500">
                  {q.evidence}
                </blockquote>
              )}
            </article>
          ))}
        </>
      )}
    </>
  );
}
export function ExportResume({ job, resume }: { job: Job; resume: string }) {
  const [selected, set] = useState<number[]>([]);
  const bullets = job.results.tailor!.bullets;
  const approved = bullets.filter((_, i) => selected.includes(i));
  const raw = job.results.sample_resume ? "" : resume.trim();
  return (
    <>
      <DownloadPDF
        job={job}
        resume={raw}
        bullets={approved.length ? approved : bullets}
      />
      <p className="text-xs text-slate-400 mb-2">
        The PDF includes all tailored bullets unless you select a subset. Review
        claims before sending.
      </p>
      {job.results.audit?.unverified_claims.length ? (
        <p role="alert">QA flagged claims. Verify them before approving.</p>
      ) : null}
      {bullets.map((line, i) => (
        <label className="block my-2" key={i}>
          <input
            type="checkbox"
            checked={selected.includes(i)}
            onChange={(e) =>
              set(
                e.target.checked
                  ? [...selected, i]
                  : selected.filter((x) => x !== i),
              )
            }
          />{" "}
          {line}
        </label>
      ))}
      {!raw && (
        <p className="text-xs">
          Only tailored highlights are available. Use your own CV and rerun to
          export a full resume.
        </p>
      )}
      <LiquidButton
        className="primary mt-3"
        disabled={!raw || !approved.length}
        onClick={() => {
          const w = window.open("", "_blank");
          if (!w) {
            alert("Allow pop-ups for print preview.");
            return;
          }
          const d = w.document;
          d.title = job.results.scout.title + " — Resume";
          const style = d.createElement("style");
          style.textContent =
            "@page{size:A4;margin:18mm}body{font:11pt/1.5 Arial,sans-serif;color:#111;max-width:720px;margin:auto;overflow-wrap:anywhere}article{white-space:pre-wrap}li{break-inside:avoid}h2{font-size:14pt;break-after:avoid}";
          d.head.append(style);
          const base = d.createElement("article");
          base.textContent = raw;
          const heading = d.createElement("h2");
          heading.textContent =
            "Selected experience · " + job.results.scout.title;
          const list = d.createElement("ul");
          for (const line of approved) {
            const li = d.createElement("li");
            li.textContent = line;
            list.append(li);
          }
          d.body.append(base, heading, list);
          w.print();
        }}
      >
        <Printer size={16} />
        Export Tailored Resume
      </LiquidButton>
      <LiquidButton
        className="secondary ml-2 mt-3"
        disabled={!raw || !approved.length}
        onClick={() => {
          const content =
            raw +
            "\n\n## Selected experience · " +
            job.results.scout.title +
            "\n\n" +
            approved.map((line) => "- " + line).join("\n");
          const link = document.createElement("a");
          link.download = "tailored-resume.md";
          link.href = URL.createObjectURL(
            new Blob([content], { type: "text/markdown;charset=utf-8" }),
          );
          link.click();
          setTimeout(() => URL.revokeObjectURL(link.href), 1000);
        }}
      >
        Markdown
      </LiquidButton>
      <p className="text-xs mt-2">
        Choose Save as PDF in the print dialog. The original resume is followed
        by your selected highlights.
      </p>
    </>
  );
}
export function Settings() {
  const [show, open] = useState(false),
    [status, set] = useState("");
  return (
    <>
      <LiquidButton
        title="Sponsor settings"
        aria-label="Sponsor settings"
        onClick={() => open(true)}
      >
        <Settings2 size={19} />
      </LiquidButton>
      {show && (
        <Popup close={() => open(false)}>
          <h2 id="heading">Import sponsor register</h2>
          <form
            className="grid gap-4 mt-5"
            onSubmit={async (e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              set("Importing…");
              try {
                const n = await upload(
                  String(f.get("country")),
                  f.get("file") as File,
                  String(f.get("token")),
                );
                set(
                  n +
                    " sponsors imported. Rerun Copilot on existing jobs to refresh their checks.",
                );
              } catch (e) {
                set(message(e));
              }
            }}
          >
            <select name="country" aria-label="Register">
              <option value="UK">UK · Skilled Worker</option>
              <option value="NL">Netherlands · IND</option>
            </select>
            <input
              type="file"
              required
              accept=".csv"
              name="file"
              aria-label="Sponsor CSV"
            />
            <input
              type="password"
              name="token"
              required
              placeholder="Admin token"
              autoComplete="off"
            />
            <p>
              This replaces the selected country’s register for all future
              checks. Upload a trusted CSV up to 40 MB.
            </p>
            <LiquidButton
              className="primary"
              disabled={status === "Importing…"}
            >
              Replace register
            </LiquidButton>
            <p role="status">{status}</p>
          </form>
        </Popup>
      )}
    </>
  );
}
