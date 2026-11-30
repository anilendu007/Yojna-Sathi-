"""Yojna Sathi: voice-first scheme assistant. Stdlib-only server (static files + /api/turn)."""
import copy, json, os, re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(os.environ.get("PORT", "3000"))
STATIC = Path(__file__).parent / "static"
def T(hi, en): return {"hi": hi, "en": en}
def both(a, b): return T(a["hi"] + " " + b["hi"], a["en"] + " " + b["en"])

# ---- SAMPLE DATA: illustrative only. Verify rules, fees and times on the official portal (src) before real use.
DOCS = {"aadhaar": T("आधार कार्ड", "Aadhaar card"), "bank": T("बैंक पासबुक", "bank passbook"),
        "ration": T("राशन कार्ड", "ration card"), "death": T("मृत्यु प्रमाण पत्र", "death certificate"),
        "address": T("पते का प्रमाण", "address proof"), "photo": T("पासपोर्ट फोटो", "passport photo"),
        "school": T("स्कूल का प्रमाण", "school certificate"), "income": T("आय प्रमाण पत्र", "income certificate")}
SCHEMES = {
    "pension": dict(name=T("पेंशन (विधवा / वृद्धावस्था)", "Pension (widow / old-age)"), fee=0, days="15-30", docs=["aadhaar", "bank", "ration"], src="nsap.nic.in"),
    "health": dict(name=T("स्वास्थ्य बीमा", "Health insurance"), fee=0, days="7", docs=["aadhaar", "ration"], src="pmjay.gov.in"),
    "ration": dict(name=T("राशन कार्ड", "Ration card"), fee=0, days="30", docs=["aadhaar", "address", "photo"], src="nfsa.gov.in"),
    "housing": dict(name=T("आवास योजना", "Housing scheme"), fee=None, days=None, docs=["aadhaar", "bank", "ration"], src="pmayg.nic.in"),
    "scholarship": dict(name=T("छात्रवृत्ति", "Scholarship"), fee=0, days="30-60", docs=["aadhaar", "bank", "school", "income"], src="scholarships.gov.in"),
    "skill": dict(name=T("कौशल प्रशिक्षण", "Skill training"), fee=0, days="7-15", docs=["aadhaar", "bank", "photo"], src="pmkvyofficial.org"),
}

# ---- Rules: (status, fact still needed, reason). status is yes / no / unknown.
def r_pension(f):
    a, w = f.get("age"), f.get("widowed")
    if a is None: return "unknown", "age", None
    if a >= 60: return "yes", None, "old"
    if a >= 40:
        if w is None: return "unknown", "widowed", None
        return ("yes", None, "widow") if w and f.get("female") is not False else ("no", None, None)
    return "no", None, None
def r_health(f):
    if (f.get("age") or 0) >= 70: return "yes", None, "age70"
    li = f.get("low_income")
    if li is None: return "unknown", "low_income", None
    return ("yes", None, "poor") if li else ("no", None, None)
def r_ration(f):
    h = f.get("has_ration")
    if h is None: return "unknown", "has_ration", None
    return ("no", None, None) if h else ("yes", None, "noration")
def r_housing(f):
    p, li = f.get("pucca"), f.get("low_income")
    if p: return "no", None, None
    if p is None: return "unknown", "pucca", None
    if li is None: return "unknown", "low_income", None
    return ("yes", None, "kutcha") if li else ("no", None, None)
def r_scholarship(f):
    s = f.get("school_child")
    if s is None: return "unknown", "school_child", None
    return ("yes", None, "student") if s else ("no", None, None)
def r_skill(f):
    a = f.get("age")
    if a is None: return "unknown", "age", None
    if not 18 <= a <= 45: return "no", None, None
    w = f.get("wage")
    if w is None: return "unknown", "wage", None
    return ("yes", None, "wage") if w else ("no", None, None)
RULES = dict(pension=r_pension, health=r_health, ration=r_ration, housing=r_housing, scholarship=r_scholarship, skill=r_skill)

