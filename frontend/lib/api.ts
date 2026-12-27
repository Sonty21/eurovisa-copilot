export const stages = [
  "Discovered",
  "Visa Verified",
  "Applied",
  "Interviewing",
  "Offer",
  "Rejected",
] as const;
export type Stage = (typeof stages)[number];
export const agents = {
  scout: "Job Scout",
  visa: "Visa Verifier",
  research: "Company Researcher",
  tailor: "Resume Tailor",
  letter: "Cover Letter",
  audit: "QA Fact-Checker",
};
export type Step = {
  agent: keyof typeof agents;
  status: "started" | "completed" | "failed" | "cancelled";
};
export type Job = {
  signals: Signals;
  sample: boolean;
  days_in_stage: number;
  follow_up_due: boolean;
  stage_updated_at: string;
  last_followed_up_at: string | null;
  rejection_reason: Reason | null;
  id: number;
  stage: Stage;
  demo: boolean;
  url: string | null;
  description: string;
  trace: Step[];
  results: {
    sample_resume?: boolean;
    ats_source?: "demo" | "fallback" | "live";
    scout: {
      title: string;
      company: string;
      country: "UK" | "NL";
      city: string | null;
      tech_stack: string[];
      salary_min: number | null;
      salary_max: number | null;
      currency: "GBP" | "EUR" | null;
      period: "annual" | "monthly" | null;
      visa_mentioned: boolean;
    };
    visa?: {
      sponsor_status: "Verified Sponsor" | "Unverified" | "Not Listed";
      salary_threshold_met: boolean;
      threshold: number;
      matched_company: string | null;
      visa_route: string;
      source: string;
    };
    research?: { profile: string };
    tailor?: {
      match_score: number;
      bullets: string[];
      missing_skills: string[];
    };
    letter?: { cover_letter: string };
    audit?: { unverified_claims: string[] };
  };
};
export type Config = {
  provider: string;
  default_demo: boolean;
  live_available: boolean;
};
const root =
  (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(
    /\/$/,
    "",
  ) + "/api";
async function request(path: string, method = "GET", body?: unknown) {
  let board = localStorage.getItem("eurovisa-board");
  if (!board) {
    board = crypto.randomUUID();
    localStorage.setItem("eurovisa-board", board);
  }
  const r = await fetch(root + path, {
    headers: {
      "X-Board": board,
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    method,
    cache: "no-store",
    ...(body
      ? {
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!r.ok) {
    const detail = (await r.json().catch(() => ({}))).detail;
    throw Error(
      typeof detail === "string"
        ? detail
        : detail?.[0]?.msg || "Request failed (" + r.status + ")",
    );
  }
  return r;
}
async function json<T>(...args: Parameters<typeof request>): Promise<T> {
  return (await request(...args)).json();
}
export const api = {
  config: () => json<Config>("/config"),
  jobs: (demo: boolean) => json<Job[]>("/jobs?demo=" + demo),
  job: (id: number) => json<Job>("/jobs/" + id),
  create: (
    body: { demo: boolean } & ({ url: string } | { description: string }),
  ) => json<Job>("/jobs", "POST", body),
  move: (id: number, stage: Stage, rejection_reason?: Reason | null) =>
    json<Job>("/jobs/" + id + "/move", "PATCH", { stage, rejection_reason }),
  async run(
    id: number,
    resume: string,
    under_30: boolean,
    progress: (step: Step) => void,
  ) {
    const response = await request("/jobs/" + id + "/run-agents", "POST", {
      resume: resume.trim() || null,
      under_30,
    });
    const reader = response
      .body!.pipeThrough(new TextDecoderStream())
      .getReader();
    let buffer = "";
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) throw Error("Stream ended early. Please retry.");
        buffer += value;
        const frames = buffer.split(/\r?\n\r?\n/);
        buffer = frames.pop()!;
        for (const frame of frames) {
          const event = frame.match(/^event: *(.*)$/m)?.[1];
          if (event === "done") return await api.job(id);
          if (event === "progress" || event === "error") {
            const step: Step = JSON.parse(frame.match(/^data: *(.*)$/m)![1]);
            progress(step);
            if (event === "error")
              throw Error(
                agents[step.agent] + " failed. Check the posting and retry.",
              );
          }
        }
      }
    } finally {
      await reader.cancel().catch(() => {});
    }
  },
};
export type Estimate = {
  net: number;
  tax: number;
  ni: number;
  exempt: number;
  delta: number;
  left: number;
  score: number;
  margin: number;
  fees: null | {
    ihs: number;
    visa: number;
    certificate: number;
    skills: number;
  };
};
export type Kit = {
  linkedin: string;
  inmail: string;
  referral: string;
  questions: { question: string; talking_point: string; evidence: string }[];
};
export const estimate = (body: {
  annual: number;
  rent: number;
  country: "UK" | "NL";
  verified: boolean;
  young: boolean;
  ruling: boolean;
}) => json<Estimate>("/pay", "POST", body);
export const prepare = (id: number, resume: string) =>
  json<Kit>("/jobs/" + id + "/prep", "POST", { resume: resume.trim() || null });
export async function upload(country: string, file: File, token: string) {
  const r = await fetch(root + "/admin/sponsors/" + country, {
    method: "POST",
    body: file,
    headers: { Authorization: "Bearer " + token, "Content-Type": "text/csv" },
  });
  const result = await r.json();
  if (!r.ok) throw Error(result.detail || "Import failed");
  return Number(result.imported);
}
export const reasons = [
  "No Response",
  "CV Screen",
  "Tech Round",
  "Visa/Sponsorship",
  "Salary",
  "Other",
] as const;
export type Reason = (typeof reasons)[number];
export type Company = {
  id: number;
  name: string;
  country: "UK" | "NL";
  ats_type: "greenhouse" | "ashby" | "lever";
  board_slug: string;
  last_synced_at: string | null;
};
export type Role = {
  signals?: Signals;
  company_id: number;
  title: string;
  country: string;
  location: string;
  url: string | null;
  description: string;
  source: "demo" | "fallback" | "live";
};
type Funnel = { stage: string; count: number; rate: number }[];
export type Stats = {
  stages: Record<Stage, number>;
  countries: Record<"UK" | "NL", Funnel>;
  funnel: Funnel;
  rejections: Record<string, number>;
};
export const extra = {
  draft: (id: number, channel: string) =>
    json<{ message: string }>("/jobs/" + id + "/generate-followup", "POST", {
      channel,
    }),
  mark: (id: number) => json<Job>("/jobs/" + id + "/mark-followed-up", "PATCH"),
  watch: () => json<Company[]>("/watchlist"),
  add: (form: FormData) =>
    json<Company>("/watchlist", "POST", Object.fromEntries(form)),
  remove: (id: number) => request("/watchlist/" + id, "DELETE"),
  sync: (demo: boolean, company_id?: number) =>
    json<Role[]>("/watchlist/sync?demo=" + demo, "POST", { company_id }),
  import: (demo: boolean, role: Role) =>
    json<Job>("/watchlist/import-job?demo=" + demo, "POST", role),
  stats: (demo: boolean) => json<Stats>("/analytics?demo=" + demo),
  insights: (demo: boolean) =>
    json<{ insights: string[] }>(
      "/analytics/rejection-insights?demo=" + demo,
      "POST",
    ),
};

export type Turn = { role: "user" | "assistant"; content: string };
export const career = {
  samples: (demo: boolean, action: "clear" | "reset") =>
    json<Job[]>("/samples/" + action + "?demo=" + demo, "POST"),
  openings: (id: number) => json<Role[]>("/watchlist/" + id + "/openings"),
  chat: (
    demo: boolean,
    messages: Turn[],
    job_id: number | undefined,
    resume: string,
  ) =>
    json<{ answer: string }>("/copilot?demo=" + demo, "POST", {
      messages: messages.slice(-12),
      job_id,
      resume,
    }),
};

export type Signals = {
  licensed: boolean;
  register: string;
  possible: string | null;
  wording: "yes" | "no" | "unknown";
  quote: string;
};
export type Profile = { titles: string[]; skills: string[]; seniority: string };
export type Parsed = { method: string; profile: Profile };
export type Vacancy = Role & { company: string; provider: string };
export type Listing = Vacancy & {
  signals: Signals;
  match: null | { score: number; matched: string[]; missing: string[] };
};
export const discovery = {
  profile: (resume: string, demo: boolean) =>
    json<Parsed>("/cv-profile?demo=" + demo, "POST", { resume }),
  search: (q: string, country: string, refresh: boolean, profile?: Profile) =>
    json<{ jobs: Listing[]; unavailable: string[] }>(
      "/jobs/live-search?" +
        new URLSearchParams({ q, country, refresh: String(refresh) }),
      "POST",
      profile,
    ),
  save: (demo: boolean, role: Vacancy) =>
    json<Job>("/jobs/live-import?demo=" + demo, "POST", role),
};
