import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { API_BASE_URL } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "sonner";

const competitors = API_BASE_URL + "/api/v1/competitors";
const base = competitors + "/watch";
async function call(path = "", options?: RequestInit) {
  const response = await fetch(base + path, options);
  const result = await response.json();
  if (!response.ok) throw Error(typeof result.detail === "string" ? result.detail : "Check your product details.");
  return result;
}
type Benchmark = {count:number; minimum:number; maximum:number; median:number; gap:number; gap_pct:number; cheaper:number; position:string};
type Advice = {action:string;reason:string;opportunity:string|null;floor:number|null;current:number|null;
  suggested:number|null;margin:number|null;profit:number|null;delta:number|null;count:number;reference:number|null};
type Watch = {cost_price:number|null;pricing:Record<"exact"|"similar",Advice>;analysis:Record<"exact"|"similar",Benchmark|null>;id:number; name:string; term:string; price:number|null; tolerance:number; freq:string; due:string|null; status:string;
  offers:{similarity:number|null;discount:number|null;discount_change:number|null;previous_discount:number|null;previous_price:number|null;previous_at:string|null;change_pct:number|null;listing_id:string|null;platform:string;product_title:string;price:number;match:string;price_band:string;reason:string;change:number|null;product_url:string;scraped_at:string;review_count:number|null;rating:number|null;stock_status:string}[]};
