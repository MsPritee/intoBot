// Telegram -> GitHub bridge for the Instagram studio bot (v5).
// Worker settings (Settings > Variables and Secrets):
//   TELEGRAM_BOT_TOKEN (secret), TELEGRAM_CHAT_ID, WEBHOOK_SECRET (secret),
//   GH_PAT (secret), GH_REPO ("yourname/yourrepo"), GH_BRANCH ("main"), GH_WORKFLOW (optional, default "post.yml")
// Also serves /media/<file> (reel videos + images from the repo) with the headers Instagram needs.

const NAME_RE = /^[a-z0-9_]{1,14}$/;
const FMT = { i: ["image", "🖼 Image"], c: ["carousel", "🎞 Carousel"], r: ["reel", "🎬 Reel"] };
const FMT_LETTER = { image: "i", carousel: "c", reel: "r" };
const TEMPLATES = {
  i: ["headline", "center", "split", "card", "minimal", "code"],
  c: ["headline", "center", "split", "card", "minimal", "code"],
  r: ["focus", "stack", "code"],
};
const HELP = `🤖 Instagram Studio
/post - choose channel → type → format → style → music
/post <channel> - start from a channel
/now <channel> - make the default post right away
/topic <channel> <type> <image|carousel|reel> <your topic> - post about your own topic
/reel [channel] - make a reel now · /reeldry [channel] - test render
/approve /discard /next /posted [channel]
/status · /report · /health · /templates [channel] · /insights
/voicetest - hear the maths-video voices
/brand - set handle, background initials, channel name
/guide - how to use this bot
/runs - last GitHub runs, which step failed, log tail`;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/media/") && (request.method === "GET" || request.method === "HEAD")) {
      return proxyMedia(url, request, env);
    }
    if (request.method !== "POST" || url.pathname !== "/webhook") return new Response("ok");
    if (request.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.WEBHOOK_SECRET) {
      return new Response("forbidden", { status: 403 });
    }
    try {
      await handle(await request.json(), env);
    } catch (e) {
      console.log("handler error", String(e));
    }
    return new Response("ok");   // always 200 so Telegram doesn't retry
  },
};

// ---------------------------------------------------------------- Telegram helpers
function tg(env, method, body) {
  return fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
}
const kb = (rows) => ({ inline_keyboard: rows.map((r) => r.map(([text, data]) => ({ text, callback_data: data.slice(0, 64) }))) });
const chunk = (a, n) => a.reduce((o, x, i) => (i % n ? o[o.length - 1].push(x) : o.push([x]), o), []);
const say = (env, text, rows) => tg(env, "sendMessage", { chat_id: env.TELEGRAM_CHAT_ID, text, ...(rows ? { reply_markup: kb(rows) } : {}) });
// show a menu: edit the message the button was on, or send a new one
const show = (env, q, text, rows) => q
  ? tg(env, "editMessageText", { chat_id: q.message.chat.id, message_id: q.message.message_id, text, reply_markup: kb(rows) })
  : say(env, text, rows);
const setKeyboard = (env, q, rows) => tg(env, "editMessageReplyMarkup", {
  chat_id: q.message.chat.id, message_id: q.message.message_id, reply_markup: rows ? kb(rows) : { inline_keyboard: [] } });

// ---------------------------------------------------------------- GitHub helpers
const ghHeaders = (env, accept = "application/vnd.github+json") => ({
  Authorization: `Bearer ${env.GH_PAT}`, Accept: accept, "User-Agent": "ig-bot-worker", "X-GitHub-Api-Version": "2022-11-28" });

