import { clsx } from "clsx";

export function ConfidencePill({ value }: { value: number | null }) {
  if (value === null || value === undefined) return <span className="text-gray-400 text-xs">—</span>;

  const pct = Math.round(value * 100);
  const color =
    pct >= 90 ? "text-green-700 bg-green-50" :
    pct >= 75 ? "text-amber-700 bg-amber-50" :
                "text-red-700 bg-red-50";

  return (
    <span className={clsx("inline-block text-xs font-mono px-1.5 py-0.5 rounded", color)}>
      {pct}%
    </span>
  );
}
