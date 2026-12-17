import { createFileRoute } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api";
import { fmt } from "@/lib/format";
import { PageHeader, QueryState } from "@/components/app/primitives";
import { Button } from "@/components/ui/button";

export const Route = createFileRoute("/forecasting")({
  head: () => ({ meta: [{ title: "Sales forecast — InsightDI" }] }),
  component: Forecasting,
});

const periods = [7, 30, 90, 6, 12];
const label = (n: number) => n + ([6, 12].includes(n) ? " months" : " days");
const dateLabel = (value?: string) => !value ? "Unavailable" :
  new Date(value + "T00:00:00").toLocaleDateString("en-IN", {
    day: "numeric", month: "short", year: "numeric",
  });
const change = (value: number | null) => value == null ? "Unavailable" : (
  <span className={value < 0 ? "text-red-600" : "text-teal-600"}>
    {value > 0 ? "+" : ""}{value.toFixed(1)}%
  </span>
);

function Forecasting() {
  const [period, setPeriod] = useState(30);
  const monthly = period === 6 || period === 12;
  const q = useQuery({
    queryKey: ["sales-summary", period, "festival"],
    queryFn: async () => {
      if (monthly) {
        const d = await api.monthly(period);
        return { ...d, series: null, festivalDrivers: Object.fromEntries(d.rows.map(r=>[r.month,r.festivals ?? {}])), breakdown: Object.fromEntries(d.rows.map(r => [r.month,r.contributions])) };
      }
      const d = await api.forecast(period, "adaptive");
      return {
        events: d.comparison?.events ?? [],
        festivalDrivers: d.festivalDrivers ?? {},
        drivers: d.drivers ?? {}, breakdown: d.dailyDrivers ?? {},
        start: d.forecast_start_date, end: d.forecast_end_date, days: period,
        total: d.expected_total, previous_pct: d.has_previous ? d.expected_change_pct : null,
        year_pct: d.comparison?.year_pct ?? null, rows: null,
        series: d.series.slice(-period - Math.max(30, period)).map(p => ({
          ...p, range: p.lower != null && p.upper != null ? [p.lower,p.upper] : null,
        })),
      };
    },
    retry: false,
  });

  return (
    <div className="space-y-5">
      <PageHeader title="Sales forecast" description="Includes scheduled promotions and automatically estimates festival campaigns from past discounts." />
      <div role="group" aria-label="Forecast period" className="flex flex-wrap gap-2">
        {periods.map(n => (
          <Button key={n} aria-pressed={period === n} variant={period === n ? "default" : "outline"}
            onClick={() => setPeriod(n)}>
            {label(n)}
          </Button>
        ))}
      </div>
      <QueryState q={q}>
        {d => (
          <section className="surface min-w-0 p-6 sm:p-8 space-y-6">
            <div>
              <h2 className="font-medium text-muted-foreground">Expected sales</h2>
              <p className="mt-2 text-3xl sm:text-5xl font-semibold tracking-tight tabular-nums">
                {fmt(d.total, "currency", false)}
              </p>
              <p className="mt-3 text-sm">{dateLabel(d.start)} – {dateLabel(d.end)}</p>
            </div>
            {d.events.some(e => e.discount != null) && (
              <p className="text-sm text-muted-foreground">
                <strong>Estimated campaigns included</strong> · {d.events.filter(e => e.discount != null)
                  .map(e => e.name + " (" + e.discount + "% discount)").join(", ")}
              </p>
            )}
            <dl className="grid gap-5 border-y py-5 sm:grid-cols-3">
              <div>
                <dt className="text-sm text-muted-foreground">Daily average</dt>
                <dd className="mt-1 text-xl font-semibold">{fmt(d.total / d.days, "currency", false)}</dd>
              </div>
              <div>
                <dt className="text-sm text-muted-foreground">vs previous {label(period)}</dt>
                <dd className="mt-1 text-xl font-semibold">{change(d.previous_pct)}</dd>
              </div>
              <div>
                <dt className="text-sm text-muted-foreground">vs same dates last year</dt>
                <dd className="mt-1 text-xl font-semibold">{change(d.year_pct)}</dd>
              </div>
            </dl>
            {d.rows ? (
              <div className="space-y-4 overflow-x-auto">
                <p className="text-sm text-muted-foreground">Planning estimates extended beyond the model’s tested 90-day horizon.</p>
                <table className="w-full text-right text-sm tabular-nums">
                  <thead><tr><th className="text-left">Month</th><th>Expected sales</th><th>vs prior month</th><th>Year over year</th></tr></thead>
                  <tbody>{d.rows.map(row => (
                    <tr key={row.month} className="border-t">
                      <th className="py-3 text-left whitespace-nowrap">{row.month}</th>
                      <td className="px-2">{fmt(row.forecast,"currency",false)}</td>
                      <td>{change(row.mom)}</td><td>{change(row.yoy)}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            ) : (
              <div className="space-y-4">
                <h2 className="font-semibold">Daily sales forecast</h2>
                <div className="flex flex-wrap gap-5 text-xs">
                  <span className="text-blue-600">━ Recorded sales</span>
                  <span className="text-teal-600">┄ Forecast</span>
                  <span className="text-muted-foreground">Shaded area · Estimated range</span>
                </div>
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={d.series} margin={{ top: 16, right: 24, bottom: 4 }}>
                      <CartesianGrid vertical={false} strokeDasharray="3 4" opacity={0.35}/>
                      <XAxis dataKey="date" fontSize={11} minTickGap={25} tickFormatter={v=>dateLabel(v).slice(0,-5)}/>
                      <YAxis width={76} fontSize={11} tickFormatter={v=>fmt(v,"currency")}/>
                      <Tooltip labelFormatter={v=>dateLabel(String(v))} formatter={v=>Array.isArray(v) ? v.map(x=>fmt(Number(x),"currency",false)).join(" – ") : fmt(Number(v),"currency",false)} contentStyle={{background:"var(--card)",borderRadius:10}}/>
                      <Area dataKey="range" name="Estimated range" fill="#14b8a6" fillOpacity={0.17} stroke="none" isAnimationActive={false}/>
                      {d.start && <ReferenceLine x={d.start} stroke="#0d9488" strokeDasharray="3 3"/>}
                      <Line dataKey="actual" name="Recorded sales" stroke="#3464bc" strokeWidth={2} dot={false} isAnimationActive={false}/>
                      <Line dataKey="forecast" name="Forecast" stroke="#0d9488" strokeWidth={2.5} strokeDasharray="5 4" dot={false} isAnimationActive={false}/>
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
            <Explanation period={period} festivals={d.festivalDrivers} key={period} drivers={d.drivers} breakdown={d.breakdown} monthly={monthly}/>
          </section>
        )}
      </QueryState>
    </div>
  );
}


type Drivers = Record<string, number>;

function Explanation({drivers, breakdown, monthly, festivals, period}: {
  period: number; festivals: Record<string,Drivers>;
  drivers: Drivers; breakdown: Record<string, Drivers>; monthly: boolean;
}) {
  const [selected, setSelected] = useState("");
  const values = (selected && breakdown[selected]) || drivers;
  const factors = Object.entries(values).filter(([name]) => name !== "Baseline")
    .sort((a,b) => Math.abs(b[1]) - Math.abs(a[1]));
  const total = Object.values(values).reduce((sum,v)=>sum+v,0);
  const festivalTotals: Drivers = {};
  for (const [date, entries] of Object.entries(festivals)) {
    if (selected && date !== selected) continue;
    for (const [name, amount] of Object.entries(entries)) {
      festivalTotals[name] = (festivalTotals[name] ?? 0) + amount;
    }
  }
  const summary = useQuery({
    queryKey: ["forecast-explanation", period, selected, total],
    queryFn: () => api.explanation(period, selected),
    staleTime: 300000, retry: false,
  });
  const top = factors[0];
  if (!factors.length) return <p>Forecast explanation unavailable.</p>;
  return (
    <div className="space-y-4 border-t pt-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">What drives the forecast?</h2>
        <select aria-label="Explanation period" value={selected} onChange={e=>setSelected(e.target.value)}
          className="rounded-md border bg-background px-3 py-2 text-sm">
          <option value="">Entire forecast</option>
          {Object.keys(breakdown).map(key=><option key={key} value={key}>{monthly ? key : dateLabel(key)}</option>)}
        </select>
      </div>
      <p className="text-sm text-muted-foreground">The baseline assumes ordinary weekdays with no promotions. Grouped Shapley values (SHAP) split the difference between that baseline and the forecast across the factors below.</p>
      <div className="rounded-lg bg-muted/50 p-4 space-y-2 text-sm">
        <h3 className="font-semibold">{summary.data?.source==="Groq" ? "Groq summary" : "Calculated summary"}</h3>
        <p>{summary.data?.text ?? (top ? top[0]+" "+(top[1]<0?"reduces":"increases")+" the baseline estimate by "+fmt(Math.abs(top[1]),"currency",false)+". Promotions contribute "+fmt(values["Promotions"] ?? 0,"currency",false)+" in total." : "")}</p>
        {summary.isError || summary.data?.source==="unavailable" ? <small>Groq is unavailable. Showing the calculated summary.</small> : null}
      </div>
      <div className="rounded-lg border p-4 space-y-2 text-sm">
        <h3 className="font-semibold">Festival contributions</h3>
        {Object.entries(festivalTotals).map(([name,amount])=><div key={name} className="flex justify-between">
          <span>{name}</span><span>{amount>0?"+":""}{fmt(amount,"currency",false)}</span>
        </div>)}
        <p className="text-xs text-muted-foreground">{Object.keys(festivalTotals).length ? "These estimates are already included in Promotions below." : "No festival campaigns in this period."}</p>
      </div>
      <dl className="divide-y text-sm tabular-nums">
        <div className="flex justify-between py-3"><dt>Baseline sales</dt><dd>{fmt(values["Baseline"],"currency",false)}</dd></div>
        {factors.map(([name,v])=>(
          <div key={name} className="flex justify-between py-2">
            <dt>{name}</dt>
            <dd className={v<0?"text-red-600":v>0?"text-teal-600":"text-muted-foreground"}>
              {v<0?"−":v>0?"+":""}{fmt(Math.abs(v),"currency",false)}
            </dd>
          </div>
        ))}
        <div className="flex justify-between py-3 font-semibold"><dt>Predicted sales</dt><dd>{fmt(total,"currency",false)}</dd></div>
      </dl>
      <p className="text-xs text-muted-foreground">Recent sales correct for earlier forecast errors. These amounts explain model estimates, not proven causes. {monthly && "The planning estimate uses the 90-day ensemble with a fixed recent sales adjustment."}</p>
    </div>
  );
}