let lastError = "";
async function dispatch(env, inputs) {
  const r = await fetch(`https://api.github.com/repos/${env.GH_REPO}/actions/workflows/${env.GH_WORKFLOW || "post.yml"}/dispatches`, {
    method: "POST", headers: { ...ghHeaders(env), "Content-Type": "application/json" },
    body: JSON.stringify({ ref: env.GH_BRANCH || "main", inputs }),
  });
  if (r.status === 204) return true;
  let msg = ""; try { msg = (await r.json()).message || ""; } catch (e) {}
  lastError = `GitHub ${r.status}: ${msg}`;
  console.log("dispatch failed", lastError);
  return false;
}
async function run(env, inputs, okText) {
  if (await dispatch(env, inputs)) return say(env, `⏳ ${okText}\n(Kuch na aaye to /runs bhejo)`);
  const tok = env.GH_PAT ? `${env.GH_PAT.slice(0, 4)}… (${env.GH_PAT.length} chars)` : "MISSING";
  return say(env, `❌ Could not start the workflow.\n${lastError}\nrepo: ${env.GH_REPO} | branch: ${env.GH_BRANCH || "main"} | GH_PAT: ${tok}`);
}
async function loadAccounts(env, includeDisabled = false) {
  const r = await fetch(`https://api.github.com/repos/${env.GH_REPO}/contents/accounts.json?ref=${env.GH_BRANCH || "main"}`,
    { headers: ghHeaders(env, "application/vnd.github.raw+json") });
  if (!r.ok) throw new Error(`accounts.json: GitHub ${r.status}`);
  const doc = JSON.parse(await r.text());
  const out = {};
  for (const [k, a] of Object.entries(doc.accounts || {})) {
    if (a.enabled === false && !includeDisabled) continue;
    const types = a.types && Object.keys(a.types).length ? a.types : { news: { label: "News" } };
    out[k] = { name: a.name || k, handle: a.handle || `@${k}`, initials: a.initials || "", types: Object.fromEntries(Object.entries(types).map(([tk, t]) =>
      [tk, { label: t.label || tk, formats: t.formats || ["image", "carousel", "reel"] }])) };
  }
  return out;
}
async function musicMoods(env) {
  try {
    const r = await fetch(`https://api.github.com/repos/${env.GH_REPO}/contents/assets/music?ref=${env.GH_BRANCH || "main"}`, { headers: ghHeaders(env) });
    if (!r.ok) return [];
    return (await r.json()).filter((x) => x.type === "dir" && /^[a-z0-9_]{1,10}$/.test(x.name)).map((x) => x.name);
  } catch (e) { return []; }
}

// ---------------------------------------------------------------- review keyboards (mirror of studio.review_buttons)
function reviewKeyboard(a, f) {
  if (f === "m") return [[["✅ Maine post kar diya", `mm:${a}`]], [["🎵 Music", `mu:${a}:m`], ["✏️ Caption", `cp:${a}:m`]],
                         [["🔄 New topic", `nx:${a}`], ["🗑 Discard", `no:${a}`]]];
  const rows = [[["✅ Post now", `ok:${a}`], ["🕘 Schedule", `sc:${a}:${f}`]], [["✏️ Caption", `cp:${a}:${f}`], ["🎨 Style", `tp:${a}:${f}`]]];
  if (f === "r") rows[1].push(["🎵 Music", `mu:${a}:r`]);
  rows.push([["🔄 New topic", `nx:${a}`], ["🗑 Discard", `no:${a}`]]);
  return rows;
}

