import React, { useEffect, useState } from "react";
import { Cpu, Play, CheckCircle2, Terminal, Upload, ChevronDown, ChevronUp } from "lucide-react";
import { api } from "../services/api";
import type { CensoringComparisonRow, DataHonestyStatus, MentorHoldoutResult, ModelVersion } from "../types";
import { useToast } from "../components/ToastContext";
import { useAuth } from "../components/AuthContext";
import { Badge, Card, PageIntro, SkeletonRows } from "../components/ui";

export const ModelPerformancePage: React.FC = () => {
  const [active, setActive] = useState<ModelVersion | null>(null);
  const [history, setHistory] = useState<ModelVersion[]>([]);
  const [censoringRows, setCensoringRows] = useState<CensoringComparisonRow[]>([]);
  const [dataStatus, setDataStatus] = useState<DataHonestyStatus | null>(null);
  const [holdoutScore, setHoldoutScore] = useState<MentorHoldoutResult | null>(null);
  const [training, setTraining] = useState(false);
  const [showLogs, setShowLogs] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [loading, setLoading] = useState(true);
  const { addToast } = useToast();
  const { isManager } = useAuth();

  const load = async () => {
    setLoading(true);
    try {
      const [act, hist, cens, dStatus] = await Promise.all([
        api.getActiveModel(),
        api.getModelHistory(),
        api.getCensoringComparison(),
        api.getDataHonestyStatus().catch(() => null),
      ]);
      setActive(act);
      setHistory(hist);
      setCensoringRows(cens);
      setDataStatus(dStatus);
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to load model metrics", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleTrain = async () => {
    if (!isManager) {
      addToast("Sign in as Demo Manager to retrain the forecasting model.", "warning");
      return;
    }
    setTraining(true);
    try {
      const job = await api.trainModelAsync("em_censored_imputation");
      addToast(`Training job ${job.job_id} queued...`);
      const poll = setInterval(async () => {
        try {
          const st = await api.getTrainingJob(job.job_id);
          if (st.status === "completed") {
            clearInterval(poll);
            setTraining(false);
            addToast("Model training & 4-fold time-split evaluation completed!");
            load();
          } else if (st.status === "failed") {
            clearInterval(poll);
            setTraining(false);
            addToast(st.error_message || "Training failed", "error");
          }
        } catch {
          clearInterval(poll);
          setTraining(false);
        }
      }, 1500);
    } catch (e: unknown) {
      setTraining(false);
      addToast(e instanceof Error ? e.message : "Failed to start training", "error");
    }
  };

  const handleMentorHoldout = async (file: File) => {
    if (!isManager) {
      addToast("Sign in as Manager to score Holdout CSV.", "warning");
      return;
    }
    try {
      const res = await api.scoreMentorHoldout(file);
      setHoldoutScore(res);
      addToast(`Scored ${res.rows_scored} unseen holdout rows (MAE=${res.metrics.mae})`);
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Holdout scoring failed", "error");
    }
  };

  if (loading) return <SkeletonRows rows={5} />;

  const holdoutMetrics = active?.metrics?.filter((m) => m.split_name === "holdout") || [];
  const selectedHoldout = holdoutMetrics.find((m) => m.is_selected);
  const dowBaseline = holdoutMetrics.find((m) => m.candidate_name === "SeasonalDOWBaseline");
  const perItem: Record<string, { item_name: string; n_obs: number; mae: number; rmse: number; wape: number; bias: number; interval_coverage?: number }> =
    selectedHoldout?.per_item_metrics_json ? JSON.parse(selectedHoldout.per_item_metrics_json) : {};
  const hp = active?.hyperparameters_json ? JSON.parse(active.hyperparameters_json) : {};
  const roCv: Record<string, { cv_mae_mean: number; cv_mae_std: number; cv_wape_mean: number; cv_wape_std: number; cv_bias_mean: number; folds: number }> =
    hp.rolling_origin_cv || {};

  return (
    <div className="space-y-6 pb-16 lg:pb-0">
      <PageIntro
        title="Forecast Accuracy"
        description="Compare how close our forecasts are to past sales, and retrain when you add new daily records."
      />
      <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Cpu className="h-4 w-4 text-[#16A34A]" /> Active Forecast Model &amp; Accuracy Comparison
          </h2>
          <p className="text-xs text-[#64748B]">
            Chosen by lowest validation error · Checked against a simple Day-of-Week baseline
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <input
            id="holdout-csv-input"
            type="file"
            accept=".csv"
            className="sr-only"
            onChange={(e) => e.target.files?.[0] && handleMentorHoldout(e.target.files[0])}
          />
          <button
            type="button"
            onClick={() => setShowAdvanced((s) => !s)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            {showAdvanced ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            {showAdvanced ? "Hide Technical Details" : "Show Technical Details"}
          </button>
          {showAdvanced && (
            <>
              <button
                type="button"
                onClick={() => document.getElementById("holdout-csv-input")?.click()}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                <Upload className="h-4 w-4 text-[#16A34A]" /> Score Holdout CSV
              </button>
              <button
                onClick={() => setShowLogs((s) => !s)}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium"
              >
                <Terminal className="h-4 w-4" /> {showLogs ? "Hide Logs" : "Training Logs"}
              </button>
            </>
          )}
          <button
            onClick={handleTrain}
            disabled={training}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-xs sm:text-sm font-medium disabled:opacity-50"
          >
            <Play className="h-4 w-4" /> {training ? "Training..." : "Retrain Model"}
          </button>
        </div>
      </Card>

      {dataStatus && !dataStatus.has_sufficient_real_history && (
        <Card className="p-4 border-amber-300 dark:border-amber-800 bg-amber-50/80 dark:bg-amber-950/30 text-xs text-amber-950 dark:text-amber-200">
          <strong>Sample Data Metrics Only:</strong> Real observed sales history is{" "}
          <strong>{dataStatus.real_history_days} / {dataStatus.min_real_history_days} days</strong> minimum.
          Accuracy metrics below come from sample data ({dataStatus.sample_history_days} sample days) until at least{" "}
          {dataStatus.min_real_history_days} days of real canteen records are logged.
        </Card>
      )}

      {active && (
        <>
          {selectedHoldout && dowBaseline && (
            <Card className="p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div>
                <span className="font-semibold text-[#0F172A] dark:text-white">
                  Baseline Comparison ({dataStatus?.has_sufficient_real_history ? "Real Sales Data" : "Sample Data"}):
                </span>{" "}
                Selected <strong>{selectedHoldout.candidate_name}</strong> (MAE {selectedHoldout.mae}, WAPE {selectedHoldout.wape}%) vs. Simple Day-of-Week Baseline (MAE {dowBaseline.mae}, WAPE {dowBaseline.wape}%).
              </div>
              <Badge variant={selectedHoldout.mae <= dowBaseline.mae ? "emerald" : "amber"}>
                {selectedHoldout.mae <= dowBaseline.mae ? "Matches or Beats Day-of-Week" : "Behind Day-of-Week Baseline"}
              </Badge>
            </Card>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card className="p-4">
              <div className="text-xs text-[#64748B]">Best Forecast Method</div>
              <div className="text-lg font-bold text-[#16A34A] mt-1">{active.model_name}</div>
              <div className="text-xs font-mono text-[#64748B]">{active.version_tag}</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-[#64748B]">Average Error (Plates Off)</div>
              <div className="text-lg font-bold mt-1">±{selectedHoldout?.mae} plates ({selectedHoldout?.wape}%)</div>
              <div className="text-xs text-[#64748B]">Compared against past sales</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-[#64748B]">Range Hit Rate</div>
              <div className="text-lg font-bold mt-1">{selectedHoldout?.interval_coverage ?? "-"}%</div>
              <div className="text-xs text-[#64748B]">Fell inside low–high range</div>
            </Card>
          </div>

          {showAdvanced && showLogs && (
            <pre className="bg-[#0F172A] text-emerald-300 text-xs p-4 rounded-xl overflow-x-auto font-mono leading-relaxed">
              {active.training_log}
            </pre>
          )}

          {/* Mentor Holdout Scoring Results */}
          {holdoutScore && (
            <Card className="p-5 border-2 border-[#16A34A]">
              <h3 className="text-sm font-semibold mb-1">
                Holdout Evaluation ({holdoutScore.model_name} {holdoutScore.model_version})
              </h3>
              <p className="text-xs text-[#64748B] mb-3">
                Scored {holdoutScore.rows_scored} unseen rows without retraining: MAE={holdoutScore.metrics.mae}, RMSE={holdoutScore.metrics.rmse}, WAPE={holdoutScore.metrics.wape}%, Bias={holdoutScore.metrics.bias}
              </p>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-[#64748B] border-b">
                      <th className="py-2">Date</th>
                      <th className="py-2">Item</th>
                      <th className="py-2 text-right">Actual</th>
                      <th className="py-2 text-right">Predicted</th>
                      <th className="py-2 text-right">Interval</th>
                      <th className="py-2 text-right">Error</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {holdoutScore.predictions.map((p, idx) => (
                      <tr key={idx}>
                        <td className="py-2 font-mono">{p.service_date}</td>
                        <td className="py-2 font-medium">{p.item_name}</td>
                        <td className="py-2 text-right">{p.actual} {p.is_lower_bound_censored ? "(LB)" : ""}</td>
                        <td className="py-2 text-right font-semibold">{p.predicted}</td>
                        <td className="py-2 text-right text-[#64748B]">[{p.lower_bound}, {p.upper_bound}]</td>
                        <td className="py-2 text-right">{p.error}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          {/* Essential: Dish-by-Dish Accuracy */}
          <Card className="overflow-hidden">
            <div className="p-4 border-b border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-semibold">Dish-by-Dish Forecast Accuracy</h3>
              <p className="text-xs text-[#64748B]">How close our forecast was to actual sales for each dish.</p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
                  <tr>
                    <th className="px-4 py-3 text-left">Dish</th>
                    <th className="px-4 py-3 text-right">Days Checked</th>
                    <th className="px-4 py-3 text-right">Avg Error (Plates)</th>
                    <th className="px-4 py-3 text-right">Error %</th>
                    <th className="px-4 py-3 text-right">Range Hit Rate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {Object.entries(perItem).map(([code, m]) => (
                    <tr key={code}>
                      <td className="px-4 py-2.5 font-medium">{m.item_name} <span className="text-xs text-[#64748B]">({code})</span></td>
                      <td className="px-4 py-2.5 text-right">{m.n_obs}</td>
                      <td className="px-4 py-2.5 text-right font-semibold">±{m.mae}</td>
                      <td className="px-4 py-2.5 text-right">{m.wape}%</td>
                      <td className="px-4 py-2.5 text-right">{m.interval_coverage ?? "-"}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {showAdvanced && (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Card className="p-4">
                  <div className="text-xs text-[#64748B]">Sell-Out Adjustment</div>
                  <div className="text-sm font-bold mt-1">{active.censoring_strategy}</div>
                  <div className="text-xs text-[#64748B]">Refitted on Train+Val: {hp.refit_on_train_val ? "Yes" : "No"}</div>
                </Card>
                <Card className="p-4">
                  <div className="text-xs text-[#64748B]">Split Rows</div>
                  <div className="text-lg font-bold mt-1">{active.training_rows} / {active.validation_rows} / {active.holdout_rows}</div>
                  <div className="text-xs text-[#64748B]">Train / Val / Holdout</div>
                </Card>
              </div>

              {/* Censoring Strategy Comparison vs Hidden Ground Truth */}
              <Card className="overflow-hidden">
                <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-semibold">Censoring Strategy Comparison (Against Hidden Synthetic Ground Truth)</h3>
                    <p className="text-xs text-[#64748B]">Ground truth is used only for censoring method validation, never as a feature.</p>
                  </div>
                  <Badge variant="emerald">EM Selected</Badge>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
                      <tr>
                        <th className="px-4 py-3 text-left">Strategy</th>
                        <th className="px-4 py-3 text-right">Censored MAE</th>
                        <th className="px-4 py-3 text-right">Censored Bias</th>
                        <th className="px-4 py-3 text-right">Holdout True MAE</th>
                        <th className="px-4 py-3 text-right">Holdout True Bias</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {censoringRows.map((r) => (
                        <tr key={r.strategy} className={r.strategy === "em_censored_imputation" ? "bg-emerald-50/40 dark:bg-emerald-950/20" : ""}>
                          <td className="px-4 py-2.5 font-mono text-xs font-semibold">{r.strategy}</td>
                          <td className="px-4 py-2.5 text-right">{r.censored_mae_vs_true}</td>
                          <td className="px-4 py-2.5 text-right">{r.censored_bias_vs_true}</td>
                          <td className="px-4 py-2.5 text-right font-bold">{r.holdout_true_mae}</td>
                          <td className="px-4 py-2.5 text-right">{r.holdout_true_bias}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>

              {/* Holdout + Rolling Origin CV */}
              <Card className="overflow-hidden">
                <div className="p-4 border-b border-slate-200 dark:border-slate-800">
                  <h3 className="text-sm font-semibold">Baseline vs. Candidate Comparison (Holdout &amp; 4-Fold Time-Split CV)</h3>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
                      <tr>
                        <th className="px-4 py-3 text-left">Candidate</th>
                        <th className="px-4 py-3 text-right">CV MAE (Mean ± SD)</th>
                        <th className="px-4 py-3 text-right">Holdout MAE</th>
                        <th className="px-4 py-3 text-right">Holdout WAPE</th>
                        <th className="px-4 py-3 text-right">Bias</th>
                        <th className="px-4 py-3 text-left">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {holdoutMetrics.map((m) => {
                        const cv = roCv[m.candidate_name];
                        return (
                          <tr key={m.id} className={m.is_selected ? "bg-emerald-50/50 dark:bg-emerald-950/20" : ""}>
                            <td className="px-4 py-2.5 font-semibold">{m.candidate_name}</td>
                            <td className="px-4 py-2.5 text-right font-mono text-xs">
                              {cv ? `${cv.cv_mae_mean} ± ${cv.cv_mae_std}` : "-"}
                            </td>
                            <td className="px-4 py-2.5 text-right font-bold">{m.mae}</td>
                            <td className="px-4 py-2.5 text-right">{m.wape}%</td>
                            <td className="px-4 py-2.5 text-right">{m.bias}</td>
                            <td className="px-4 py-2.5">
                              {m.is_selected ? (
                                <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#16A34A]">
                                  <CheckCircle2 className="h-3.5 w-3.5" /> Selected
                                </span>
                              ) : (
                                <span className="text-xs text-[#64748B]">Evaluated</span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </Card>
            </>
          )}
        </>
      )}

      {showAdvanced && history.length > 0 && (
        <Card className="p-4">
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
        </Card>
      )}
    </div>
  );
};
