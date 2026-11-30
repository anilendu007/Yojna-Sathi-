const $ = id => document.getElementById(id), sleep = ms => new Promise(r => setTimeout(r, ms));
const LC = { hi: "hi-IN", en: "en-IN" }, SR = window.SpeechRecognition || window.webkitSpeechRecognition;
const CAM = { dark: 60, flat: 4, motion: 14 };            // camera-guidance thresholds: tune on real phones
const UI = {
  hi: { lang: "English", sample: "नमूना जानकारी", greet: "नमस्ते! अपनी उम्र और हालात बताइए। जैसे: मेरी उम्र 65 साल है, पति नहीं रहे।", tap: "बोलने के लिए दबाइए", on: "सुन रही हूँ…",
        noise: "ठीक से सुनाई नहीं दिया। फ़ोन पास लाइए और दोबारा बोलिए।", nomic: "माइक की अनुमति दीजिए, या Demo दबाइए।", nospeech: "इस ब्राउज़र में आवाज़ पहचान नहीं है। Chrome में खोलिए, या Demo दबाइए।",
        usedemo: "सुनाई नहीं दे रहा। शोर कम करें, या Demo दबाइए।", days: " दिन", nodays: "समय पक्का नहीं", clerk: "क्लर्क को यह कहिए", nocam: "कैमरा नहीं खुला।", shot: "ठीक है, फोटो ले ली।",
        cam: { light: "रोशनी बढ़ाइए।", closer: "कागज़ को पास लाइए।", steady: "फ़ोन स्थिर रखिए।" } },
  en: { lang: "हिन्दी", sample: "Sample data", greet: "Hello! Tell me your age and situation. For example: I am 65 and my husband died.", tap: "Tap to speak", on: "Listening…",
        noise: "I could not hear you well. Come closer and say it again.", nomic: "Please allow the microphone, or press Demo.", nospeech: "Speech recognition is not available here. Open in Chrome, or press Demo.",
        usedemo: "I cannot hear you. Reduce the noise, or press Demo.", days: " days", nodays: "time not confirmed", clerk: "Say this to the clerk", nocam: "Camera could not open.", shot: "Good, photo taken.",
        cam: { light: "Add more light.", closer: "Bring the document closer.", steady: "Hold the phone steady." } } };
const STORIES = ["मेरी उम्र 65 साल है, पति गुजर गए, राशन कार्ड है, ज़मीन नहीं है", "meri umar 72 saal hai, kaccha ghar hai, main garib hoon", "I am 30, I do daily wage work and my child studies in school"];
let st = {}, lang = "hi", last = null, busy = false, demoOn = false, skip = false, rec = null, noisy = 0, si = 0;
const photos = {};

