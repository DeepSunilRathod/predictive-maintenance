import { useState } from "react";
import { useQuery } from "../hooks/useQuery";
import { api } from "../services/api";
import AlertItem from "../components/AlertItem";
import PageHeader from "../components/PageHeader";
import { Skeleton } from "../components/Skeleton";
import { CheckCircle2 } from "lucide-react";

export default function Alerts() {
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");

  const { data: alerts, loading, refetch } = useQuery(
    () => api.getAlerts({ severity: severity || undefined, status: status || undefined, limit: 100 }),
    [severity, status],
    6000
  );

  async function handleAcknowledge(id) {
    await api.acknowledgeAlert(id);
    refetch();
  }
  async function handleResolve(id) {
    await api.resolveAlert(id);
    refetch();
  }

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        title="Alerts"
        subtitle="Threshold-crossing events for the monitored motor"
        action={
          <div className="flex gap-2">
            <select value={severity} onChange={(e) => setSeverity(e.target.value)}
              className="bg-base-900 border border-base-700 text-sm text-base-200 rounded px-3 py-1.5 focus-ring">
              <option value="">All severities</option>
              <option value="INFO">Info</option>
              <option value="WARNING">Warning</option>
              <option value="CRITICAL">Critical</option>
            </select>
            <select value={status} onChange={(e) => setStatus(e.target.value)}
              className="bg-base-900 border border-base-700 text-sm text-base-200 rounded px-3 py-1.5 focus-ring">
              <option value="">All statuses</option>
              <option value="ACTIVE">Active</option>
              <option value="ACKNOWLEDGED">Acknowledged</option>
              <option value="RESOLVED">Resolved</option>
            </select>
          </div>
        }
      />

      {loading && !alerts ? (
        <div className="flex flex-col gap-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="bg-base-900 border border-base-700 rounded-sm p-4 flex flex-col gap-2">
              <Skeleton className="h-4 w-40" />
              <Skeleton className="h-3 w-full" />
              <Skeleton className="h-3 w-2/3" />
            </div>
          ))}
        </div>
      ) : (!alerts || alerts.length === 0) ? (
        <div className="bg-base-900 border border-base-700 rounded-sm p-10 flex flex-col items-center gap-2 text-center">
          <CheckCircle2 className="text-signal-teal" size={28} />
          <p className="text-sm text-base-300 font-medium">No alerts match the current filters</p>
          <p className="text-xs text-base-500">All monitored parameters are within their configured thresholds.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {alerts.map((a) => (
            <AlertItem key={a.id} alert={a} onAcknowledge={handleAcknowledge} onResolve={handleResolve} />
          ))}
        </div>
      )}
    </div>
  );
}