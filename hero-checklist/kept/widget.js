// Hero checklist: today's missions with a power meter, and from 22:30 a night mode to add tomorrow's missions.
const POOL = ["ดื่มน้ำ 8 แก้ว", "ออกกำลังกาย", "อ่านหนังสือ", "ทานวิตามิน", "เดิน 8,000 ก้าว", "นอนก่อน 23:30", "นั่งสมาธิ", "จดรายจ่าย", "ทบทวนเป้าหมาย", "โทรหาครอบครัว"];
const START = [0, 1, 2, 3, 4, 5];
const NIGHT = (22 * 60 + 30) * 60000;   // 22:30

const DAY = 86400000;
const dayAt = (year, month, day) => Date.UTC(year, month - 1, day) / DAY;
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };
const dayOf = (when, zone) => {
  if (typeof when === "string" && /^\d{4}-\d{2}-\d{2}([T ][\d:.]+)?$/.test(when)) return dayAt(+when.slice(0, 4), +when.slice(5, 7), +when.slice(8, 10));
  if (typeof when === "number" && Math.abs(when) < 1e7) return when;
  const date = new Date(typeof when === "number" && when >= 1e9 && when < 4e9 ? when * 1000 : when ?? NaN), p = {};
  if (isNaN(date)) return NaN;
  for (const { type, value } of formatOf("en-US", { timeZone: zone, year: "numeric", month: "numeric", day: "numeric" }).formatToParts(date)) p[type] = +value;
  return dayAt(p.year, p.month, p.day);
};
const sayDay = (day, locale, options = { weekday: "short", month: "short", day: "numeric" }) => formatOf(locale, { ...options, timeZone: "UTC" }).format(new Date(day * DAY));
const msOfDay = (now, zone) => { const p = {}; for (const { type, value } of formatOf("en-US", { timeZone: zone, hour: "numeric", minute: "numeric", second: "numeric", hourCycle: "h23" }).formatToParts(new Date(now))) p[type] = +value; return ((p.hour % 24) * 3600 + p.minute * 60 + p.second) * 1000 + now % 1000; };

const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const dice = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const draw = (d, w, h, paint) => Path({ d, width: w, height: h, ...paint });
const burst = (n = 13, inner = 0.34, seed = 4) => { const r = dice(seed), d = [], m = Math.max(3, Math.min(48, Math.round(n))), k = Math.max(0.05, Math.min(0.45, inner));
  for (let i = 0; i < m * 2; i++) { const a = Math.PI * (i + (i % 2 ? 0 : (r() - 0.5) * 0.5)) / m - Math.PI / 2, q = i % 2 ? k * (0.92 + r() * 0.16) : 0.5 - r() * 0.09; d.push([i ? "L" : "M", 0.5 + Math.cos(a) * q, 0.5 + Math.sin(a) * q]); }
  return [...d, ["Z"]]; };
const outlined = (d, w, h, fill, edge, t = 3, ...kids) => ZStack({ width: w, height: h }, draw(d, w, h, { fill: edge }), draw(d, Math.max(1, w - t * 2), Math.max(1, h - t * 2), { fill }), kids);
const system = ({ ground = { light: "#FFFFFF", dark: "#1F1F1F" }, well = { light: "#F4F4F4", dark: "#2C2C2C" }, ink = { light: "#1A1A1A", dark: "#EFEFEF" }, gray = { light: "#1A1A1AB3", dark: "#EFEFEFB3" }, accent = ink, muted = { light: "#1A1A1A9E", dark: "#EFEFEF8C" } } = {}) => {
  const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: ink, lineLimit: 1, ...o }), pill = (label, color, { icon, font = 15, ...o }) => HStack({ spacing: 6, clip: "capsule", ...o }, icon ? Icon(icon, { font: 17, weight: "semibold", color }) : null, t(label, font, "semibold", { color, padding: { trailing: icon ? 4 : 0 } }));
  return { ground, well, ink, gray, accent, muted, t, second: (s, font = 15, o = {}) => t(s, font, "regular", { color: gray, ...o }),
    main: (label, action, args, o = {}) => Button({ action, args }, pill(label, ground, { height: 40, padding: { horizontal: 16 }, background: ink, ...o })),
    hero: (label, value, font = 34, o = {}) => VStack({ align: "leading", spacing: 2 }, t(label, 15, "regular", { color: gray }), t(value, font, "bold", { contentTransition: "numericText", accentable: true, ...o })),
    root: { containerBackground: { linear: [ground, ground] }, tint: accent, color: ink, lineGap: 3, padding: 4, ...FULL } }; };