// ---------------------------------------------------------------- wizard
async function showChannels(env, q) {
  const accs = await loadAccounts(env);
  const rows = chunk(Object.entries(accs).map(([k, a]) => [`📣 ${a.name}`, `w1:${k}`]), 2);
  return show(env, q, "Kaunsa channel?", rows);
}
async function showTypes(env, q, acct) {
  const a = (await loadAccounts(env))[acct];
  if (!a) return show(env, q, `Unknown channel '${acct}'.`, [[["↩ Back", "w0"]]]);
  const rows = chunk(Object.entries(a.types).map(([k, t]) => [t.label, `w2:${acct}:${k}`]), 2);
  rows.push([["✍️ Apna topic", `wt:${acct}`]], [["↩ Back", "w0"]]);
  return show(env, q, `${a.name}\nKya banana hai?`, rows);
}
async function showFormats(env, q, acct, type) {
  const a = (await loadAccounts(env))[acct];
  const t = a && a.types[type];
  if (!t) return show(env, q, "Unknown type.", [[["↩ Back", "w0"]]]);
  const rows = [t.formats.filter((f) => FMT_LETTER[f]).map((f) => [FMT[FMT_LETTER[f]][1], `w3:${acct}:${type}:${FMT_LETTER[f]}`])];
  rows.push([["↩ Back", `w1:${acct}`]]);
  return show(env, q, `${a.name} · ${t.label}\nFormat?`, rows);
}
function showTemplates(env, q, acct, type, f) {
  const rows = [[["🎯 Auto (recommended)", `w4:${acct}:${type}:${f}:auto`]],
    ...chunk(TEMPLATES[f].map((t) => [t, `w4:${acct}:${type}:${f}:${t}`]), 3), [["↩ Back", `w2:${acct}:${type}`]]];
  return show(env, q, "Style/template?\nAuto = is type ka fixed look (series continuity).", rows);
}
async function showMusic(env, q, acct, type, f, tpl) {
  const moods = await musicMoods(env);
  const base = `w5:${acct}:${type}:${f}:${tpl}`;
  const rows = [[["🎵 Auto", `${base}:auto`]], ...chunk(moods.map((m) => [m, `${base}:${m}`]), 3),
    [["🔇 No music", `${base}:none`], ["📱 Instagram audio (manual)", `${base}:manual`]], [["↩ Back", `w3:${acct}:${type}:${f}`]]];
  return show(env, q, "Music?\n📱 Manual = bot video bhejega, tum Instagram ke apne audio ke saath khud post karoge.", rows);
}
async function showSummary(env, q, acct, type, f, tpl, mus) {
  const a = (await loadAccounts(env))[acct];
  const t = a.types[type];
  const text = `✅ Ready\nChannel: ${a.name}\nType: ${t.label}\nFormat: ${FMT[f][1]}\nStyle: ${tpl}` + (f === "r" ? `\nMusic: ${mus}` : "");
  return show(env, q, text, [[["🚀 Generate", `wg:${acct}:${type}:${f}:${tpl}:${mus}`]], [["↩ Start over", "w0"]]]);
}

async function onWizard(env, q, data) {
  const [step, acct, type, f, tpl, mus] = data.split(":");
  if (acct && !NAME_RE.test(acct)) return;
  if (step === "w0") return showChannels(env, q);
  if (step === "w1") return showTypes(env, q, acct);
  if (step === "wt") return show(env, q, `✍️ Apna topic bhejo aise:\n\n/topic ${acct} <type> <image|carousel|reel> aapka topic yahan\n\nExample:\n/topic ${acct} sql reel What is a LEFT JOIN?`, [[["↩ Back", `w1:${acct}`]]]);
  if (!FMT[f] && step !== "w2") return;
  if (step === "w2") return showFormats(env, q, acct, type);
  if (step === "w3") return showTemplates(env, q, acct, type, f);
  if (step === "w4") return f === "r" ? showMusic(env, q, acct, type, f, tpl) : showSummary(env, q, acct, type, f, tpl, "-");
  if (step === "w5") return showSummary(env, q, acct, type, f, tpl, mus);
  if (step === "wg") {
    const ok = await dispatch(env, { action: "make", account: acct, type, format: FMT[f][0], template: tpl, music: mus === "-" ? "auto" : mus });
    await tg(env, "answerCallbackQuery", { callback_query_id: q.id, text: ok ? "Generating…" : "GitHub rejected the request", show_alert: !ok });
    if (ok) await show(env, q, `⏳ Generating (${f === "r" ? "5–15" : "1–2"} min). Preview yahin Telegram par aayega.`, []);
    return;
  }
}