function speak(text) {
  return new Promise(res => {
    if (!window.speechSynthesis) return res();
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text); u.lang = LC[lang]; u.rate = 0.85;
    const v = speechSynthesis.getVoices().find(v => v.lang.replace("_", "-").startsWith(lang));
    if (v) u.voice = v;
    u.onend = u.onerror = () => res(); speechSynthesis.speak(u);
  });
}
function setMic(on) { $("mic").classList.toggle("on", on); $("micl").textContent = UI[lang][on ? "on" : "tap"]; }
function listen() {
  return new Promise(res => {
    let done = false; const fin = v => { if (!done) { done = true; rec = null; setMic(false); res(v); } };
    const r = rec = new SR(); r.lang = LC[lang]; r.interimResults = false; r.maxAlternatives = 1;
    r.onresult = e => fin({ text: e.results[0][0].transcript, conf: e.results[0][0].confidence });
    r.onerror = e => fin({ err: e.error }); r.onend = () => fin(null);
    setMic(true); try { r.start(); } catch { fin(null); }
  });
}
function render(r) {
  const u = UI[lang];
  $("sample").textContent = u.sample; setMic(false);
  if (!r) { $("say").textContent = u.greet; $("heard").textContent = ""; for (const i of ["cards", "docs", "clerk", "steps"]) $(i).innerHTML = ""; return; }
  $("say").textContent = r.say[lang];
  $("cards").innerHTML = r.cards.map(c => `<button class="card ${c.id === st.chosen ? "on" : ""}" onclick="pick('${c.id}')"><b>${c.name[lang]}</b><span class="badge ${c.badge}">${c.badge_text[lang]}</span><small>${c.days ? c.days + u.days : u.nodays}</small></button>`).join("");
  $("docs").innerHTML = r.docs.map(d => `<li class="${d.have === true ? "y" : d.have === false ? "n" : ""}"><span>${d.name[lang]}</span>${photos[d.id] ? `<img src="${photos[d.id]}">` : ""}<button onclick="cam('${d.id}')">📷</button></li>`).join("");
  $("clerk").innerHTML = r.clerk ? `<div class="clerk"><small>${u.clerk}</small><p>${r.clerk[lang]}</p><button onclick="speak(last.clerk[lang])">🔊</button></div>` : "";
  $("steps").innerHTML = r.steps ? "<ol>" + r.steps.map(s => `<li>${s[lang]}</li>`).join("") + "</ol>" : "";
}
async function turn(text) {
  $("heard").textContent = text ? "“" + text + "”" : "";
  const r = await fetch("/api/turn", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ state: st, text }) }).then(x => x.json());
  st = r.state; last = r; render(r); await speak(r.say[lang]); return r;
}
async function converse() {                                  // hands-free loop: listen -> turn -> speak
  while (st.phase !== "done") {
    const h = await listen();
    if (skip) { skip = false; continue; }
    if (h && (h.err === "not-allowed" || h.err === "service-not-allowed")) { $("hint").textContent = UI[lang].nomic; return; }
    if (!h || h.err || !h.text || (h.conf > 0 && h.conf < 0.6)) {   // noise / low confidence: ask again, then offer Demo
      if (++noisy >= 3) { $("hint").textContent = UI[lang].usedemo; return; }
      await speak(UI[lang].noise); continue;
    }
    noisy = 0; await turn(h.text);
  }
}
async function begin() {
  if (busy) return; busy = true; $("hint").textContent = "";
  try {
    if (!SR) { $("hint").textContent = UI[lang].nospeech; return; }
    if (!st.phase) { render(); await speak(UI[lang].greet); }
    await converse();
  } finally { busy = false; setMic(false); }
}
async function demo() {                                      // scripted journey through the same pipeline, no microphone
  if (busy) return; busy = demoOn = true; st = {}; $("hint").textContent = "";
  try {
    let r = await turn(STORIES[si++ % STORIES.length]);
    while (st.phase !== "done" && demoOn) {
      await sleep(900); const p = st.phase, q = st.q;
      r = await turn(p === "confirm" ? "हाँ" : p === "ask" && q === "age" ? "65 साल" : p === "results" ? r.cards[0].id : p === "docs" && q === "death" ? "नहीं" : "हाँ");
    }
  } finally { busy = demoOn = false; }
}
window.pick = async id => { if (rec) { skip = true; rec.abort(); } speechSynthesis.cancel(); await turn(id); };
window.speak = speak;
window.cam = async id => {                                   // guided document photo: light, distance and steadiness hints
  const m = $("cam"), v = $("vid"); let s;
  try { s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }); } catch { return speak(UI[lang].nocam); }
  m.hidden = false; v.srcObject = s; await v.play();
  const c = document.createElement("canvas"); c.width = 160; c.height = 120; const x = c.getContext("2d", { willReadFrequently: true });
  let good = 0, said = 0, prev = null;
  const stop = () => { clearInterval(iv); s.getTracks().forEach(t => t.stop()); m.hidden = true; };
  const shot = () => {
    const f = document.createElement("canvas"); f.width = v.videoWidth; f.height = v.videoHeight; f.getContext("2d").drawImage(v, 0, 0);
    photos[id] = f.toDataURL("image/jpeg", 0.7); stop(); render(last); speak(UI[lang].shot);
  };
  const iv = setInterval(() => {
    x.drawImage(v, 0, 0, 160, 120); const d = x.getImageData(0, 0, 160, 120).data, n = d.length / 4, y = new Uint8Array(n);
    let sum = 0, g = 0, mo = 0;
    for (let i = 0; i < n; i++) { y[i] = d[4 * i] * .3 + d[4 * i + 1] * .6 + d[4 * i + 2] * .1; sum += y[i]; if (i) g += Math.abs(y[i] - y[i - 1]); if (prev) mo += Math.abs(y[i] - prev[i]); }
    prev = y; const msg = sum / n < CAM.dark ? "light" : mo / n > CAM.motion ? "steady" : g / n < CAM.flat ? "closer" : null;
    $("camsay").textContent = msg ? UI[lang].cam[msg] : "✓";
    if (msg && Date.now() - said > 2500) { said = Date.now(); speak(UI[lang].cam[msg]); }
    good = msg ? 0 : good + 1; if (good >= 3) shot();
  }, 600);
  $("snap").onclick = shot; $("x").onclick = stop;
};
$("mic").onclick = begin; $("demo").onclick = demo;
$("replay").onclick = () => speak(last ? last.say[lang] : UI[lang].greet);
$("again").onclick = () => { demoOn = false; speechSynthesis.cancel(); if (rec) { skip = true; rec.abort(); } st = {}; last = null; render(); };
$("lang").onclick = () => { lang = lang === "hi" ? "en" : "hi"; document.documentElement.lang = lang; $("lang").textContent = UI[lang].lang; render(last); };
fetch("/api/config").then(r => r.json()).then(c => { lang = c.lang === "en" ? "en" : "hi"; $("lang").textContent = UI[lang].lang; render(); }).catch(() => render());