WHY = {"old": T("आपकी उम्र 60 साल या ज़्यादा है।", "You are 60 or older."),
       "widow": T("आप विधवा हैं और आपकी उम्र 40 साल से ऊपर है।", "You are a widow aged 40 or more."),
       "age70": T("आपकी उम्र 70 साल या ज़्यादा है।", "You are 70 or older."),
       "poor": T("आपके घर की कमाई कम है।", "Your household income is low."),
       "noration": T("आपके पास राशन कार्ड नहीं है, नया बन सकता है।", "You have no ration card, so you can apply for one."),
       "kutcha": T("आपका घर कच्चा है और कमाई कम है।", "Your house is not concrete and income is low."),
       "student": T("आपका बच्चा पढ़ाई कर रहा है।", "Your child is studying."),
       "wage": T("आपकी उम्र काम की है और काम की कमी है।", "You are of working age and short of work.")}
MAYBE = T("पक्का नहीं है, कुछ जानकारी बाकी है।", "Not certain yet, some information is missing.")
Q = {"age": T("आपकी उम्र कितनी है?", "How old are you?"),
     "widowed": T("क्या आपके जीवनसाथी का देहांत हो चुका है? हाँ या नहीं।", "Has your spouse passed away? Yes or no."),
     "low_income": T("क्या आपके घर की कमाई बहुत कम है? हाँ या नहीं।", "Is your household income very low? Yes or no."),
     "has_ration": T("क्या आपके पास राशन कार्ड है? हाँ या नहीं।", "Do you have a ration card? Yes or no."),
     "pucca": T("क्या आपका पक्का मकान है? हाँ या नहीं।", "Do you own a concrete house? Yes or no."),
     "school_child": T("क्या आपका कोई बच्चा स्कूल या कॉलेज में पढ़ता है? हाँ या नहीं।", "Does any child of yours study in school or college? Yes or no."),
     "wage": T("क्या आप मज़दूरी करते हैं या अभी काम नहीं है? हाँ या नहीं।", "Do you do daily-wage work, or have no work now? Yes or no.")}
RETRY = T("माफ़ कीजिए, समझ नहीं आया। अपनी उम्र और हालात बताइए। जैसे: मेरी उम्र 65 साल है, पति नहीं रहे।",
          "Sorry, I did not catch that. Tell me your age and situation, for example: I am 65 and my husband died.")
YN = T("हाँ या नहीं में बताइए।", "Please answer yes or no.")

# ---- Language understanding: Hindi (Devanagari), romanised Hindi and English keywords
DK = re.compile(r"pata nahi|pta nahi|पता नहीं|मालूम नहीं|nahi pata|नहीं पता|don't know|dont know|not sure")
DEATH = r"(died|death|passed|expired|dead|guzar|gujar|गुज़र|गुजर|देहांत|निधन|मृत्यु|नहीं रहे|nahi rahe|mar gaye|मर गए)"
YES = {"haan", "han", "ha", "haa", "haanji", "yes", "yeah", "yep", "ji", "sahi", "theek", "correct", "right", "हाँ", "हां", "हा", "जी", "सही", "ठीक"}
NO = {"nahi", "nahin", "nope", "no", "not", "galat", "na", "नहीं", "नही", "ना", "गलत"}
NUMW = {"चालीस": 40, "पैंतालीस": 45, "पचास": 50, "पचपन": 55, "साठ": 60, "पैंसठ": 65, "सत्तर": 70, "पचहत्तर": 75, "अस्सी": 80,
        "पचासी": 85, "नब्बे": 90, "तीस": 30, "पैंतीस": 35, "पच्चीस": 25, "बीस": 20}
NUMS = sorted(NUMW.items(), key=lambda kv: -len(kv[0]))
AGE_PATS = [r"(\d{1,3})\s*(?:saal|sal|साल|वर्ष|years?|yrs?|yr)", r"(?:umar|umr|उम्र|आयु|age)\D{0,12}(\d{1,3})", r"(?:\bi am|\bi'm|\bmain)\s+(\d{1,3})\b"]

PRED = {"है", "हैं", "hai", "hain", "hu", "hun", "हूँ", "हूं", "have", "has", "had", "था", "थी", "tha", "thi", "is", "are", "am"}
PRE_STOP = {"है", "हैं", "hai", "hain"}
POST_NEG = {"nahi", "nahin", "nhi", "नहीं", "नही"}
PRE_NEG = {"no", "not", "without", "bina", "बिना", "don't", "dont"}
def toks(t): return re.findall(r"[a-z0-9\u0900-\u097f']+", t.lower())
def neg_near(t, m):
    """Is the matched word negated? Speech transcripts have no punctuation, so stop at the verb (है / hai / have)."""
    for w in toks(t[m.end():])[:4]:
        if w in PRED: break
        if w in POST_NEG: return True
    for w in toks(t[:m.start()])[::-1][:3]:
        if w in PRE_STOP: break
        if w in PRE_NEG: return True
    return False
