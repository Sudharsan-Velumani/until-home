# Until Home: how PetFinder.my would run it

Draft operating plan. Items marked **(to confirm)** need PetFinder.my's or a lawyer's input; we could not verify them.

## 1. Where it lives
- An add-on to existing PetFinder.my listings: a "Sponsor my care" panel on the listing page and a "Start a care campaign"
  button for the rescuer. It reuses the listing's fields and photos, so rescuers type nothing new.
- All three models run in the visitor's browser. The server only stores campaign records, gifts and receipts.
- Photo analysis runs once, when the rescuer creates the campaign. The results (appeal, quality flags, hash,
  embedding) are stored with the campaign, so donors never download the 19 MB photo model.

## 2. Campaign life cycle
| Step | Who | What happens | Time |
|---|---|---|---|
| Create | Rescuer | Photos are checked in the browser. The app predicts the wait, builds the budget and runs the trust check | 3 min |
| Automatic checks | System | Reused photo (hash distance ≤ 4 or embedding cosine ≥ 0.85): **hold**. Goal > 3x the estimate without a vet quote: **hold**. Goal 1.5-3x: **review**. Species mismatch: **review** | instant |
| Review | PetFinder.my staff | Held or review campaigns go to a queue with the evidence (matching photo side by side, goal vs estimate). Approve or reject | 5 min each; target 1 working day |
| Live | Donors | Sponsor days, items or any amount. Matching goes to animals with P(wait > 100 days) ≥ 0.3 | |
| Payout | Staff + system | Vet items: paid **directly to the clinic** against its invoice, so money for medical care cannot be diverted. Food and care: paid to the rescuer every two weeks after a photo check-in | 3 min per campaign |
| Adopted | Rescuer marks it; adopter confirms | Monthly gifts stop automatically. Donors get a "gone home" photo. Unspent money goes to the same rescuer's next animal or the general pool, as shown at checkout | |

## 3. Fraud and abuse controls
- **Fake appeals:** duplicate-photo search across all campaigns and listings (1.8% of PetFinder pets shared an identical
  photo with another rescuer). Verified-rescuer badge after first successful payout. Payouts to clinics for vet items.
- **Card testing:** minimum gift RM5, at most 3 attempts per minute and 3 declines per hour per device, at most 5 gifts per
  campaign per hour per device. Production adds the payment provider's own fraud screening.
- **Inflated goals:** the goal check compares the request with the itemised estimate built from public clinic prices.
- **Model errors:** predictions are shown as probabilities with a link to how they are made. Staff can override the
  matching flag. The model is retrained every 6 months on new listings and checked for calibration before release.

## 4. Measuring whether it works (built into the rollout)
Observational data cannot show that sponsorship *causes* faster adoption or better care. So the rollout itself is the experiment:
1. **Randomised matching.** Among eligible campaigns (P(long) ≥ 0.3), randomly give half the sponsor match for the first 4 weeks
   and half later. Compare money raised, care funded and days to adoption. Same idea as Karlan & List (2007), who
   measured matching by randomising it.
2. **Photo-coach A/B test.** Show photo tips to a random half of new listings. Measure cover appeal and time to adoption.
3. **Monitored metrics:** share of match money reaching animals that wait 100+ days (replay estimate: 75% vs 33% at random),
   review-queue time, payout time, fraud rate, cost per RM raised.

## 5. Money and compliance
- Payment provider with FPX and cards (for example Billplz or Stripe). Fees are shown to the donor at checkout.
- **(to confirm)** Whether collecting donations for third-party rescuers needs a licence or a registered charity partner in
  Malaysia, and how SST applies to optional tips.
- Personal data (rescuer contacts, donor emails) is handled under Malaysia's Personal Data Protection Act 2010.
  Photos and listing text are analysed in the browser and never sent to a third party.

## 6. People and cost
About 3.5 staff-minutes per campaign (review share 10% x 5 min + 3 min payout check). At 20 campaigns per 1,000 users
that is 70 minutes. The full cost model is on the app's Costs page: about RM42 per 1,000 users against about RM480 raised,
with every assumption editable.
