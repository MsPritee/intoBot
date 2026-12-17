// Usage: node render.js <template.html> <data.json> <out.mp4>
// Renders the HTML page frame by frame (animations are paused and seeked, so the result is deterministic),
// pipes JPEG frames into FFmpeg and writes an H.264 MP4 with an AAC track (music file, or silence).
const puppeteer = require("puppeteer");
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");

const [htmlPath, dataPath, outPath] = process.argv.slice(2);
if (!outPath) { console.error("usage: node render.js <template.html> <data.json> <out.mp4>"); process.exit(2); }
const data = JSON.parse(fs.readFileSync(dataPath, "utf8"));
const FPS = Number(data.fps) || 30, W = 1080, H = 1920;

(async () => {
  const browser = await puppeteer.launch({
    headless: true,
    executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || undefined,
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-gpu", "--hide-scrollbars",
           "--allow-file-access-from-files", "--font-render-hinting=none"],
  });
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
    page.on("pageerror", (e) => console.error("[page error]", e.message));
    page.on("console", (m) => console.log("[page]", m.text()));
    await page.evaluateOnNewDocument((d) => { window.DATA = d; }, data);
    await page.goto("file://" + path.resolve(htmlPath), { waitUntil: "load" });
    await page.waitForFunction("window.READY === true", { timeout: 30000 });
    await page.evaluate(() => document.fonts.ready);

    const duration = await page.evaluate(() => window.DURATION);
    const frames = Math.round(duration * FPS);
    console.log(`rendering ${frames} frames (${duration.toFixed(1)}s @ ${FPS}fps)`);

    if (data.qa_out) {                                   // layout self-check at the times python asked for
      const problems = [];
      for (const t of data.qa_times || []) {
        const r = await page.evaluate((tt) => { window.seek(tt); return window.checkLayout ? window.checkLayout() : []; }, t);
        r.forEach((m) => problems.push(`${m} @${t.toFixed(1)}s`));
      }
      fs.writeFileSync(data.qa_out, JSON.stringify(problems));
      console.log(`layout check: ${problems.length} problem(s)`);
    }
    const music = data.music && fs.existsSync(data.music) ? data.music : null;
    const args = ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "mjpeg", "-i", "-"];
    if (data.no_audio) args.push("-an");                 // audio is mixed separately and muxed in afterwards
    else if (music) args.push("-stream_loop", "-1", "-i", music);
    else args.push("-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo");      // Instagram likes an audio track
    args.push("-t", duration.toFixed(2));
    if (!data.no_audio) args.push("-af", `afade=t=in:d=0.5,afade=t=out:st=${(duration - 1.5).toFixed(2)}:d=1.5`,
      "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "128k");
    args.push("-c:v", "libx264", "-preset", "medium", "-crf", "24", "-maxrate", "4M", "-bufsize", "8M",
      "-pix_fmt", "yuv420p", "-r", String(FPS), "-movflags", "+faststart", outPath);

    const ff = spawn("ffmpeg", args, { stdio: ["pipe", "inherit", "inherit"] });
    ff.stdin.on("error", () => {});                       // ffmpeg died; the 'close' handler reports it
    const done = new Promise((resolve, reject) => {
      ff.on("error", reject);
      ff.on("close", (code) => (code === 0 ? resolve() : reject(new Error("ffmpeg exited with code " + code))));
    });

    for (let i = 0; i < frames; i++) {
      await page.evaluate((t) => window.seek(t), i / FPS);
      const buf = await page.screenshot({ type: "jpeg", quality: 92, optimizeForSpeed: true });
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once("drain", r));
      if (i % 90 === 0) console.log(`  frame ${i}/${frames}`);
    }
    ff.stdin.end();
    await done;
    console.log("wrote " + outPath);
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