def yesno(t):
    w = set(re.findall(r"[a-z0-9\u0900-\u097f']+", t.lower()))
    return False if w & NO else True if w & YES else None
def age_in(t):
    m = re.search(r"\d{1,3}", t)
    if m and 0 < int(m.group()) < 121: return int(m.group())
    for w, n in NUMS:
        if w in t: return n

def extract(text):
    t, f = text.lower(), {}
    for p in AGE_PATS:
        m = re.search(p, t)
        if m and 0 < int(m.group(1)) < 121: f["age"] = int(m.group(1)); break
    else:
        for w, n in NUMS:
            if re.search(w + r"\s*(?:saal|sal|साल|वर्ष)", t): f["age"] = n; break
    if re.search(r"(patni|wife|पत्नी)\D{0,30}" + DEATH, t): f.update(widowed=True, female=False)
    elif re.search(r"vidhwa|widow|विधवा|(pati|husband|पति)\D{0,30}" + DEATH, t): f.update(widowed=True, female=True)
    if "female" not in f:
        if re.search(r"mahila|aurat|woman|\bfemale\b|महिला|औरत", t): f["female"] = True
        elif re.search(r"\bman\b|\bmale\b|aadmi|purush|आदमी|पुरुष", t): f["female"] = False
    m = re.search(r"ration|राशन", t)
    if m: f["has_ration"] = not neg_near(t, m)
    if re.search(r"garib|गरीब|poor|\bbpl\b|kam kamai|कम कमाई|low income", t): f["low_income"] = True
    m = re.search(r"pakka|pucca|पक्का", t)
    if re.search(r"kaccha|kachcha|कच्चा|jhopdi|झोपड़ी|\bhut\b|mud house", t): f["pucca"] = False
    elif m: f["pucca"] = not neg_near(t, m)
    if re.search(r"school|college|स्कूल|कॉलेज|padh|पढ़|stud", t) and re.search(r"bachch|bache|beta|beti|बच्च|बेटा|बेटी|\bson\b|daughter|child|kids?", t): f["school_child"] = True
    if re.search(r"mazdoori|majdoori|मज़दूरी|मजदूरी|daily wage|labou?r|berozgar|बेरोज़गार|बेरोजगार|unemployed|kaam nahi|काम नहीं", t): f["wage"] = True
    return f

KEYS = {"pension": "pension|पेंशन", "health": "health|ayushman|आयुष्मान|swasth|स्वास्थ्य|bima|बीमा|ilaj|इलाज", "ration": "ration|राशन",
        "housing": "housing|house|ghar|घर|awas|आवास", "scholarship": "scholar|chhatra|छात्रवृत्ति|vajifa|वजीफा", "skill": "skill|training|कौशल|प्रशिक्षण"}
ORD = [r"pehla|पहला|first|\bone\b|\b1\b|एक", r"doosra|dusra|दूसरा|second|\btwo\b|\b2\b|दो", r"teesra|तीसरा|third|\bthree\b|\b3\b|तीन"]
def pick(t, ids):
    t = t.lower()
    for sid in ids:
        if re.search(KEYS[sid], t): return sid
    for i, o in enumerate(ORD):
        if i < len(ids) and re.search(o, t): return ids[i]

# ---- Dialogue
def describe(f):
    hi, en = [], []
    def add(a, b): hi.append(a); en.append(b)
    if "age" in f: add(f"उम्र {f['age']} साल", f"age {f['age']}")
    if "female" in f: add("महिला" if f["female"] else "पुरुष", "a woman" if f["female"] else "a man")
    if f.get("widowed"): add("जीवनसाथी का देहांत", "spouse has passed away")
    if "has_ration" in f: add("राशन कार्ड है" if f["has_ration"] else "राशन कार्ड नहीं है", "has a ration card" if f["has_ration"] else "no ration card")
    if f.get("low_income"): add("कमाई कम है", "low income")
    if "pucca" in f: add("पक्का घर" if f["pucca"] else "कच्चा घर", "concrete house" if f["pucca"] else "no concrete house")
    if f.get("school_child"): add("बच्चा पढ़ाई कर रहा है", "a child is studying")
    if f.get("wage"): add("मज़दूरी या काम की कमी", "daily-wage work or no work")
    return ", ".join(hi), ", ".join(en)
