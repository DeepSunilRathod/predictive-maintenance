import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Brush, ResponsiveContainer } from "recharts";

const COLORS = { temperature: "#EF5A5A", current: "#F0A93B", vibration: "#4C8DFF", rpm: "#2DD9C4" };
const LABELS = { temperature: "Temperature (°C)", current: "Current (A)", vibration: "Vibration (mm/s RMS)", rpm: "RPM" };

function formatTime(ts) {
  const d = new Date(ts);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export default function LiveChart({ data, parameter, showZoom = false }) {
  const chartData = data.map((row) => ({
    time: formatTime(row.timestamp),
    value: row[parameter],
  }));

  return (
    <div className={showZoom ? "h-96 w-full" : "h-72 w-full"}>
      {chartData.length === 0 ? (
        <div className="h-full flex items-center justify-center text-base-500 text-sm">
          No data in this time range yet.
        </div>
      ) : (
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData} margin={{ top: 8, right: 16, left: -8, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--color-base-700))" />
            <XAxis dataKey="time" tick={{ fontSize: 11, fill: "rgb(var(--color-base-400))" }} minTickGap={30} />
            <YAxis tick={{ fontSize: 11, fill: "rgb(var(--color-base-400))" }} domain={["auto", "auto"]} />
            <Tooltip
              contentStyle={{ background: "rgb(var(--color-base-900))", border: "1px solid rgb(var(--color-base-700))", borderRadius: 4, fontSize: 12 }}
              labelStyle={{ color: "rgb(var(--color-base-300))" }}
            />
            <Line
              type="monotone"
              dataKey="value"
              name={LABELS[parameter]}
              stroke={COLORS[parameter]}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, strokeWidth: 0 }}
              isAnimationActive={false}
              animationDuration={400}
            />
            {showZoom && (
              <Brush
                dataKey="time"
                height={28}
                stroke={COLORS[parameter]}
                fill="rgb(var(--color-base-800))"
                travellerWidth={10}
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}