// ---------------------------------------------------------------- review buttons
async function onReview(env, q, data) {
  const [verb, acct, arg] = data.split(":");
  if (!NAME_RE.test(acct || "")) return;
  const direct = { ok: "approve", no: "discard", nx: "next", mm: "posted" };
  const withArg = { s: ["schedule", ""], c: ["caption", ""], t: ["restyle", ""], m: ["music", ""] };
  let inputs = null;
  if (direct[verb]) inputs = { action: direct[verb], account: acct };
  else if (withArg[verb] && arg) { inputs = { action: withArg[verb][0], account: acct, arg }; }
  else {   // submenus
    const f = arg;
    let rows = null;
    if (verb === "sc") rows = [[["⏱ In 1 hour", `s:${acct}:1h`], ["🌙 Tonight 8 PM", `s:${acct}:8pm`]], [["🌅 Tomorrow 9 AM", `s:${acct}:9am`]]];
    if (verb === "cp") rows = [[["✂️ Shorter", `c:${acct}:short`], ["😄 Funny", `c:${acct}:fun`], ["🔁 Redo", `c:${acct}:redo`]]];
    if (verb === "tp") rows = chunk((TEMPLATES[f] || []).map((t) => [t, `t:${acct}:${t}`]), 3);
    if (verb === "mu") {
      const moods = await musicMoods(env);
      rows = [[["🎵 Auto", `m:${acct}:auto`]], ...chunk(moods.map((m) => [m, `m:${acct}:${m}`]), 3),
              [["🔇 No music", `m:${acct}:none`], ["📱 Manual", `m:${acct}:manual`]]];
    }
    if (verb === "bk") return setKeyboard(env, q, reviewKeyboard(acct, f));
    if (!rows) return tg(env, "answerCallbackQuery", { callback_query_id: q.id, text: "Unknown button" });
    rows.push([["↩ Back", `bk:${acct}:${f}`]]);
    await tg(env, "answerCallbackQuery", { callback_query_id: q.id });
    return setKeyboard(env, q, rows);
  }
  const ok = await dispatch(env, inputs);
  await tg(env, "answerCallbackQuery", { callback_query_id: q.id, text: ok ? `${inputs.action} started…` : "GitHub rejected the request (check GH_PAT / GH_REPO)", show_alert: !ok });
  if (ok) await setKeyboard(env, q, null);
}

// ---------------------------------------------------------------- entry
async function handle(update, env) {
  if (update.callback_query) {
    const q = update.callback_query;
    if (String(q.message?.chat?.id) !== String(env.TELEGRAM_CHAT_ID)) return;   // owner only
    const data = q.data || "";
    if (/^b[01hinp](:|$)/.test(data)) { await tg(env, "answerCallbackQuery", { callback_query_id: q.id }); return onBrand(env, q, data); }
    if (/^w[0-9tg]/.test(data)) { await tg(env, "answerCallbackQuery", { callback_query_id: q.id }); return onWizard(env, q, data); }
    return onReview(env, q, data);
  }
  const m = update.message;
  if (!m || !m.text || String(m.chat.id) !== String(env.TELEGRAM_CHAT_ID)) return;
  const ref = ((m.reply_to_message && m.reply_to_message.text) || "").match(/\(ref: brand-(handle|initials|name)-([a-z0-9_]{1,14})\)/);
  if (ref && !m.text.startsWith("/")) return onBrandReply(env, ref[1], ref[2], m.text);     // an answer to one of the bot's questions
  const parts = m.text.trim().split(/\s+/);
  const cmd = parts[0].split("@")[0].toLowerCase();
  const arg = (parts[1] || "").toLowerCase();
  if (arg && arg !== "all" && !NAME_RE.test(arg)) return say(env, "Invalid channel name.");
  const acct = arg || "auto";

  switch (cmd) {
    case "/start": case "/help": return say(env, HELP);
    case "/post":
      if (!arg) return showChannels(env, null);
      if (arg === "all") return run(env, { action: "make", account: "all" }, "Making the default post for all channels…");
      return showTypes(env, null, arg);
    case "/now": return run(env, { action: "make", account: arg || "all" }, `Making the default post for ${arg || "all channels"}…`);
    case "/topic": {
      const [, a, type, fmt] = parts.map((x, i) => (i < 4 ? x.toLowerCase() : x));
      const text = parts.slice(4).join(" ");
      if (!a || !NAME_RE.test(a) || !type || !FMT_LETTER[fmt] || !text) {
        return say(env, "Use: /topic <channel> <type> <image|carousel|reel> <your topic>\nExample: /topic code sql reel What is a LEFT JOIN?");
      }
      return run(env, { action: "make", account: a, type, format: fmt, topic: text.slice(0, 200) }, `Making a ${fmt} about "${text.slice(0, 60)}"…`);
    }
    case "/reel": return run(env, { action: "make", account: arg || "all", format: "reel" }, `Making a reel for ${arg || "all channels"} (maths videos: 5–15 min)…`);
    case "/reeldry": return run(env, { action: "dry-run", account: acct, format: "reel" }, "Test render started (5–15 min), nothing is saved…");
    case "/approve": case "/discard": case "/next": case "/posted":
      return run(env, { action: cmd.slice(1), account: acct }, `${cmd.slice(1)} started…`);
    case "/status": return run(env, { action: "status" }, "Fetching status…");
    case "/report": return run(env, { action: "report" }, "Building the report…");
    case "/health": return run(env, { action: "health" }, "Checking tokens…");
    case "/templates": return run(env, { action: "templates", account: acct }, "Rendering style previews…");
    case "/brand": return arg && arg !== "all" ? showBrandMenu(env, null, arg) : showBrandChannels(env, null);
    case "/guide": return sendGuide(env);
    case "/runs": return runsReport(env);
    case "/voicetest": return run(env, { action: "voicetest" }, "Voice samples coming (1–2 min)…");
    case "/insights": return run(env, { action: "insights" }, "Collecting insights…");
    default: return say(env, "Unknown command. Try /help");
  }
}