const RED = "#E5262E", GOLD = "#F5C33B", INK = "#FFFFFF";
const DS = system({ ground: { light: "#141414", dark: "#0C0C0C" }, well: "#2A2A2A", ink: INK, gray: "#FFFFFFB8", muted: "#FFFFFF85", accent: GOLD });
const NS = system({ ground: { light: "#121A45", dark: "#0B1030" }, well: "#26306A", ink: INK, gray: "#FFFFFFB8", muted: "#FFFFFF85", accent: GOLD });
const LEFT = { maxWidth: "infinity", frameAlign: "leading" };
// Captain Volt: an original pixel hero, 10 x 12 cells, 2 steps of a walk.
const PAL = { h: "#3A2416", y: GOLD, w: "#FFFFFF", s: "#F2C9A0", g: "#22B573", p: "#8A5CFF", k: "#0E6B43" };
const BODY = ["...hhhh...", "..hhhhhh..", "..ywyywy..", "..ssssss..", ".pggggggp.", "pggyyyggp.", "psggyyggsp", "p.ggyygg.p", "p.kkkkkk.p"];
const LEGS = [["..gg..gg..", "..gg..gg..", ".kk....kk."], ["..gg.gg...", ".gg...gg..", "kk.....kk."]];
const SPRITE = LEGS.map(l => [...BODY, ...l].join("").split("").map(c => PAL[c] ?? null));
const sprite = (w, step, label) => Dots({ data: SPRITE[step % 2], columns: 10, gap: 0, shape: "square", width: w, height: w * 1.2, label });
const WORDS = ["POW!", "BAM!", "ZAP!"];
const mix = (a, b, k) => "#" + [1, 3, 5].map(i => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - k) + parseInt(b.slice(i, i + 2), 16) * k).toString(16).padStart(2, "0")).join("");

// The state of today, with the day rolled over if a new one has begun.
const view = ctx => {
  const s = ctx.state, day = dayOf(ctx.now, ctx.timeZone), fresh = s.day === day, ms = msOfDay(ctx.now, ctx.timeZone), night = ms >= NIGHT;
  const today = fresh ? s.today : (s.next ?? s.today), done = fresh ? s.done.filter(i => today.includes(i)) : [], next = fresh && s.next ? s.next : today;
  const since = ctx.now - ms + (night ? NIGHT : 0), plan = s.viewAt >= since ? s.viewPlan : night;
  return { day, today, done, next, night, plan, ms };
};
const settle = ctx => { const v = view(ctx), s = ctx.state; if (s.day !== v.day) { s.next = null; s.viewAt = 0; } s.day = v.day; s.today = v.today; s.done = v.done; return v; };
const logDay = (ctx, v) => { const log = { ...ctx.state.log, [v.day]: [ctx.state.done.length, v.today.length] }; ctx.state.log = Object.fromEntries(Object.entries(log).filter(([d]) => +d > v.day - 30)); };

