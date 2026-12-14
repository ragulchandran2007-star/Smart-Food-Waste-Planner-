import React from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, ShieldAlert } from "lucide-react";

interface LegalPageProps {
  section: "privacy" | "terms" | "food-safety";
}

export const LegalPage: React.FC<LegalPageProps> = ({ section }) => {
  return (
    <div className="min-h-screen bg-[#F8FAFC] dark:bg-[#090D16] text-[#0F172A] dark:text-slate-100 py-10 px-4 sm:px-8">
      <div className="max-w-3xl mx-auto space-y-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 sm:p-10 shadow-sm">
        <div className="flex items-center justify-between gap-4">
          <Link to="/login" className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#16A34A] hover:underline">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Sign In
          </Link>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-300 border border-amber-300 dark:border-amber-800">
            <ShieldAlert className="h-3.5 w-3.5" /> DRAFT — FOR LEGAL REVIEW ONLY
          </span>
        </div>

        <div className="p-3.5 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-xs text-amber-900 dark:text-amber-200">
          <strong>Notice:</strong> This document is an initial draft prepared for review by qualified legal counsel and food-safety compliance officers before commercial launch.
        </div>

        {section === "privacy" && (
          <section className="space-y-3 text-sm leading-relaxed text-slate-700 dark:text-slate-300">
            <h1 className="text-2xl font-bold text-[#0F172A] dark:text-white">Privacy Policy (Draft)</h1>
            <p>
              Smart Canteen Food Waste Planner collects only the account details required for staff authentication (name, work email address, role, and encrypted authentication tokens) and operational kitchen records (menu items, daily preparation/sales counts, and calendar events).
            </p>
            <p>
              No personal customer or diner payment data is collected. Authentication cookies are strictly HTTP-only session cookies. Staff may request account deactivation or data export through their canteen administrator.
            </p>
          </section>
        )}

        {section === "terms" && (
          <section className="space-y-3 text-sm leading-relaxed text-slate-700 dark:text-slate-300">
            <h1 className="text-2xl font-bold text-[#0F172A] dark:text-white">Terms of Service (Draft)</h1>
            <p>
              Smart Canteen Food Waste Planner provides statistical demand forecasts and cost-balanced preparation suggestions as a decision-support tool. Authorized canteen managers retain full responsibility for final cooking quantities, supplier orders, and daily operational decisions.
            </p>
            <p>
              Forecast intervals and cost simulations are estimates derived from historical records and configured cost assumptions and do not guarantee specific financial or waste-reduction outcomes.
            </p>
          </section>
        )}

        {section === "food-safety" && (
          <section className="space-y-3 text-sm leading-relaxed text-slate-700 dark:text-slate-300">
            <h1 className="text-2xl font-bold text-[#0F172A] dark:text-white">Food-Safety Disclaimer (Draft)</h1>
            <p>
              Shelf-life caps and batch-preparation suggestions in this application are operational planning aids based on item-level shelf-life hours configured by your kitchen team. They do not replace local food-safety regulations, FSSAI/FDA/HACCP temperature controls, allergen management, or physical food inspection by certified kitchen staff.
            </p>
            <p>
              Never hold, reheat, or serve perishable food beyond approved safe holding times or temperatures, even if forecasted demand suggests higher quantities.
            </p>
          </section>
        )}

        <div className="pt-4 border-t border-slate-200 dark:border-slate-800 flex flex-wrap gap-4 text-xs text-slate-500">
          <Link to="/privacy" className="hover:underline">Privacy Policy</Link>
          <Link to="/terms" className="hover:underline">Terms of Service</Link>
          <Link to="/food-safety" className="hover:underline">Food-Safety Disclaimer</Link>
        </div>
      </div>
    </div>
  );
};
