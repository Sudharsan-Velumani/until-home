// Simulated checkout with layered defences against card testing (attackers use donation forms to test
// stolen cards with many small charges). Nothing is charged; no card data is collected.
// Production: the same rules run server-side in front of the payment provider (e.g. Stripe Radar rules).
import { load, save, logEvent, campaign } from "./store.js?v=72d90a84";

export const RULES = {
  minAmount: 5,               // RM; card testers mostly use < $5 charges
  maxAttemptsPerMinute: 3,    // per device
  maxDeclinesPerHour: 3,      // per device; then checkout is locked for the hour
  maxGiftsPerCampaignPerHourPerDevice: 5,
};

function deviceId() {
  let id = localStorage.getItem("untilhome.device");
  if (!id) { id = "dev_" + Math.random().toString(36).slice(2, 10); localStorage.setItem("untilhome.device", id); }
  return id;
}

/** Risk check before a (simulated) charge. Returns {ok, reason, score}. */
export function riskCheck({ amount, campaignId, device = deviceId(), now = Date.now() }) {
  const ev = load().events.filter(e => e.device === device);
  const lastMin = ev.filter(e => e.type.startsWith("attempt") && now - e.at < 60000).length;
  const declinesHour = ev.filter(e => e.type === "attempt_declined" && now - e.at < 3600000).length;
  const sameCampaign = ev.filter(e => e.type === "attempt_ok" && e.campaignId === campaignId && now - e.at < 3600000).length;
  let score = 0;
  if (amount < RULES.minAmount) return { ok: false, score: 1, reason: `Minimum gift is RM${RULES.minAmount}.` };
  if (declinesHour >= RULES.maxDeclinesPerHour) return { ok: false, score: 1, reason: "Too many declined payments from this device. Checkout is paused for an hour." };
  if (lastMin >= RULES.maxAttemptsPerMinute) return { ok: false, score: 0.9, reason: "Too many attempts in a minute. Please wait a moment." };
  if (sameCampaign >= RULES.maxGiftsPerCampaignPerHourPerDevice) return { ok: false, score: 0.8, reason: "Many gifts to this campaign from one device; please try later." };
  score += 0.2 * lastMin + 0.3 * declinesHour + (amount < 10 ? 0.1 : 0);
  return { ok: true, score: Math.min(1, score) };
}

/**
 * Simulated payment. kind: 'day' | 'item' | 'general'; monthly: sponsor until adopted.
 * simulateDecline: lets the demo controls reproduce a declined (stolen) card.
 */
export function give({ campaignId, amount, tip = 0, kind = "general", itemKey = null, days = [], monthly = false,
  donor = "Anonymous", simulateDecline = false, device = deviceId() }) {
  const db = load(), c = campaign(campaignId);
  const risk = riskCheck({ amount, campaignId, device });
  if (!risk.ok) { logEvent({ type: "attempt_blocked", device, campaignId, amount, reason: risk.reason }); return { ok: false, reason: risk.reason }; }
  if (simulateDecline) { logEvent({ type: "attempt_declined", device, campaignId, amount }); return { ok: false, reason: "Payment declined (simulated)." }; }
  // sponsor match: 1:1 from the pool, only for animals the model flags as likely long-stayers
  let matched = 0;
  const sp = db.sponsors[0];
  if (sp && c.pLong >= 0.3 && sp.used < sp.pool) { matched = Math.min(amount, sp.pool - sp.used); sp.used += matched; }
  const gift = { at: Date.now(), amount, matched, tip, kind, itemKey, days, monthly, donor };
  c.gifts.push(gift);
  if (kind === "day") c.claimedDays.push(...days);
  if (kind === "item" && itemKey) c.fundedItems.push(itemKey);
  db.tips += tip;
  logEvent({ type: "attempt_ok", device, campaignId, amount, matched, tip, risk: risk.score });
  save();
  return { ok: true, gift };
}
