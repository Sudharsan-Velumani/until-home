// Listing form -> wait-model feature vector. Mirrors base_features() in wait_model.py exactly
// (checked by tests/features_parity.mjs). Codes follow the PetFinder.my listing schema.

const GENERIC = /^(no name|none|nil|puppy|puppies|kitten|kittens|kitty|cat|dog|baby|unknown|-|\.)?$/i;
const CJK = /[一-鿿]/;
const YNU = { yes: 1, no: 2, unsure: 3 };
const HEALTH = { healthy: 1, minor: 2, serious: 3 };
export const MIXED_BREED = 307;

/** form: {type:'dog'|'cat', name, ageMonths, breed1, breed2, gender:1|2|3, colors:[ids], size:1-4 (0 unknown),
 *  fur:1-3 (0 unknown), vaccinated, dewormed, sterilised:'yes'|'no'|'unsure', health:'healthy'|'minor'|'serious',
 *  quantity, fee, state, videos, photos, description, rescuerListings} */
export function encode(form, featureNames) {
  const desc = form.description || "";
  const colors = (form.colors || []).filter(c => c > 0);
  const b1 = +form.breed1 || 0, b2 = +form.breed2 || 0;
  const f = {
    type: form.type === "cat" ? 2 : 1,
    age: +form.ageMonths || 0,
    breed1: b1,
    mixed: (b1 === MIXED_BREED || (b2 !== 0 && b2 !== b1)) ? 1 : 0,
    gender: +form.gender || 1,
    color1: colors[0] || 0,
    n_colors: Math.min(3, colors.length),
    maturity: +form.size || 0,
    fur: +form.fur || 0,
    vacc: YNU[form.vaccinated] || 3,
    dewormed: YNU[form.dewormed] || 3,
    sterilized: YNU[form.sterilised] || 3,
    health: HEALTH[form.health] || 1,
    quantity: Math.max(1, +form.quantity || 1),
    fee: +form.fee || 0,
    state: +form.state || 0,
    videos: +form.videos || 0,
    photos: +form.photos || 0,
    desc_len: [...desc].length,
    desc_words: desc.split(/\s+/).filter(Boolean).length,
    desc_cjk: CJK.test(desc) ? 1 : 0,
    named: GENERIC.test((form.name || "").trim()) ? 0 : 1,
    rescuer_listings: Math.max(1, +form.rescuerListings || 1),
  };
  return featureNames.map(n => {
    if (!(n in f) && !(n in (form.extra || {}))) throw new Error("unknown feature " + n);
    return n in f ? f[n] : form.extra[n];
  });
}
