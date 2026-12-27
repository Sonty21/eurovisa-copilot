export const SPRING_SNAPPY = {
  type: "spring",
  stiffness: 420,
  damping: 32,
  mass: 0.8,
} as const;
export const SPRING_FLUID = {
  type: "spring",
  stiffness: 260,
  damping: 28,
  mass: 1,
} as const;
export const EASE_APPLE = [0.22, 1, 0.36, 1] as const;

export function spotlight(e: React.PointerEvent<HTMLElement>) {
  if (e.pointerType === "touch") return;
  const el = e.currentTarget;
  const box = el.getBoundingClientRect();
  el.style.setProperty("--x", e.clientX - box.left + "px");
  el.style.setProperty("--y", e.clientY - box.top + "px");
}
