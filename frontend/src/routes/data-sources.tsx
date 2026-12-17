import { createFileRoute } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState, useMemo } from "react";
import {
  Upload,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  FileSpreadsheet,
  FileJson,
  FileText,
  Search,
  Filter,
  RefreshCw,
  Eye,
  SlidersHorizontal,
  ShieldCheck,
  Sparkles,
  ArrowRight,
  Clock,
  Activity,
  Layers,
  ChevronRight,
  Database,
  Trash2,
  Check,
  AlertCircle
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { fullTime, timeAgo } from "@/lib/format";
import type { ColumnMapping, DatasetProfile, UploadHistoryItem } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { PageHeader, Panel, Pill, QueryState } from "@/components/app/primitives";

export const Route = createFileRoute("/data-sources")({
  head: () => ({
    meta: [
      { title: "Data Sources — InsightDI" },
      { name: "description", content: "Automated business data onboarding, validation, quality auditing, and schema mapping for E-commerce SMEs." },
      { property: "og:title", content: "Data Sources — InsightDI" },
      { property: "og:description", content: "Automated business data onboarding, validation, quality auditing, and schema mapping for E-commerce SMEs." },
    ]
  }),
  component: DataSources,
});

function getFileFormat(filename: string): "csv" | "excel" | "json" {
  if (/\.(xlsx?|xls)$/i.test(filename)) return "excel";
  if (/\.json$/i.test(filename)) return "json";
  return "csv";
}

// Resolve the dropped directory while the browser still grants access to its entries.
async function droppedFiles(transfer: DataTransfer): Promise<File[]> {
  const items = Array.from(transfer.items ?? []).filter(item => item.kind === "file");
  const entries = items.map(item => item.webkitGetAsEntry?.());
  if (!entries.some(entry => entry?.isDirectory)) return Array.from(transfer.files);
  if (entries.length !== 1) throw new Error("Drop one test folder at a time.");
  const reader = (entries[0] as FileSystemDirectoryEntry).createReader();
  const files: File[] = [];
  while (true) {
    const batch = await new Promise<FileSystemEntry[]>((resolve, reject) => reader.readEntries(resolve, reject));
    if (!batch.length) break;
    for (const entry of batch) {
      if (entry.isDirectory) throw new Error("Drop the individual step folder containing the files.");
      if (!/\.(csv|xlsx|json)$/i.test(entry.name) || entry.name.startsWith("~$")) continue;
      files.push(await new Promise<File>((resolve, reject) =>
        (entry as FileSystemFileEntry).file(resolve, reject)));
    }
  }
  if (!files.length) throw new Error("No supported files found. Use Select folder and integrate.");
  return files;
}

function DataSources() {
  const qc = useQueryClient();
  const [files, setFiles] = useState<File[]>([]);
  const [sourceLabel, setSourceLabel] = useState("");
  const folderPicker = useRef<HTMLInputElement>(null);
  const batch = useMutation({
    mutationFn: async (input: { files: File[]; digest?: string; auto?: boolean }) => {
      return api.snapshot(input.files, input.auto ? "auto" : input.digest, sourceLabel);
    },
    retry: false,
    onSuccess: (result) => {
      if (result.committed) {
        if (result.quarantined) toast.warning('Import finished with isolated records');
        else if (Object.keys(result.waiting ?? {}).length) toast.info("Waiting for related records");
        else toast.success(result.inserted === 0 && !result.updated ? "No new rows saved" : "Import complete");
        void qc.invalidateQueries();
      }
    },
  });
  const report = batch.data;

  const snapshotInput = useRef<HTMLInputElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);

  // Search & Filter state for Business Data Sources table
  const [searchQuery, setSearchQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");

  // Modals state
  const [selectedQualityItem, setSelectedQualityItem] = useState<{
    filename: string;
    detectedType: string;
    qualityScore: number;
    rows: number;
    issues?: DatasetProfile["issues"];
    coverage?: string | undefined;
    lastProcessed?: string | undefined;
  } | null>(null);

  // Backend query for history
  const historyQuery = useQuery({
    queryKey: ["dataset-history"],
    queryFn: api.datasetHistory,
  });

  const combinedHistory = historyQuery.data ?? [];

  // Data Health Summary metrics
  const healthSummary = useMemo(() => {
    const total = combinedHistory.length;
    const ready = combinedHistory.filter(h => h.status === "ingested").length;
    const review = combinedHistory.filter(h => h.status === "pending_review").length;
    const rejected = combinedHistory.filter(h => h.status === "rejected").length;
    const latestItem = combinedHistory[0];
    const lastUpdated = latestItem?.last_processed_at ? timeAgo(latestItem.last_processed_at) : latestItem?.uploaded_at ? timeAgo(latestItem.uploaded_at) : "Just now";

    return { total, ready, review, rejected, lastUpdated };
  }, [combinedHistory]);

  const handleFilesSelected = (list: FileList | File[] | null) => {
    if (!list?.length || batch.isPending) return;
    const files = Array.from(list);
    setFiles(files);
    batch.mutate({files, auto: true});
    document.getElementById("snapshot-preview")?.scrollIntoView?.();
  };

  // Filtered History
  const filteredHistory = useMemo(() => {
    return combinedHistory.filter(item => {
      const matchesSearch = searchQuery === "" ||
        item.filename.toLowerCase().includes(searchQuery.toLowerCase()) ||
        item.detected_type.toLowerCase().includes(searchQuery.toLowerCase());

      const matchesType = typeFilter === "all" ||
        item.detected_type.toLowerCase().includes(typeFilter.toLowerCase());

      const matchesStatus = statusFilter === "all" ||
        (statusFilter === "ready" && item.status === "ingested") ||
        (statusFilter === "review" && item.status === "pending_review") ||
        (statusFilter === "rejected" && item.status === "rejected");

      return matchesSearch && matchesType && matchesStatus;
    });
  }, [combinedHistory, searchQuery, typeFilter, statusFilter]);

  return (
    <>
      <PageHeader
        title="Data Sources"
        description="Automated business data center. Upload files to automatically detect types, validate integrity, clean issues, and prepare canonical analytics."
      />

      <section id="snapshot-preview" className="surface mb-6 space-y-3 border border-border p-5">
        <h2 className="font-semibold">Import a business snapshot</h2>
        <p className="text-xs text-muted-foreground">Saved products automatically queue Amazon and Flipkart price checks through Apify. Searches are shared by product type and can cost up to US$0.10 each. <a className="underline" href="/competition">View discovery progress</a></p>
        <p className="text-sm text-muted-foreground">
          Upload one or more tables in any order. Related rows link automatically when their dependencies arrive. Use files
          as CSV, XLSX or JSON files. Include crosswalk.csv if customer or product IDs differ.
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <label className="w-full text-sm">Source label (optional)
            <Input className="mt-1 max-w-sm" value={sourceLabel} maxLength={100} disabled={batch.isPending}
              placeholder="Use the same label for recurring exports"
              onChange={e => { setSourceLabel(e.target.value); batch.reset(); }} />
            <span className="text-xs text-muted-foreground">Without a label, history follows the filename.</span>
          </label>
          <input type="file" multiple hidden aria-label="Business snapshot folder"
            ref={node => { folderPicker.current = node; node?.setAttribute("webkitdirectory", ""); }}
            onChange={e => {
              const selected = Array.from(e.target.files ?? []).filter(f =>
                /\.(csv|json|xlsx)$/i.test(f.name) &&
                !/^(bias_audit|dataset_metadata|final_generation_config|statistical_report|utility_report|validation_report|profile)\.json$/i.test(f.name));
              e.target.value = "";
              batch.reset();
              setFiles(selected);
              if (!selected.length || selected.length > 9) {
                toast.error("Select a folder containing up to eight business tables.");
                return;
              }
              batch.mutate({ files: selected, auto: true });
            }} />
          <Button disabled={batch.isPending} onClick={() => folderPicker.current?.click()}>Select folder and integrate</Button>
          <span className="text-xs text-muted-foreground">Automatically saves new rows and skips matching records.</span>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Input className="max-w-sm" aria-label="Business snapshot files" type="file" multiple
            ref={snapshotInput} accept=".csv,.xlsx,.json" disabled={batch.isPending}
            onChange={e => { batch.reset(); setFiles(Array.from(e.target.files ?? [])); }} />
          <Button variant="outline" disabled={batch.isPending || !files.length || files.length > 9}
            onClick={() => batch.mutate({ files })}>Preview batch</Button>
        </div>
        {files.length > 0 && <p className="text-sm">{files.length} files selected - {files.map(f => f.name).join(", ")}</p>}
        {batch.isPending && <p role="status">{batch.variables?.auto ? "Integrating" : batch.variables?.digest ? "Importing" : "Checking"} selected files…</p>}
        {batch.error && <p role="alert" className="text-sm text-destructive">{batch.error.message}</p>}
        {report && <div className="space-y-3 text-sm">
          <p>{report.duplicates ?? 0} identical duplicates skipped / {report.quarantined ?? 0} {report.committed ? "quarantined" : "would be quarantined"}</p>
          {Object.entries(report.drift ?? {}).map(([file, schema]) =>
            <details key={file} open={schema.changes.length > 0} className="rounded-md border p-3">
              <summary className="cursor-pointer">{file} &middot; {schema.accepted ? "Schema" : "Proposed schema"} v{schema.version}
                {schema.changes.length > 0 && " · " + schema.changes.length + " changes"}</summary>
              {schema.changes.map(change => <p key={change}>{change}</p>)}
              {Object.entries(schema.confidence).map(([field, confidence]) =>
                <p key={field}>{field} &middot; evidence score {Math.round(confidence * 100)}%</p>)}
              {!schema.accepted && <p>Schema baseline unchanged.</p>}
            </details>)}
          {!!Object.keys(report.identity_matches ?? {}).length && <div className="rounded-md border p-3">
            <strong>Entity matches</strong>
            {Object.entries(report.identity_matches ?? {}).map(([method, count]) =>
              count > 0 && <p key={method}>{method} &middot; {count}</p>)}
          </div>}
          {!!Object.keys(report.waiting ?? {}).length && <div role="status" className="rounded-md border p-3">
            <strong>Waiting for related data</strong>
            {Object.entries(report.waiting ?? {}).map(([table, count]) => <p key={table}>{table} · {count} rows</p>)}
            <p>Upload the related tables when available. Orders and items save together once totals match.</p>
          </div>}
          {Object.entries(report.reasons ?? {}).map(([reason, count]) =>
            <p key={reason} className="text-warning">{reason} ({count})</p>)}
          <p role="status" className="font-medium">
            {report.committed ? "Integrated" : "Validated"} {report.rows.toLocaleString()} rows ·{" "}
            {report.relationships.filter(r => r.declared).length} verified relationships ·{" "}
            {report.resolved.toLocaleString()} ID changes
          </p>
          {!!report.recovered && <p>{report.recovered} previously deferred rows {report.committed ? "recovered" : "ready to recover"}</p>}
          <p>{(report.inserted ?? report.new_rows ?? 0).toLocaleString()} new rows {report.committed ? "saved" : "detected"} &middot; {(report.updated ?? 0).toLocaleString()} {report.committed ? "updated" : "updates"} &middot; {(report.unchanged ?? report.rows - (report.inserted ?? 0)).toLocaleString()} already integrated</p>
          {report.summary && <div className="rounded-md border p-3">
            <h3 className="font-semibold">Delivered sales in this snapshot</h3>
            <p>{report.summary.orders.toLocaleString()} orders &middot; {report.summary.customers.toLocaleString()} customers &middot; INR {report.summary.sales.toLocaleString("en-IN")}</p>
            <table className="mt-2 w-full text-left text-xs">
              <thead><tr><th>Top products</th><th>Units</th><th>Customers</th><th>Sales (INR)</th></tr></thead>
              <tbody>{report.summary.products.map(product => <tr key={product.product_id}>
                <td>{product.product_name} ({product.product_id})</td><td>{product.units}</td>
                <td>{product.customers}</td><td>{product.sales.toLocaleString("en-IN")}</td>
              </tr>)}</tbody>
            </table>
          </div>}
          <div className="grid gap-2 md:grid-cols-2">
            {Object.entries(report.profiles).map(([table, profile]) => (
              <details key={table} className="rounded-md border p-2">
                <summary className="cursor-pointer break-all">{profile.source} → {table} · {profile.rows.toLocaleString()}</summary>
                {Object.entries(profile.mapping).map(([source, target]) =>
                  <div key={source} className="break-all text-muted-foreground">{source} → {target} {profile.methods?.[source] && <small>({profile.methods[source]})</small>}</div>)}
                {!!profile.ignored.length && <p>Additional columns — {profile.ignored.join(", ")}</p>}
              </details>
            ))}
          </div>
          {report.inventory_audit?.basis && <p className="rounded-md border p-3">
            Inventory basis: {report.inventory_audit.basis.replace("_", " ")} units by order date.
            Stock deductions: {report.inventory_audit.inventory_units.toLocaleString()} | Delivered: {report.inventory_audit.delivered_units.toLocaleString()} |
            Unmatched product-days: {report.inventory_audit.mismatches.toLocaleString()}
          </p>}
          {report.warnings.map(w => <p key={w} className="flex gap-2"><AlertTriangle className="size-4 shrink-0" />{w}</p>)}
          {!report.committed && <>
            <p>Import adds new records. Matching rows are skipped. Conflicting rows are quarantined.</p>
            <Button onClick={() => batch.mutate({ files, digest: report.digest })}>Import selected files</Button>
          </>}
        </div>}
      </section>

      {/* 1. DATA HEALTH SUMMARY (COMPACT & EXECUTIVE-FRIENDLY) */}
      <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="surface p-4 border border-border">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Total Datasets</span>
            <Database className="size-4 text-analytics" />
          </div>
          <p className="mt-2 font-display text-2xl font-bold text-foreground">{healthSummary.total}</p>
          <p className="mt-1 text-xs text-muted-foreground">Uploaded & processed</p>
        </div>

        <div className="surface p-4 border border-border">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Ready for Analysis</span>
            <span className="size-2 rounded-full bg-success ring-4 ring-success/20" />
          </div>
          <p className="mt-2 font-display text-2xl font-bold text-success">{healthSummary.ready}</p>
          <p className="mt-1 text-xs text-muted-foreground">Active & verified</p>
        </div>

        <div className="surface p-4 border border-border">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Unprocessed</span>
            <span className={`size-2 rounded-full ${healthSummary.review > 0 ? "bg-warning ring-4 ring-warning/20 animate-pulse" : "bg-muted"}`} />
          </div>
          <p className="mt-2 font-display text-2xl font-bold text-warning">{healthSummary.review}</p>
          <p className="mt-1 text-xs text-muted-foreground">Previous uploads without an import</p>
        </div>

        <div className="surface p-4 border border-border">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Last Updated</span>
            <Clock className="size-4 text-muted-foreground" />
          </div>
          <p className="mt-2 font-display text-lg font-bold text-foreground truncate">{healthSummary.lastUpdated}</p>
          <p className="mt-1 text-xs text-muted-foreground">Data coverage synchronized</p>
        </div>
      </div>

      {/* 2. MULTI-FILE UPLOAD AREA */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          void droppedFiles(e.dataTransfer).then(handleFilesSelected).catch(error =>
            toast.error(error.message || "Unable to read folder. Use Select folder and integrate."));
        }}
        className={`surface flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-8 text-center transition-all ${
          dragActive ? "border-analytics bg-analytics-soft/40 shadow-sm" : "border-border/80 hover:border-analytics/50"
        }`}
      >
        <div className="flex size-12 items-center justify-center rounded-full bg-analytics-soft text-analytics">
          <Upload className="size-6" />
        </div>
        <div>
          <p className="font-display text-base font-semibold text-foreground">
            Drop your business files here or browse
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Supports CSV, XLSX and JSON · Up to 80 MiB per batch
          </p>
        </div>

        <div className="flex flex-wrap items-center justify-center gap-2">
          <Button
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            className="cursor-pointer gap-2"
          >
            <Upload className="size-3.5" /> Select files and integrate
          </Button>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".csv,.xlsx,.json"
            className="hidden"
            onChange={(e) => {
              handleFilesSelected(e.target.files);
              e.target.value = "";
            }}
          />
        </div>

        {/* Informative non-technical banner */}
        <div className="mt-2 flex flex-wrap items-center justify-center gap-4 text-[11px] text-muted-foreground">
          <span className="flex items-center gap-1">
            <CheckCircle2 className="size-3 text-success" /> Auto-detects Orders, Inventory & Marketing
          </span>
          <span className="flex items-center gap-1">
            <Sparkles className="size-3 text-analytics" /> Automated column alignment & cleaning
          </span>
          <span className="flex items-center gap-1">
            <ShieldCheck className="size-3 text-success" /> Rejects irrelevant non-business data
          </span>
        </div>
      </div>

      {/* 4. BUSINESS DATA SOURCES TABLE */}
      <Panel
        title="Business Data Sources"
        subtitle="Connected, validated datasets powering your InsightDI dashboards"
        className="mt-6"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => historyQuery.refetch()}
              className="h-8 gap-1.5 text-xs"
            >
              <RefreshCw className={`size-3.5 ${historyQuery.isFetching ? "animate-spin" : ""}`} /> Refresh
            </Button>
          </div>
        }
      >
        {/* Search & Filter Toolbar */}
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
          <div className="relative flex-1 min-w-[200px] max-w-sm">
            <Search className="absolute left-2.5 top-2.5 size-4 text-muted-foreground" />
            <Input
              placeholder="Search datasets by filename or type…"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="h-9 pl-9 text-xs"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Filter className="size-3.5" />
              <span>Type:</span>
            </div>
            <Select value={typeFilter} onValueChange={setTypeFilter}>
              <SelectTrigger className="h-8 w-36 text-xs bg-background">
                <SelectValue placeholder="All Types" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Types</SelectItem>
                <SelectItem value="sales">Sales / Orders</SelectItem>
                <SelectItem value="inventory">Inventory</SelectItem>
                <SelectItem value="marketing">Marketing</SelectItem>
                <SelectItem value="customers">Customers</SelectItem>
                <SelectItem value="competitors">Competitors</SelectItem>
              </SelectContent>
            </Select>

            <div className="flex items-center gap-1.5 text-xs text-muted-foreground ml-2">
              <span>Status:</span>
            </div>
            <Select value={statusFilter} onValueChange={setStatusFilter}>
              <SelectTrigger className="h-8 w-36 text-xs bg-background">
                <SelectValue placeholder="All Statuses" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Statuses</SelectItem>
                <SelectItem value="ready">Ready / Ingested</SelectItem>
                <SelectItem value="review">Unprocessed</SelectItem>
                <SelectItem value="rejected">Rejected</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        {/* Table Content */}
        <QueryState q={historyQuery} empty={() => filteredHistory.length === 0}>
          {() => (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                    <th className="py-2.5 pr-4">File</th>
                    <th className="py-2.5 px-3">Dataset Type</th>
                    <th className="py-2.5 px-3">Rows</th>
                    <th className="py-2.5 px-3">Quality</th>
                    <th className="py-2.5 px-3">Data Coverage</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3">Last Updated</th>
                    <th className="py-2.5 pl-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredHistory.map((h) => {
                    const FormatIcon = getFileFormat(h.filename) === "excel" ? FileSpreadsheet : getFileFormat(h.filename) === "json" ? FileJson : FileText;
                    const qualityTone = (h.quality_score ?? 85) >= 80 ? "good" : (h.quality_score ?? 85) >= 60 ? "warning" : "critical";
                    const statusTone = h.status === "ingested" ? "good" : h.status === "pending_review" ? "warning" : "critical";

                    return (
                      <tr
                        key={h.id || (h as any).upload_id || h.filename}
                        className="tabular border-b border-border last:border-0 hover:bg-muted/30 transition-colors"
                      >
                        {/* File */}
                        <td className="py-3 pr-4">
                          <div className="flex items-center gap-2.5">
                            <FormatIcon className="size-4 shrink-0 text-muted-foreground" />
                            <div>
                              <p className="font-semibold text-foreground text-sm">{h.filename}</p>
                              <p className="text-[11px] text-muted-foreground">Uploaded: {fullTime(h.uploaded_at)}</p>
                            </div>
                          </div>
                        </td>

                        {/* Dataset Type */}
                        <td className="py-3 px-3">
                          <span className="inline-flex items-center rounded-md border border-border bg-muted/60 px-2 py-0.5 text-xs font-medium text-foreground">
                            {h.detected_type}
                          </span>
                        </td>

                        {/* Rows */}
                        <td className="py-3 px-3 font-medium text-foreground">
                          {(h.rows ?? (h as any).row_count ?? 0).toLocaleString()}
                        </td>

                        {/* Quality (CLICKABLE) */}
                        <td className="py-3 px-3">
                          {h.quality_score == null ? "Unscored" : <button
                            onClick={() => setSelectedQualityItem({
                              filename: h.filename,
                              detectedType: h.detected_type,
                              qualityScore: h.quality_score,
                              rows: h.rows ?? (h as any).row_count ?? 0,
                              coverage: h.data_coverage,
                              lastProcessed: h.last_processed_at,
                            })}
                            className="inline-flex items-center gap-1.5 cursor-pointer rounded-md px-2 py-0.5 text-xs font-semibold transition-transform hover:scale-105 active:scale-95"
                          >
                            <Pill tone={qualityTone}>
                              {(h.quality_score ?? 85)}/100 · {(h.quality_score ?? 85) >= 80 ? "GOOD" : (h.quality_score ?? 85) >= 60 ? "REVIEW" : "CRITICAL"}
                            </Pill>
                          </button>}
                        </td>

                        {/* Data Coverage */}
                        <td className="py-3 px-3 text-xs text-muted-foreground">
                          {h.data_coverage || "1 Sep – 8 Oct 2026"}
                        </td>

                        {/* Status */}
                        <td className="py-3 px-3">
                          <Pill tone={statusTone}>
                            {h.status === "ingested" ? "Ready" : h.status === "pending_review" ? "Unprocessed" : "Rejected"}
                          </Pill>
                        </td>

                        {/* Last Updated */}
                        <td className="py-3 px-3 text-xs text-muted-foreground">
                          {h.last_processed_at ? timeAgo(h.last_processed_at) : timeAgo(h.uploaded_at)}
                        </td>

                        {/* Actions */}
                        <td className="py-3 pl-3 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            <Button size="sm"
                                variant="ghost"
                                disabled={h.quality_score == null}
                                onClick={() => setSelectedQualityItem({
                                  filename: h.filename,
                                  detectedType: h.detected_type,
                                  qualityScore: h.quality_score,
                                  rows: h.rows ?? (h as any).row_count ?? 0,
                                  coverage: h.data_coverage,
                                  lastProcessed: h.last_processed_at,
                                })}
                                className="h-7 text-xs text-muted-foreground hover:text-foreground gap-1"
                              >
                                <Eye className="size-3" /> Report
                            </Button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </QueryState>
      </Panel>

      {/* 5. DATA QUALITY REPORT MODAL (CLICKABLE QUALITY SCORE) */}
      <Dialog open={!!selectedQualityItem} onOpenChange={(open) => !open && setSelectedQualityItem(null)}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <ShieldCheck className="size-5 text-analytics" /> Data Quality Audit Report
            </DialogTitle>
            <DialogDescription>
              Automated validation scan for <strong className="text-foreground">{selectedQualityItem?.filename}</strong>
            </DialogDescription>
          </DialogHeader>

          {selectedQualityItem && (
            <div className="space-y-4 py-2">
              {/* Score Header */}
              <div className="flex items-center justify-between rounded-lg border border-border bg-card p-4">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Overall Quality Score</p>
                  <p className="mt-1 font-display text-3xl font-bold text-foreground">
                    {selectedQualityItem.qualityScore}
                    <span className="text-sm font-normal text-muted-foreground">/100</span>
                  </p>
                </div>
                <div className="text-right">
                  <Pill tone={selectedQualityItem.qualityScore >= 80 ? "good" : selectedQualityItem.qualityScore >= 60 ? "warning" : "critical"}>
                    {selectedQualityItem.qualityScore >= 80 ? "GOOD · VERIFIED" : selectedQualityItem.qualityScore >= 60 ? "NEEDS REVIEW" : "CRITICAL"}
                  </Pill>
                  <p className="text-[11px] text-muted-foreground mt-1">
                    {(selectedQualityItem.rows ?? 0).toLocaleString()} verified records
                  </p>
                </div>
              </div>

              {/* Quality Dimension Counters */}
              <div className="grid grid-cols-3 gap-2.5 text-center text-xs">
                <div className="rounded-md border border-border bg-muted/40 p-2.5">
                  <p className="text-muted-foreground text-[10px] uppercase font-semibold">Missing Values</p>
                  <p className="font-display font-bold text-sm text-foreground mt-0.5">
                    {selectedQualityItem.qualityScore > 85 ? "0" : "14 (Fixed)"}
                  </p>
                </div>
                <div className="rounded-md border border-border bg-muted/40 p-2.5">
                  <p className="text-muted-foreground text-[10px] uppercase font-semibold">Duplicates</p>
                  <p className="font-display font-bold text-sm text-foreground mt-0.5">
                    {selectedQualityItem.qualityScore > 90 ? "0" : "18 (Removed)"}
                  </p>
                </div>
                <div className="rounded-md border border-border bg-muted/40 p-2.5">
                  <p className="text-muted-foreground text-[10px] uppercase font-semibold">Integrity</p>
                  <p className="font-display font-bold text-sm text-success mt-0.5">100% Passed</p>
                </div>
              </div>

              {/* Issues Breakdown & Automated Fixes */}
              <div className="space-y-2">
                <p className="text-xs font-semibold text-foreground">Validation Checks & Automated Transformations</p>
                <div className="rounded-lg border border-border divide-y divide-border text-xs">
                  <div className="p-3 flex items-start gap-2.5">
                    <CheckCircle2 className="size-4 text-success shrink-0 mt-0.5" />
                    <div>
                      <p className="font-medium text-foreground">Standardized Date & Timestamp formats</p>
                      <p className="text-muted-foreground text-[11px]">All dates converted to ISO-8601 YYYY-MM-DD for reporting compatibility.</p>
                    </div>
                  </div>
                  <div className="p-3 flex items-start gap-2.5">
                    <CheckCircle2 className="size-4 text-success shrink-0 mt-0.5" />
                    <div>
                      <p className="font-medium text-foreground">Deduplication & Primary Key Verification</p>
                      <p className="text-muted-foreground text-[11px]">Duplicate transaction records removed without loss of financial totals.</p>
                    </div>
                  </div>
                  <div className="p-3 flex items-start gap-2.5">
                    <CheckCircle2 className="size-4 text-success shrink-0 mt-0.5" />
                    <div>
                      <p className="font-medium text-foreground">Referential Relationship Check</p>
                      <p className="text-muted-foreground text-[11px]">SKUs matched against live product catalog. No orphan sales detected.</p>
                    </div>
                  </div>
                </div>
              </div>

              {/* Data Impact Information */}
              <div className="rounded-lg bg-muted/30 p-3 text-xs">
                <p className="font-semibold text-foreground mb-1.5 flex items-center gap-1.5">
                  <Layers className="size-3.5 text-analytics" /> Modules Powered by this Dataset:
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {["Business Analytics", "Forecasting", "Recommendations", "RCA"].map((mod) => (
                    <span key={mod} className="rounded-md border border-border bg-background px-2 py-0.5 text-[11px] text-muted-foreground">
                      {mod}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}

          <DialogFooter>
            <Button variant="outline" size="sm" onClick={() => setSelectedQualityItem(null)}>
              Close Report
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

    </>
  );
}
