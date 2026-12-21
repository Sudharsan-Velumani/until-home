// Care budget: one-time medical needs read from the listing's health fields, plus daily care for the
// expected days in care (from the wait model). All prices in RM; editable per shelter or region.
// Sources (checked Dec 2026; ranges vary by clinic, these are subsidised / budget figures):
//  - SPCA Selangor spay & neuter price list: cat sterilisation RM120, vaccination RM50
//    https://www.spca.org.my/what-we-do/spay-neuter/
//  - Government (DVS) clinics: core vaccine RM40-65 per dose (theSun 2024 via pgh.my)
//    https://www.pgh.my/blog/government-vet-clinics-selangor/
//  - Deworming RM10-20 per tablet; dog food RM50/month (small) to RM300+/month (large)
//    https://www.oyen.my/post/cost-of-owning-a-dog-malaysia-full-budget
//  - Budget cat food + litter about RM50-200/month
//    https://www.oyen.my/post/costs-of-owning-a-pet-in-malaysia-and-how-to-manage-unexpected-expenses

export const COSTS = {
  vaccination: { cat: 50, dog: 60, label: "Core vaccination", note: "SPCA Selangor / DVS clinic price, per dose" },
  vaccinationDosesYoung: 2,          // primary course for animals under 4 months
  deworming: { cat: 15, dog: 15, label: "Deworming", note: "one tablet course" },
  sterilisation: { cat: 120, dog: 250, label: "Sterilisation", note: "subsidised clinic price; dog estimate is higher" },
  minorInjury: { cat: 150, dog: 150, label: "Vet check & treatment (minor injury)", note: "estimate; replace with the vet's quote" },
  seriousInjury: { cat: 800, dog: 800, label: "Vet treatment (serious injury)", note: "placeholder; a vet quote is required" },
  // food (+ litter for cats) per animal per day, by maturity size 1-4
  dailyCare: { cat: [3, 3, 4, 4], dog: [2.5, 4, 7, 10] },
  minSterilisationAgeMonths: 5,
};

/**
 * @param pet {type:'cat'|'dog', ageMonths, size 1-4, vaccinated, dewormed, sterilised ('yes'|'no'|'unsure'),
 *             health 'healthy'|'minor'|'serious', quantity}
 * @param careDays expected days in care within the first 100 days (wait model)
 * @returns {items:[{key,label,amount,note,oneTime}], total}
 */
export function careBudget(pet, careDays) {
  const sp = pet.type, n = Math.max(1, pet.quantity || 1), items = [];
  const add = (key, label, amount, note, oneTime = true, meta = {}) =>
    items.push({ key, label, amount: Math.round(amount), note, oneTime, meta: { n, ...meta } });
  if (pet.vaccinated !== "yes") {
    const doses = pet.ageMonths < 4 ? COSTS.vaccinationDosesYoung : 1;
    add("vaccination", `${COSTS.vaccination.label} (${doses} dose${doses > 1 ? "s" : ""}${n > 1 ? ` x ${n}` : ""})`,
        COSTS.vaccination[sp] * doses * n, COSTS.vaccination.note, true, { doses });
  }
  if (pet.dewormed !== "yes") add("deworming", COSTS.deworming.label + (n > 1 ? ` x ${n}` : ""), COSTS.deworming[sp] * n, COSTS.deworming.note);
  if (pet.sterilised !== "yes") {
    const later = pet.ageMonths < COSTS.minSterilisationAgeMonths;
    add("sterilisation", COSTS.sterilisation.label + (n > 1 ? ` x ${n}` : "") + (later ? " (when old enough)" : ""),
        COSTS.sterilisation[sp] * n, COSTS.sterilisation.note, true, { later });
  }
  if (pet.health === "minor") add("vet", COSTS.minorInjury.label, COSTS.minorInjury[sp], COSTS.minorInjury.note);
  if (pet.health === "serious") add("vet", COSTS.seriousInjury.label, COSTS.seriousInjury[sp], COSTS.seriousInjury.note, true, { serious: true });
  const perDay = COSTS.dailyCare[sp][Math.min(3, Math.max(0, (pet.size || 2) - 1))] * n;
  const days = Math.max(1, Math.round(careDays));
  add("care", `Food & care: ${days} days x RM${perDay.toFixed(2)}`, perDay * days,
      "expected days in care within the first 100 days, from the wait model", false, { days, perDay });
  return { items, perDay, days, total: items.reduce((s, i) => s + i.amount, 0) };
}

/** Goal plausibility for the trust check: requested goal vs estimated need. */
export function goalCheck(requested, estimated, hasVetQuote) {
  const ratio = requested / Math.max(1, estimated);
  if (ratio <= 1.5) return { level: "ok", key: "g.ok", ratio, text: "Goal is in line with the estimated need." };
  if (hasVetQuote) return { level: "ok", key: "g.okQuote", ratio, text: "Goal is above the estimate but backed by an uploaded vet quote." };
  if (ratio <= 3) return { level: "review", key: "g.review", ratio, text: `Goal is ${ratio.toFixed(1)}x the estimated need: add a vet quote or it will be reviewed.` };
  return { level: "hold", key: "g.hold", ratio, text: `Goal is ${ratio.toFixed(1)}x the estimated need: held for review until a vet quote is added.` };
}
