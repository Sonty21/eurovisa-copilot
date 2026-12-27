import { motion } from "framer-motion";
import { SPRING_FLUID, EASE_APPLE } from "../lib/motion";
import { useEffect, useRef } from "react";
import { X } from "lucide-react";
export function Popup({
  drawer = false,
  close,
  children,
}: {
  drawer?: boolean;
  close: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <motion.dialog
      initial={{
        opacity: 0,
        x: drawer ? "100%" : "0%",
        scale: drawer ? 1 : 0.94,
      }}
      animate={{ opacity: 1, x: "0%", scale: 1 }}
      exit={{ opacity: 0, x: drawer ? "100%" : "0%", scale: drawer ? 1 : 0.96 }}
      transition={{
        ...SPRING_FLUID,
        opacity: { ease: EASE_APPLE, duration: 0.22 },
      }}
      ref={ref}
      aria-labelledby="heading"
      className={
        drawer ? "drawer liquid-glass-elevated" : "liquid-glass-elevated"
      }
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="p-6 min-h-full">
        <button className="float-right p-1" onClick={close} aria-label="Close">
          <X size={20} />
        </button>
        {children}
      </div>
    </motion.dialog>
  );
}
export const message = (e: unknown) =>
  e instanceof Error ? e.message : "Please try again.";
