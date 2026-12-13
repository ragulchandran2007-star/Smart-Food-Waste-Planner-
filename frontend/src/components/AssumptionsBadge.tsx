import React from "react";
import { Info } from "lucide-react";

interface AssumptionsBadgeProps {
  shortagePenalty?: number;
  disposalCost?: number;
  horizonDays?: number;
  dataSource?: string;
}

export const AssumptionsBadge: React.FC<AssumptionsBadgeProps> = ({
  shortagePenalty = 25,
  disposalCost = 3,
  horizonDays = 30,
  dataSource = "Synthetic (54d) + Observed Spot (2d)",
}) => {
  return (
    <div
      className="inline-flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/70 px-3 py-1.5 text-[11px] text-[#64748B] dark:text-slate-300"
      title="NFR-02 Cost & Data Disclosure"
    >
      <Info className="h-3.5 w-3.5 text-[#16A34A] shrink-0" />
      <span>
        <strong>Assumptions (NFR-02):</strong> Shortage Penalty ₹{shortagePenalty}/unit · Disposal ₹{disposalCost}/unit · Horizon {horizonDays}d · Source:{" "}
        <span className="font-medium text-[#101828] dark:text-white">{dataSource}</span>
      </span>
    </div>
  );
};
