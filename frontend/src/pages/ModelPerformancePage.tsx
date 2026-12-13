import React, { useEffect, useState } from "react";
import { Cpu, Play, CheckCircle2, Terminal } from "lucide-react";
import { api } from "../services/api";
import { ModelVersion } from "../types";
import { useToast } from "../components/ToastContext";

export const ModelPerformancePage: React.FC = () => {
  const [active, setActive] = useState<ModelVersion | null>(null);
  const [history, setHistory] = useState<ModelVersion[]>([]);
  const [training, setTraining] = useState(false);
  const [showLogs, setShowLogs] = useState(false);
  const { addToast } = useToast();

  const load = async () => {
    try {
      const [act, hist] = await Promise.all([api.getActiveModel(), api.getModelHistory()]);
      setActive(act);
      setHistory(hist);
    } catch (e: any) {
      addToast(e.message, "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleTrain = async () => {
    setTraining(true);
    try {
      const res = await api.trainModel("exclude_censored_from_fit");
      addToast(`Trained ${res.model_name} (${res.version_tag}) in ${res.training_duration_sec}s`);
      load();
    } catch (e: any) {
      addToast(e.message, "error");
    } finally {
      setTraining(false);
    }
  };

  const holdoutMetrics = active?.metrics?.filter((m) => m.split_name === "holdout") || [];
  const selectedHoldout = holdoutMetrics.find((m) => m.is_selected);
  const perItem = selectedHoldout?.per_item_metrics_json ? JSON.parse(selectedHoldout.per_item_metrics_json) : {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
        <div>
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Cpu className="h-4 w-4 text-[#16A34A]" /> Active Model & Holdout Evaluation
          </h2>
          <p className="text-xs text-[#64748B]">
            Chronological Train/Val/Holdout split · Stock-out censored rows excluded from target fit
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setShowLogs((s) => !s)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 text-xs font-medium"
          >
            <Terminal className="h-4 w-4" /> {showLogs ? "Hide Logs" : "View Training Logs"}
          </button>
          <button
            onClick={handleTrain}
            disabled={training}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-medium disabled:opacity-50"
          >
            <Play className="h-4 w-4" /> {training ? "Training Models..." : "Train & Evaluate Model"}
          </button>
        </div>
      </div>

      {active && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
              <div className="text-xs text-[#64748B]">Selected Model</div>
              <div className="text-lg font-bold text-[#16A34A] mt-1">{active.model_name}</div>
              <div className="text-xs font-mono text-[#64748B]">{active.version_tag}</div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
              <div className="text-xs text-[#64748B]">Holdout MAE / RMSE</div>
              <div className="text-lg font-bold mt-1">{selectedHoldout?.mae} / {selectedHoldout?.rmse}</div>
              <div className="text-xs text-[#64748B]">WAPE: {selectedHoldout?.wape}%</div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
              <div className="text-xs text-[#64748B]">80% Interval Coverage</div>
              <div className="text-lg font-bold mt-1">{selectedHoldout?.interval_coverage ?? "-"}%</div>
              <div className="text-xs text-[#64748B]">Holdout empirical coverage</div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
              <div className="text-xs text-[#64748B]">Dataset Split Rows</div>
              <div className="text-lg font-bold mt-1">{active.training_rows} / {active.validation_rows} / {active.holdout_rows}</div>
              <div className="text-xs text-[#64748B]">Train / Val / Holdout</div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
              <div className="text-xs text-[#64748B]">Features & Duration</div>
              <div className="text-lg font-bold mt-1">{active.feature_count} features</div>
              <div className="text-xs text-[#64748B]">Trained in {active.training_duration_sec}s</div>
            </div>
          </div>

          {showLogs && (
            <pre className="bg-[#101828] text-emerald-300 text-xs p-4 rounded-xl overflow-x-auto font-mono leading-relaxed">
              {active.training_log}
            </pre>
          )}

          {/* Candidate Model Comparison Table */}
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
            <div className="p-4 border-b border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-semibold">Baseline vs. ML Candidate Comparison (Unseen Holdout Split)</h3>
            </div>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
                <tr>
                  <th className="px-4 py-3 text-left">Candidate Model</th>
                  <th className="px-4 py-3 text-right">MAE</th>
                  <th className="px-4 py-3 text-right">RMSE</th>
                  <th className="px-4 py-3 text-right">WAPE (%)</th>
                  <th className="px-4 py-3 text-right">Bias</th>
                  <th className="px-4 py-3 text-left">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {holdoutMetrics.map((m) => (
                  <tr key={m.id} className={m.is_selected ? "bg-emerald-50/50 dark:bg-emerald-950/20" : ""}>
                    <td className="px-4 py-2.5 font-semibold">{m.candidate_name}</td>
                    <td className="px-4 py-2.5 text-right">{m.mae}</td>
                    <td className="px-4 py-2.5 text-right">{m.rmse}</td>
                    <td className="px-4 py-2.5 text-right">{m.wape}%</td>
                    <td className="px-4 py-2.5 text-right">{m.bias}</td>
                    <td className="px-4 py-2.5">
                      {m.is_selected ? (
                        <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#16A34A]">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Selected Active
                        </span>
                      ) : (
                        <span className="text-xs text-[#64748B]">Evaluated</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Per-item holdout errors */}
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
            <div className="p-4 border-b border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-semibold">Per-Item Holdout Forecasting Errors ({active.model_name})</h3>
            </div>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
                <tr>
                  <th className="px-4 py-3 text-left">Item Code</th>
                  <th className="px-4 py-3 text-left">Item Name</th>
                  <th className="px-4 py-3 text-right">Holdout Obs</th>
                  <th className="px-4 py-3 text-right">MAE</th>
                  <th className="px-4 py-3 text-right">RMSE</th>
                  <th className="px-4 py-3 text-right">WAPE (%)</th>
                  <th className="px-4 py-3 text-right">Bias</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {Object.entries(perItem).map(([code, m]: [string, any]) => (
                  <tr key={code}>
                    <td className="px-4 py-2.5 font-mono text-xs">{code}</td>
                    <td className="px-4 py-2.5 font-medium">{m.item_name}</td>
                    <td className="px-4 py-2.5 text-right">{m.n_obs}</td>
                    <td className="px-4 py-2.5 text-right">{m.mae}</td>
                    <td className="px-4 py-2.5 text-right">{m.rmse}</td>
                    <td className="px-4 py-2.5 text-right">{m.wape}%</td>
                    <td className="px-4 py-2.5 text-right">{m.bias}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {history.length > 0 && (
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-4">
          <h3 className="text-sm font-semibold mb-2">Model Training History</h3>
          <div className="space-y-1.5 text-xs">
            {history.map((h) => (
              <div key={h.id} className="flex justify-between py-1 border-b border-slate-100 dark:border-slate-800 last:border-0">
                <span className="font-mono">{h.version_tag} — {h.model_name} ({h.censoring_strategy})</span>
                <span className={h.is_active ? "text-[#16A34A] font-semibold" : "text-[#64748B]"}>
                  {h.is_active ? "Active" : "Archived"} · {h.training_duration_sec}s
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
