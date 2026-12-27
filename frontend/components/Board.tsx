import { motion, AnimatePresence } from "framer-motion";
import {
  SPRING_FLUID,
  SPRING_SNAPPY,
  spotlight,
  EASE_APPLE,
} from "../lib/motion";
import {
  DndContext,
  useDraggable,
  useDroppable,
  MouseSensor,
  TouchSensor,
  KeyboardSensor,
  useSensor,
  useSensors,
  closestCorners,
} from "@dnd-kit/core";
import {
  Radar,
  BadgeCheck,
  Send,
  MessagesSquare,
  Trophy,
  CircleX,
  GripVertical,
  ShieldCheck,
  ShieldQuestion,
  ShieldX,
  CircleCheck,
  TriangleAlert,
  Wallet,
  Sparkles,
  Plus,
} from "lucide-react";
import { Job, stages, Stage } from "../lib/api";
const icons = [Radar, BadgeCheck, Send, MessagesSquare, Trophy, CircleX];
const colors = [
  "#91abff",
  "#50eac4",
  "#66c2ff",
  "#c197ff",
  "#ffcc73",
  "#ff8898",
];
export function salary({ results: { scout: s } }: Job) {
  const symbol = s.currency === "GBP" ? "£" : s.currency === "EUR" ? "€" : "";
  function money(n: number) {
    return (
      symbol +
      (n >= 10000 && n % 1000 === 0
        ? n / 1000 + "k"
        : n.toLocaleString("en-GB"))
    );
  }
  const a = s.salary_min,
    b = s.salary_max;
  return !a && !b
    ? "Not disclosed"
    : (a
        ? money(a) + (b && b !== a ? " – " + money(b) : "")
        : "Up to " + money(b!)) +
        (s.period === "monthly" ? " /mo" : s.period === "annual" ? " /yr" : "");
}
export function Brand({ name }: { name: string }) {
  const marks: Record<string, [string, React.ReactNode]> = {
    Monzo: [
      "#172b40",
      <svg key="monzo" viewBox="0 0 32 32">
        <path fill="#fe6462" d="M4 6l12 10L28 6v9L16 25 4 15Z" />
        <path fill="#46cbd0" d="M4 6v15l7 6V12" />
        <path fill="#ffa34a" d="M28 6v15l-7 6V12" />
      </svg>,
    ],
    Adyen: ["#0ab968", "a"],
    Wise: [
      "#9fea62",
      <Send key="wise" color="#133a18" strokeWidth={3} size={20} />,
    ],
    "Booking.com": ["#073886", "B."],
    TomTom: ["#ee3343", "T"],
    "Northbank Labs": ["#6254df", "N"],
  };
  const [bg, letter] = Object.hasOwn(marks, name)
    ? marks[name]
    : ["#4465a1", name[0]];
  return (
    <span aria-hidden className="brand" style={{ background: bg }}>
      {letter}
    </span>
  );
}
function Card({
  job,
  open,
  order,
}: {
  order: number;
  job: Job;
  open: () => void;
}) {
  const { setNodeRef, listeners, attributes, transform, isDragging } =
    useDraggable({ id: job.id });
  const { scout: s, visa: v, tailor: t } = job.results;
  const status = v?.sponsor_status ?? "Unverified";
  const [tone, Shield] =
    status === "Verified Sponsor"
      ? (["green", ShieldCheck] as const)
      : status === "Not Listed"
        ? (["red", ShieldX] as const)
        : (["amber", ShieldQuestion] as const);
  return (
    <motion.div
      layout={isDragging ? false : "position"}
      initial={{ opacity: 0, scale: 0.94 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.94, transition: { duration: 0.13 } }}
      transition={{
        ...SPRING_FLUID,
        delay: Math.min(order, 9) * 0.035,
        opacity: {
          duration: 0.25,
          ease: EASE_APPLE,
          delay: Math.min(order, 9) * 0.035,
        },
      }}
      className="card-slot"
    >
      <button
        ref={setNodeRef}
        {...attributes}
        {...listeners}
        onClick={open}
        className={job.follow_up_due ? "job stale" : "job"}
        style={
          isDragging && transform
            ? {
                transform:
                  "translate3d(" + transform.x + "px," + transform.y + "px,0)",
                zIndex: 5,
                cursor: "grabbing",
              }
            : {}
        }
      >
        <motion.span
          onPointerMove={spotlight}
          className={
            "surface liquid-glass spot " +
            tone +
            "-rim" +
            (isDragging ? " lifted" : "")
          }
          animate={{
            rotate: isDragging ? 2.5 : 0,
            scale: isDragging ? 1.035 : 1,
          }}
          whileHover={isDragging ? undefined : { y: -3 }}
          transition={SPRING_SNAPPY}
        >
          <span className="flex items-center gap-2 font-semibold">
            <Brand name={s.company} />
            {s.company}
            <GripVertical className="ml-auto text-slate-300" size={16} />
          </span>
          {job.results.ats_source === "fallback" && (
            <span className="pill amber mt-2">Offline sample</span>
          )}
          {job.follow_up_due && (
            <span className="pill amber sonar mt-3">
              Follow-Up Due ({job.days_in_stage}d)
            </span>
          )}
          <strong className="block mt-4 mb-2 text-[15px] leading-5 tracking-tight">
            {s.title}
          </strong>
          <span className="row">
            <span className="font-medium">
              {s.country === "UK" ? "🇬🇧 UK" : "🇳🇱 NL"}
            </span>
            {s.city && " · " + s.city}
          </span>
          <span className="row my-2.5">
            <Wallet size={14} />
            {salary(job)}
            {v &&
              (v.salary_threshold_met ? (
                <CircleCheck
                  aria-label="Threshold met"
                  size={14}
                  color="#50eac4"
                />
              ) : (
                <TriangleAlert
                  aria-label="Threshold not confirmed"
                  size={14}
                  color="#ffbd66"
                />
              ))}
          </span>
          <span className={"pill " + tone}>
            <Shield size={14} />
            {status}
          </span>
          <span className="mt-4 pt-3 border-t border-slate-100 flex gap-2 items-center text-blue-700 font-semibold text-xs">
            <Sparkles size={15} />
            {t ? t.match_score + "% match" : "Run to score"}
            {t && (
              <span className="flex-1 bg-blue-100 h-1.5 rounded-full">
                <span
                  className="block h-full bg-blue-500 rounded-full"
                  style={{ width: t.match_score + "%" }}
                />
              </span>
            )}
          </span>
        </motion.span>
      </button>
    </motion.div>
  );
}
type Props = {
  jobs: Job[];
  open: (job: Job) => void;
  move: (job: Job, to: Stage) => void;
  add: (stage: Stage) => void;
};
function Column({
  index,
  jobs,
  open,
  add,
}: Omit<Props, "move"> & { index: number }) {
  const stage = stages[index],
    Icon = icons[index];
  const { setNodeRef, isOver } = useDroppable({ id: stage });
  return (
    <section
      ref={setNodeRef}
      className={"lane " + (isOver ? "over" : "")}
      style={{ "--accent": colors[index] } as React.CSSProperties}
    >
      <h2 className="flex items-center gap-2 font-semibold">
        <Icon size={17} />
        {stage}
        <span>{jobs.length}</span>
        <button
          aria-label={"Add job to " + stage}
          className="ml-auto"
          onClick={() => add(stage)}
        >
          <Plus size={17} />
        </button>
      </h2>
      <AnimatePresence>
        {jobs.map((job, i) => (
          <Card
            order={index + i}
            key={job.id}
            job={job}
            open={() => open(job)}
          />
        ))}
      </AnimatePresence>
    </section>
  );
}
export default function Board(p: Props) {
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, {
      activationConstraint: { delay: 220, tolerance: 6 },
    }),
    useSensor(KeyboardSensor),
  );
  return (
    <DndContext
      id="pipeline"
      sensors={sensors}
      collisionDetection={closestCorners}
      onDragEnd={({ active, over }) => {
        const job = p.jobs.find((j) => j.id === active.id);
        if (job && over) p.move(job, over.id as Stage);
      }}
    >
      <div className="board">
        {stages.map((s, i) => (
          <Column
            key={s}
            index={i}
            jobs={p.jobs.filter((j) => j.stage === s)}
            open={p.open}
            add={p.add}
          />
        ))}
      </div>
    </DndContext>
  );
}
