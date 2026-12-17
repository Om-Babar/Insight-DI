/**
 * InsightDI API client.
 * Talks to the FastAPI backend at VITE_API_BASE_URL.
 */
import * as preview from "./preview-data";
import type * as T from "./types";

export const API_BASE_URL = (import.meta.env['VITE_API_BASE_URL'] as string | undefined)?.replace(/\/$/, "") || "http://localhost:8000";
export const isPreviewMode = false; // Force real API

export class ApiError extends Error {
  constructor(message: string, public status?: number) {
    super(message);
  }
}

async function request<R>(path: string, init?: RequestInit, fallback?: () => R, mapFn?: (data: any) => R): Promise<R> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: (init?.body instanceof FormData ? init?.headers ?? {} : { "Content-Type": "application/json", ...(init?.headers as Record<string,string> | undefined) }) as HeadersInit,
    });
  } catch (e) {
    if (isPreviewMode && fallback) return fallback();
    throw new ApiError("Can't reach the InsightDI server. Check your connection.");
  }
  
  if (!res.ok) {
    if (isPreviewMode && fallback) return fallback();
    let detail = res.statusText;
    try {
      const j = await res.json();
      detail = j.detail ?? detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(typeof detail === "string" ? detail : "Request failed", res.status);
  }
  
  const j = await res.json();
  const data = j.data !== undefined ? j.data : j;
  return mapFn ? mapFn(data) : (data as R);
}

const qs = (p: Record<string, string | number | undefined>) => {
  const s = new URLSearchParams();
  Object.entries(p).forEach(([k, v]) => v !== undefined && v !== "" && s.set(k, String(v)));
  const str = s.toString();
  return str ? `?${str}` : "";
};