// ---------------------------------------------------------------- media proxy
async function proxyMedia(url, request, env) {
  const name = url.pathname.slice("/media/".length);
  if (!/^[A-Za-z0-9._-]+\.(mp4|jpg)$/.test(name)) return new Response("not found", { status: 404 });
  const headers = {};
  const range = request.headers.get("Range");
  if (range) headers.Range = range;
  const up = await fetch(`https://raw.githubusercontent.com/${env.GH_REPO}/${env.GH_BRANCH || "main"}/media/${name}`, { headers });
  if (up.status !== 200 && up.status !== 206) return new Response("not found", { status: 404 });
  const h = new Headers({ "Content-Type": name.endsWith(".mp4") ? "video/mp4" : "image/jpeg", "Accept-Ranges": "bytes", "Cache-Control": "public, max-age=300" });
  for (const k of ["content-length", "content-range"]) if (up.headers.get(k)) h.set(k, up.headers.get(k));
  return new Response(request.method === "HEAD" ? null : up.body, { status: up.status, headers: h });
}

// ---------------------------------------------------------------- /runs: see what GitHub actually did
const RUN_ICON = { success: "✅", failure: "❌", cancelled: "⚪", skipped: "⚪", timed_out: "⏱" };
const ago = (t) => { const m = Math.max(0, Math.round((Date.now() - Date.parse(t)) / 60000)); return m < 60 ? `${m} min ago` : `${Math.round(m / 60)} h ago`; };

async function runsReport(env) {
  const r = await fetch(`https://api.github.com/repos/${env.GH_REPO}/actions/runs?per_page=6`, { headers: ghHeaders(env) });
  if (!r.ok) return say(env, `Could not read the runs: GitHub ${r.status}. Check GH_PAT and GH_REPO.`);
  const runs = (await r.json()).workflow_runs || [];
  if (!runs.length) return say(env, "No workflow runs yet. Is GitHub Actions enabled for this repo (Actions tab)?");
  const mark = (x) => x.status === "completed" ? (RUN_ICON[x.conclusion] || "•") : x.status === "in_progress" ? "🔄" : "⏳";
  await say(env, "🧾 Last runs\n" + runs.map((x) => `${mark(x)} #${x.run_number} ${x.name} (${(x.path || "").split("@")[0].split("/").pop()}) · ${x.event} · ${x.status === "completed" ? x.conclusion : x.status} · ${ago(x.created_at)}`).join("\n"));
  return runDetail(env, runs.find((x) => x.event === "workflow_dispatch") || runs[0]);
}