widget = {
  layout: 2,
  initialState: { day: null, today: START, done: [], next: null, viewAt: 0, viewPlan: false, log: {} },
  refreshMinutes: 720,
  leftOut: { medium: ["setView"] },   // there the view turns by the clock: tomorrow's plan from 22:30
  actions: {
    toggle(ctx, a) { const v = settle(ctx), d = ctx.state.done; ctx.state.done = d.includes(a.id) ? d.filter(i => i !== a.id) : [...d, a.id]; logDay(ctx, v); },
    pick(ctx, a) { const v = settle(ctx), n = v.next; ctx.state.next = (n.includes(a.id) ? n.filter(i => i !== a.id) : [...n, a.id]).sort((x, y) => x - y); },
    setView(ctx, a) { settle(ctx); ctx.state.viewPlan = !!a.plan; ctx.state.viewAt = ctx.now; },
  },
  timeline(ctx) {
    const mid = ctx.now - msOfDay(ctx.now, ctx.timeZone);
    return [NIGHT, DAY, DAY + NIGHT, 2 * DAY, 2 * DAY + NIGHT, 3 * DAY].map(x => mid + x + 1000).filter(at => at > ctx.now).map(at => ({ at, state: {} }));
  },
  relevantNow(ctx) { return view(ctx).night; },
  render(ctx) {
    const v = view(ctx), f = ctx.family, H = ctx.height, W = ctx.width;
    const S = v.plan ? NS : DS, { t, second, main, hero } = S, root = { ...S.root, align: "leading", spacing: 0 };
    const total = v.today.length, did = v.done.length, left = total - did;
    const label = v.plan ? "แผนพรุ่งนี้" : "ภารกิจวันนี้";
    const value = v.plan ? v.next.length + " ภารกิจ" : !total ? "ว่าง" : left ? "เหลือ " + left : "ครบแล้ว!";
    const sub = v.plan ? (v.night ? "22:30 ได้เวลาเพิ่มเช็คลิสต์" : "เลือกภารกิจของพรุ่งนี้") : !total ? "เพิ่มภารกิจได้ตอน 22:30" : "ทำแล้ว " + did + " จาก " + total;
    // The motif: a power cell that charges with each done mission.
    const cells = v.plan ? POOL.length : Math.max(total, 1), lit = v.plan ? v.next.length : did;
    const meter = (w, h, vertical) => (vertical ? VStack : HStack)({ spacing: 3, width: w, height: h, label: "พลัง " + lit + " จาก " + cells },
      Array.from({ length: cells }, (_, k) => { const i = vertical ? cells - 1 - k : k, on = i < lit;
        return RoundedRectangle({ radius: 3, fill: on ? (v.plan ? mix("#7C8CFF", GOLD, i / Math.max(1, cells - 1)) : mix(RED, GOLD, i / Math.max(1, cells - 1))) : { color: INK, opacity: 0.15 } }); }));
    // The hero walks along the meter: 1 step for each done mission.
    const k = cells ? lit / cells : 0, step = lit, who = "กัปตันโวลต์ เดินไปแล้ว " + lit + " ก้าว จาก " + cells;
    const lane = (w, sw) => ZStack({ align: "bottomLeading", width: w, height: sw * 1.2 },
      VStack({ offset: { x: k * (w - sw), y: 0 }, animation: { curve: "bouncy", duration: 0.8, value: lit } }, sprite(sw, step, who)));
    const climb = (w, h, sw) => ZStack({ align: "bottom", width: w, height: h }, meter(16, h, true),
      VStack({ offset: { x: 0, y: -k * (h - sw * 1.2) }, animation: { curve: "bouncy", duration: 0.8, value: lit } }, sprite(sw, step, who)));
    const pop = s => !v.plan && did && left ? ZStack({ id: "pop" + did, transition: "scale", animation: { curve: "bouncy", duration: 0.6, value: did } },
      outlined(burst(12, 0.44, 3 + did), s, s, GOLD, RED, 4, Text(WORDS[(did - 1) % WORDS.length], { font: 15, weight: "heavy", color: "#141414", lineLimit: 1 }))) : badge(s);
    const badge = s => outlined(burst(12, 0.36, 5), s, s, v.plan ? GOLD : RED, v.plan ? "#FFFFFF" : GOLD, 3,
      Icon(v.plan ? "moon-stars" : !total || left ? "lightning" : "star", { style: "fill", font: s >= 56 ? 28 : 17, color: v.plan ? "#121A45" : "#FFFFFF", label: v.plan ? "โหมดกลางคืน" : left ? "พลังฮีโร่" : "ครบทุกภารกิจ" }));
    const fs = f === "medium" || f === "small" ? 13 : 15, lines = f === "small" ? { lineLimit: 2 } : {};
    const row = h => id => {
      const on = v.plan ? v.next.includes(id) : v.done.includes(id), name = POOL[id];
      const icon = Icon(on ? "check-circle" : v.plan ? "plus-circle" : "circle", { style: on ? "fill" : "regular", font: fs === 13 ? 17 : 20, color: on ? GOLD : { color: INK, opacity: 0.6 },
        label: (v.plan ? (on ? "อยู่ในแผน, " : "เพิ่ม, ") : (on ? "ทำแล้ว, " : "ยังไม่ทำ, ")) + name });
      return Button({ action: v.plan ? "pick" : "toggle", args: { id } }, HStack({ spacing: fs === 13 ? 8 : 12, height: h, maxWidth: "infinity" }, icon,
        on && !v.plan ? t(name, fs, "regular", { color: S.muted, ...LEFT, ...lines }) : t(name, fs, "semibold", { ...LEFT, ...lines })));
    };
    const ids = v.plan ? POOL.map((_, i) => i) : v.today;
    const swap = Button({ action: "setView", args: { plan: !v.plan } }, Icon(v.plan ? "sun" : "moon-stars", { label: v.plan ? "ดูภารกิจวันนี้" : "วางแผนพรุ่งนี้", font: 17, color: S.gray, width: 32, height: 32, frameAlign: "trailing" }));
    const head = v.plan ? "เพิ่มเช็คลิสต์พรุ่งนี้" : "ภารกิจ " + total + " ข้อ";
    const listBlock = (h, small) => !ids.length ? VStack({ ...FULL, spacing: 8 }, Icon("moon-stars", { font: 28, style: "duotone", color: INK, fill: GOLD }), second("วันนี้ยังไม่มีภารกิจ", 15), main("วางแผนพรุ่งนี้", "setView", { plan: true }, { height: 36, background: GOLD }))
      : ZStack({ align: "topTrailing", ...FULL }, List({ id: v.plan ? "plan" : "today", spacing: 0 }, Header({ height: 32, padding: { trailing: small ? 0 : 32 } }, t(small ? (v.plan ? "เพิ่ม" : "ภารกิจ") : head, 15, "semibold", { ...LEFT, minScale: 0.8 })), ids.map(row(h))), small ? null : swap);
    const history = (w, h) => { const days = Array.from({ length: 7 }, (_, i) => v.day - 6 + i), bw = Math.floor((w - 6 * 10) / 7);
      const full = days.filter(d => { const e = d === v.day ? [did, total] : ctx.state.log?.[d]; return e && e[1] && e[0] >= e[1]; }).length;
      return VStack({ align: "leading", spacing: 8, width: w }, t("7 วันล่าสุด", 15, "semibold"), ZStack({ label: "ทำครบ " + full + " จาก 7 วัน" }, HStack({ align: "bottom", spacing: 10 }, days.map(d => {
        const e = d === v.day ? [did, total] : ctx.state.log?.[d], k = e && e[1] ? e[0] / e[1] : 0;
        return VStack({ spacing: 6, width: bw }, ZStack({ align: "bottom", width: bw, height: h }, Capsule({ fill: k > 0 ? mix(RED, GOLD, k) : { color: INK, opacity: d === v.day ? 0.5 : 0.18 }, width: bw, height: Math.max(bw, k * h) })),
          t(sayDay(d, ctx.locale, { weekday: "narrow" }), 13, "regular", { color: d === v.day ? INK : S.muted, fixedSize: true })); })))); };

    if (f === "small") {
      if (v.plan) return VStack(root, List({ id: "plan", spacing: 0 }, Header({ height: 32 }, t("พรุ่งนี้", 15, "semibold", { ...LEFT, minScale: 0.8 })), ids.map(row(45))));
      const first = v.today.find(i => !v.done.includes(i));
      const BTN = { height: 36, padding: { horizontal: 12 }, background: GOLD, cornerRadius: 12, maxWidth: "infinity", margin: { horizontal: -4, bottom: -4 } };
      const act = first !== undefined ? Button({ action: "toggle", args: { id: first } }, HStack({ spacing: 6, ...BTN },
          Icon("circle", { font: 17, weight: "semibold", color: "#141414", label: "ยังไม่ทำ, " + POOL[first] }), t(POOL[first], 13, "semibold", { color: "#141414", lineLimit: 2, padding: { trailing: 4 }, ...LEFT })))
        : Button({ action: "setView", args: { plan: true } }, HStack({ spacing: 6, ...BTN }, Icon("moon-stars", { font: 17, color: "#141414" }), t("วางแผน", 13, "semibold", { color: "#141414", padding: { trailing: 4 }, ...LEFT })));
      return VStack(root, second(label, 13, { padding: { top: 3 } }),t(value, 28, "bold", { minScale: 0.7, accentable: true, contentTransition: "numericText" }), Spacer({ minLength: 2 }), VStack({ spacing: 2 }, lane(ctx.width - 40, 15), meter(ctx.width - 40, 6, false)), Spacer({ minLength: 2 }), act);
    }
    const top = VStack({ align: "leading", spacing: 4, padding: { top: 4 } }, hero(label, value, 34, { minScale: 0.8 }), second(sub, 15));
    if (f === "medium") return HStack({ ...root, align: "top", spacing: 16 },
      VStack({ align: "leading", spacing: 0, width: 120, maxHeight: "infinity" },
        HStack({ spacing: 8 }, badge(32), second(v.plan ? "พรุ่งนี้" : "วันนี้", 15)), Spacer({ minLength: 0 }),
        t(v.plan ? v.next.length + " ภารกิจ" : value, 28, "bold", { minScale: 0.7, accentable: true, contentTransition: "numericText" }),
        VStack({ height: 18, frameAlign: "bottom" }, meter(120, 10, false))),
      VStack({ ...FULL, margin: { vertical: -4 } }, listBlock((H - 64) / 3, true)));
    if (f === "extraWide") {
      const cw = (W - 40 - 32) / 2;
      return HStack({ ...root, align: "top", spacing: 32 },
        VStack({ align: "leading", spacing: 16, width: cw, maxHeight: "infinity" }, HStack({ align: "top" }, top, Spacer({ minLength: 0 }), pop(64)), VStack({ spacing: 4 }, lane(cw, 24), meter(cw, 16, false)), Spacer({ minLength: 0 }), history(cw, 88)),
        VStack({ ...FULL, margin: { vertical: -4 } }, listBlock(Math.min(48, (H - 36) / Math.max(5, Math.min(ids.length, 7))))));
    }
    const xl = f === "extraLarge", headH = 90, histH = xl ? 150 : 0, rowH = Math.min(48, (H - 40 - headH - histH - 32) / Math.max(5, Math.min(ids.length, 6)));
    return HStack({ ...root, align: "top", spacing: 16 },
      VStack({ align: "leading", spacing: 0, ...FULL },
        HStack({ align: "top", height: headH, frameAlign: "top" }, top, Spacer({ minLength: 0 }), pop(64)),
        VStack({ ...FULL, margin: { bottom: xl ? 0 : -4 } }, listBlock(rowH)),
        xl ? VStack({ height: histH, frameAlign: "bottomLeading", ...LEFT }, history(W - 82, 80)) : null),
      climb(24, H - 40, 20));
  },
  extraWide: ctx => widget.render(ctx),
  lockScreen: {
    circular: ctx => { const v = view(ctx), n = v.today.length, d = v.done.length;
      return v.plan ? VStack({ spacing: 0 }, Icon("moon-stars", { font: 17, style: "fill", label: "วางแผนพรุ่งนี้" }), Text(String(v.next.length), { font: 20, weight: "bold", lineLimit: 1, minScale: 0.6 }))
        : Gauge({ value: d, max: Math.max(n, 1), valueLabel: d + "/" + n, label: "ภารกิจ", style: "circularCapacity" }); },
    rectangular: ctx => { const v = view(ctx), n = v.today.length, d = v.done.length;
      return VStack({ align: "leading", spacing: 0, maxWidth: "infinity", frameAlign: "leading" },
        Text(v.plan ? "แผนพรุ่งนี้" : "ภารกิจวันนี้", { font: 15, weight: "semibold", lineLimit: 1 }),
        Text(v.plan ? v.next.length + " ภารกิจ" : n && !(n - d) ? "ครบแล้ว!" : "เหลือ " + (n - d) + " จาก " + n, { font: 15, lineLimit: 1, minScale: 0.6 }),
        v.plan ? Progress({ value: v.next.length, total: POOL.length }) : Progress({ value: d, total: Math.max(n, 1) })); },
    inline: ctx => { const v = view(ctx), n = v.today.length, d = v.done.length;
      return Text(v.plan ? "เพิ่มเช็คลิสต์พรุ่งนี้" : n && !(n - d) ? "ภารกิจครบแล้ว!" : "ภารกิจ เหลือ " + (n - d) + " จาก " + n); },
  },
};