def confirm_msg(f):
    hi, en = describe(f)
    return T(f"मैंने समझा: {hi}। क्या यह सही है? हाँ या नहीं बोलिए।", f"I understood: {en}. Is that right? Say yes or no.")
def evaluate(f):
    out = []
    for sid, rule in RULES.items():
        s, need, why = rule(f)
        if s != "no": out.append(dict(id=sid, status=s, need=need, why=why))
    return sorted(out, key=lambda m: m["status"] != "yes")
def next_need(f, st):
    skip, counts = set(st["asked"]) | set(st["unk"]), {}
    for m in evaluate(f):
        if m["status"] == "unknown" and m["need"] not in skip: counts[m["need"]] = counts.get(m["need"], 0) + 1
    return max(counts, key=counts.get) if counts and len(st["asked"]) < 4 else None
def fee_t(s):
    return T("आवेदन मुफ़्त है, किसी को पैसे न दें", "Applying is free, do not pay anyone") if s["fee"] == 0 else T("शुल्क पक्का नहीं है, CSC पर पूछिए", "Fee not confirmed, ask at the CSC")
def days_t(s):
    return T(f"लगभग {s['days']} दिन", f"about {s['days']} days") if s["days"] else T("समय पक्का नहीं है", "time not confirmed")
def docs_for(sid, f):
    d = list(SCHEMES[sid]["docs"])
    if sid == "pension" and f.get("widowed") and f.get("female") is not False: d.append("death")
    return d
def docq(d): return T(f"क्या आपके पास {DOCS[d]['hi']} है? हाँ या नहीं।", f"Do you have your {DOCS[d]['en']}? Yes or no.")
def names(ids, l): return ", ".join(DOCS[i][l] for i in ids) or ("कुछ नहीं" if l == "hi" else "none")

def advance(st):
    q = next_need(st["facts"], st)
    if q:
        st.update(phase="ask", q=q); st["asked"].append(q); return Q[q]
    ms = evaluate(st["facts"])[:3]; st["phase"] = "results"
    if not ms: return T("अभी कोई पक्की योजना नहीं मिली। नज़दीकी CSC पर पूछिए।", "No clear scheme found yet. Please ask at the nearest CSC.")
    hi = ", ".join(SCHEMES[m["id"]]["name"]["hi"] for m in ms); en = ", ".join(SCHEMES[m["id"]]["name"]["en"] for m in ms)
    return T(f"आपके लिए ये योजनाएँ हो सकती हैं: {hi}। किसी का नाम बोलिए या दबाइए। यह नमूना जानकारी है, CSC पर पक्का करें।",
             f"You may qualify for: {en}. Say or tap one. This is sample data; confirm at the CSC.")

def summary(st):
    s, dv = SCHEMES[st["chosen"]], st["docs"]
    have, miss = [d for d, v in dv.items() if v], [d for d, v in dv.items() if not v]
    nh, ne, fee, dys = s["name"]["hi"], s["name"]["en"], fee_t(s), days_t(s)
    say = T(f"{nh}: {fee['hi']}; {dys['hi']}। साथ ले जाएँ: {names(have, 'hi')}। बनवाना है: {names(miss, 'hi')}। नीचे का वाक्य क्लर्क को सुनाइए।",
            f"{ne}: {fee['en']}; {dys['en']}. Bring: {names(have, 'en')}. Still to get: {names(miss, 'en')}. Read the line below to the clerk.")
    gh = f"{names(miss, 'hi')} नहीं है, कृपया बताइए कैसे बनेगा।" if miss else "मेरे पास सभी कागज़ हैं।"
    ge = f"I do not have {names(miss, 'en')}; please tell me how to get it." if miss else "I have all the documents."
    clerk = T(f"मुझे {nh} के लिए आवेदन करना है। मेरे पास {names(have, 'hi')} है। {gh}", f"I want to apply for {ne}. I have {names(have, 'en')}. {ge}")
    steps = [T(f"साथ रखिए: {names(have, 'hi')}।", f"Carry: {names(have, 'en')}."), T("नज़दीकी CSC या ब्लॉक ऑफिस जाइए।", "Go to the nearest CSC or block office."),
             T(f"ऑपरेटर को योजना का नाम बताइए: {nh}।", f"Tell the operator the scheme: {ne}."),
             T("फ़ॉर्म पर नाम और नंबर जाँचिए। रसीद या आवेदन नंबर माँगिए।", "Check the name and numbers on the form. Ask for the receipt or application number.")]
    return say, dict(clerk=clerk, steps=steps)

