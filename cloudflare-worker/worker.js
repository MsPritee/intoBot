// Telegram -> GitHub bridge. Buttons and commands in Telegram start the "Daily post" workflow.
// Required Worker settings (Settings > Variables and Secrets):
//   TELEGRAM_BOT_TOKEN (secret), TELEGRAM_CHAT_ID, WEBHOOK_SECRET (secret),
//   GH_PAT (secret), GH_REPO (e.g. "yourname/yourrepo"), GH_BRANCH (e.g. "main")
// Also serves /media/<file> (reel videos + covers from the repo) with correct headers for Instagram.

// button -> [workflow file, action]
const BUTTONS = {
  approve: ["post.yml", "approve"], discard: ["post.yml", "discard"], next: ["post.yml", "next"],
  vapprove: ["video.yml", "approve"], vdiscard: ["video.yml", "discard"], vnext: ["video.yml", "next"],
};
const NAME_RE = /^[a-z0-9_]{1,20}$/;

const HELP = `🤖 Bot commands
/status - accounts, pending posts, last post
/post [account|all] - make a new post now
/approve [account] - publish the pending post
/discard [account] - drop the pending post
/next [account] - reject topic, make another
/templates [account] - preview all post styles
/reel [account|all] - make a reel (sent here for review)
/reeldry [account] - test render, nothing is saved
/rapprove [account] - upload the reviewed reel
/rdiscard [account] - drop the pending reel
/rnext [account] - reject topic, new reel
/insights - collect likes/reach
/help - this message

[account] is optional when only one post is pending.`;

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

async function handle(update, env) {
  if (update.callback_query) return onButton(update.callback_query, env);
  const m = update.message;
  if (!m || !m.text) return;
  if (String(m.chat.id) !== String(env.TELEGRAM_CHAT_ID)) return;   // owner only

  const parts = m.text.trim().split(/\s+/);
  const cmd = parts[0].split("@")[0].toLowerCase();
  const arg = (parts[1] || "").toLowerCase();
  if (arg && arg !== "all" && !NAME_RE.test(arg)) return say(env, "Invalid account name.");

  switch (cmd) {
    case "/start":
    case "/help":
      return say(env, HELP);
    case "/status":
    case "/accounts":
      return run(env, "status", "auto", "Fetching status…");
    case "/post":
      return run(env, "run", arg || "all", `Creating a post for ${arg || "all accounts"}…`);
    case "/approve":
    case "/discard":
    case "/next":
      return run(env, cmd.slice(1), arg || "auto", `${cmd.slice(1)} started…`);
    case "/reel":
      return run(env, "make", arg || "all", `Making a reel for ${arg || "all accounts"} (takes ~3 min)…`, "video.yml");
    case "/reeldry":
      return run(env, "dry-run", arg || "auto", "Test render started (~3 min)…", "video.yml");
    case "/rapprove":
    case "/rdiscard":
    case "/rnext":
      return run(env, { "/rapprove": "approve", "/rdiscard": "discard", "/rnext": "next" }[cmd], arg || "auto",
                 "Working on the reel…", "video.yml");
    case "/templates":
      return run(env, "templates", arg || "auto", "Rendering style previews…");
    case "/insights":
      return run(env, "insights", "auto", "Collecting insights…");
    default:
      return say(env, "Unknown command. Try /help");
  }
}

async function onButton(q, env) {
  if (String(q.message?.chat?.id) !== String(env.TELEGRAM_CHAT_ID)) return;   // owner only
  const [action, account] = (q.data || "").split(":");
  if (!BUTTONS[action] || !NAME_RE.test(account || "")) {
    return tg(env, "answerCallbackQuery", { callback_query_id: q.id, text: "Unknown button" });
  }
  const [wf, act] = BUTTONS[action];
  const ok = await dispatch(env, act, account, wf);
  await tg(env, "answerCallbackQuery", {
    callback_query_id: q.id,
    text: ok ? `${act} started for ${account}…` : "GitHub rejected the request (check GH_PAT / GH_REPO)",
    show_alert: !ok,
  });
  if (ok) {   // remove the buttons so they can't be pressed twice
    await tg(env, "editMessageReplyMarkup", {
      chat_id: q.message.chat.id, message_id: q.message.message_id, reply_markup: { inline_keyboard: [] },
    });
  }
}

async function run(env, action, account, okText, workflow = "post.yml") {
  const ok = await dispatch(env, action, account, workflow);
  return say(env, ok ? `⏳ ${okText}` : "❌ Could not start the workflow (check GH_PAT / GH_REPO / GH_BRANCH).");
}

async function dispatch(env, action, account, workflow = "post.yml") {
  const r = await fetch(`https://api.github.com/repos/${env.GH_REPO}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GH_PAT}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "ig-bot-worker",
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: env.GH_BRANCH || "main", inputs: { action, account } }),
  });
  if (r.status !== 204) console.log("dispatch failed", r.status, await r.text());
  return r.status === 204;
}

const say = (env, text) => tg(env, "sendMessage", { chat_id: env.TELEGRAM_CHAT_ID, text });

function tg(env, method, body) {
  return fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
}

// Serves media/<file> from the repo with the headers Instagram expects (video/mp4, byte ranges).
async function proxyMedia(url, request, env) {
  const name = url.pathname.slice("/media/".length);
  if (!/^[A-Za-z0-9._-]+\.(mp4|jpg)$/.test(name)) return new Response("not found", { status: 404 });
  const headers = {};
  const range = request.headers.get("Range");
  if (range) headers.Range = range;
  const up = await fetch(`https://raw.githubusercontent.com/${env.GH_REPO}/${env.GH_BRANCH || "main"}/media/${name}`, { headers });
  if (up.status !== 200 && up.status !== 206) return new Response("not found", { status: 404 });
  const h = new Headers({ "Content-Type": name.endsWith(".mp4") ? "video/mp4" : "image/jpeg",
                          "Accept-Ranges": "bytes", "Cache-Control": "public, max-age=300" });
  for (const k of ["content-length", "content-range"]) if (up.headers.get(k)) h.set(k, up.headers.get(k));
  return new Response(request.method === "HEAD" ? null : up.body, { status: up.status, headers: h });
}
