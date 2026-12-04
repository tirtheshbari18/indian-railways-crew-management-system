import React from "react";

type Variant = "green" | "amber" | "red" | "blue" | "slate";

const styles: Record<Variant, string> = {
  green: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  amber: "bg-amber-50 text-amber-800 ring-amber-600/20",
  red: "bg-rose-50 text-rose-700 ring-rose-600/20",
  blue: "bg-sky-50 text-sky-700 ring-sky-600/20",
  slate: "bg-slate-100 text-slate-700 ring-slate-500/20",
};

export const Badge: React.FC<{ variant?: Variant; children: React.ReactNode }> = ({
  variant = "slate",
  children,
}) => (
  <span
    className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${styles[variant]}`}
  >
    {children}
  </span>
);

export function statusVariant(status: string): Variant {
  switch (status) {
    case "ACTIVE":
    case "AVAILABLE":
    case "VALID":
    case "COMPLETED":
    case "APPROVED":
      return "green";
    case "SIGNED_ON":
    case "ON_DUTY":
    case "SCHEDULED":
      return "blue";
    case "EXPIRING_SOON":
    case "PENDING":
    case "IN_REST":
    case "WARNING":
      return "amber";
    case "EXPIRED":
    case "REJECTED":
    case "CANCELLED":
    case "TRAINING_HOLD":
    case "BLOCK":
    case "INACTIVE":
      return "red";
    default:
      return "slate";
  }
}
