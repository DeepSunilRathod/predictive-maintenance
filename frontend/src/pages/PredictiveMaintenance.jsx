import { useEffect, useState } from "react";
import { api } from "../services/api";
import StatusBadge from "../components/StatusBadge";
import { AlertTriangle, TrendingUp } from "lucide-react";
import PageHeader from "../components/PageHeader";

export default function PredictiveMaintenance() {
  const [prediction, setPrediction] = useState(null);
  const [predError, setPredError] = useState(null);
  const [predLoading, setPredLoading] = useState(true);

  const [rul, setRul] = useState(null);
  const [rulLoading, setRulLoading] = useState(true);

  useEffect(() => {
    async function runPrediction() {
      setPredLoading(true);
      try {
        const latest = await api.getLatestSensors();
        const values = {};
        latest.parameters.forEach((p) => { values[p.parameter] = p.value; });

        if (Object.values(values).some((v) => v === null || v === undefined)) {
          setPredError("Not enough live sensor data yet to run a prediction.");
          setPrediction(null);
          return;
        }

        const result = await api.runPredict(values);
        setPrediction(result);
        setPredError(null);
      } catch (e) {
        setPredError("Could not reach the prediction API.");
      } finally {
        setPredLoading(false);
      }
    }

    async function runRUL() {
      setRulLoading(true);
      try {
        const result = await api.getRUL();
        setRul(result);
      } catch (e) {
        setRul(null);
      } finally {
        setRulLoading(false);
      }
    }

    runPrediction();
    runRUL();
    const interval = setInterval(() => {
      runPrediction();
      runRUL();
    }, 15000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex flex-col gap-8 max-w-3xl">
      {/* ===== Section 1: ML Fault Classification (CNN+LSTM) ===== */}
      <div className="flex flex-col gap-4">
        <PageHeader
          title="Predictive Maintenance"
          subtitle="Fault classification — trained CNN+LSTM model"
        />

        {predLoading && <p className="text-sm text-base-500">Running prediction...</p>}
        {predError && (
          <div className="bg-base-900 border border-base-700 rounded-sm p-4 flex gap-3 items-start">
            <AlertTriangle className="text-signal-amber shrink-0" size={18} />
            <p className="text-sm text-base-300">{predError}</p>
          </div>
        )}

        {prediction && (
          <>
            {!prediction.model_available && (
              <div className="bg-signal-amber/5 border border-signal-amber/30 rounded-sm p-4 text-sm text-signal-amber">
                {prediction.note}
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="bg-base-900 border border-base-700 rounded-sm p-5">
                <div className="text-xs text-base-500 mb-1">Failure Probability</div>
                <div className="mono text-3xl text-base-100">
                  {prediction.failure_probability !== null ? `${(prediction.failure_probability * 100).toFixed(0)}%` : "—"}
                </div>
              </div>
              <div className="bg-base-900 border border-base-700 rounded-sm p-5">
                <div className="text-xs text-base-500 mb-1">Predicted Condition</div>
                <div className="text-xl text-base-100">{prediction.predicted_condition || "—"}</div>
              </div>
            </div>

            <div className="bg-base-900 border border-base-700 rounded-sm p-5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm text-base-400">Confidence</span>
                <span className="text-sm text-base-100 mono">
                  {prediction.confidence !== null ? `${(prediction.confidence * 100).toFixed(0)}%` : "—"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-base-400">Status</span>
                <StatusBadge status={prediction.status} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-base-400">Prediction timestamp</span>
                <span className="text-sm text-base-100 mono">
                  {new Date(prediction.prediction_timestamp).toLocaleString()}
                </span>
              </div>
            </div>

            <p className="text-xs text-base-500 leading-relaxed">{prediction.note}</p>
          </>
        )}
      </div>

      {/* ===== Section 2: Statistical RUL Estimate ===== */}
      <div className="flex flex-col gap-4 border-t border-base-800 pt-6">
        <div className="flex items-center gap-2">
          <TrendingUp size={18} className="text-signal-blue" />
          <div>
            <h2 className="text-sm font-semibold text-base-100">Remaining Useful Life — Statistical Estimate</h2>
            <p className="text-xs text-base-500 mt-0.5">
              Linear trend extrapolation on this motor's own recent history — not a trained ML model
            </p>
          </div>
        </div>

        {rulLoading && <p className="text-sm text-base-500">Computing estimate...</p>}

        {!rulLoading && rul && (
          <>
            <div className="bg-base-900 border border-base-700 rounded-sm p-5">
              <div className="text-xs text-base-500 mb-1">Estimated Remaining Useful Life</div>
              <div className="mono text-3xl text-base-100">
                {rul.rul_available && rul.estimated_rul_hours !== null
                  ? `${rul.estimated_rul_hours.toLocaleString()} hours`
                  : "Not available"}
              </div>
            </div>

            {rul.rul_available && (
              <div className="bg-base-900 border border-base-700 rounded-sm p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-base-400">Limiting parameter</span>
                  <span className="text-sm text-base-100 capitalize">{rul.limiting_parameter}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-base-400">Trend fit strength (R²)</span>
                  <span className="text-sm text-base-100 mono">{rul.trend_r2}</span>
                </div>
                {rul.capped_by_rated_life && (
                  <div className="text-xs text-signal-blue">
                    Capped by this motor's configured rated service life.
                  </div>
                )}
              </div>
            )}

            <p className="text-xs text-base-500 leading-relaxed border-t border-base-800 pt-3">{rul.note}</p>
          </>
        )}
      </div>
    </div>
  );
}