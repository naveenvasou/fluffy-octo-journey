import { clsx } from "clsx";
import type { InvoiceStatus } from "@/types";

const config: Record<InvoiceStatus, { label: string; classes: string }> = {
  pending:   { label: "Pending",   classes: "bg-amber-100 text-amber-800 border-amber-200" },
  reviewing: { label: "Reviewing", classes: "bg-blue-100 text-blue-800 border-blue-200" },
  approved:  { label: "Approved",  classes: "bg-green-100 text-green-800 border-green-200" },
  exported:  { label: "Exported",  classes: "bg-purple-100 text-purple-800 border-purple-200" },
  rejected:  { label: "Rejected",  classes: "bg-red-100 text-red-800 border-red-200" },
  failed:    { label: "Failed",    classes: "bg-gray-100 text-gray-600 border-gray-200" },
};

export function StatusBadge({ status }: { status: InvoiceStatus }) {
  const { label, classes } = config[status] ?? config.failed;
  return (
    <span className={clsx("inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border", classes)}>
      {label}
    </span>
  );
}