async function runDetail(env, run) {
  if (run.conclusion === "action_required") {     // GitHub parked the run: nothing executed, so there is no log and no error
    return say(env, `⏸ Run #${run.run_number} is NOT running: GitHub is waiting for you to approve it.\n` +
      `1) Open ${run.html_url}\n2) Click the yellow "Approve and run" button (or, on a forked repo, "I understand my workflows, go ahead and enable them" in the Actions tab).\n` +
      `If there is no button: https://github.com/${env.GH_REPO}/settings/actions - allow all actions and workflows.`);
  }
  const jr = await fetch(run.jobs_url, { headers: ghHeaders(env) });
  const job = jr.ok ? ((await jr.json()).jobs || [])[0] : null;
  let text = `Run #${run.run_number} (${run.event}): ${run.status}${run.conclusion ? "/" + run.conclusion : ""}`;
  if (!job) return say(env, `${text}\nNo job started yet - GitHub may still be queueing it (another run in front?).\n${run.html_url}`);
  const steps = job.steps || [];
  const bad = steps.find((s) => s.conclusion === "failure"), cur = steps.find((s) => s.status === "in_progress");
  if (bad) text += `\n❌ failed step: ${bad.name}`; else if (cur) text += `\n🔄 running now: ${cur.name}`;
  text += `\n${run.html_url}`;
  if (bad) {
    const lg = await fetch(`https://api.github.com/repos/${env.GH_REPO}/actions/jobs/${job.id}/logs`, { headers: ghHeaders(env) });
    if (lg.ok) {
      const tail = (await lg.text()).split("\n").map((l) => l.replace(/^\S+Z /, "")).filter((l) => l.trim()).slice(-25).join("\n");
      text += "\n\n" + tail.slice(-1500);
    }
  }
  return say(env, text);
}

// ---------------------------------------------------------------- branding: the bot asks, you answer
const CLEAN = {
  handle: (v) => { v = "@" + v.trim().replace(/^@+/, ""); return /^@[A-Za-z0-9._]{2,30}$/.test(v) ? v : null; },
  initials: (v) => { v = v.replace(/\s+/g, "").toUpperCase(); return /^[\p{L}\p{N}_&+π]{1,3}$/u.test(v) ? v : null; },
  name: (v) => { v = v.trim().replace(/\s+/g, " "); return v.length >= 2 && v.length <= 30 ? v : null; },
};
const HINT = { handle: "letters, numbers, . ya _ (jaise @mathmagic)", initials: "1 se 3 akshar (jaise MM)", name: "2 se 30 akshar (jaise Math Magic)" };

