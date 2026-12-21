// Mock backend. In production these calls map to PetFinder.my's own API and database; in this demo
// everything is kept in the browser's localStorage so judges can test without accounts.
// All animals, rescuers, donors and sponsors here are invented. Payments are simulated.

const KEY = "untilhome.v2";
const DAY = 86400000;

const DEMO = [
  { id: "milo", name: "Milo", type: "cat", ageMonths: 14, gender: 1, breed1: 266, colors: [2], size: 2, fur: 1, vaccinated: "no", dewormed: "yes", sterilised: "no", health: "healthy", quantity: 1, fee: 0, state: 41326, photos: 2, story: "Found under a car at a petrol station in Shah Alam. Gentle, loves chin scratches, a bit shy with dogs.", rescuer: "r_aisyah", daysListed: 34 },
  { id: "bobo", name: "Bobo", type: "dog", ageMonths: 48, gender: 1, breed1: 307, colors: [1, 7], size: 2, fur: 1, vaccinated: "yes", dewormed: "yes", sterilised: "no", health: "minor", quantity: 1, fee: 0, state: 41401, photos: 3, story: "Street dog with a healing leg wound. Calm on the leash and good with children.", rescuer: "r_kenneth", daysListed: 71 },
  { id: "lulu", name: "Lulu", type: "cat", ageMonths: 3, gender: 2, breed1: 266, colors: [6], size: 1, fur: 1, vaccinated: "no", dewormed: "no", sterilised: "no", health: "healthy", quantity: 1, fee: 0, state: 41326, photos: 4, story: "Playful kitten rescued from a drain with her siblings. Litter trained.", rescuer: "r_aisyah", daysListed: 5 },
  { id: "kopi", name: "Kopi", type: "dog", ageMonths: 3, gender: 2, breed1: 307, colors: [1, 2, 7], size: 2, fur: 1, vaccinated: "yes", dewormed: "yes", sterilised: "no", health: "healthy", quantity: 1, fee: 50, state: 41326, photos: 5, story: "Friendly puppy who loves car rides and belly rubs. First vaccination done.", rescuer: "r_shelter", daysListed: 12 },
  { id: "hitam", name: "Hitam", type: "cat", ageMonths: 36, gender: 1, breed1: 266, colors: [1], size: 2, fur: 1, vaccinated: "unsure", dewormed: "unsure", sterilised: "no", health: "healthy", quantity: 1, fee: 0, state: 41336, photos: 1, story: "All-black adult cat, very affectionate once he knows you. Has been waiting a long time.", rescuer: "r_kenneth", daysListed: 120 },
  { id: "putih", name: "Putih", type: "dog", ageMonths: 24, gender: 2, breed1: 307, colors: [7], size: 3, fur: 3, vaccinated: "no", dewormed: "no", sterilised: "no", health: "healthy", quantity: 1, fee: 0, state: 41336, photos: 2, story: "Shy but sweet. Was living at a construction site; slowly learning to trust people.", rescuer: "r_shelter", daysListed: 48 },
  { id: "kelabu", name: "Kelabu", type: "cat", ageMonths: 60, gender: 1, breed1: 266, colors: [6], size: 2, fur: 1, vaccinated: "no", dewormed: "no", sterilised: "yes", health: "healthy", quantity: 1, fee: 0, state: 41327, photos: 1, story: "Senior grey cat surrendered when his owner moved overseas. Sleeps most of the day; perfect flat companion.", rescuer: "r_mei", daysListed: 95 },
  { id: "harimau", name: "Harimau", type: "cat", ageMonths: 7, gender: 1, breed1: 266, colors: [2, 3], size: 2, fur: 1, vaccinated: "yes", dewormed: "yes", sterilised: "no", health: "healthy", quantity: 1, fee: 0, state: 41401, photos: 3, story: "Curious young tabby who follows you from room to room. Gets along with other cats.", rescuer: "r_shelter", daysListed: 9 },
  { id: "mochi", name: "Mochi", type: "cat", ageMonths: 30, gender: 2, breed1: 266, colors: [2, 5], size: 2, fur: 1, vaccinated: "yes", dewormed: "yes", sterilised: "yes", health: "healthy", quantity: 1, fee: 0, state: 41327, photos: 2, story: "Talkative and loving. Found in a market car park, now fully vetted.", rescuer: "r_mei", daysListed: 22 },
  { id: "coco", name: "Coco", type: "dog", ageMonths: 18, gender: 2, breed1: 307, colors: [3, 7], size: 2, fur: 1, vaccinated: "yes", dewormed: "yes", sterilised: "yes", health: "healthy", quantity: 1, fee: 100, state: 41326, photos: 6, story: "Smart and gentle, already knows sit and paw. Spayed and vaccinated.", rescuer: "r_shelter", daysListed: 6 },
  { id: "rocky", name: "Rocky", type: "dog", ageMonths: 72, gender: 1, breed1: 307, colors: [2], size: 3, fur: 1, vaccinated: "no", dewormed: "yes", sterilised: "no", health: "minor", quantity: 1, fee: 0, state: 41330, photos: 1, story: "Big softie with skin problems from life on the street. Needs a patient family with a yard.", rescuer: "r_kenneth", daysListed: 140 },
  { id: "bean", name: "Bean", type: "dog", ageMonths: 10, gender: 1, breed1: 307, colors: [1, 2], size: 1, fur: 1, vaccinated: "no", dewormed: "no", sterilised: "no", health: "healthy", quantity: 1, fee: 0, state: 41330, photos: 2, story: "Small, energetic and very loyal. Rescued from a drain after heavy rain.", rescuer: "r_mei", daysListed: 17 },
  { id: "tompok", name: "Tompok", type: "dog", ageMonths: 96, gender: 1, breed1: 307, colors: [1, 7], size: 3, fur: 1, vaccinated: "no", dewormed: "no", sterilised: "no", health: "serious", quantity: 1, fee: 0, state: 41342, photos: 1, story: "Old spotted boy hit by a motorcycle; needs surgery on his hind leg. Still wags at everyone.", rescuer: "r_kenneth", daysListed: 60 },
  { id: "salji", name: "Salji", type: "cat", ageMonths: 20, gender: 2, breed1: 264, colors: [5, 7], size: 2, fur: 3, vaccinated: "no", dewormed: "yes", sterilised: "no", health: "healthy", quantity: 1, fee: 0, state: 41324, photos: 2, story: "Long-haired beauty with blue eyes. Needs daily brushing and a calm home.", rescuer: "r_aisyah", daysListed: 28 },
  { id: "bella", name: "Bella", type: "dog", ageMonths: 84, gender: 2, breed1: 307, colors: [1, 7], size: 2, fur: 2, vaccinated: "yes", dewormed: "no", sterilised: "no", health: "healthy", quantity: 1, fee: 0, state: 41332, photos: 2, story: "Senior girl left at a vet clinic. Housetrained and quiet; loves short walks.", rescuer: "r_mei", daysListed: 83 },
].map(d => ({ ...d, photo: `assets/demo/${d.id}.jpg` }));