const money = (v:number) => "₹"+v.toLocaleString("en-IN",{maximumFractionDigits:2});
export function Watchlist({paused,onChecked}:{paused:boolean;onChecked:()=>void}){
  const [filter,setFilter]=useState("");
  const [minimum,setMinimum]=useState(20);
  const [focus,setFocus]=useState("All actions");
  const q=useQuery<Watch[]>({queryKey:["watchlist",minimum],queryFn:()=>call("?minimum="+minimum),refetchInterval:60000});
  const action=useMutation({
    onSettled:(_,__,args)=>{if(args.path.endsWith('/check'))onChecked()},
    mutationFn:({path,body,method="POST"}:{path:string;body?:FormData|string;method?:string})=>
      call(path,{method,body:body??null,headers:typeof body==="string"?{"Content-Type":"application/json"}:{}}),
    onSuccess:r=>{
      q.refetch();
      if(r?.errors?.length) toast.warning(r.errors.join(" "));
      else toast.success(r?.count!=null ? r.count+" records processed" : "Watchlist updated");
    },
    onError:e=>toast.error(e.message)
  });
  const busy=action.isPending;
  const [basis,setBasis]=useState<"exact"|"similar">("similar");
  const [position,setPosition]=useState("All");
  const products=q.data?.filter(p=>(p.name+" "+p.term).toLowerCase().includes(filter.toLowerCase()))??[];
  const positioned=products.filter(p=>position==="All" || (p.analysis?.[basis]?.position??"No benchmark")===position);
  const matches=(p:Watch,label:string)=>label==="All actions" || (label==="Market alerts"?!!p.pricing[basis].opportunity:p.pricing[basis].action===label);
  const rows=positioned.filter(p=>matches(p,focus));
  const unique=new Map<string,Watch["offers"][number]>();
  for(const p of rows) for(const o of p.offers){
    if(basis==="exact" ? o.match!=="Exact match" : o.match!=="Similar" || o.price_band!=="Within range") continue;
    const key=o.platform+(o.listing_id||o.product_url);
    if((unique.get(key)?.scraped_at??"")<o.scraped_at) unique.set(key,o);
  }
  const offers=Array.from(unique.values());
  const changes=(field:"change"|"discount_change")=>{
    const values=offers.flatMap(o=>o[field]==null?[]:[o[field]]);
    return values.length ? values.filter(v=>v>0).length+" up · "+values.filter(v=>v<0).length+" down · "+values.filter(v=>v===0).length+" unchanged" : "Awaiting comparable readings";
  };
  return <section className="surface p-5 space-y-4 mb-5">
    <div className="flex flex-wrap justify-between items-center gap-3">
      <h2 className="font-semibold">Product watchlist ({q.data?.length??0})</h2>
      <a className="underline text-sm" href="/watchlist.csv" download>Download sample CSV</a>
      <label className="text-sm">Upload CSV <input type="file" disabled={busy} accept=".csv" className="max-w-48" onChange={e=>{
        const file=e.target.files?.[0];if(!file)return;
        const body=new FormData();body.append("file",file);action.mutate({path:"/csv",body});e.target.value="";
      }}/></label>
      <Button variant="outline" disabled={busy} onClick={()=>action.mutate({path:"/catalog"})}>Sync catalog again</Button>
    </div>
    <form className="grid gap-3 sm:grid-cols-5 items-end text-sm" onSubmit={e=>{
      e.preventDefault();const data=new FormData(e.currentTarget);
      action.mutate({path:"",body:JSON.stringify({...Object.fromEntries(data),price:data.get("price")||null})});
    }}>
      <label>Product name<Input required name="product_name" placeholder="Brand, model and variant"/></label>
      <label>Your price (₹)<Input type="number" min="0.01" step="0.01" name="price" placeholder="749"/></label>
      <label>Search term<Input name="search_term" placeholder="wireless earbuds"/></label>
      <label>Price range ±%<Input required type="number" min="1" max="100" defaultValue="25" name="tolerance"/></label>
      <Button disabled={busy}>Add or update</Button>
    </form>
    <p className="text-xs text-muted-foreground">Data Sources products sync automatically. Use a category to find alternatives or leave search blank to use the product name. Matching names update existing entries. Each check costs up to US$0.10. Schedules run while the backend is online. Weekend checks run Saturday at 9 am IST and monthly checks on the first at 9 am IST. Automatic checks pause at 20 total searches per rolling day. Shared limits are one per minute, 10 manual and 24 total.</p>
    {q.isError && <p role="alert">Watchlist unavailable. {q.error.message}</p>}
    <div className="rounded bg-muted p-3 text-sm">
      {rows.filter(p=>p.offers.length>0).length} products with comparable listings · {rows.filter(p=>p.offers.some(o=>o.price_band==="Within range")).length} with offers within range · {new Set(rows.filter(p=>p.freq==="manual" && p.due).map(p=>p.term)).size} searches queued
      <p className="text-xs">Searches are shared by product type. Prices are compared against your selling price before delivery. Results within range appear first.</p>
    </div>
    <Input placeholder="Filter watched products" value={filter} onChange={e=>setFilter(e.target.value)}/>
    <div className="space-y-3 rounded-xl border p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="mr-auto font-semibold">Market positioning</h3>
        {(["similar","exact"] as const).map(b=><Button key={b} size="sm" variant={basis===b?"default":"outline"}
          onClick={()=>{setBasis(b);setPosition("All");setFocus("All actions")}}>{b==="exact"?"Exact matches":"Similar within range"}</Button>)}
      </div>
      {q.data?.length ? <Explanation key={basis+minimum+JSON.stringify(q.data.map(p=>[p.id,p.pricing[basis].action,p.analysis[basis]?.position,p.offers[0]?.scraped_at]))} basis={basis} minimum={minimum}/> : null}
      <div className="grid gap-2 grid-cols-2 md:grid-cols-5">
        {["All","Above","Aligned","Below","No benchmark"].map(label=><button key={label} aria-pressed={position===label}
          onClick={()=>setPosition(label)} className={"rounded-lg p-3 border text-left "+(position===label?"bg-muted border-primary":"")}>
          <span className="text-xs">{label}</span><strong className="block text-xl">{products.filter(p=>label==="All"||(p.analysis?.[basis]?.position??"No benchmark")===label).length}</strong>
        </button>)}
      </div>
      <p className="text-xs text-muted-foreground">Aligned means your price is within 5% of the median of available offers. Each product counts once. Select a category to filter.</p>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-3">
        <h3 className="font-semibold">Pricing recommendations</h3>
        <label className="text-sm">Minimum gross margin
          <select className="ml-2 rounded border p-1" value={minimum} onChange={e=>setMinimum(Number(e.target.value))}>
            {[10,15,20,25,30,35,40,45,50].map(v=><option key={v} value={v}>{v}%</option>)}
          </select>
        </label>
      </div>
      <p className="text-xs text-muted-foreground">Advisory only. Uses unit cost and the last 48 hours of offers. Market pricing requires one exact or two similar offers. Margin excludes fees, delivery and taxes. The selected minimum applies to this view.</p>
      <div className="flex flex-wrap gap-2">{["All actions","Protect margin","Test higher","Test lower","Hold","Restock","Market alerts","Wait"].map(label=>
        <Button key={label} size="sm" variant={focus===label?"default":"outline"} onClick={()=>setFocus(label)}>
          {label} ({positioned.filter(p=>matches(p,label)).length})
        </Button>)}</div>
      <div className="grid gap-3 sm:grid-cols-2 text-sm">
        <div><strong>Competitor price movements</strong><p>{changes("change")}</p></div>
        <div><strong>Discount trends</strong><p>{changes("discount_change")}</p></div>
      </div>
      <p className="text-xs text-muted-foreground">Latest versus previous reading for each of {offers.length} distinct listings in this view. Only paired values count. Discount changes use percentage points (pp).</p>
    </div>
    {busy&&<p role="status">Processing request… Marketplace checks can take up to two minutes.</p>}
    <div className="max-h-[540px] overflow-auto divide-y">
    {!q.isLoading && !rows.length && <p>No products match these filters.</p>}
    {rows.map(p=><article key={p.id} className="py-4 space-y-2 text-sm">
      <div className="flex flex-wrap gap-3 items-center">
        <div className="flex-1 min-w-48"><strong>{p.name} {p.price?" · Your price "+money(p.price):""}</strong>
          <p>{p.term} {p.price && " · "+money(p.price*(1-p.tolerance/100))+" – "+money(p.price*(1+p.tolerance/100))}</p></div>
        <select aria-label={"Schedule "+p.name} className="border rounded p-2" value={p.freq} disabled={busy} onChange={e=>{
          const f=e.target.value;
          if(f==="manual"||window.confirm("Enable recurring paid Apify checks for this product? Up to US$0.10 per check."))action.mutate({path:"/"+p.id+"/schedule?frequency="+encodeURIComponent(f)});
        }}>{["manual","hourly","6 hours","weekend","monthly"].map(f=><option key={f}>{f}</option>)}</select>
        <Button disabled={busy || paused} onClick={()=>action.mutate({path:"/"+p.id+"/check"})}>Check now</Button>
        <Button variant="outline" disabled={busy} onClick={()=>action.mutate({path:"/"+p.id,method:"DELETE"})}>Untrack</Button>
      </div>
      {p.due && <p>{p.freq==="manual"?"Queued for one check":"Next check "+new Date(p.due).toLocaleString()}</p>}
      {!p.due && p.status && <p>{p.status}</p>}
      {([basis,basis==="exact"?"similar":"exact"] as const).map(key=>{
        const b=p.analysis?.[key];
        return b && <div key={key} className="bg-muted/50 rounded-lg p-3">
          <strong>{key==="exact"?"Exact matches":"Similar within range"} · {b.position}</strong>
          <span> · Your price is {b.gap===0?"at the median":money(Math.abs(b.gap))+" ("+Math.abs(b.gap_pct)+"%) "+(b.gap>0?"above":"below")+" the median"}</span>
          <div className="text-xs mt-1">Median {money(b.median)} · Low {money(b.minimum)} · High {money(b.maximum)} · {b.cheaper} of {b.count} offers cheaper{b.count===1?" · Single listing":""}</div>
        </div>
      })}
      <Pricing advice={p.pricing[basis]} cost={p.cost_price}/>
      <Explanation key={basis+minimum+JSON.stringify([p.pricing[basis],p.price,p.offers[0]?.scraped_at])} basis={basis} minimum={minimum} id={p.id}/>
      <details><summary className="cursor-pointer text-analytics">{p.offers.filter(o=>o.match==="Exact match").length} exact · {p.offers.filter(o=>o.match==="Similar" && o.price_band==="Within range").length} similar within range · {p.offers.length} total · View price movement</summary>
      <p className="text-xs my-2">Latest available listings per marketplace. Changes compare the same listing with its previous observation. Exact matches use listing text and brand. Verify the variant before repricing.</p>
      {p.offers.map(o=><div key={o.product_url} className="grid gap-2 py-2 border-t sm:grid-cols-[1fr_2fr_1fr_1fr]">
        <div><strong className={o.match==="Exact match"?"text-teal-600":"text-foreground"}>{o.match}</strong>
          <div>{o.platform} · {o.price_band}</div><small className="text-muted-foreground">{o.reason}{o.similarity!=null && <span className="block" title="MiniLM cosine similarity between the search term and listing title, not a probability">Semantic similarity {o.similarity.toFixed(2)}</span>}</small></div><a className="underline line-clamp-2" target="_blank" rel="noreferrer" href={o.product_url}>{o.product_title}</a>
        <div><strong>{money(o.price)}</strong>
          {p.price && <p className="text-xs font-medium">{o.price===p.price?"Same as yours":money(Math.abs(o.price-p.price))+" ("+(100*Math.abs(o.price-p.price)/p.price).toFixed(1)+"%) "+(o.price<p.price?"below":"above")+" yours"}</p>}
          <small>Movement · {o.change==null?"First reading":o.change===0?"Unchanged":(o.change>0?"+":"−")+money(Math.abs(o.change))}{o.change_pct!=null && " ("+o.change_pct+"%)"}</small>
          <div className="text-xs">Discount · {o.discount==null?"Unknown":o.discount+"%"}
            {o.discount_change!=null && " ("+(o.discount_change>0?"+":"")+o.discount_change+" pp)"}</div>
          {o.previous_at && <small>Previously {o.previous_price!=null && money(o.previous_price)}{o.previous_discount!=null && " · "+o.previous_discount+"% off"} · {new Date(o.previous_at).toLocaleString()}</small>}
        </div>
        <small>{o.stock_status} · {o.rating??"—"} ★ · {o.review_count??"—"} reviews<br/>{new Date(o.scraped_at).toLocaleString()}</small>
      </div>)}</details>
    </article>)}
    </div>
  </section>
}

