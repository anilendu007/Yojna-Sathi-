# Yojna Sathi

Voice-to-voice assistant that helps people who cannot read or write find government schemes and prepare their application.
Speak your situation in Hindi, Hinglish or English. The app repeats it back, asks a few short questions, names the schemes you may qualify for, says what they cost and how long they take, checks your documents by voice, guides a document photo, and ends with one sentence to say to the clerk.

## Run
```
docker compose up --build
```
Open http://localhost:3000. No API keys and no `.env` needed (`.env.example` lists the optional variables).
Use Chrome or Edge (speech recognition). Mic and camera need `localhost` or HTTPS, so a deployed link must be HTTPS.
Press **Demo** to run a full spoken journey without a microphone.

## How it works
- `server.py` (Python standard library only): static files plus `POST /api/turn`. The server is stateless; the client sends the conversation state each turn.
- Rule engine: each scheme rule returns yes / no / unknown plus the one fact it still needs, so the assistant asks only what is missing (max 4 questions) and says "not sure, ask the CSC" instead of guessing.
- Language handling: a bilingual keyword extractor (Devanagari, romanised Hindi, English) with number words and negation handling; every key fact is repeated back for a yes/no check.
- Browser Web Speech API for speech in, speechSynthesis for speech out. Photos stay in the browser.

## Sample data
The six schemes, rules, fees and times in `server.py` are illustrative samples, marked as such in the UI. Verify each against the official portal (`src` field) before real use. Unknown fee or time is shown as "not confirmed", never guessed.
