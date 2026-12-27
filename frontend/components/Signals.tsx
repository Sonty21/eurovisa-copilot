import type { Signals } from "../lib/api";
import { ShieldCheck, Circle, CircleAlert, CircleCheck } from "lucide-react";
export function Badges({
  signals: s,
  country,
}: {
  signals: Signals;
  country: string;
}) {
  const Register = s.licensed ? ShieldCheck : Circle;
  const Icon =
    s.wording === "no"
      ? CircleAlert
      : s.wording === "yes"
        ? CircleCheck
        : Circle;
  return (
    <span className="signals">
      <span
        className={s.licensed ? "green" : ""}
        title={[s.register, s.possible].filter(Boolean).join(" · ")}
      >
        <Register />
        {s.licensed
          ? country === "UK"
            ? "Licensed UK Sponsor"
            : "Licensed NL IND Sponsor"
          : "Not on Sponsor Register"}
        {s.register.startsWith("Mock") ? " · Seed" : ""}
      </span>
      <span
        className={
          s.wording === "no" ? "red" : s.wording === "yes" ? "green" : "amber"
        }
        title={s.quote || "No explicit wording found in available text"}
      >
        <Icon />
        {s.wording === "no"
          ? "No Sponsorship Stated"
          : s.wording === "yes"
            ? "Explicitly Offers Sponsorship"
            : "Not Mentioned in JD"}
      </span>
    </span>
  );
}
