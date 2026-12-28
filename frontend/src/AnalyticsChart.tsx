import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

interface AnalyticsPoint {
  name: string;
  value: number;
  fill: string;
}

export default function AnalyticsChart({ data }: { data: AnalyticsPoint[] }) {
  return <ResponsiveContainer width="100%" height="100%">
    <BarChart data={data} margin={{ top: 4, right: 8, left: -24, bottom: 0 }}>
      <CartesianGrid stroke="rgba(255,255,255,.055)" vertical={false} />
      <XAxis dataKey="name" tick={{ fill: "#82909f", fontSize: 10 }} axisLine={false} tickLine={false} />
      <YAxis allowDecimals={false} tick={{ fill: "#647384", fontSize: 10 }} axisLine={false} tickLine={false} />
      <Tooltip contentStyle={{ background: "#0e1a26", border: "1px solid rgba(255,255,255,.1)", borderRadius: 9, color: "#e5edf2", fontSize: 11 }} />
      <Bar dataKey="value" name="Saved reports" radius={[5, 5, 0, 0]}>
        {data.map((item) => <Cell key={item.name} fill={item.fill} />)}
      </Bar>
    </BarChart>
  </ResponsiveContainer>;
}
