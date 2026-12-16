import { afterEach, expect, test, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Route } from "@/routes/data-sources";

afterEach(() => { vi.unstubAllGlobals(); });

test("the general file picker automatically integrates eight files", async () => {
  const fetcher = vi.fn(async (url: string) => Response.json({data: url.endsWith("/history") ? [] : {
    rows: 30, relationships: [], profiles: {}, warnings: [], resolved: 0, digest: "test", committed: true,
  }}));
  vi.stubGlobal("fetch", fetcher);
  const Page = Route.options.component!;
  const {container} = render(<QueryClientProvider client={new QueryClient()}><Page /></QueryClientProvider>);
  const files = ["customers","products","orders","order_items","competitors","inventory","marketing","promotions"]
    .map(name => new File(["test"], name + ".csv"));
  fireEvent.change(container.querySelector("input.hidden[type=file]")!, {target: {files}});
  expect(await screen.findByText(/Integrated 30 rows/)).toBeTruthy();
  expect(fetcher.mock.calls.filter(([url]) => !url.endsWith("/history")).map(([url]) => url.split("/").pop()))
    .toEqual(["snapshot?commit=auto"]);
});

test("single upload adapts suggested mappings and quality issues", async () => {
  vi.stubGlobal("fetch", vi.fn()
    .mockResolvedValueOnce(Response.json({data:{upload_id: 5, row_count: 3,
      suggested_mappings:[{source_column:"SKU",canonical_column:"product_id",confidence:1}]}}))
    .mockResolvedValueOnce(Response.json({data:{overall_score:100,issues:[]}})));
  const result = await api.uploadDataset(new File(["SKU"],"products.csv"));
  expect(result.mapping.map(m => m.target_field)).toEqual(["product_id"]);
  expect(result.issues).toEqual([]);
  expect(result.rows).toBe(3);
});

test("folder automatically integrates validated files and shows matched rows", async () => {
  const fetcher = vi.fn(async (url: string) => Response.json({data: url.endsWith("/history") ? [] : {
    rows: 30, relationships: [], profiles: {}, warnings: [], resolved: 0, digest: "test",
    committed: url.endsWith("?commit=auto"), inserted: 0,
    summary: {orders: 3, customers: 3, sales: 3040, products: []},
  }}));
  vi.stubGlobal("fetch", fetcher);
  const Page = Route.options.component!;
  render(<QueryClientProvider client={new QueryClient()}><Page /></QueryClientProvider>);
  const files = Array.from({length: 8}, (_, i) => new File(["test"], i + ".csv"));
  fireEvent.change(screen.getByLabelText("Business snapshot folder"), {target: {files}});
  expect(await screen.findByText(/30 already integrated/)).toBeTruthy();
  expect(screen.getByText(/INR 3,040/)).toBeTruthy();
  expect(fetcher.mock.calls.filter(([url]) => url.endsWith("?commit=auto"))).toHaveLength(1);
});

test("preview displays schema drift and sends the source label", async () => {
  const fetcher = vi.fn(async (url: string) => Response.json({data: url.endsWith("/history") ? [] : {
    rows: 1, relationships: [], profiles: {}, warnings: [], resolved: 0, digest: "test", committed: false,
    drift: {"ads.csv": {version: 2, accepted: false, confidence: {}, changes: ["Added region_code"]}},
  }}));
  vi.stubGlobal("fetch", fetcher);
  const Page = Route.options.component!;
  render(<QueryClientProvider client={new QueryClient()}><Page /></QueryClientProvider>);
  fireEvent.change(screen.getByPlaceholderText("Use the same label for recurring exports"), {target: {value:"Shop A"}});
  fireEvent.change(screen.getByLabelText("Business snapshot files"), {target: {files:[new File(["test"],"ads.csv")]}});
  fireEvent.click(screen.getByText("Preview batch"));
  expect(await screen.findByText("Added region_code")).toBeTruthy();
  expect(fetcher.mock.calls.some(([url]) => url.endsWith("snapshot?source=Shop+A"))).toBe(true);
});

test("dropping a folder reads the files and integrates once", async () => {
  const fetcher = vi.fn(async (url: string) => Response.json({data: url.endsWith("/history") ? [] : {
    rows: 3, inserted: 3, relationships: [], profiles: {}, warnings: [], resolved: 0, committed: true,
  }}));
  vi.stubGlobal("fetch", fetcher);
  const Page = Route.options.component!;
  render(<QueryClientProvider client={new QueryClient()}><Page /></QueryClientProvider>);
  const file = new File(["test"], "marketing.csv");
  const readEntries = vi.fn().mockImplementationOnce(cb => cb([{name:file.name, file:(done: (f: File) => void) => done(file)}]))
    .mockImplementationOnce(cb => cb([]));
  const item = {kind:"file", webkitGetAsEntry:() => ({isDirectory:true, createReader:() => ({readEntries})})};
  fireEvent.drop(screen.getByText("Drop your business files here or browse"), {dataTransfer:{items:[item]}});
  expect(await screen.findByText(/Integrated 3 rows/)).toBeTruthy();
  expect(fetcher.mock.calls.filter(([url]) => url.endsWith("?commit=auto"))).toHaveLength(1);
});