function Pricing({advice:a,cost}:{advice:Advice;cost:number|null}){
  return <div className="rounded-lg border p-3 space-y-2">
    <div className="flex flex-wrap gap-3">
      <strong className={a.action==="Protect margin"?"text-amber-700":"text-analytics"}>{a.action}</strong>
      {a.suggested!=null && <strong>{money(a.suggested)}</strong>}
      {a.reference!=null && <span>Recent median {money(a.reference)} · {a.count} offers</span>}
    </div>
    <p>{a.reason}</p>
    {a.floor!=null && cost!=null && <p className="text-xs">Unit cost {money(cost)} · Minimum price {money(a.floor)} · Current margin {a.current}%
      {a.profit!=null && <> · Proposed margin {a.margin}% · Gross profit {money(a.profit)} per unit
        {!!a.delta && <> ({a.delta>0?"+":"-"}{money(Math.abs(a.delta))} vs current)</>}</>}</p>}
    {a.opportunity && <p className="font-medium text-analytics">{a.opportunity}</p>}
  </div>
}

function Explanation({basis,minimum,id}:{basis:string;minimum:number;id?:number}){
  const summary=useMutation<{source:string;text:string;time:string;evidence?:string},Error,void>({
    mutationFn:async()=>{
      const response=await fetch(competitors+"/explanation?basis="+basis+"&minimum="+minimum+(id?"&product_id="+id:""),{method:"POST"});
      if(!response.ok) throw Error("Unable to load explanation");
      const result=await response.json();
      return {...result,time:new Date().toLocaleTimeString("en-IN")};
    },
    retry:false
  });
  const data=summary.data;
  return <div className="rounded-xl border bg-muted/30 p-3 space-y-2 text-sm">
    <div className="flex flex-wrap items-center gap-2">
      <strong className="mr-auto">{id?"Pricing explanation":"Full watchlist summary"}</strong>
      <Button size="sm" variant="outline" disabled={summary.isPending} onClick={()=>summary.mutate()}>
        {summary.isPending?"Summarizing…":data?"Refresh summary":id?"Explain price with Groq":"Summarize market with Groq"}
      </Button>
    </div>
    {!id && <p className="text-xs text-muted-foreground">Covers all watched products for the selected match type and margin, regardless of filters.</p>}
    <div aria-live="polite">
      {data && <><p className="leading-relaxed">{data.text}</p>
        {data.evidence && <details open={!id} className="mt-2 text-xs"><summary className="cursor-pointer font-medium">See the calculations behind this summary</summary><p className="mt-2">{data.evidence}</p></details>}
        <p className="mt-1 text-xs text-muted-foreground">{data.source} · {data.time} · {basis==="similar"?"Similar within range":"Exact matches"} · {minimum}% minimum margin</p></>}
      {summary.isError && <p role="alert">Summary unavailable. The pricing calculations are still shown.</p>}
    </div>
  </div>
}
