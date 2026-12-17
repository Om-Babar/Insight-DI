import { createFileRoute } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { useState, useMemo } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, BarChart, Bar, Cell } from "recharts";
import { Filter, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { shortDate } from "@/lib/format";
import type { RcaData } from "@/lib/types";
import { PageHeader, Panel, QueryState } from "@/components/app/primitives";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Input } from "@/components/ui/input";

export const Route = createFileRoute("/root-cause")({
  head: () => ({
    meta: [
      { title: "Root Cause Analysis — InsightDI" },
      { name: "description", content: "Understand what changed in your e-commerce business, why it changed, where it happened, and what to investigate next." },
      { property: "og:title", content: "Root Cause Analysis — InsightDI" },
      { property: "og:description", content: "Understand what changed in your e-commerce business, why it changed, where it happened, and what to investigate next." },
    ],
  }),
  component: RootCausePage,
});

function RootCausePage() {
  const options = useQuery({queryKey:["rca-options"],queryFn:api.rcaOptions});

  // URL search params initialization
  const searchParams = typeof window !== "undefined" ? new URLSearchParams(window.location.search) : null;
  const initialMetric = searchParams?.get("metric") || "revenue";
  const initialPeriod = searchParams?.get("period") || "30d";
  const initialSku = searchParams?.get("sku") || searchParams?.get("product_id") || "";
  const initialCategory = searchParams?.get("category") || "";

  // ── Investigation Controls State ─────────────────────────────────────
  const [metric, setMetric] = useState<string>(initialMetric);
  const [period, setPeriod] = useState<string>(initialPeriod);
  const [startDate, setStartDate] = useState<string>("");
  const [endDate, setEndDate] = useState<string>("");
  const [filterProduct, setFilterProduct] = useState<string>(initialSku);
  const [filterCategory, setFilterCategory] = useState<string>(initialCategory);
  const [filterChannel, setFilterChannel] = useState<string>("all");
  const [filterSegment, setFilterSegment] = useState<string>("all");

  // Fetch RCA Data with real-time controls
  const queryParams = useMemo(() => ({
    metric,
    period,
    start_date: period === "custom" && startDate ? startDate : undefined,
    end_date: period === "custom" && endDate ? endDate : undefined,
    filter_product_id: filterProduct && filterProduct !== "all" ? filterProduct : undefined,
    filter_category: filterCategory && filterCategory !== "all" ? filterCategory : undefined,
    filter_channel: filterChannel && filterChannel !== "all" ? filterChannel : undefined,
    filter_segment: filterSegment && filterSegment !== "all" ? filterSegment : undefined,
  }), [metric, period, startDate, endDate, filterProduct, filterCategory, filterChannel, filterSegment]);

  const q = useQuery({
    queryKey: ["rca", queryParams],
    queryFn: () => api.rca(queryParams), retry:false, enabled:period!=="custom" || !!(startDate && endDate),
  });

  const resetFilters = () => {
    setFilterProduct("");
    setFilterCategory("all");
    setFilterChannel("all");
    setFilterSegment("all");
    setPeriod("30d");
    setStartDate("");
    setEndDate("");
  };

  const hasActiveFilters = Boolean(
    (filterProduct && filterProduct !== "all") ||
    (filterCategory && filterCategory !== "all") ||
    (filterChannel && filterChannel !== "all") ||
    (filterSegment && filterSegment !== "all")
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Root Cause Analysis"
        description="Explain what changed in your business, how much it changed, what factors contributed, where it happened, and what to investigate next."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => q.refetch()}
              disabled={q.isFetching || (period==="custom" && !(startDate && endDate))}
              className="text-xs"
            >
              <RefreshCw className={`mr-1.5 size-3.5 ${q.isFetching ? "animate-spin" : ""}`} />
              Refresh Diagnostic
            </Button>
            {hasActiveFilters && (
              <Button variant="ghost" size="sm" onClick={resetFilters} className="text-xs text-muted-foreground">
                Reset Filters
              </Button>
            )}
          </div>
        }
      />

      {/* ── SECTION A: INVESTIGATION CONTROLS ──────────────────────────── */}
      <section className="surface p-4 border border-border rounded-xl">
        <div className="flex items-center justify-between border-b border-border pb-3 mb-3">
          <div className="flex items-center gap-2">
            <Filter className="size-4 text-analytics" />
            <h2 className="text-sm font-semibold text-foreground">Investigation Scope & Controls</h2>
          </div>
          <span className="text-[11px] text-muted-foreground">
            Comparison Baseline: <strong className="text-foreground">Previous Equivalent Period</strong>
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {/* 1. Metric Selector */}
          <div>
            <label className="text-[11px] font-medium text-muted-foreground block mb-1">Business Metric</label>
            <Select value={metric} onValueChange={setMetric}>
              <SelectTrigger className="h-8 text-xs bg-background">
                <SelectValue placeholder="Metric" />
              </SelectTrigger>
              <SelectContent>
                {Object.entries(labels).map(([k,v])=><SelectItem key={k} value={k}>{v}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>

          {/* 2. Reporting Period */}
          <div>
            <label className="text-[11px] font-medium text-muted-foreground block mb-1">Time Horizon</label>
            <Select value={period} onValueChange={setPeriod}>
              <SelectTrigger className="h-8 text-xs bg-background">
                <SelectValue placeholder="Period" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="7d">Last 7 Days</SelectItem>
                <SelectItem value="30d">Last 30 Days</SelectItem>
                <SelectItem value="90d">Last 90 Days</SelectItem>
                <SelectItem value="custom">Custom Range</SelectItem>
              </SelectContent>
            </Select>
          </div>

          {/* 3. Category Filter */}
          <div>
            <label className="text-[11px] font-medium text-muted-foreground block mb-1">Product Category</label>
            <Select value={filterCategory || "all"} onValueChange={(v) => setFilterCategory(v === "all" ? "" : v)}>
              <SelectTrigger className="h-8 text-xs bg-background">
                <SelectValue placeholder="All Categories" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Categories</SelectItem>
                {options.data?.categories.map(v=><SelectItem key={v} value={v}>{v}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>

          {/* 4. Channel Filter */}
          <div>
            <label className="text-[11px] font-medium text-muted-foreground block mb-1">Sales Channel</label>
            <Select value={filterChannel} onValueChange={setFilterChannel}>
              <SelectTrigger className="h-8 text-xs bg-background">
                <SelectValue placeholder="All Channels" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Channels</SelectItem>
                {options.data?.channels.map(v=><SelectItem key={v} value={v}>{v}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>

          {/* 5. Customer Segment */}
          <div>
            <label className="text-[11px] font-medium text-muted-foreground block mb-1">Customer Segment</label>
            <Select value={filterSegment} onValueChange={setFilterSegment}>
              <SelectTrigger className="h-8 text-xs bg-background">
                <SelectValue placeholder="All Segments" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Segments</SelectItem>
                {options.data?.segments.map(v=><SelectItem key={v} value={v}>{v}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>

          {/* 6. Product SKU Focus */}
          <div>
            <label className="text-[11px] font-medium text-muted-foreground block mb-1">Product SKU / ID</label>
            <Input
              placeholder="e.g. PROD0305"
              value={filterProduct}
              onChange={(e) => setFilterProduct(e.target.value.trim())}
              className="h-8 text-xs bg-background"
            />
          </div>
        </div>

        {/* Custom date range inputs if selected */}
        {period === "custom" && (
          <div className="mt-3 flex items-center gap-3 pt-3 border-t border-border">
            <span className="text-xs text-muted-foreground">Custom Date Limits:</span>
            <Input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="h-8 w-40 text-xs"
              placeholder="Start Date"
            />
            <span className="text-xs text-muted-foreground">to</span>
            <Input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="h-8 w-40 text-xs"
              placeholder="End Date"
            />
          </div>
        )}
      </section>

      {period==="custom" && !(startDate && endDate) ? <p>Select both dates to compare periods.</p> :
        <QueryState q={q}>{d=><Results data={d}/>}</QueryState>}
    </div>
  );
}

const labels:Record<string,string> = {revenue:"Net revenue",gross_revenue:"Gross sales",order_count:"Orders placed",
  aov:"Net average order value",gross_profit:"Gross profit",return_rate:"Return rate",cancellation_rate:"Cancellation rate",
  availability:"Inventory availability",marketing_spend:"Marketing spend"};
const counts=["order_count","cancelled","returned","fulfilled"];
const rates=["availability","return_rate","cancellation_rate","undercut_rate"];
function show(k:string,v:number|null|undefined){
  if(v==null)return "Unavailable";
  const n=v.toLocaleString("en-IN",{maximumFractionDigits:2});
  return rates.includes(k)?n+"%":counts.includes(k)?n:"₹"+n;
}
function Results({data:d}:{data:RcaData}){
  const [dim,setDim]=useState<keyof RcaData["business_impact"]>("by_product");
  const s=d.summary,k=s.metric_key,finance=d.financial_impact;
  const val=(v:number|null)=>show(k,v);
  const rows=d.business_impact[dim];
  const explain=useQuery({queryKey:["rca-model",s.period_current_label],queryFn:()=>api.rcaExplain(s.period_current_label.slice(-10)),enabled:false,retry:false});
  const daily=d.unusual_activity;
  const flags=daily.filter(x=>x.is_anomaly);
  return <div className="space-y-5">
    <Panel title={s.metric_label} subtitle={s.investigation_scope??"All orders"}>
      <div className="grid gap-4 sm:grid-cols-3">
        {[[s.period_current_label,val(s.current_value)],[s.period_previous_label,val(s.previous_value)],
          ["Period change",s.absolute_change==null?"Unavailable":rates.includes(k)?s.absolute_change.toFixed(2)+" pp":val(s.absolute_change)]].map(([name,value])=>
          <div key={name} className="rounded-lg bg-muted p-4"><div className="text-xs text-muted-foreground">{name}</div>
            <strong className="block text-xl mt-2">{value}</strong></div>)}
      </div>
      <p className="text-sm mt-3">{s.percent_change==null?"Relative change unavailable without a nonzero baseline.":s.percent_change.toFixed(2)+"% relative change."} Dates use the original order date, including subsequent refunds.</p>
    </Panel>
    <Panel title="Business metrics" subtitle="Context for the selected period. These changes alone do not establish a cause.">
      <div className="overflow-auto"><table className="w-full text-sm text-right">
        <thead><tr><th className="text-left">Metric</th><th>Previous</th><th>Current</th></tr></thead>
        <tbody>{Object.entries({...labels,fulfilled:"Fulfilled orders",returned:"Returned orders",cancelled:"Cancelled orders",refunds:"Recorded refunds",discounts:"Discounts",undercut_rate:"Historical offers below our price"}).map(([id,title])=>
          <tr key={id} className={"border-t "+(id===k?"bg-muted font-semibold":"")}><td className="py-2 text-left">{title}</td>
            <td>{show(id,d.metrics.previous[id])}</td><td>{show(id,d.metrics.current[id])}</td></tr>)}</tbody>
      </table></div>
      <details className="mt-3 text-xs leading-6"><summary className="cursor-pointer font-semibold">How these metrics are calculated</summary>
        <p>Orders placed includes every status. Fulfilled includes delivered, completed and returned orders. Net revenue uses fulfilled amounts less refunds. Gross sales uses fulfilled quantities at original unit prices.</p>
        <p>Average order value divides net revenue by distinct fulfilled orders. Returns use fulfilled orders as the denominator. Cancellations use all orders placed. Rate differences are in percentage points (pp).</p>
        <p>Gross profit deducts item costs for retained goods, assuming returned items recover their cost. Product shares of order amounts and refunds use discounted line values.</p>
        <p>Availability measures recorded product-days with positive closing stock. Marketing spend and historical competitor prices apply only store-wide. Inventory cannot be split by channel or customer segment.</p>
      </details>
    </Panel>
    {finance.is_additive_waterfall && <Panel title="What changed in rupees" subtitle="Signed contributions to the difference between periods">
      <ResponsiveContainer width="100%" height={215}><BarChart data={finance.steps} layout="vertical">
        <XAxis type="number" fontSize={11}/><YAxis type="category" dataKey="name" width={145} fontSize={11}/><Tooltip/>
        <Bar dataKey="value" name="Change (INR)">{finance.steps.map(i=><Cell key={i.name} fill={i.value<0?"#c2413d":"#087c73"}/>)}</Bar>
      </BarChart></ResponsiveContainer>
      <div className="flex flex-wrap gap-4 text-sm">{finance.steps.map(i=><span key={i.name}>{i.name} <strong>{val(i.value)}</strong></span>)}</div>
      <p className="mt-3 text-xs">{finance.reconciliation_verified?"Verified against the total change.":"Unreconciled difference "+val(finance.unexplained_residual)} Cancelled and pending orders are excluded from both periods.</p>
    </Panel>}
    <Panel title="Where the metric changed" subtitle="Largest absolute changes first. An order can appear in multiple product groups.">
      <div className="flex flex-wrap gap-2">{(Object.keys(d.business_impact) as (typeof dim)[]).map(id=>
        <Button key={id} variant={dim===id?"default":"outline"} onClick={()=>setDim(id)}>{id.slice(3)}</Button>)}</div>
      {rows.length?<div className="max-h-80 overflow-auto mt-3"><table className="w-full text-right text-sm">
        <thead><tr><th className="text-left">Group</th><th>Previous</th><th>Current</th><th>Change</th></tr></thead>
        <tbody>{rows.map(i=><tr className="border-t" key={i.id}><td className="py-2 text-left">{i.name} {i.id!==i.name&&i.id}</td><td>{val(i.previous_val)}</td><td>{val(i.current_val)}</td><td>{rates.includes(k)&&i.abs_change!=null?i.abs_change.toFixed(2)+" pp":val(i.abs_change)}</td></tr>)}</tbody>
      </table></div>:<p className="mt-3 text-sm">No comparable breakdown for this metric and period.</p>}
    </Panel>
    <Panel title="Anomaly detection" subtitle="Daily observations against a weekly baseline built from earlier dates only.">
      {daily.length?<div className="space-y-4">
        <div className="flex flex-wrap gap-5 text-sm">
          <strong>{flags.length} alerts</strong>
          <span>{flags.filter(i=>i.severity==="critical").length} critical</span>
          <span>{daily.filter(i=>i.is_anomaly!=null).length} days scored</span>
          <span>{daily.filter(i=>i.isolation_score!=null).length} checked by Isolation Forest</span>
        </div>
        <ResponsiveContainer width="100%" height={260}><LineChart data={daily}>
          <CartesianGrid vertical={false}/><XAxis dataKey="date" tickFormatter={shortDate}/><YAxis width={90} fontSize={11}/><Tooltip/>
          <Line dataKey="expected" name="Seasonal baseline" stroke="#64748b" strokeDasharray="4 4" dot={false}/>
          <Line dataKey="actual" name={s.metric_label} stroke="#087c73" dot={daily.length===1}/>
          <Line dataKey="flag" name="Alert" stroke="none" dot={{r:4,fill:"#c2413d"}} isAnimationActive={false}/>
        </LineChart></ResponsiveContainer>
        <p className="text-xs">Green shows observed values. The dashed line shows expected values. Red dots flag unusual days for investigation. Missing dates are omitted.</p>
        {daily.some(i=>i.is_anomaly==null)&&<p className="text-sm">Some days have insufficient history or variation to score.</p>}
        <div className="max-h-80 overflow-auto"><table className="w-full text-sm text-right whitespace-nowrap">
          <thead className="sticky top-0 bg-background"><tr>{["Date","Status","Actual","Expected","Difference","Robust Z","MAD","Forest score","Evidence"].map(t=><th className="px-2 py-2" key={t}>{t}</th>)}</tr></thead>
          <tbody>{[...flags,...daily.filter(i=>!i.is_anomaly)].map(i=><tr className="border-t" key={i.date}>
            <td className="p-2">{i.date}</td><td className={i.is_anomaly?"text-critical font-semibold":""}>{i.severity}</td>
            <td className="p-2">{val(i.actual)}</td><td>{val(i.expected)}</td>
            <td className="p-2">{rates.includes(k)?i.deviation_abs.toFixed(2)+" pp":val(i.deviation_abs)}</td>
            <td>{i.robust_z?.toFixed(2)??"-"}</td><td className="p-2">{i.mad?.toFixed(2)??"-"}</td>
            <td>{i.isolation_score?.toFixed(4)??"-"}</td><td className="p-2">{i.signals.join(" + ")||i.method}</td>
          </tr>)}</tbody></table></div>
      </div>:<p>Insufficient history. At least four prior observations of the same weekday are needed for a baseline.</p>}
      <details className="mt-4 text-xs leading-6"><summary className="cursor-pointer font-semibold">How alerts are calculated</summary>
        <p>Seasonal decomposition (STL) estimates the trend and weekly pattern from 4 to 12 complete weeks. Exact weekly patterns use their observed trend. Gaps can trigger a same-weekday median fallback.</p>
        <p>MAD is the median absolute deviation of past prediction errors. After 14 errors, a robust Z-score of +3.5 or higher or -3.5 or lower flags a change. A break from a perfectly flat error history is flagged separately.</p>
        <p>Isolation Forest looks for unusual combinations of prediction error and week-over-week change using at least 42 earlier pairs. Positive scores flag unusual activity. A dash means no score is available.</p>
        <p>Two signals or an absolute Z-score of 5 or more mark a critical day. A flag alone cannot establish the cause. Check promotions and product changes for the same dates.</p>
      </details>
    </Panel>
    {daily.length>0 && d.controls && <DiscoveryPanel key={JSON.stringify(d.controls)} data={d}/>}
    {d.event_timeline.length>0&&<Panel title="Promotions during this period">{d.event_timeline.map(e=><p key={e.event_id}>{e.title} · {e.date} · {e.description}</p>)}</Panel>}
    {k==="revenue" && s.investigation_scope==="Store-wide" && <Panel title="Optional model explanation" subtitle="TreeSHAP explains the separate XGBoost booked-sales prediction for the last day. It cannot attribute historical net revenue changes.">
      <Button disabled={explain.isFetching} onClick={()=>explain.refetch()}>Explain model prediction</Button>
      {explain.isError&&<p>Model explanation unavailable for this date.</p>}
      {explain.data&&<><p className="my-3">{explain.data.natural_language_xai_summary}</p>{explain.data.waterfall_contributions.map(i=><p key={i.feature}>{i.feature} · {val(i.shap_value)}</p>)}</>}
    </Panel>}
  </div>
}

const dimensions:Record<string,string> = {
  product_id:"Products", category:"Categories", channel:"Sales channels",
  customer_segment:"Customer segments", ad_channel:"Advertising channels"
};

function DiscoveryPanel({data}:{data:RcaData}) {
  const days = [...data.unusual_activity].sort((a,b)=>
    Number(!!b.is_anomaly)-Number(!!a.is_anomaly) || Math.abs(b.deviation_abs)-Math.abs(a.deviation_abs));
  const [day,setDay] = useState(days[0]!.date);
  const [tab,setTab] = useState("");
  const [focus,setFocus] = useState<{dim:string;key:string;label:string}>();
  const c = data.controls, metric = data.summary.metric_key;
  const params = {day,metric,filter_product_id:c.filter_product_id||undefined,
    filter_channel:c.filter_channel||undefined,filter_segment:c.filter_segment||undefined,
    filter_category:c.filter_category||undefined,drill:focus?.dim,key:focus?.key};
  const query = useQuery({queryKey:["rca-discovery",params],queryFn:()=>api.rcaDiscovery(params),retry:false});
  const report = query.data;
  const tabs = Object.keys(report?.groups??{}).filter(t=>t!==focus?.dim);
  const active = tabs.includes(tab)?tab:tabs[0]!;
  const fmt = (v:number)=>rates.includes(metric)?v.toFixed(3)+" pp":show(metric,v);
  return <Panel title="Daily change drivers" subtitle="Explore where the difference came from. These comparisons alone cannot prove a cause.">
    <select aria-label="Investigation day" className="border rounded-md p-2 bg-background text-sm" value={day}
      onChange={e=>{setDay(e.target.value);setFocus(undefined)}}>
      {days.map(d=><option key={d.date} value={d.date}>{d.date} / {d.severity} / {fmt(d.deviation_abs)}</option>)}
    </select>
    {query.isLoading && <p role="status">Comparing prior weekdays...</p>}
    {query.error && <p role="alert">{query.error.message}</p>}
    {report && <div className="space-y-3 mt-3 text-sm">
      {report.model && report.reasons && <SalesSummary day={day}/>}
      {report.model && <section className="rounded-lg border p-4 space-y-2">
        <h3 className="font-semibold text-base">XGBoost sales explanation (SHAP)</h3>
        <p>Model baseline <strong>{fmt(report.model.base)}</strong> / Estimated sales <strong>{fmt(report.model.estimate)}</strong> / Actual minus estimate <strong>{fmt(report.model.residual)}</strong></p>
        <p>These factors move the estimate away from the model baseline. Retained units exclude returns and cancellations. Retained price mix is the average catalogue price per kept unit. Promotion uses the highest active discount.</p>
        <div className="grid gap-2 sm:grid-cols-2">{report.model.factors.map(f=>
          <div className="flex justify-between border-b py-1" key={f.name}>
            <span className="capitalize">{f.name}</span><strong>{f.impact>=0?"+":"-"}{fmt(Math.abs(f.impact))}</strong>
          </div>)}</div>
        <p className="text-xs text-muted-foreground">Store-wide model trained on 2021–2024 simulation data. It uses observed orders and returns to explain past sales. SHAP shows associations, not proof of cause. Keep these estimates separate from the accounting breakdown.</p>
      </section>}
      {report.reasons && <SalesReasons reasons={report.reasons}/>}
      {focus ? <p><button className="underline mr-3" onClick={()=>{setTab(focus.dim);setFocus(undefined)}}>All groups</button>
        {focus.label} contributed <strong>{fmt(report.change)}</strong></p> :
        <p>Change from the last {report.days} matching weekdays <strong>{fmt(report.change)}</strong>
          {" / "}Seasonal adjustment <strong>{fmt(report.adjustment)}</strong>
          {" / "}Difference from expected <strong>{fmt(report.deviation)}</strong></p>}
      <div className="flex flex-wrap gap-2">{tabs.map(t=><Button size="sm" variant={active===t?"default":"outline"}
        key={t} onClick={()=>setTab(t)}>{dimensions[t]}</Button>)}</div>
      <div className="overflow-auto max-h-80"><table className="w-full text-right whitespace-nowrap" aria-label="Daily contributions">
        <thead className="sticky top-0 bg-background"><tr><th className="text-left">{dimensions[active]}</th>
          <th>Usual share</th><th>Actual share</th><th>Change</th><th>Effect</th></tr></thead>
        <tbody>{report.groups[active]!.map(row=><tr key={row.key} className="border-t">
          <td className="py-2 text-left">{!focus && tabs.length>1 ?
            <button className="underline" onClick={()=>{setFocus({dim:active,key:row.key,label:row.label});setTab("")}}>{row.label}</button>:row.label}</td>
          <td>{fmt(row.usual)}</td><td>{fmt(row.actual)}</td><td className="font-semibold">{fmt(row.delta)}</td><td>{row.effect}</td>
        </tr>)}</tbody>
      </table></div>
      <p className="text-xs text-muted-foreground">Drivers move with the daily difference. Offsets move against it. Each tab explains the same change, so use one at a time. The seasonal adjustment bridges the weekday average and the model expectation.
        {metric==="order_count" && " Orders are split equally across their selected lines."}
        {(rates.includes(metric)||metric==="aov") && " Shares use the full daily denominator."}</p>
    </div>}
  </Panel>
}

function SalesReasons({reasons:r}:{reasons:NonNullable<import("@/lib/types").Discovery["reasons"]>}) {
  const money=(v:number)=>show("revenue",v);
  const number=(v:number)=>v.toLocaleString("en-IN",{maximumFractionDigits:2});
  const diff=r.actual-r.expected;
  const seasonal=r.factors.find(row=>row.name.startsWith("Weekday average"));
  const lead=r.factors.find(row=>row!==seasonal && row.impact*diff>0);
  return <section className="rounded-lg border p-4 space-y-3">
    <h3 className="font-semibold text-base">Why sales changed</h3>
    <p>Sales were {money(r.actual)} against an expectation of {money(r.expected)}.
      {Math.abs(diff)<0.005 ? " Sales matched expectations." : lead &&
        <> The largest measured business contribution to the {diff>0?"increase":"decrease"} came from <strong>{lead.name.toLowerCase()}</strong> ({money(lead.impact)}).</>}</p>
    {seasonal && Math.abs(seasonal.impact)>Math.abs(diff)/2 && seasonal.impact*diff>0 &&
      <p>More than half the gap reflects the difference between the seasonal expectation and typical weekday sales.</p>}
    <div className="overflow-auto"><table className="w-full whitespace-nowrap text-right">
      <thead><tr><th className="text-left">Factor</th><th>From</th><th>To</th><th>Sales impact</th></tr></thead>
      <tbody>{r.factors.map(f=>{
        const format=f.unit==="orders"?number:money;
        return <tr key={f.name} className="border-t"><td className="text-left py-2">{f.name}</td>
          <td>{format(f.before)}</td><td>{format(f.after)}</td><td className="font-semibold">{money(f.impact)}</td></tr>
      })}</tbody>
    </table></div>
    <p>Orders placed moved from {number(r.usual_placed)} to {r.placed}. Cancellations moved from {number(r.usual_cancellations)} to {r.cancellations}.</p>
    {r.promotions.length>0 && <p>Store promotions on this date included {r.promotions.join(", ")}. Their individual sales effects are unknown.</p>}
    <p className="text-xs text-muted-foreground">We compare matching weekdays with the selected day. We value changes in fulfilled orders at the usual basket value, then apply basket changes to today's orders. The seasonal row connects the expected sales to the weekday average. These impacts already include the group changes below.</p>
  </section>
}

function SalesSummary({day}:{day:string}) {
  const query = useQuery({queryKey:["rca-summary",day],queryFn:()=>api.rcaSummary(day),
    retry:false, enabled:false, gcTime:0});
  const summary = query.data;
  return <section className="rounded-lg bg-muted p-4 space-y-3">
    <h3 className="font-semibold text-base">Sales insights and next steps</h3>
    <Button disabled={query.isFetching} onClick={()=>query.refetch()}>
      {query.isFetching?"Preparing insights...":summary?"Refresh insights":"Generate Groq summary"}
    </Button>
    {query.error && <p role="alert">{query.error.message}</p>}
    {summary && !query.isFetching && !query.error && <>
      <p className="text-xs">{summary.source} / {day}</p>
      <p>{summary.business}</p><p>{summary.model}</p>
      <strong>What to check</strong>
      <ul className="list-disc pl-5">{summary.actions.map((a,i)=><li key={i}>{a}</li>)}</ul>
    </>}
    <p className="text-xs text-muted-foreground">Only aggregate business changes and model contributions are sent to Groq. These are leads to investigate.</p>
  </section>
}