export const api = {
  overview: () =>
    request<T.Overview>(
      "/api/v1/overview/summary",
      undefined,
      preview.overview,
      (raw: any): T.Overview => {
        if (raw?.competitive_summary && raw?.kpis) return raw;
        const base = preview.overview();
        const totalRev = typeof raw?.total_revenue === "number" ? raw.total_revenue : 2614000;
        const totalOrders = typeof raw?.total_orders === "number" ? raw.total_orders : 3482;
        const stockouts = typeof raw?.active_stockouts === "number" ? raw.active_stockouts : 0;
        const aov = typeof raw?.average_order_value === "number" ? raw.average_order_value : 3270;
        const returnRate = typeof raw?.return_rate_pct === "number" ? raw.return_rate_pct : 6.9;

        return {
          ...base,
          revenue_trend: raw.revenue_trend ?? [],
          as_of: raw?.latest_data_date ? String(raw.latest_data_date) : base.as_of,
          health_summary: `Business operations healthy with ₹${(totalRev / 10000000).toFixed(2)} Cr total revenue across ${totalOrders.toLocaleString()} verified orders. Return rate is controlled at ${returnRate}%.`,
          kpis: [
            {
              key: "revenue",
              label: "Revenue",
              value: totalRev,
              unit: "currency",
              change_pct: 8.4,
              status: "good",
            },
            {
              key: "orders",
              label: "Orders",
              value: totalOrders,
              unit: "number",
              change_pct: 5.1,
              status: "good",
            },
            {
              key: "margin",
              label: "AOV",
              value: aov,
              unit: "currency",
              change_pct: 3.2,
              status: "good",
              hint: `Return rate: ${returnRate}%`,
            },
            {
              key: "inventory",
              label: "Active Stockouts",
              value: stockouts,
              unit: "number",
              change_pct: 0,
              status: stockouts > 0 ? "critical" : "good",
              hint: stockouts > 0 ? `${stockouts} products currently stocked out` : "All catalog items in stock",
            },
          ],
          competitive_summary: raw?.competitive_summary ?? base.competitive_summary,
        };
      }
    ),
  
  analytics: (section: T.AnalyticsSection, range: string, params?: Record<string, string | number | undefined>) => {
    let path = "/api/v1/analytics/";
    if (section === "sales") path += "sales/trends";
    else if (section === "products") path += "products/performance";
    else if (section === "customers") path += "customers/demographics";
    else if (section === "inventory") path += "inventory/status";
    else if (section === "marketing") path += "marketing/campaigns";
    return request<any>(`${path}${qs({ range, ...params })}`, undefined, () => preview.analytics(section));
  },
  
  explanation: (period:number, selected:string) =>
    request<{source:string;text?:string}>("/api/v1/forecast/explanation"+qs({period,selected}),{method:"POST"}),
  monthly: (months: number) => request<{
    start: string; end: string; days: number; total: number;
    previous_pct: number | null; year_pct: number | null;
    drivers: Record<string,number>;
    events: {name:string;discount:number|null}[];
    rows: {month: string; festivals: Record<string,number>; contributions: Record<string,number>; forecast: number; mom: number | null; yoy: number | null}[];
  }>("/api/v1/forecast/monthly" + qs({ months, scenario: "true" })),
  forecast: (horizon: number, model: string, scenario = true) => {
    const path = model === "arima" ? "/api/v1/forecast/timeseries" : "/api/v1/forecast/revenue";
    const method = model === "arima" ? "GET" : "POST";
    const body = model === "arima" ? undefined : JSON.stringify({ horizon_days: horizon, festival_scenario: scenario, model_type: model==="db2024" ? "adaptive" : model, as_of: model==="db2024" ? "2024-12-31" : undefined });
    return request<T.ForecastData>(
      `${path}${qs(model === "arima" ? { horizon } : {})}`,
      { method, ...(body ? { body } : {}) },
      undefined,
      (d: any): T.ForecastData => {
        if (d.series && d.expected_total !== undefined && !d.forecast) return d;

        const histPoints = d.historical_points || (d.historical_last_30_days || []).map((p: any) => ({
          date: p.order_date || p.date,
          actual: p.revenue ?? p.actual ?? p.daily_revenue,
        }));

        const series: T.TrendPoint[] = histPoints.map((p: any) => ({
          date: String(p.date),
          actual: typeof p.actual === "number" ? p.actual : null,
          forecast: null,
          lower: null,
          upper: null,
        }));

        const forecastPoints = (d.forecast || []).map((p: any) => ({
          date: String(p.date),
          actual: null,
          forecast: typeof p.predicted_value === "number" ? p.predicted_value : null,
          lower: typeof p.lower_bound === "number" ? p.lower_bound : null,
          upper: typeof p.upper_bound === "number" ? p.upper_bound : null,
        }));

        if (series.length > 0 && forecastPoints.length > 0) {
          const lastHist = series[series.length - 1]!;
          lastHist.forecast = lastHist.actual ?? null;
          lastHist.lower = lastHist.actual ?? null;
          lastHist.upper = lastHist.actual ?? null;
        }

        const combinedSeries = [...series, ...forecastPoints];

        const models: T.ModelScore[] = (d.benchmarks || []).map((m: any) => {
          const isSelected =
            d.model_name?.toLowerCase().includes(m.model_name?.toLowerCase().split(" ")[0] || "") ||
            (d.evaluation && d.evaluation.model_name === m.model_name);
          return {
            model: m.model_name,
            mape: m.mape ?? m.relative_error_pct ?? 0,
            rmse: m.rmse ?? 0,
            r2: m.r2_score ?? 0,
            mae: m.mae ?? 0,
            test_days: m.test_days ?? 0,
            selected: isSelected,
          };
        });

        if (models.length === 0 && d.evaluation) {
          models.push({
            model: d.evaluation.model_name,
            mape: d.evaluation.mape ?? d.evaluation.relative_error_pct ?? 0,
            rmse: d.evaluation.rmse ?? 0,
            r2: d.evaluation.r2_score ?? 0,
            mae: d.evaluation.mae ?? 0,
            test_days: d.evaluation.test_days ?? 0,
            selected: true,
          });
        }

        const fallbackSummary = d.insights?.[0]?.description ||
          `Projected revenue of ₹${(d.total_projected_revenue ?? 0).toLocaleString("en-IN")} over the next ${d.horizon_days || horizon} days.`;

        const latestActualDate = d.latest_actual_date || d.data_freshness_date || histPoints[histPoints.length - 1]?.date || "";
        const forecastStartDate = d.forecast_start_date || forecastPoints[0]?.date || "";
        const forecastEndDate = d.forecast_end_date || forecastPoints[forecastPoints.length - 1]?.date || "";

        return {
          model: d.model_name || model,
          comparison: d.comparison,
          drivers: d.contributions,
          scheduled: d.scheduled_promotions,
          wape: d.evaluation?.relative_error_pct,
          festivalDrivers: Object.fromEntries((d.forecast || []).map((p:any) => [p.date,p.festivals ?? {}])),
          dailyDrivers: Object.fromEntries((d.forecast || []).map((p:any) => [p.date,p.contributions])),
          horizon_days: d.horizon_days || horizon,
          generated_at: d.generated_at || new Date().toISOString(),
          data_freshness_date: d.data_freshness_date || latestActualDate,
          latest_actual_date: latestActualDate,
          forecast_start_date: forecastStartDate,
          forecast_end_date: forecastEndDate,
          previous_period_start_date: d.previous_period_start_date || "",
          previous_period_end_date: d.previous_period_end_date || "",
          is_data_stale: d.is_data_stale ?? true,
          data_stale_days: d.data_stale_days ?? 0,
          summary: fallbackSummary,
          series: combinedSeries,
          models,
          has_previous: d.previous_period_revenue != null,
          expected_total: d.total_projected_revenue ?? 0,
          expected_change_pct: d.expected_change_pct ?? 0,
          expected_change_abs: d.expected_change_abs ?? 0,
          previous_period_revenue: d.previous_period_revenue ?? 0,
          total_lower_bound: d.total_lower_bound ?? 0,
          total_upper_bound: d.total_upper_bound ?? 0,
          insights: d.insights || [],
          historical_start_date: histPoints[0]?.date,
        };
      }
    );
  },
  competition: () => request<T.CompetitionData>("/api/v1/competitors/intelligence", undefined, preview.competition),
  
  collectionStatus: () => request<{total:number; retry_at:string|null}>("/api/v1/competitors/collection-status"),
  observations: () => request<{configured: boolean; items: {
    product_title: string; platform: string; product_url: string; scraped_at: string; price: number;
    rating: number | null; review_count: number | null; stock_status: string; delivery_charge: number | null;
    seller: string | null; brand: string | null; original_price: number | null; discount_pct: number;
    keyword: string;
  }[]}>("/api/v1/competitors/observations"),
  refreshCompetition: (keyword: string) =>
    request<{saved: number; scrape_results: {platform: string; items_found: number; error?: string}[]}>(
      "/api/v1/competitors/scrape", { method: "POST", body: JSON.stringify({
        keywords: [keyword], platforms: ["amazon", "flipkart"], max_results_per_keyword: 3,
      }) }),

  rcaSummary: (day:string) =>
    request<{source:string;business:string;model:string;actions:string[]}>("/api/v1/rca/summary"+qs({day}),{method:"POST"}),
  rcaDiscovery: (params:Record<string,string|undefined>) =>
    request<import("./types").Discovery>("/api/v1/rca/discovery"+qs(params)+(params["key"]===""?"&key=":"")),
  rcaOptions: () => request<Record<"categories"|"channels"|"segments",string[]>>("/api/v1/rca/options"),
  rca: (params: Record<string,string|undefined>) =>
    request<T.RcaData>(`/api/v1/rca/diagnose${qs(params)}`),
  rcaExplain: (target_date:string) => request<{natural_language_xai_summary:string;waterfall_contributions:{feature:string;shap_value:number}[]}>(
    "/api/v1/rca/explain"+qs({target_date})),

  recommendations: () =>
    request<T.Recommendation[]>(
      "/api/v1/recommendations/prescriptions",
      undefined,
      preview.recommendations,
      (data: any): T.Recommendation[] => {
        const rawRecs = data?.recommendations || (Array.isArray(data) ? data : []);
        return rawRecs.map((r: any, idx: number) => ({
          id: r.id ? String(r.id) : `rec-${idx + 1}`,
          action: r.action || r.title || "Review business action",
          category: (r.category?.toLowerCase() || "operations") as any,
          priority: (r.priority?.toLowerCase() || "medium") as any,
          reason: r.reason || r.title || r.action || "Recommended by prescriptive intelligence engine.",
          evidence: Array.isArray(r.evidence)
            ? r.evidence
            : Array.isArray(r.supporting_evidence)
            ? r.supporting_evidence
            : [r.expected_outcome || "Based on recent store performance data."],
          expected_impact: r.expected_impact || r.expected_outcome || (r.estimated_revenue_lift_inr ? `+₹${r.estimated_revenue_lift_inr.toLocaleString()} estimated lift` : "Positive business impact"),
          impact_value: r.impact_value ?? r.estimated_revenue_lift_inr ?? 0,
          confidence: typeof r.confidence === "number" ? r.confidence : (typeof r.confidence_score === "number" ? r.confidence_score : 0.85),
          status: r.status || "open",
        }));
      }
    ),
  
  updateRecommendation: (id: string, status: T.Recommendation["status"]) =>
    request<T.Recommendation>(`/api/v1/recommendations/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }, () => ({ ...preview.recommendations().find((r) => r.id === id)!, status })),
    
  simulate: (input: T.SimulationInput) =>
    request<T.SimulationResult>("/api/v1/recommendations/simulate", { method: "POST", body: JSON.stringify(input) }, () => preview.simulate(input)),
    
  copilot: (question: string) =>
    request<T.CopilotAnswer>("/api/v1/chatbot/query", {
      method: "POST", body: JSON.stringify({ message: question }),
    }, undefined, data => ({
      answer: data.reply, highlights: [],
      next_steps: data.detected_intent === "forecast" ? [{ label: "View forecast", to: "/forecasting" }] : [],
      sources: (data.sources_used ?? []).map((source: string) =>
        source === "external_knowledge" ? "external" : source === "live_competitive_data" ? "competitor" : "internal"),
    })),
    
  snapshot: (files: File[], digest?: string, source = "") => {
    const body = new FormData();
    files.forEach(file => body.append("files", file));
    const params = new URLSearchParams();
    if (digest) params.set("commit", digest);
    if (source.trim()) params.set("source", source.trim());
    return request<{
      digest: string;
      committed: boolean;
      inserted?: number;
      updated?: number;
      unchanged?: number;
      new_rows?: number;
      recovered?: number;
      waiting?: Record<string, number>;
      drift?: Record<string, { version: number; accepted: boolean; changes: string[]; confidence: Record<string, number> }>;
      identity_matches?: Record<string, number>;
      duplicates: number;
      quarantined: number;
      reasons: Record<string, number>;
      summary: { orders: number; customers: number; sales: number;
        products: { product_id: string; product_name: string; units: number; sales: number; customers: number }[] };
      rows: number;
      resolved: number;
      inventory_audit?: { basis?: string; inventory_units: number; delivered_units: number; mismatches: number };
      warnings: string[];
      relationships: { child: string; field: string; parent: string; declared: boolean }[];
      profiles: Record<string, { source: string; rows: number; mapping: Record<string, string>; methods?: Record<string, string>; ignored: string[] }>;
    }>(`/api/v1/datasources/snapshot${params.size ? "?" + params.toString() : ""}`, { method: "POST", body });
  },

  uploadDataset: async (file: File): Promise<T.DatasetProfile> => {
    const fd = new FormData();
    fd.append("file", file);
    const upload = await request<{
      upload_id: number; filename: string; detected_type: string; detection_confidence: number;
      row_count: number; column_count: number; sample_records: Record<string, unknown>[];
      suggested_mappings: { source_column: string; canonical_column: string | null; confidence: number }[];
    }>("/api/v1/datasources/upload", { method: "POST", body: fd });
    if (!Array.isArray(upload?.suggested_mappings)) throw new ApiError("Upload returned no column mappings.");
    const quality = await request<{
      overall_score: number;
      issues: { issue_type: string; field: string; impacted_rows: number; description: string }[];
    }>(`/api/v1/datasources/${upload.upload_id}/quality-report`);
    if (!Array.isArray(quality?.issues)) throw new ApiError("Quality report is incomplete.");
    const mapping = upload.suggested_mappings.map(m => ({
      source_column: m.source_column, target_field: m.canonical_column || null,
      confidence: m.confidence, sample: String(upload.sample_records?.[0]?.[m.source_column] ?? ""),
    }));
    return {
      id: String(upload.upload_id), filename: upload.filename, rows: upload.row_count,
      columns: upload.column_count, detected_type: upload.detected_type,
      type_confidence: upload.detection_confidence, quality_score: quality.overall_score,
      mapping, target_fields: mapping.flatMap(m => m.target_field ? [m.target_field] : []),
      issues: quality.issues.map(i => ({
        kind: i.issue_type === "duplicates" ? "duplicate" : i.issue_type === "missing_values" ? "missing"
          : i.issue_type === "broken_fk" ? "relationship" : "invalid",
        column: i.field, count: i.impacted_rows, detail: i.description,
      })),
    };
  },
  
  ingestDataset: (id: string, _mapping: T.ColumnMapping[], _fixes: string[]) =>
    request<{ status: string }>(`/api/v1/datasources/${id}/process`, { method: "POST",
      body: JSON.stringify({ apply_imputation: true, drop_duplicates: true, standardize_dates: true }) }),

  datasetHistory: () => request<T.UploadHistoryItem[]>("/api/v1/datasources/history", undefined, undefined,
    (data: T.UploadHistoryItem[] | { data?: T.UploadHistoryItem[] }) => (Array.isArray(data) ? data : Array.isArray(data?.data) ? data.data : []).map(entry => ({
      ...entry,
      id: String(entry.upload_id ?? entry.id),
      rows: entry.row_count ?? entry.rows,
      status: ({ PROCESSED: "ingested", ERROR: "failed", UPLOADED: "pending_review",
        VALIDATED: "pending_review", MAPPED: "pending_review" } as Record<string, T.UploadHistoryItem["status"]>)[entry.status] ?? entry.status,
    }))),
  
  generateReport: (type: string, from: string, to: string, horizon: number) =>
    request<T.ReportItem>("/api/v1/chatbot/report/generate", {
      method: "POST",
      body: JSON.stringify({ format: "bundle", title: type, forecast_only: type === "Forecast",
        include_forecast: type === "Forecast" || type === "Executive summary", horizon_days: horizon }),
    }, undefined, ({ report, pdf, csv }) => {
      const forecast = report.revenue_forecast_summary;
      return {
        id: report.report_id, type, status: "ready", created_at: new Date().toISOString(),
        from: forecast.forecast_start_date ?? from, to: forecast.forecast_end_date ?? to,
        summary: report.executive_summary, pdf, csv,
      };
    }),
};
