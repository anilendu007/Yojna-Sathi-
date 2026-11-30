<div align="center">

# 🎙️ योजना साथी · Yojna Sathi

**बोलिए। समझिए। तैयार होकर जाइए।**
*Speak. Understand. Walk in prepared.*

A voice-to-voice assistant that helps people who cannot read or write find the government schemes they may qualify for, and arrive at the counter with the right papers.

![Run](https://img.shields.io/badge/run-docker%20compose%20up-2496ED?logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/python-3.12%20stdlib%20only-3776AB?logo=python&logoColor=white)
![Voice](https://img.shields.io/badge/voice--first-Hindi%20%7C%20Hinglish%20%7C%20English-D9631E)
![Keys](https://img.shields.io/badge/API%20keys-none%20needed-1D7A4C)
![Data](https://img.shields.io/badge/scheme%20data-sample%20only-F2C14E)

**[▶ Watch the 3-minute demo](YOUR_YOUTUBE_LINK_HERE)** · **[🌐 Try the live link](YOUR_RENDER_LINK_HERE)**

</div>

---

## 😔 The problem, in one scene

Sita is 64 and cannot read. Her husband died two years ago. A neighbour says there is a pension for widows. She gives up a day's wage, pays the bus fare to the block office and waits in line. At the counter she is told her husband's death certificate is missing, and the name on her ration card is spelled differently from her Aadhaar. *Come back another day.* Outside, someone offers to fix the form for a fee. She cannot tell whether the fee is real.

*(An illustrative case, not a real person.)*

What Sita could not find out before leaving home: **which scheme is mine? which papers, how many days, how much money? is this fee real?**
Scheme portals assume you can read them. The people who most need them often cannot.

## ✨ What Yojna Sathi does

She talks. It asks. She walks in prepared. Everything is spoken in and spoken out; nobody types or reads.

| Step | What happens |
|---|---|
| 🎤 **Tell** | Speak your situation in Hindi or Hinglish (an English mode is one tap away). |
| ✅ **Confirm** | It repeats what it understood. You say *haan* or *nahin*. |
| ❓ **Answer** | Up to four short yes/no questions, one at a time, only what it still needs. |
| 🏷️ **Choose** | Up to three schemes you likely qualify for, with the **cost said out loud**: *free, do not pay anyone* or *fee not confirmed*. |
| 📄 **Check** | Yes or no for each document. Optional camera practice that speaks hints: more light, closer, hold steady. |
| 🗣️ **Say** | One sentence to say to the clerk, naming what is missing. It can be replayed. |

## 🧭 Three choices we made on purpose

1. **It tells you the price.** Every scheme card says whether applying is free. If we do not have the fee, it says so and sends you to the CSC. Nobody should pay for a form that costs nothing.
2. **It says "I am not sure."** Each rule answers *yes*, *no* or *unknown*. Unknown never becomes a guess. It becomes a question, and after four questions a pointer to the nearest Common Service Centre.
3. **It repeats back.** Accents and noise cause mishearing, so every key fact is read back for a yes/no. Shaky speech is asked again, and a **Demo** mode runs the whole journey without a microphone.

No sign-up. No database. Document photos stay on the phone.

## 🔄 How a conversation flows

```mermaid
flowchart LR
  A[🎤 Speak] --> B[Understand<br/>keywords + numbers]
  B --> C{Confirm?}
  C -- no --> A
  C -- yes --> D[Rule engine<br/>yes / no / unknown]
  D -- needs one fact --> E[Ask one short question]
  E --> D
  D -- decided --> F[Scheme cards<br/>with cost badge]
  F --> G[Document check<br/>by voice]
  G --> H[Clerk sentence<br/>+ next steps]
```

## 🚀 Quick start

No API keys and no `.env` needed.

**With Docker (how the judges run it)**
```bash
docker compose up --build
```
Open **http://localhost:3000** in Chrome. (`0.0.0.0` in the log is the listen address, not a link.)

**Without Docker**
```bash
python server.py
```
Nothing to install: the server uses only Python's standard library.

**Try it in 30 seconds:** press **▶ Demo**. It plays a scripted journey through the same pipeline, with spoken replies, no microphone needed.

> The microphone and camera work on `localhost` or HTTPS only. Use Chrome or Edge for speech recognition.

**Deploy on Render:** New → Web Service → pick this repo → Language **Docker** → Instance **Free**. No environment variables needed. A free service sleeps when idle, so open it once before showing it.

## 🏗️ How it works

```mermaid
flowchart TB
  subgraph Phone["Browser on the phone"]
    UI[Big-button UI] --- SR[Web Speech API<br/>speech in]
    UI --- TTS[speechSynthesis<br/>speech out]
    UI --- CAM[Camera hints<br/>light, distance, steadiness]
  end
  UI -- "POST /api/turn (state + text)" --> S
  subgraph Server["server.py - Python stdlib, stateless"]
    S[Dialogue] --> N[Hindi / Hinglish / English<br/>extractor]
    S --> R[Rule engine]
    R --> D[(Sample scheme data)]
  end
```

- **Stateless server.** The browser sends the conversation state with every turn, so the server keeps nothing between requests.
- **Understanding.** A bilingual extractor reads Devanagari, romanised Hindi and English keywords, Hindi number words (for ages) and negation ("no ration card" versus "ration card").
- **Rule engine.** Each scheme rule returns `(status, fact still needed, reason)`. Asking the missing fact with the most demand first keeps the interview short (max 4 questions).
- **Noise handling.** Low-confidence speech is asked again; after three misses the app points to Demo.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | liveness check |
| `GET /api/config` | default language |
| `POST /api/turn` | `{state, text}` in, `{state, say, cards, docs, clerk?, steps?}` out |

## 📁 Project structure

```
├── server.py            # static files, dialogue, language extractor, rule engine, sample data
├── static/
│   ├── index.html
│   ├── style.css
│   └── app.js           # speech in/out, UI, demo player, camera guidance
├── Dockerfile
├── docker-compose.yml
├── .env.example         # PORT, DEFAULT_LANG (both optional)
└── README.md
```

## 🔌 What it depends on, and Plan B

| Dependency | If it breaks or gets costly | Plan B |
|---|---|---|
| Browser speech recognition | Needs internet; the browser vendor processes the audio; rural-dialect accuracy untested | Swap in a hosted Indic speech provider behind the same interface; yes/no repeat-back; Demo mode |
| Browser text-to-speech | A Hindi voice may be missing on some phones | Big on-screen text with replay; recorded audio for fixed sentences |
| Scheme data | Rules and fees change; stale data is the biggest risk | Source and last-checked date per entry; unsure means ask the CSC |
| Phone camera | Permission denied or a weak camera | Skip the photo; the checklist still works |

No AI model API is used today. Matching is rule-based, so there is no per-query model cost.

## 👥 Who it is for

The 2011 census counted about **25.8 crore illiterate adults** aged 15+. Literacy has risen since (81.1% overall in PLFS 2025), so today's figure is probably lower, but still tens of crores. Not everyone needs a scheme at a given moment, so we start narrow: **widows and elderly people applying for pensions, at one Common Service Centre.** CSC operators benefit too: fewer repeated explanations and fewer incomplete applications.

## 📏 How we would know it works

A four-week pilot at one CSC, with the operator's agreement, after recording a baseline.

| Signal | Target |
|---|---|
| Return trips per completed application | cut by half |
| Money paid for services that should be free (self-reported) | near zero |
| People who can name the documents to bring after a session | 8 of 10 |
| Confident wrong answers found in the pilot | zero |

## ⚠️ Honest limits

- **Scheme data is sample data.** Rules, fees and times in `server.py` are illustrative and marked in the UI. Verify against the official portal (the `src` field) before real use. An unknown fee or time is shown as *not confirmed*, never guessed.
- Understanding is keyword-based: unusual phrasings may get "I did not understand".
- Camera hints are simple heuristics (brightness, detail, motion) tuned by guess; thresholds are the `CAM` line in `static/app.js`.
- The camera does not read or verify documents. Nothing is uploaded or submitted.
- Automated tests are not included yet.

## 🗺️ Roadmap

| Now (this prototype) | Next | Later |
|---|---|---|
| Voice interview, rule engine, cost badges, document check, clerk sentence, guided photo | Read each photo to confirm the right document and matching names; bundle checked photos into one pack | Hand the pack to the CSC operator by code or QR; speak the application number and remind her to follow up; more schemes and states with operators who verify local data |

ID photos are sensitive, so any real version needs clear consent, minimal storage, deletion after hand-off and a check against India's data protection rules.

---

<div align="center">

Built for the **Scaler × Wispr Flow "India Runs on Voice"** hackathon.
*So nobody has to read to claim what is theirs.*

</div>
