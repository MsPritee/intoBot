# Bot ka Guide (kaise use karein)

## 1. Ye bot kya karta hai
```
Topic chuno  →  Gemini likhta hai  →  Image / Carousel / Reel banta hai  →  Telegram par PREVIEW
→  tum ✅ dabate ho  →  Instagram par post
```
- **Roz apne aap:** `accounts.json` ke `schedule` ke hisaab se (jaise roz 09:00 news image).
- **Abhi, urgent:** Telegram mein `/post`.
- **Review:** `review: true` ho to bina tumhare ✅ ke kuch post nahi hota. **Pehle poore mahine ye true rakho.**

## 2. Pehli baar setup (ek baar)
1. GitHub repo **public** ho (Instagram ko images/videos ka link chahiye). Actions chalu ho.
2. Secrets: `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `GH_PAT`, aur har channel ke `IG_USER_ID_*` / `IG_TOKEN_*` (naam `accounts.json` mein likhe hain).
3. Cloudflare Worker deploy (`cloudflare-worker/worker.js`) + variables (`GH_REPO`, `GH_PAT`, `GH_BRANCH`, ...), phir `python setup_telegram.py <worker-url>`.
4. Telegram mein: `/health` (tokens theek?) → `/brand` (har channel ka handle) → `/voicetest` (awaaz) → `/status`.

## 3. Branding: handle, background initials, naam  (`/brand`)
Bot khud puchta hai, tum **reply** karte ho:
1. `/brand` → channel chuno → **✏️ Handle** / **🔤 Initials** / **📛 Channel name**.
2. Bot ek sawaal bhejta hai (reply box ke saath). Us message ko **reply** karke likho: `mathmagic`, `MM`, `Math Magic`.
3. Bot save karke **2 preview** bhejta hai: post ka look aur video ka background (initials ring ke andar).
- Handle: akshar, number, `.` `_` (2 se 30). `@` apne aap lag jata hai.
- Initials: 1 se 3 akshar (jaise `MM`). Ye maths video ke background mein halke ring ke andar dikhte hain.
- Sample handle (`@yourmathhandle`) rehne tak bot us channel ki **asli post banata hi nahi**, pehle `/brand` poochta hai.
- Ye settings `data/brand.json` mein save hoti hain, code badalne ya push karne ki zaroorat nahi.

## 4. Abhi koi post chahiye (urgent)
| Kya | Kaise |
|---|---|
| Step-by-step | `/post` → channel → type → format → style → music → 🚀 Generate |
| Default post turant | `/now math` |
| Apna topic | `/topic code sql reel What is a LEFT JOIN?` |
| Sirf test (kuch save nahi) | `/reeldry math` ← **hamesha channel ka naam likho** |

## 5. Preview ke neeche ke buttons
✅ **Post now** · 🕘 **Schedule** (1 ghanta / aaj 8 PM / kal 9 AM) · ✏️ **Caption** (chhota / funny / dobara) · 🎨 **Style** · 🎵 **Music** · 🔄 **New topic** · 🗑 **Discard**

Ek channel par ek waqt mein ek hi pending post hoti hai. Pehle usko ✅ ya 🗑 karo.

## 6. Content ke type aur format
- **news:** trending khabrein (Gemini apne shabdon mein likhta hai, source caption mein jata hai).
- **evergreen** (SQL, Python, tips): topic `topics/*.txt` se, ya Gemini naya suggest karta hai. Code post se pehle **chalaya** jata hai, galat code kabhi post nahi hota.
- **math:** multiplication-trick reel. Numbers sirf Python se nikalte hain (galat answer ho hi nahi sakta). Awaaz free Edge voice. Pinned comment ke liye "Answer: ..." Telegram par aata hai.
- **Formats:** Image · Carousel · Reel. Maths sirf Reel.
- Purani text-reels (News/Code) mein **awaaz nahi hoti** (sirf music). Awaaz sirf maths reels mein hai.

## 7. accounts.json (cheat-sheet)
| Key | Matlab |
|---|---|
| `enabled` | channel chalu/band |
| `review` | `true` = har post tumhare ✅ ke baad |
| `schedule` | `[{"at":"09:00","type":"news","format":"image","days":["mon","wed"]}]` (waqt IST) |
| `autopost_after_min` | `>0` = scheduled post ka jawab na aaye to itne minute baad khud post (pehle mahine 0 rakho) |
| `types` | channel ke content type (engine: news / evergreen / math) |
| `video` (maths) | `edge_voice`, `rate`, `examples` (3 ya 4), `fps` (24 = tez), `tts` ("edge,gemini") |

`accounts.json` badalne ke baad GitHub par **main** branch mein push karo.

## 8. Music
- Royalty-free tracks `assets/music/<mood>/` mein (jaise `lofi`, `calm`). License mein social media allowed ho.
- Instagram ka apna audio bot nahi laga sakta. Wizard mein **📱 Instagram audio (manual)**: bot video + caption bhejta hai, tum phone se post karo, phir **"Maine post kar diya"** dabao.

## 9. Commands
`/post` `/now` `/topic` `/reel` `/reeldry` · `/approve` `/discard` `/next` `/posted` · `/brand` `/guide` · `/status` `/report` `/health` `/templates` `/voicetest` `/insights` · `/runs`

## 10. Dikkat aaye to
| Dikkat | Kya karo |
|---|---|
| Command ke baad kuch nahi aaya | `/runs` (kaunsa step fail hua, log ke aakhri lines) |
| `/runs` mein `action_required` | GitHub approval maang raha hai: run kholo → **Approve and run** |
| "handle abhi sample hai" | `/brand` se handle set karo |
| Video mein awaaz nahi | Caption dekho: `[Math Magic]` = awaaz hoti hai, `[Tech News]` text-reel = awaaz nahi |
| Gemini TTS quota | Edge voice use karo (`video.tts: "edge,gemini"`) |
| Instagram error 190 | token galat/expire: naya token, secret update |
| "still waiting for your decision" | pehle pending post ko ✅/🗑 karo |

## 11. Niyam
- Pehle mahine har post khud dekho. 20 lagatar bina edit ke approve hon tabhi auto karo.
- Ek jaisi template videos zyada mat daalo (hafte mein 3 se 5 theek), warna reach ghat sakti hai.
- Facts ki zimmedari tumhari: news/explainer mein review message ke "claims" aur numbers khud dekho.
- Tokens/keys kisi ko mat dikhao (chat mein bhi nahi).
