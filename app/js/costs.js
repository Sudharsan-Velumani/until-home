// Running-cost and funds model per 1,000 monthly users. Every default is labelled: measured (this app),
// sourced (URL), or assumption (editable on the Costs page). All amounts in RM.
export const DEFAULTS = [
  // traffic
  { key: "users", label: "Monthly users", v: 10000, kind: "assumption", note: "for spreading fixed costs" },
  { key: "rescuerShare", label: "Share of users who are rescuers creating a campaign", v: 0.02, kind: "assumption" },
  { key: "donorMB", label: "Download per donor visit (MB, compressed)", v: 1.1, kind: "measured", note: "app + wait model + photos, gzip" },
  { key: "rescuerMB", label: "Extra download per rescuer (MB, once, cached)", v: 19, kind: "measured", note: "photo model + runtime, gzip" },
  { key: "cdnPerGB", label: "CDN price per GB", v: 0, kind: "sourced", note: "Cloudflare Pages: static requests free and unlimited",
    src: "https://developers.cloudflare.com/pages/functions/pricing/" },
  { key: "backendMonthly", label: "Backend per month (campaign records, payment webhooks)", v: 25, kind: "assumption",
    note: "a small serverless plan, about US$5; PetFinder.my may already host this" },
  // giving
  { key: "conversion", label: "Share of visitors who give", v: 0.016, kind: "sourced", note: "M+R Benchmarks 2025: website visitors who donate",
    src: "https://mrbenchmarks.com/" },
  { key: "avgGift", label: "Average gift", v: 30, kind: "assumption", note: "a few sponsored days or one vaccination" },
  { key: "tipRate", label: "Average optional tip to PetFinder.my", v: 0.025, kind: "assumption", note: "5% default, assume half keep it" },
  { key: "feePerTxn", label: "Payment fee per FPX gift", v: 1.35, kind: "sourced", note: "Billplz Basic RM1.25 + 8% SST (verify before launch)",
    src: "https://hitpayapp.com/my/blog/billplz-pricing-comparison" },
  // people
  { key: "reviewShare", label: "Share of campaigns held for manual review", v: 0.1, kind: "assumption", note: "reused photos were 1.8% of pets; goal checks add more" },
  { key: "reviewMin", label: "Minutes per review", v: 5, kind: "assumption" },
  { key: "payoutMin", label: "Minutes to check vet receipts per campaign", v: 3, kind: "assumption" },
  { key: "staffHour", label: "Staff cost per hour", v: 15, kind: "assumption", note: "Malaysian minimum wage RM1,700/month is about RM8/hour; loaded cost higher",
    src: "https://www.thestar.com.my/news/nation/2025/02/01/new-rm1700-minimum-wage-takes-effect-today" },
];

export function model(p) {
  const per = 1000, gifts = per * p.conversion, raised = gifts * p.avgGift, campaigns = per * p.rescuerShare;
  const lines = [
    { label: "Model inference (runs in the visitor's browser)", rm: 0 },
    { label: "Data transfer", rm: (per * p.donorMB + campaigns * p.rescuerMB) / 1024 * p.cdnPerGB },
    { label: "Backend (fixed, spread over users)", rm: p.backendMonthly * per / Math.max(1, p.users) },
    { label: `Payment fees (${gifts.toFixed(0)} gifts)`, rm: gifts * p.feePerTxn },
    { label: `Staff time (${campaigns.toFixed(0)} campaigns)`, rm: campaigns * (p.reviewShare * p.reviewMin + p.payoutMin) / 60 * p.staffHour },
  ];
  const cost = lines.reduce((s, l) => s + l.rm, 0), tips = raised * p.tipRate;
  return { lines, cost, raised, tips, gifts, campaigns, costShare: cost / Math.max(1, raised) };
}
