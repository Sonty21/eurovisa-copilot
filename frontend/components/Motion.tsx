"use client";
import {
  animate,
  HTMLMotionProps,
  MotionConfig,
  motion,
  useReducedMotion,
} from "framer-motion";
import { useEffect, useRef } from "react";
import { Check, TriangleAlert } from "lucide-react";
import { EASE_APPLE, SPRING_SNAPPY } from "../lib/motion";
import { agents, Step } from "../lib/api";

export function MotionRoot({ children }: { children: React.ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}
export function LiquidButton({
  children,
  disabled,
  ...props
}: HTMLMotionProps<"button">) {
  return (
    <motion.button
      disabled={disabled}
      whileHover={disabled ? undefined : { scale: 1.02 }}
      whileTap={disabled ? undefined : { scale: 0.96 }}
      transition={SPRING_SNAPPY}
      {...props}
    >
      {children}
    </motion.button>
  );
}
export function Indicator({ drawer = false }: { drawer?: boolean }) {
  return (
    <motion.span
      aria-hidden
      layoutId={drawer ? "drawer-tab-indicator" : "active-nav-pill"}
      transition={SPRING_SNAPPY}
      className="indicator liquid-pill"
    />
  );
}
export function Count({ value }: { value: number }) {
  const ref = useRef<HTMLSpanElement>(null),
    reduced = useReducedMotion();
  useEffect(() => {
    const el = ref.current!;
    if (reduced) {
      el.textContent = String(value);
      return;
    }
    const controls = animate(0, value, {
      duration: 0.85,
      ease: EASE_APPLE,
      onUpdate: (v) => {
        el.textContent = String(Math.round(v));
      },
    });
    return () => controls.stop();
  }, [value, reduced]);
  return (
    <span ref={ref} aria-label={String(value)}>
      0
    </span>
  );
}
export function Meter({ value, label }: { value: number; label: string }) {
  return (
    <div
      className="meter"
      role="progressbar"
      aria-label={label}
      aria-valuenow={value}
    >
      <motion.div
        initial={{ scaleX: 0 }}
        animate={{ scaleX: value / 100 }}
        transition={{ duration: 0.85, ease: EASE_APPLE }}
      />
    </div>
  );
}
export function NeuralPipeline({
  trace,
  busy,
}: {
  trace: Step[];
  busy: boolean;
}) {
  const nodes = Object.entries(agents).map(([key, name]) => ({
    name,
    status: trace.findLast((x) => x.agent === key)?.status,
  }));
  return (
    <section className="neural liquid-glass" aria-live="polite">
      <div className="flex items-center justify-between mb-4">
        <b>Agent pipeline</b>
        <small>
          {nodes.filter((n) => n.status === "completed").length} / 6 complete
        </small>
      </div>
      <ol>
        {nodes.map(({ name, status }, i) => {
          const done = status === "completed",
            active = busy && status === "started";
          return (
            <li
              key={name}
              className={
                done ? "done" : active ? "active" : status ? "failed" : ""
              }
            >
              {i > 0 && (
                <span className="wire">
                  <motion.span
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: status ? 1 : 0 }}
                    transition={{ duration: 0.32, ease: EASE_APPLE }}
                  />
                </span>
              )}
              <span className="node">
                {done ? (
                  <motion.span
                    initial={{ scale: 0.3, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    transition={SPRING_SNAPPY}
                  >
                    <Check size={16} strokeWidth={3} />
                  </motion.span>
                ) : status && !active ? (
                  <TriangleAlert size={14} />
                ) : (
                  i + 1
                )}
              </span>
              <span className="node-label">{name}</span>
              <span className="sr-only">{status || "Pending"}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