NEW = dict(phase="start", facts={}, pending={}, q=None, asked=[], unk=[], chosen=None, docs={}, tries=0)

def turn(st, text):
    f, t, ph, extra = st["facts"], (text or "").strip(), st["phase"], {}
    if ph == "start":
        new = extract(t)
        if new: st.update(phase="confirm", pending=new, tries=0); say = confirm_msg(new)
        else: st["tries"] += 1; say = RETRY
    elif ph == "confirm":
        yn = yesno(t)
        if yn is True: f.update(st["pending"]); st["pending"] = {}; say = advance(st)
        elif yn is False: st.update(phase="start", pending={}); say = T("ठीक है, दोबारा बताइए।", "OK, please tell me again.")
        else:
            new = extract(t)
            if new: st["pending"].update(new); say = confirm_msg(st["pending"])
            else: say = YN
    elif ph == "ask":
        q = st["q"]
        if DK.search(t.lower()): st["unk"].append(q); say = advance(st)
        elif q == "age":
            a = age_in(t)
            if a: f["age"] = a; say = advance(st)
            else: say = Q["age"]
        else:
            yn = yesno(t)
            if yn is None: say = both(YN, Q[q])
            else: f[q] = yn; say = advance(st)
    elif ph == "results":
        ms = evaluate(f)[:3]; sid = pick(t, [m["id"] for m in ms])
        if sid:
            m = next(x for x in ms if x["id"] == sid); s = SCHEMES[sid]; ds = docs_for(sid, f)
            st.update(chosen=sid, phase="docs", docs={}, q=ds[0])
            why, fee, dys = WHY.get(m["why"], MAYBE), fee_t(s), days_t(s)
            say = both(T(f"{why['hi']} {fee['hi']}; {dys['hi']}।", f"{why['en']} {fee['en']}; {dys['en']}."), docq(ds[0]))
        else: say = T("योजना का नाम बोलिए, जैसे पेंशन।", "Say the scheme name, for example pension.")
    elif ph == "docs":
        yn, ds = yesno(t), docs_for(st["chosen"], f)
        if yn is None: say = both(YN, docq(st["q"]))
        else:
            st["docs"][st["q"]] = yn; i = ds.index(st["q"])
            if i + 1 < len(ds): st["q"] = ds[i + 1]; say = docq(st["q"])
            else: st["phase"] = "done"; say, extra = summary(st)
    else: say, extra = summary(st)
    return say, extra

def respond(state, text):
    st = {**copy.deepcopy(NEW), **state}
    say, extra = turn(st, text)
    f, ph, cards, docs = st["facts"], st["phase"], [], []
    if ph in ("results", "docs", "done"):
        for m in evaluate(f)[:3]:
            s = SCHEMES[m["id"]]
            cards.append(dict(id=m["id"], name=s["name"], status=m["status"], days=s["days"], badge="free" if s["fee"] == 0 else "unknown", badge_text=fee_t(s)))
    if ph in ("docs", "done") and st["chosen"]:
        docs = [dict(id=d, name=DOCS[d], have=st["docs"].get(d)) for d in docs_for(st["chosen"], f)]
    return dict(state=st, say=say, cards=cards, docs=docs, **extra)

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/api/health": return self._send(200, b'{"ok":true}')
        if p == "/api/config": return self._send(200, json.dumps({"lang": os.environ.get("DEFAULT_LANG", "hi")}).encode())
        f = (STATIC / ("index.html" if p == "/" else p.lstrip("/"))).resolve()
        if STATIC.resolve() not in f.parents or not f.is_file(): return self._send(404, b"not found", "text/plain")
        ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}.get(f.suffix, "application/octet-stream")
        self._send(200, f.read_bytes(), ctype)
    def do_POST(self):
        if self.path != "/api/turn": return self._send(404, b"{}")
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            self._send(200, json.dumps(respond(d.get("state") or {}, d.get("text", "")), ensure_ascii=False).encode())
        except Exception as e:
            self._send(400, json.dumps({"error": str(e)}).encode())
    def log_message(self, *a): pass

if __name__ == "__main__":
    print(f"Yojna Sathi is running. Open http://localhost:{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