const RESCUERS = {
  r_aisyah: { id: "r_aisyah", name: "Aisyah (individual rescuer)", listings: 3, verified: true },
  r_kenneth: { id: "r_kenneth", name: "Kenneth (individual rescuer)", listings: 9, verified: true },
  r_mei: { id: "r_mei", name: "Mei Ling (individual rescuer)", listings: 14, verified: true },
  r_shelter: { id: "r_shelter", name: "Happy Tails Shelter (demo)", listings: 120, verified: true },
};

const SPONSORS = [
  { id: "s_kibble", name: "KibbleCo (invented sponsor)", pool: 2000, used: 0, ratio: 1, rule: "Matches gifts 1:1, prioritising animals predicted to wait longest" },
];

function fresh() {
  const now = Date.now();
  return {
    version: 1,
    rescuers: RESCUERS,
    sponsors: SPONSORS,
    campaigns: DEMO.map(d => ({ ...d, demo: true, createdAt: now - d.daysListed * DAY, status: "live",
      gifts: [], claimedDays: [], fundedItems: [], adoptedAt: null })),
    events: [],          // audit log: gifts, blocked attempts, trust flags
    tips: 0,             // optional tips to PetFinder.my
  };
}

let db = null;
export function load() {
  if (db) return db;
  try { db = JSON.parse(localStorage.getItem(KEY)) || fresh(); } catch { db = fresh(); }
  return db;
}
export function save() { localStorage.setItem(KEY, JSON.stringify(db, (k, v) => (k.startsWith("_") ? undefined : v))); }
export function reset() { db = fresh(); save(); return db; }

export const campaigns = () => load().campaigns;
export const campaign = id => load().campaigns.find(c => c.id === id);
export const rescuer = id => load().rescuers[id];
export function addCampaign(c) { load().campaigns.unshift(c); save(); }
export function logEvent(e) { load().events.unshift({ at: Date.now(), ...e }); save(); }
export const daysWaiting = c => Math.max(0, Math.floor(((c.adoptedAt || Date.now()) - c.createdAt) / DAY));
export const raised = c => c.gifts.reduce((s, g) => s + g.amount + (g.matched || 0), 0);