async function loadBrand(env) {
  try {
    const r = await fetch(`https://api.github.com/repos/${env.GH_REPO}/contents/data/brand.json?ref=${env.GH_BRANCH || "main"}`, { headers: ghHeaders(env, "application/vnd.github.raw+json") });
    return r.ok ? JSON.parse(await r.text()) : {};
  } catch (e) { return {}; }
}
async function brandOf(env, acct) {
  const a = (await loadAccounts(env, true))[acct];
  if (!a) return null;
  const b = (await loadBrand(env))[acct] || {};
  const name = b.name || a.name, handle = b.handle || a.handle;
  return { name, handle, initials: b.initials || a.initials || name.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase(),
           sample: /^@your\w*handle$/i.test(handle) || handle.toLowerCase() === `@${acct}` };
}
async function showBrandChannels(env, q) {
  const accs = await loadAccounts(env, true);
  return show(env, q, "🎨 Kis channel ka branding set karna hai?", chunk(Object.entries(accs).map(([k, a]) => [`🎨 ${a.name}`, `b1:${k}`]), 2));
}
async function showBrandMenu(env, q, acct) {
  const b = await brandOf(env, acct);
  if (!b) return show(env, q, `Unknown channel '${acct}'.`, [[["↩ Back", "b0"]]]);
  const text = `🎨 Branding · ${b.name}\nHandle: ${b.handle}${b.sample ? "  ⚠️ sample - apna daalo" : ""}\nBackground initials: ${b.initials}\nChannel name: ${b.name}`;
  return show(env, q, text, [[["✏️ Handle", `bh:${acct}`], ["🔤 Initials", `bi:${acct}`]], [["📛 Channel name", `bn:${acct}`], ["👁 Preview", `bp:${acct}`]], [["↩ Back", "b0"]]]);
}
async function askBrand(env, field, acct) {
  const b = await brandOf(env, acct);
  const ask = {
    handle: `✏️ [${b.name}] Instagram handle likho (is message ko REPLY karo).\nYe videos aur posts mein dikhega.\nAbhi: ${b.handle}`,
    initials: `🔤 [${b.name}] Video ke background mein jo initials dikhane hain wo likho (is message ko REPLY karo).\n${HINT.initials}\nAbhi: ${b.initials}`,
    name: `📛 [${b.name}] Channel ka naam likho (is message ko REPLY karo). Ye upar pill mein dikhega.\nAbhi: ${b.name}`,
  }[field];
  return tg(env, "sendMessage", { chat_id: env.TELEGRAM_CHAT_ID, text: `${ask}\n\n(ref: brand-${field}-${acct})`,
    reply_markup: { force_reply: true, selective: true, input_field_placeholder: { handle: "@mathmagic", initials: "MM", name: "Math Magic" }[field] } });
}
async function onBrand(env, q, data) {
  const [verb, acct] = data.split(":");
  if (verb === "b0") return showBrandChannels(env, q);
  if (!NAME_RE.test(acct || "")) return;
  if (verb === "b1") return showBrandMenu(env, q, acct);
  if (verb === "bp") return run(env, { action: "brand", account: acct, arg: "preview" }, "Preview bana raha hoon…");
  return askBrand(env, { bh: "handle", bi: "initials", bn: "name" }[verb], acct);
}
async function onBrandReply(env, field, acct, text) {
  const value = CLEAN[field](text);
  if (!value) {
    await say(env, `❌ '${text.slice(0, 40)}' chalega nahi. ${field}: ${HINT[field]}. Dobara likho:`);
    return askBrand(env, field, acct);
  }
  return run(env, { action: "brand", account: acct, arg: `${field}=${value}` }, `${field} = ${value} save ho raha hai (preview aayega)…`);
}

// ---------------------------------------------------------------- /guide
const GUIDE_1 = `📘 BOT GUIDE (1/2)

1) Roz apne aap
accounts.json ke schedule ke hisaab se bot post/reel banata hai → Telegram par preview aata hai → tum ✅ dabate ho → Instagram par jata hai. (review: true ho to bina tumhare OK ke kuch post nahi hota)

2) Abhi koi post chahiye? (urgent)
/post → channel → type → format → style → music → 🚀 Generate
Ya seedha: /now <channel>
Apna topic: /topic <channel> <type> <image|carousel|reel> <topic>

3) Preview ke neeche buttons
✅ Post now · 🕘 Schedule (1h / aaj 8 PM / kal 9 AM) · ✏️ Caption (chhota/funny/dobara) · 🎨 Style · 🎵 Music · 🔄 New topic · 🗑 Discard

4) Branding (pehli baar zaroor)
/brand → channel → Handle / Initials / Channel name. Bot khud puchta hai, tum reply karte ho. Sample handle (@your...) par bot post banata hi nahi.`;
const GUIDE_2 = `📘 BOT GUIDE (2/2)

Maths reel: /reeldry math (test, kuch save nahi) · /post → Math Magic → Maths Trick → Reel
Awaaz chunna: /voicetest, phir accounts.json → video.edge_voice
Music: assets/music/<mood>/ folders mein royalty-free tracks. Instagram ka apna audio bot nahi laga sakta: wizard mein "📱 Instagram audio (manual)" chuno, video phone se post karo, phir "Maine post kar diya" dabao.

Dekhna: /status (channels, pending) · /report (kya chal raha) · /health (tokens) · /templates (styles)
Kuch na aaye / atka lage: /runs (kaunsa step fail hua)
Naya channel: GitHub secrets (IG_USER_ID_X, IG_TOKEN_X) + accounts.json entry + /brand
Pehle mahine: review: true rakho aur har post khud dekho.

Poori guide: repo ki GUIDE.md`;
async function sendGuide(env) { await say(env, GUIDE_1); return say(env, GUIDE_2); }
