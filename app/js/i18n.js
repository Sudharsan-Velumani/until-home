import { W } from "./i18n_wizard.js?v=297d19f6";
// UI text for donors and rescuers in English, Bahasa Melayu and Simplified Chinese, Malaysia's main languages.
// (Listing text itself is mostly English: about 1% of training descriptions contain Chinese characters and about 3%
// common Malay words.) Staff pages stay in English.
// Translations are first drafts and should be reviewed by native speakers before launch.
const D = {
  en: {
    "nav.animals": "Animals", "nav.new": "Start a campaign", "nav.admin": "Trust & safety", "nav.how": "How it works", "nav.costs": "Costs",
    banner: "Demo for the PetFinder.my AI Fur Good hackathon. Animals, rescuers and sponsors are invented; payments are simulated and nothing is charged.",
    "home.h1": "Every day they wait costs their rescuer money",
    "home.lead": "Sponsor the care of a rescue animal until it finds a home: a day of food, a missing vaccination, sterilisation. Our models predict how long each animal is likely to wait, so help goes first to those who will wait longest.",
    "home.match": "<b>{sp}</b> doubles gifts to animals likely to wait more than 100 days: <b>{left}</b> of {pool} left.",
    invented: "(Invented sponsor.)", loading: "Loading predictions...",
    "badge.adopted": "Adopted!", "badge.review": "In review", "badge.long": "Likely long wait", "badge.waiting": "Waiting",
    cat: "Cat", dog: "Dog", months: "{n} months", waitingDays: "waiting {n} days", ofBudget: "<b>{raised}</b> of {goal} care budget",
    female: "Female", male: "Male", vacc: "Vaccinated: {v}", dew: "Dewormed: {v}", ster: "Sterilised: {v}",
    yes: "yes", no: "no", unsure: "not sure",
    listedBy: "Listed by {name}", verified: "· ✔ verified rescuer", funds: "Funds are released to the rescuer against vet receipts (simulated).",
    daysWaiting: "days waiting", ofRaised: "of {goal} raised", inReview: "This campaign is being checked by PetFinder.my before it can take gifts.",
    howLong: "How long {name} may wait",
    likelyLine: "Most likely adopted <b>{likely}</b>. Chance of still waiting after 100 days: <b>{p}</b>, higher than about {pc}% of PetFinder listings.",
    appeal: "Cover photo appeal: {n}/100.", howLink: "How we predict this", doubled: "🤝 Gifts to {name} are doubled while the sponsor pool lasts.",
    budgetH: "{name}'s care budget", funded: "Funded", fund: "Fund", total: "Total",
    feed: "Feed {name} for a day ({amt} each)", sponsorSel: "Sponsor selected days", sponsorN: "Sponsor {n} day(s): {amt}", giveAny: "Give any amount",
    giftsSoFar: "{n} gift(s) so far. Monthly sponsors stop paying automatically when {name} is adopted.",
    buckets: ["Same day", "1-7 days", "8-30 days", "31-90 days", "100+ days"],
    likely: ["the same day", "within a week", "within a month", "within 3 months", "after more than 100 days"],
    "it.vaccination": "Core vaccination ({d} {dw})", "it.deworming": "Deworming", "it.sterilisation": "Sterilisation", later: " (when old enough)",
    "it.vetminor": "Vet check & treatment (minor injury)", "it.vetserious": "Vet treatment (serious injury)", "it.care": "Food & care: {days} days x {pd}",
    "nt.vaccination": "SPCA Selangor / DVS clinic price, per dose", "nt.deworming": "one tablet course",
    "nt.sterilisation": "subsidised clinic price; dog estimate is higher", "nt.vetminor": "estimate; replace with the vet's quote",
    "nt.vetserious": "placeholder; a vet quote is required", "nt.care": "expected days in care within the first 100 days, from the wait model",
    support: "Support {name}", kindDay: "{n} day(s) of food and care", kindItem: "Fund this specific need", kindGeneral: "A gift towards the care budget",
    monthly: "Give this every month until {name} is adopted", matched: "Matched by the sponsor: {name} receives {amt}.",
    tip: "Optional tip to keep PetFinder.my running:", noTip: "No tip", pay: "Pay {amt} (simulated FPX)", cancel: "Cancel",
    simulated: "Simulated payment: no money moves and no card details are asked for.", thanks: "Thank you! 🐾",
    received: "{name} received {amt}", inclMatch: " including the sponsor match", monthlyStops: "Your monthly gift stops automatically when {name} is adopted.",
    update: "You'll get an update with a photo when {name} goes home.", done: "Done", amountAria: "Amount in RM",
  },
  ms: {
    "nav.animals": "Haiwan", "nav.new": "Mulakan kempen", "nav.admin": "Keselamatan", "nav.how": "Cara ia berfungsi", "nav.costs": "Kos",
    banner: "Demo untuk hackathon PetFinder.my AI Fur Good. Haiwan, penyelamat dan penaja adalah rekaan; pembayaran disimulasikan dan tiada wang dicaj.",
    "home.h1": "Setiap hari mereka menunggu, penyelamat menanggung kos",
    "home.lead": "Taja penjagaan haiwan terbiar sehingga ia mendapat rumah: makanan sehari, vaksin yang belum diberi, pemandulan. Model kami meramal berapa lama setiap haiwan mungkin menunggu, supaya bantuan sampai dahulu kepada yang paling lama menunggu.",
    "home.match": "<b>{sp}</b> menggandakan sumbangan kepada haiwan yang mungkin menunggu lebih 100 hari: baki <b>{left}</b> daripada {pool}.",
    invented: "(Penaja rekaan.)", loading: "Memuatkan ramalan...",
    "badge.adopted": "Sudah diambil!", "badge.review": "Dalam semakan", "badge.long": "Mungkin lama menunggu", "badge.waiting": "Menunggu",
    cat: "Kucing", dog: "Anjing", months: "{n} bulan", waitingDays: "menunggu {n} hari", ofBudget: "<b>{raised}</b> daripada bajet penjagaan {goal}",
    female: "Betina", male: "Jantan", vacc: "Vaksin: {v}", dew: "Ubat cacing: {v}", ster: "Dimandulkan: {v}",
    yes: "ya", no: "tidak", unsure: "tidak pasti",
    listedBy: "Disenaraikan oleh {name}", verified: "· ✔ penyelamat disahkan", funds: "Dana diberikan kepada penyelamat berdasarkan resit doktor haiwan (simulasi).",
    daysWaiting: "hari menunggu", ofRaised: "daripada {goal} terkumpul", inReview: "Kempen ini sedang disemak oleh PetFinder.my sebelum boleh menerima sumbangan.",
    howLong: "Berapa lama {name} mungkin menunggu",
    likelyLine: "Paling mungkin diambil <b>{likely}</b>. Peluang masih menunggu selepas 100 hari: <b>{p}</b>, lebih tinggi daripada kira-kira {pc}% senarai PetFinder.",
    appeal: "Daya tarikan foto utama: {n}/100.", howLink: "Cara kami meramal", doubled: "🤝 Sumbangan kepada {name} digandakan selagi dana penaja masih ada.",
    budgetH: "Bajet penjagaan {name}", funded: "Ditaja", fund: "Taja", total: "Jumlah",
    feed: "Beri {name} makan untuk sehari ({amt} sehari)", sponsorSel: "Taja hari yang dipilih", sponsorN: "Taja {n} hari: {amt}", giveAny: "Beri sebarang jumlah",
    giftsSoFar: "{n} sumbangan setakat ini. Penaja bulanan berhenti membayar secara automatik apabila {name} diambil.",
    buckets: ["Hari yang sama", "1-7 hari", "8-30 hari", "31-90 hari", "100+ hari"],
    likely: ["pada hari yang sama", "dalam seminggu", "dalam sebulan", "dalam 3 bulan", "selepas lebih 100 hari"],
    "it.vaccination": "Vaksin teras ({d} dos)", "it.deworming": "Ubat cacing", "it.sterilisation": "Pemandulan", later: " (apabila cukup umur)",
    "it.vetminor": "Pemeriksaan & rawatan doktor haiwan (kecederaan kecil)", "it.vetserious": "Rawatan doktor haiwan (kecederaan serius)",
    "it.care": "Makanan & penjagaan: {days} hari x {pd}",
    "nt.vaccination": "harga klinik SPCA Selangor / DVS, setiap dos", "nt.deworming": "satu kursus tablet",
    "nt.sterilisation": "harga klinik bersubsidi; anggaran anjing lebih tinggi", "nt.vetminor": "anggaran; gantikan dengan sebut harga doktor haiwan",
    "nt.vetserious": "anggaran sahaja; sebut harga doktor haiwan diperlukan", "nt.care": "jangkaan hari dalam jagaan dalam 100 hari pertama, daripada model ramalan",
    support: "Sokong {name}", kindDay: "{n} hari makanan dan penjagaan", kindItem: "Taja keperluan ini", kindGeneral: "Sumbangan untuk bajet penjagaan",
    monthly: "Beri jumlah ini setiap bulan sehingga {name} diambil", matched: "Dipadankan oleh penaja: {name} menerima {amt}.",
    tip: "Tip pilihan untuk menyokong PetFinder.my:", noTip: "Tiada tip", pay: "Bayar {amt} (FPX simulasi)", cancel: "Batal",
    simulated: "Pembayaran simulasi: tiada wang berpindah dan tiada butiran kad diminta.", thanks: "Terima kasih! 🐾",
    received: "{name} menerima {amt}", inclMatch: " termasuk padanan penaja", monthlyStops: "Sumbangan bulanan anda berhenti secara automatik apabila {name} diambil.",
    update: "Anda akan menerima berita bersama foto apabila {name} pulang ke rumah baharu.", done: "Selesai", amountAria: "Jumlah dalam RM",
  },
  zh: {
    "nav.animals": "动物", "nav.new": "发起募捐", "nav.admin": "信任与安全", "nav.how": "运作方式", "nav.costs": "成本",
    banner: "PetFinder.my AI Fur Good 黑客松演示。动物、救援者和赞助商均为虚构；付款为模拟，不会扣款。",
    "home.h1": "它们每多等一天，救援者就多付一天的钱",
    "home.lead": "资助流浪动物的照顾费用，直到它找到家：一天的食物、还没打的疫苗、绝育手术。我们的模型预测每只动物可能要等多久，让帮助先到达等得最久的动物。",
    "home.match": "<b>{sp}</b> 为可能等待超过100天的动物提供一比一配捐：剩余 <b>{left}</b>（共 {pool}）。",
    invented: "（虚构赞助商）", loading: "正在加载预测……",
    "badge.adopted": "已被领养！", "badge.review": "审核中", "badge.long": "可能久等", "badge.waiting": "等待中",
    cat: "猫", dog: "狗", months: "{n}个月", waitingDays: "已等待{n}天", ofBudget: "已筹 <b>{raised}</b>，照顾预算 {goal}",
    female: "母", male: "公", vacc: "疫苗：{v}", dew: "驱虫：{v}", ster: "绝育：{v}",
    yes: "是", no: "否", unsure: "不确定",
    listedBy: "发布者：{name}", verified: "· ✔ 已认证救援者", funds: "款项凭兽医收据拨给救援者（模拟）。",
    daysWaiting: "天等待", ofRaised: "已筹（目标 {goal}）", inReview: "此募捐正在由 PetFinder.my 审核，通过后才能接受捐款。",
    howLong: "{name}可能要等多久",
    likelyLine: "最可能的领养时间：<b>{likely}</b>。100天后仍未被领养的概率：<b>{p}</b>，高于约 {pc}% 的 PetFinder 刊登。",
    appeal: "封面照片吸引力：{n}/100。", howLink: "我们如何预测", doubled: "🤝 配捐资金用完前，捐给{name}的款项将翻倍。",
    budgetH: "{name}的照顾预算", funded: "已资助", fund: "资助", total: "合计",
    feed: "资助{name}一天的伙食（每天 {amt}）", sponsorSel: "资助所选日期", sponsorN: "资助{n}天：{amt}", giveAny: "自定金额捐款",
    giftsSoFar: "目前已有{n}笔捐款。{name}被领养后，每月捐款将自动停止。",
    buckets: ["当天", "1-7天", "8-30天", "31-90天", "100天以上"],
    likely: ["当天", "一周内", "一个月内", "三个月内", "超过100天"],
    "it.vaccination": "核心疫苗（{d}剂）", "it.deworming": "驱虫", "it.sterilisation": "绝育", later: "（到适龄时）",
    "it.vetminor": "兽医检查与治疗（轻伤）", "it.vetserious": "兽医治疗（重伤）", "it.care": "食物与照顾：{days}天 x {pd}",
    "nt.vaccination": "SPCA Selangor / DVS 诊所价格，每剂", "nt.deworming": "一个疗程的药片",
    "nt.sterilisation": "补贴诊所价格；狗的估价较高", "nt.vetminor": "估价；请换成兽医报价",
    "nt.vetserious": "仅为估价；需要兽医报价", "nt.care": "根据等待模型，前100天内预计需要照顾的天数",
    support: "支持{name}", kindDay: "{n}天的食物与照顾", kindItem: "资助这项需要", kindGeneral: "捐给照顾预算",
    monthly: "在{name}被领养前每月捐这个金额", matched: "赞助商配捐：{name}将收到 {amt}。",
    tip: "可选：给 PetFinder.my 的小费，支持平台运作：", noTip: "不给小费", pay: "支付 {amt}（模拟 FPX）", cancel: "取消",
    simulated: "模拟付款：不会转账，也不会要求提供银行卡资料。", thanks: "谢谢！🐾",
    received: "{name}收到了 {amt}", inclMatch: "（含赞助商配捐）", monthlyStops: "{name}被领养后，你的每月捐款将自动停止。",
    update: "{name}回家时，你会收到附照片的近况。", done: "完成", amountAria: "金额（RM）",
  },
};
for (const l of Object.keys(W)) Object.assign(D[l], W[l]);
export const LANGS = [["en", "English"], ["ms", "Bahasa Melayu"], ["zh", "中文"]];
let lang = localStorage.getItem("untilhome.lang") || (navigator.language || "en").slice(0, 2);
if (!D[lang]) lang = "en";
export const getLang = () => lang;
export function setLang(l) { if (D[l]) { lang = l; localStorage.setItem("untilhome.lang", l); } }
export function t(key, vars = {}) {
  const s = D[lang][key] ?? D.en[key] ?? key;
  return typeof s === "string" ? s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "") : s;
}
/** English text (for the staff review queue, which stays in English). */
export function tEn(key, vars = {}) {
  const s = D.en[key] ?? key;
  return typeof s === "string" ? s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "") : s;
}
/** Translated label and note for a care-budget item (see budget.js meta). */
export function itemText(it, fmtRM) {
  const k = it.key === "vet" ? (it.meta.serious ? "vetserious" : "vetminor") : it.key;
  let label = t("it." + k, { d: it.meta.doses, dw: it.meta.doses > 1 ? "doses" : "dose", days: it.meta.days, pd: it.meta.perDay != null ? fmtRM(it.meta.perDay) : "" });
  if (it.meta.n > 1 && it.key !== "care") label += ` x ${it.meta.n}`;
  if (it.meta.later) label += t("later");
  return { label, note: t("nt." + k) };
}
