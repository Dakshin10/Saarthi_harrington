// Plain-English lines for the derived events the phone sends. Built from closed values only
// (kind, label, source, skill id), never from message text.
import { isLang, type FamilyEvent, type Lang } from "./types";

const SOURCES: Record<string, string> = {
  sms: "an SMS",
  whatsapp: "a WhatsApp message",
  screen: "the screen",
  share: "a shared message",
  call: "a call",
};

function str(e: FamilyEvent, key: string): string {
  const v = e.params[key];
  return typeof v === "string" ? v : "";
}

export function skillName(skillId: string): string {
  const tail = skillId.split(".").pop() ?? skillId;
  return tail.replace(/_/g, " ");
}

export function eventWords(e: FamilyEvent): string {
  const label = str(e, "label") || "a medicine";
  const source = SOURCES[str(e, "source")] ?? "a message";
  const skill = str(e, "skill_id") ? skillName(str(e, "skill_id")) : "a lesson";
  switch (e.kind) {
    case "dose_taken":
      return `Took ${label}`;
    case "dose_snoozed":
      return `Snoozed ${label}`;
    case "missed_dose":
      return `Missed ${label}`;
    case "scam_flagged":
      return `Stopped a scam in ${source}`;
    case "scam_high":
      return `Warned about a likely scam in ${source}`;
    case "red_flag":
      return "Health warning: Saarthi offered to call for help";
    case "task_sent":
      return `Lesson sent: ${skill}`;
    case "task_accepted":
      return `Lesson accepted: ${skill}`;
    case "task_declined":
      return `Lesson declined: ${skill}`;
    case "task_stopped":
      return `Lesson stopped partway: ${skill}`;
    case "task_done":
      return `Lesson finished: ${skill}`;
    case "skill_learned":
      return `Learned: ${skill}`;
    case "read_done":
      return "Read something aloud";
    case "pairing_connected":
      return `${label === "a medicine" ? "A family member" : label} joined`;
    case "consent_changed":
      return "Changed a privacy setting";
    default:
      return "Something happened";
  }
}

/** Her family member's language when the website speaks it, English otherwise. */
function pick(lang: string | null | undefined): Lang {
  return isLang(lang) ? lang : "en";
}

// ---- Memory pages (Maga port M2). Copy adapted from Maga's web app, "Maga" -> "Saarthi".
// TA, HI, KN, TE and ML lines NEED NATIVE REVIEW.

export type MemoryWords = {
  memoryTitle: string;
  memorySub: (name: string) => string;
  graphHint: string;
  factsOn: (label: string, n: number) => string;
  hide: string;
  hidden: string;
  off: (name: string) => string;
  empty: (name: string) => string;
  unreachable: string;
  remembersTitle: string;
  remembersSub: (name: string) => string;
  xrayTitle: string;
  xraySub: (name: string) => string;
  xrayEmpty: (name: string) => string;
  reads: (read: number, known: number, name: string) => string;
  howFound: string;
  latest: string;
  kinds: Record<string, string>;
  why: Record<string, string>;
};

const KINDS_EN = {
  person: "People", doctor: "Doctors", medication: "Medicines", place: "Places", condition: "Conditions",
  routine: "Routines", preference: "Likes", fact: "Other things", episode: "Conversations", action: "Things Saarthi did",
};

export const MEMORY_WORDS: Record<Lang, MemoryWords> = {
  en: {
    memoryTitle: "What Saarthi remembers",
    memorySub: (n) => `The people, medicines and places ${n} saved, and how they connect.`,
    graphHint: "Pick a circle to see what Saarthi remembers about it.",
    factsOn: (l, n) => `${l}: ${n} ${n === 1 ? "fact" : "facts"}`,
    hide: "Hide",
    hidden: "Hidden from these pages.",
    off: (n) => `${n} has not turned on memory sharing. On their phone: Settings, then "Show my family what Saarthi remembers". Saarthi still remembers on their phone; it is not shared until they say yes.`,
    empty: (n) => `Nothing shared yet. When ${n} saves a name, a medicine or a place, it shows here.`,
    unreachable: "Couldn't reach Saarthi's memory. Try again in a minute.",
    remembersTitle: "Everything Saarthi keeps",
    remembersSub: (n) => `Each fact ${n} shared, by kind. Hide one and it leaves these pages.`,
    xrayTitle: "How Saarthi remembers",
    xraySub: (n) => `Saarthi doesn't reread everything it knows about ${n} each time. For every question it picks the few facts that matter, and here you can see exactly which.`,
    xrayEmpty: (n) => `Nothing to show yet. The next time ${n} talks to Saarthi with this turned on, you'll see what it looked at here.`,
    reads: (r, k, n) => (k > r ? `For a typical question Saarthi reads ${r} tokens, out of ${k} it knows about ${n}.` : `For a typical question Saarthi reads ${r} tokens.`),
    howFound: "How it found them",
    latest: "Latest questions",
    kinds: KINDS_EN,
    why: { bm25: "Memory search", vector: "Meaning match", graph: "Family graph", recent: "Recent", profile: "Profile", now: "Right now" },
  },
  ta: {
    memoryTitle: "சாரதி நினைவில் வைத்திருப்பவை",
    memorySub: (n) => `${n} சேமித்த நபர்கள், மருந்துகள், இடங்கள், அவை எப்படி இணைகின்றன.`,
    graphHint: "ஒரு வட்டத்தைத் தொட்டால், அதைப் பற்றி சாரதி நினைவில் வைத்திருப்பது தெரியும்.",
    factsOn: (l, n) => `${l}: ${n} தகவல்`,
    hide: "மறை",
    hidden: "இந்தப் பக்கங்களில் இருந்து மறைக்கப்பட்டது.",
    off: (n) => `${n} நினைவுப் பகிர்வை இயக்கவில்லை. அவர்கள் போனில்: அமைப்புகள், பின் "சாரதி நினைவில் வைத்திருப்பதை என் குடும்பத்தினருக்கு காட்டு". அவர்கள் ஆம் சொல்லும் வரை எதுவும் பகிரப்படாது.`,
    empty: (n) => `இன்னும் எதுவும் பகிரப்படவில்லை. ${n} ஒரு பெயர், மருந்து அல்லது இடத்தைச் சேமித்தால் இங்கே தெரியும்.`,
    unreachable: "சாரதியின் நினைவை அடைய முடியவில்லை. ஒரு நிமிடம் கழித்து முயற்சிக்கவும்.",
    remembersTitle: "சாரதி வைத்திருப்பவை அனைத்தும்",
    remembersSub: (n) => `${n} பகிர்ந்த ஒவ்வொரு தகவலும், வகைப்படி. மறைத்தால் இந்தப் பக்கங்களில் இருந்து போய்விடும்.`,
    xrayTitle: "சாரதி எப்படி நினைவில் வைக்கிறது",
    xraySub: (n) => `ஒவ்வொரு கேள்விக்கும் ${n} பற்றித் தெரிந்த எல்லாவற்றையும் சாரதி மீண்டும் படிப்பதில்லை. தேவையான சில தகவல்களை மட்டும் எடுக்கிறது; அவை எவை என்று இங்கே பார்க்கலாம்.`,
    xrayEmpty: (n) => `இன்னும் காட்ட எதுவும் இல்லை. அடுத்த முறை ${n} சாரதியிடம் பேசும்போது இங்கே தெரியும்.`,
    reads: (r, k, n) => (k > r ? `ஒரு கேள்விக்கு சாரதி ${r} டோக்கன்களைப் படிக்கிறது; ${n} பற்றி மொத்தம் ${k} தெரியும்.` : `ஒரு கேள்விக்கு சாரதி ${r} டோக்கன்களைப் படிக்கிறது.`),
    howFound: "எப்படிக் கண்டுபிடித்தது",
    latest: "சமீபத்திய கேள்விகள்",
    kinds: { person: "நபர்கள்", doctor: "மருத்துவர்கள்", medication: "மருந்துகள்", place: "இடங்கள்", condition: "உடல்நிலைகள்", routine: "வழக்கங்கள்", preference: "விருப்பங்கள்", fact: "பிற", episode: "உரையாடல்கள்", action: "சாரதி செய்தவை" },
    why: { bm25: "நினைவுத் தேடல்", vector: "பொருள் பொருத்தம்", graph: "குடும்ப வரைபடம்", recent: "சமீபத்தியது", profile: "சுயவிவரம்", now: "இப்போது" },
  },
  hi: {
    memoryTitle: "सारथी क्या याद रखता है",
    memorySub: (n) => `${n} के सहेजे लोग, दवाइयाँ और जगहें, और वे कैसे जुड़ी हैं।`,
    graphHint: "किसी गोले को चुनें, देखें सारथी उसके बारे में क्या याद रखता है।",
    factsOn: (l, n) => `${l}: ${n} बातें`,
    hide: "छिपाएं",
    hidden: "इन पन्नों से छिपा दिया गया।",
    off: (n) => `${n} ने याद साझा करना चालू नहीं किया है। उनके फ़ोन पर: सेटिंग्स, फिर "सारथी जो याद रखता है, वह मेरे परिवार को दिखाएं"। उनकी हाँ के बिना कुछ साझा नहीं होता।`,
    empty: (n) => `अभी कुछ साझा नहीं हुआ। जब ${n} कोई नाम, दवा या जगह सहेजेंगे, वह यहाँ दिखेगी।`,
    unreachable: "सारथी की याद तक नहीं पहुँच पाए। एक मिनट बाद फिर कोशिश करें।",
    remembersTitle: "सारथी जो कुछ रखता है",
    remembersSub: (n) => `${n} की साझा की हर बात, प्रकार के अनुसार। छिपाएं तो वह इन पन्नों से हट जाएगी।`,
    xrayTitle: "सारथी कैसे याद रखता है",
    xraySub: (n) => `सारथी हर बार ${n} के बारे में सब कुछ दोबारा नहीं पढ़ता। हर सवाल के लिए वह कुछ ज़रूरी बातें चुनता है, और यहाँ आप देख सकते हैं कि कौन सी।`,
    xrayEmpty: (n) => `अभी दिखाने को कुछ नहीं। अगली बार ${n} सारथी से बात करेंगे तो यहाँ दिखेगा।`,
    reads: (r, k, n) => (k > r ? `एक सवाल के लिए सारथी ${r} टोकन पढ़ता है, ${n} के बारे में जानी ${k} में से।` : `एक सवाल के लिए सारथी ${r} टोकन पढ़ता है।`),
    howFound: "कैसे ढूँढा",
    latest: "हाल के सवाल",
    kinds: { person: "लोग", doctor: "डॉक्टर", medication: "दवाइयाँ", place: "जगहें", condition: "बीमारियाँ", routine: "दिनचर्या", preference: "पसंद", fact: "अन्य बातें", episode: "बातचीत", action: "सारथी ने क्या किया" },
    why: { bm25: "याद में खोज", vector: "अर्थ से मेल", graph: "परिवार का नक्शा", recent: "हाल का", profile: "प्रोफ़ाइल", now: "अभी" },
  },
  kn: {
    memoryTitle: "ಸಾರಥಿ ನೆನಪಿಟ್ಟುಕೊಂಡಿರುವುದು",
    memorySub: (n) => `${n} ಅವರು ಉಳಿಸಿದ ವ್ಯಕ್ತಿಗಳು, ಔಷಧಿಗಳು, ಸ್ಥಳಗಳು ಮತ್ತು ಅವು ಹೇಗೆ ಒಂದಕ್ಕೊಂದು ಸಂಬಂಧಿಸಿವೆ.`,
    graphHint: "ಒಂದು ವೃತ್ತವನ್ನು ಆರಿಸಿ, ಅದರ ಬಗ್ಗೆ ಸಾರಥಿ ಏನು ನೆನಪಿಟ್ಟಿದೆ ಎಂದು ನೋಡಿ.",
    factsOn: (l, n) => `${l}: ${n} ಮಾಹಿತಿ`,
    hide: "ಮರೆಮಾಡಿ",
    hidden: "ಈ ಪುಟಗಳಿಂದ ಮರೆಮಾಡಲಾಗಿದೆ.",
    off: (n) => `${n} ಅವರು ನೆನಪು ಹಂಚಿಕೆಯನ್ನು ಆನ್ ಮಾಡಿಲ್ಲ. ಅವರ ಫೋನ್‌ನಲ್ಲಿ: ಸೆಟ್ಟಿಂಗ್ಸ್, ನಂತರ "ಸಾರಥಿ ನೆನಪಿಟ್ಟಿರುವುದನ್ನು ನನ್ನ ಕುಟುಂಬಕ್ಕೆ ತೋರಿಸಿ". ಅವರು ಹೌದು ಎನ್ನುವವರೆಗೆ ಏನೂ ಹಂಚಿಕೊಳ್ಳಲಾಗುವುದಿಲ್ಲ.`,
    empty: (n) => `ಇನ್ನೂ ಏನೂ ಹಂಚಿಕೊಂಡಿಲ್ಲ. ${n} ಅವರು ಒಂದು ಹೆಸರು, ಔಷಧಿ ಅಥವಾ ಸ್ಥಳವನ್ನು ಉಳಿಸಿದಾಗ ಅದು ಇಲ್ಲಿ ಕಾಣಿಸುತ್ತದೆ.`,
    unreachable: "ಸಾರಥಿಯ ನೆನಪನ್ನು ತಲುಪಲು ಆಗಲಿಲ್ಲ. ಒಂದು ನಿಮಿಷದ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    remembersTitle: "ಸಾರಥಿ ಇಟ್ಟುಕೊಂಡಿರುವುದೆಲ್ಲ",
    remembersSub: (n) => `${n} ಅವರು ಹಂಚಿಕೊಂಡ ಪ್ರತಿಯೊಂದು ಮಾಹಿತಿ, ಬಗೆಯ ಪ್ರಕಾರ. ಮರೆಮಾಡಿದರೆ ಅದು ಈ ಪುಟಗಳಿಂದ ಹೋಗುತ್ತದೆ.`,
    xrayTitle: "ಸಾರಥಿ ಹೇಗೆ ನೆನಪಿಟ್ಟುಕೊಳ್ಳುತ್ತದೆ",
    xraySub: (n) => `ಪ್ರತಿ ಸಲ ${n} ಅವರ ಬಗ್ಗೆ ತಿಳಿದಿರುವುದೆಲ್ಲವನ್ನೂ ಸಾರಥಿ ಮತ್ತೆ ಓದುವುದಿಲ್ಲ. ಪ್ರತಿ ಪ್ರಶ್ನೆಗೆ ಬೇಕಾದ ಕೆಲವು ಮಾಹಿತಿಗಳನ್ನು ಮಾತ್ರ ಆರಿಸುತ್ತದೆ; ಅವು ಯಾವುವು ಎಂದು ಇಲ್ಲಿ ನೋಡಬಹುದು.`,
    xrayEmpty: (n) => `ಇನ್ನೂ ತೋರಿಸಲು ಏನೂ ಇಲ್ಲ. ಮುಂದಿನ ಸಲ ${n} ಅವರು ಸಾರಥಿಯೊಂದಿಗೆ ಮಾತನಾಡಿದಾಗ ಇಲ್ಲಿ ಕಾಣಿಸುತ್ತದೆ.`,
    reads: (r, k, n) => (k > r ? `ಒಂದು ಪ್ರಶ್ನೆಗೆ ಸಾರಥಿ ${r} ಟೋಕನ್‌ಗಳನ್ನು ಓದುತ್ತದೆ; ${n} ಅವರ ಬಗ್ಗೆ ಒಟ್ಟು ${k} ತಿಳಿದಿದೆ.` : `ಒಂದು ಪ್ರಶ್ನೆಗೆ ಸಾರಥಿ ${r} ಟೋಕನ್‌ಗಳನ್ನು ಓದುತ್ತದೆ.`),
    howFound: "ಹೇಗೆ ಕಂಡುಹಿಡಿಯಿತು",
    latest: "ಇತ್ತೀಚಿನ ಪ್ರಶ್ನೆಗಳು",
    kinds: { person: "ವ್ಯಕ್ತಿಗಳು", doctor: "ವೈದ್ಯರು", medication: "ಔಷಧಿಗಳು", place: "ಸ್ಥಳಗಳು", condition: "ಆರೋಗ್ಯ ಸ್ಥಿತಿಗಳು", routine: "ದಿನಚರಿ", preference: "ಇಷ್ಟಗಳು", fact: "ಇತರೆ", episode: "ಮಾತುಕತೆಗಳು", action: "ಸಾರಥಿ ಮಾಡಿದ್ದು" },
    why: { bm25: "ನೆನಪಿನ ಹುಡುಕಾಟ", vector: "ಅರ್ಥದ ಹೊಂದಾಣಿಕೆ", graph: "ಕುಟುಂಬದ ನಕ್ಷೆ", recent: "ಇತ್ತೀಚಿನದು", profile: "ಪ್ರೊಫೈಲ್", now: "ಈಗ" },
  },
  te: {
    memoryTitle: "సారథి గుర్తుంచుకున్నవి",
    memorySub: (n) => `${n} గారు దాచిన వ్యక్తులు, మందులు, ప్రదేశాలు, అవి ఎలా ఒకదానికొకటి కలిసి ఉన్నాయో.`,
    graphHint: "ఒక వృత్తాన్ని ఎంచుకోండి, దాని గురించి సారథి ఏమి గుర్తుంచుకుందో చూడండి.",
    factsOn: (l, n) => `${l}: ${n} విషయాలు`,
    hide: "దాచు",
    hidden: "ఈ పేజీల నుండి దాచబడింది.",
    off: (n) => `${n} గారు జ్ఞాపకాలను పంచుకోవడం ఆన్ చేయలేదు. వారి ఫోన్‌లో: సెట్టింగ్‌లు, తర్వాత "సారథి గుర్తుంచుకున్నవి నా కుటుంబానికి చూపించు". వారు అవును అనే వరకు ఏదీ పంచుకోబడదు.`,
    empty: (n) => `ఇంకా ఏదీ పంచుకోలేదు. ${n} గారు ఒక పేరు, మందు లేదా ప్రదేశాన్ని దాచినప్పుడు అది ఇక్కడ కనిపిస్తుంది.`,
    unreachable: "సారథి జ్ఞాపకాన్ని చేరలేకపోయాం. ఒక నిమిషం తర్వాత మళ్ళీ ప్రయత్నించండి.",
    remembersTitle: "సారథి దగ్గర ఉన్నవన్నీ",
    remembersSub: (n) => `${n} గారు పంచుకున్న ప్రతి విషయం, రకం ప్రకారం. దాచితే అది ఈ పేజీల నుండి వెళ్ళిపోతుంది.`,
    xrayTitle: "సారథి ఎలా గుర్తుంచుకుంటుంది",
    xraySub: (n) => `ప్రతిసారీ ${n} గారి గురించి తెలిసినదంతా సారథి మళ్ళీ చదవదు. ప్రతి ప్రశ్నకు అవసరమైన కొన్ని విషయాలనే ఎంచుకుంటుంది; అవి ఏవో ఇక్కడ చూడవచ్చు.`,
    xrayEmpty: (n) => `ఇంకా చూపించడానికి ఏమీ లేదు. తదుపరిసారి ${n} గారు సారథితో మాట్లాడినప్పుడు ఇక్కడ కనిపిస్తుంది.`,
    reads: (r, k, n) => (k > r ? `ఒక ప్రశ్నకు సారథి ${r} టోకెన్లు చదువుతుంది; ${n} గారి గురించి మొత్తం ${k} తెలుసు.` : `ఒక ప్రశ్నకు సారథి ${r} టోకెన్లు చదువుతుంది.`),
    howFound: "ఎలా కనుగొంది",
    latest: "ఇటీవలి ప్రశ్నలు",
    kinds: { person: "వ్యక్తులు", doctor: "డాక్టర్లు", medication: "మందులు", place: "ప్రదేశాలు", condition: "ఆరోగ్య పరిస్థితులు", routine: "దినచర్యలు", preference: "ఇష్టాలు", fact: "ఇతర విషయాలు", episode: "సంభాషణలు", action: "సారథి చేసినవి" },
    why: { bm25: "జ్ఞాపకాల్లో వెతుకులాట", vector: "అర్థం సరిపోలిక", graph: "కుటుంబ పటం", recent: "ఇటీవలిది", profile: "ప్రొఫైల్", now: "ఇప్పుడు" },
  },
  ml: {
    memoryTitle: "സാരഥി ഓർത്തുവെക്കുന്നവ",
    memorySub: (n) => `${n} സേവ് ചെയ്ത ആളുകൾ, മരുന്നുകൾ, സ്ഥലങ്ങൾ, അവ തമ്മിൽ എങ്ങനെ ബന്ധപ്പെട്ടിരിക്കുന്നു എന്നും.`,
    graphHint: "ഒരു വൃത്തം തിരഞ്ഞെടുക്കൂ, അതിനെക്കുറിച്ച് സാരഥി എന്ത് ഓർക്കുന്നു എന്ന് കാണാം.",
    factsOn: (l, n) => `${l}: ${n} വിവരങ്ങൾ`,
    hide: "മറയ്ക്കുക",
    hidden: "ഈ പേജുകളിൽ നിന്ന് മറച്ചു.",
    off: (n) => `${n} ഓർമ്മ പങ്കിടൽ ഓണാക്കിയിട്ടില്ല. അവരുടെ ഫോണിൽ: സെറ്റിംഗ്സ്, പിന്നെ "സാരഥി ഓർക്കുന്നത് എന്റെ കുടുംബത്തെ കാണിക്കുക". അവർ സമ്മതിക്കുന്നതുവരെ ഒന്നും പങ്കിടില്ല.`,
    empty: (n) => `ഇതുവരെ ഒന്നും പങ്കിട്ടിട്ടില്ല. ${n} ഒരു പേര്, മരുന്ന് അല്ലെങ്കിൽ സ്ഥലം സേവ് ചെയ്യുമ്പോൾ അത് ഇവിടെ കാണാം.`,
    unreachable: "സാരഥിയുടെ ഓർമ്മയിലേക്ക് എത്താനായില്ല. ഒരു മിനിറ്റ് കഴിഞ്ഞ് വീണ്ടും ശ്രമിക്കൂ.",
    remembersTitle: "സാരഥി സൂക്ഷിക്കുന്നതെല്ലാം",
    remembersSub: (n) => `${n} പങ്കിട്ട ഓരോ വിവരവും, തരം തിരിച്ച്. ഒന്ന് മറച്ചാൽ അത് ഈ പേജുകളിൽ നിന്ന് പോകും.`,
    xrayTitle: "സാരഥി എങ്ങനെ ഓർക്കുന്നു",
    xraySub: (n) => `ഓരോ തവണയും ${n}-നെക്കുറിച്ച് അറിയുന്നതെല്ലാം സാരഥി വീണ്ടും വായിക്കാറില്ല. ഓരോ ചോദ്യത്തിനും ആവശ്യമുള്ള കുറച്ച് വിവരങ്ങൾ മാത്രം എടുക്കുന്നു; അവ ഏതൊക്കെയെന്ന് ഇവിടെ കാണാം.`,
    xrayEmpty: (n) => `ഇതുവരെ കാണിക്കാൻ ഒന്നുമില്ല. അടുത്ത തവണ ${n} സാരഥിയോട് സംസാരിക്കുമ്പോൾ ഇവിടെ കാണാം.`,
    reads: (r, k, n) => (k > r ? `ഒരു ചോദ്യത്തിന് സാരഥി ${r} ടോക്കണുകൾ വായിക്കുന്നു; ${n}-നെക്കുറിച്ച് ആകെ ${k} അറിയാം.` : `ഒരു ചോദ്യത്തിന് സാരഥി ${r} ടോക്കണുകൾ വായിക്കുന്നു.`),
    howFound: "എങ്ങനെ കണ്ടെത്തി",
    latest: "പുതിയ ചോദ്യങ്ങൾ",
    kinds: { person: "ആളുകൾ", doctor: "ഡോക്ടർമാർ", medication: "മരുന്നുകൾ", place: "സ്ഥലങ്ങൾ", condition: "ആരോഗ്യാവസ്ഥകൾ", routine: "ദിനചര്യകൾ", preference: "ഇഷ്ടങ്ങൾ", fact: "മറ്റുള്ളവ", episode: "സംഭാഷണങ്ങൾ", action: "സാരഥി ചെയ്തവ" },
    why: { bm25: "ഓർമ്മയിൽ തിരയൽ", vector: "അർത്ഥം ഒത്തുനോക്കൽ", graph: "കുടുംബ ഭൂപടം", recent: "സമീപകാലം", profile: "പ്രൊഫൈൽ", now: "ഇപ്പോൾ" },
  },
};

export function memoryWords(lang: string | null | undefined): MemoryWords {
  return MEMORY_WORDS[pick(lang)];
}

// ---- Add a medicine reminder (Maga port E04). TA, HI, KN, TE and ML lines NEED NATIVE REVIEW.

export type AddMedWords = {
  title: string;
  intro: (name: string) => string;
  name: string;
  namePlaceholder: string;
  times: string;
  addTime: string;
  removeTime: string;
  purpose: string;
  purposes: Record<string, string>;
  send: string;
  sent: (name: string) => string;
  noNumbers: string;
};

const PURPOSES_EN = { "": "Not sure", bp: "Blood pressure", sugar: "Sugar", thyroid: "Thyroid", heart: "Heart", pain: "Pain", other: "Other" };

export const ADD_MED_WORDS: Record<Lang, AddMedWords> = {
  en: {
    title: "Add a medicine reminder",
    intro: (n) => `It reaches ${n}'s phone the next time Saarthi checks in, and rings only if ${n} allowed reminders from family in Saarthi's settings.`,
    name: "Medicine",
    namePlaceholder: "e.g. Metformin",
    times: "Times",
    addTime: "Add a time",
    removeTime: "Remove this time",
    purpose: "What it is for",
    purposes: PURPOSES_EN,
    send: "Send to phone",
    sent: (n) => `Sent. It will appear on ${n}'s phone at the next check-in.`,
    noNumbers: "Please leave out numbers like codes or account numbers.",
  },
  ta: {
    title: "மருந்து நினைவூட்டல் சேர்க்கவும்",
    intro: (n) => `அடுத்த முறை சாரதி இணையும்போது ${n} போனுக்குச் செல்லும்; ${n} அமைப்புகளில் குடும்ப நினைவூட்டல்களை அனுமதித்திருந்தால் மட்டுமே ஒலிக்கும்.`,
    name: "மருந்து",
    namePlaceholder: "எ.கா. Metformin",
    times: "நேரங்கள்",
    addTime: "நேரம் சேர்",
    removeTime: "இந்த நேரத்தை நீக்கு",
    purpose: "எதற்காக",
    purposes: { "": "தெரியாது", bp: "ரத்த அழுத்தம்", sugar: "சர்க்கரை", thyroid: "தைராய்டு", heart: "இதயம்", pain: "வலி", other: "மற்றவை" },
    send: "போனுக்கு அனுப்பு",
    sent: (n) => `அனுப்பப்பட்டது. அடுத்த இணைப்பில் ${n} போனில் தெரியும்.`,
    noNumbers: "குறியீடுகள், கணக்கு எண்கள் போன்ற எண்களைச் சேர்க்க வேண்டாம்.",
  },
  hi: {
    title: "दवा का रिमाइंडर जोड़ें",
    intro: (n) => `अगली बार सारथी जुड़ने पर यह ${n} के फ़ोन पर पहुँचेगा, और तभी बजेगा जब ${n} ने सेटिंग्स में परिवार के रिमाइंडर की अनुमति दी हो।`,
    name: "दवा",
    namePlaceholder: "जैसे Metformin",
    times: "समय",
    addTime: "समय जोड़ें",
    removeTime: "यह समय हटाएं",
    purpose: "किसलिए",
    purposes: { "": "पता नहीं", bp: "ब्लड प्रेशर", sugar: "शुगर", thyroid: "थायरॉइड", heart: "दिल", pain: "दर्द", other: "अन्य" },
    send: "फ़ोन पर भेजें",
    sent: (n) => `भेज दिया। अगली बार जुड़ने पर ${n} के फ़ोन पर दिखेगा।`,
    noNumbers: "कृपया कोड या खाता नंबर जैसे नंबर न लिखें।",
  },
  kn: {
    title: "ಔಷಧಿ ಜ್ಞಾಪನೆ ಸೇರಿಸಿ",
    intro: (n) => `ಮುಂದಿನ ಸಲ ಸಾರಥಿ ಸಂಪರ್ಕಿಸಿದಾಗ ಇದು ${n} ಅವರ ಫೋನ್ ತಲುಪುತ್ತದೆ; ${n} ಅವರು ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ ಕುಟುಂಬದ ಜ್ಞಾಪನೆಗಳಿಗೆ ಅನುಮತಿ ನೀಡಿದ್ದರೆ ಮಾತ್ರ ಸದ್ದು ಮಾಡುತ್ತದೆ.`,
    name: "ಔಷಧಿ",
    namePlaceholder: "ಉದಾ. Metformin",
    times: "ಸಮಯಗಳು",
    addTime: "ಸಮಯ ಸೇರಿಸಿ",
    removeTime: "ಈ ಸಮಯ ತೆಗೆದುಹಾಕಿ",
    purpose: "ಯಾವುದಕ್ಕಾಗಿ",
    purposes: { "": "ಗೊತ್ತಿಲ್ಲ", bp: "ರಕ್ತದೊತ್ತಡ", sugar: "ಸಕ್ಕರೆ", thyroid: "ಥೈರಾಯ್ಡ್", heart: "ಹೃದಯ", pain: "ನೋವು", other: "ಇತರೆ" },
    send: "ಫೋನ್‌ಗೆ ಕಳುಹಿಸಿ",
    sent: (n) => `ಕಳುಹಿಸಲಾಗಿದೆ. ಮುಂದಿನ ಸಲ ಸಂಪರ್ಕಿಸಿದಾಗ ${n} ಅವರ ಫೋನ್‌ನಲ್ಲಿ ಕಾಣಿಸುತ್ತದೆ.`,
    noNumbers: "ದಯವಿಟ್ಟು ಕೋಡ್ ಅಥವಾ ಖಾತೆ ಸಂಖ್ಯೆಯಂತಹ ಸಂಖ್ಯೆಗಳನ್ನು ಬರೆಯಬೇಡಿ.",
  },
  te: {
    title: "మందు రిమైండర్ జోడించండి",
    intro: (n) => `తదుపరిసారి సారథి కలిసినప్పుడు ఇది ${n} గారి ఫోన్‌కు చేరుతుంది; ${n} గారు సెట్టింగ్‌లలో కుటుంబ రిమైండర్‌లను అనుమతించి ఉంటేనే మోగుతుంది.`,
    name: "మందు",
    namePlaceholder: "ఉదా. Metformin",
    times: "సమయాలు",
    addTime: "సమయం జోడించండి",
    removeTime: "ఈ సమయం తీసివేయండి",
    purpose: "దేని కోసం",
    purposes: { "": "తెలియదు", bp: "బీపీ", sugar: "షుగర్", thyroid: "థైరాయిడ్", heart: "గుండె", pain: "నొప్పి", other: "ఇతర" },
    send: "ఫోన్‌కు పంపండి",
    sent: (n) => `పంపాం. తదుపరిసారి సారథి కలిసినప్పుడు ${n} గారి ఫోన్‌లో కనిపిస్తుంది.`,
    noNumbers: "దయచేసి కోడ్‌లు లేదా ఖాతా నంబర్ల వంటి నంబర్లు రాయకండి.",
  },
  ml: {
    title: "മരുന്ന് ഓർമ്മപ്പെടുത്തൽ ചേർക്കുക",
    intro: (n) => `അടുത്ത തവണ സാരഥി ബന്ധപ്പെടുമ്പോൾ ഇത് ${n}-ന്റെ ഫോണിൽ എത്തും; ${n} സെറ്റിംഗ്സിൽ കുടുംബത്തിന്റെ ഓർമ്മപ്പെടുത്തലുകൾ അനുവദിച്ചിട്ടുണ്ടെങ്കിൽ മാത്രമേ ശബ്ദിക്കൂ.`,
    name: "മരുന്ന്",
    namePlaceholder: "ഉദാ. Metformin",
    times: "സമയങ്ങൾ",
    addTime: "സമയം ചേർക്കുക",
    removeTime: "ഈ സമയം നീക്കുക",
    purpose: "എന്തിനുള്ളത്",
    purposes: { "": "അറിയില്ല", bp: "രക്തസമ്മർദ്ദം", sugar: "ഷുഗർ", thyroid: "തൈറോയ്ഡ്", heart: "ഹൃദയം", pain: "വേദന", other: "മറ്റുള്ളവ" },
    send: "ഫോണിലേക്ക് അയയ്ക്കുക",
    sent: (n) => `അയച്ചു. അടുത്ത തവണ ബന്ധപ്പെടുമ്പോൾ ${n}-ന്റെ ഫോണിൽ കാണാം.`,
    noNumbers: "കോഡുകളോ അക്കൗണ്ട് നമ്പറുകളോ പോലുള്ള നമ്പറുകൾ ദയവായി എഴുതരുത്.",
  },
};

export function addMedWords(lang: string | null | undefined): AddMedWords {
  return ADD_MED_WORDS[pick(lang)];
}

// ---- Lesson packs and the pack maker (Maga port M4). TA, HI, KN, TE and ML lines NEED NATIVE REVIEW.

export type PackWords = {
  title: string;
  intro: (name: string) => string;
  on: string;
  off: string;
  turnOn: string;
  turnOff: string;
  uses: (n: number) => string;
  lessons: string;
  tips: string;
  never: string;
  more: string;
  less: string;
  empty: string;
  makerTitle: string;
  makerIntro: string;
  fTitle: string;
  fGoal: string;
  fLessons: string;
  fNever: string;
  makeDraft: string;
  draftNote: string;
  pickOne: string;
};

export const PACK_WORDS: Record<Lang, PackWords> = {
  en: {
    title: "Lesson packs",
    intro: (n) => `Groups of lessons Saarthi can teach ${n}. Each pack is off until you turn it on. Saarthi never pays or books anything for ${n}.`,
    on: "On",
    off: "Off",
    turnOn: "Turn on",
    turnOff: "Turn off",
    uses: (n) => (n === 1 ? "Used once" : `Used ${n} times`),
    lessons: "Lessons",
    tips: "Spoken tips",
    never: "Saarthi will never",
    more: "Show what is inside",
    less: "Hide",
    empty: "No lesson packs yet.",
    makerTitle: "Suggest a new pack",
    makerIntro: "This makes a draft only. Nothing reaches the phone until the Saarthi team checks it and adds it.",
    fTitle: "Name of the pack",
    fGoal: "What should it teach?",
    fLessons: "Lessons in the pack",
    fNever: "Things Saarthi must never do (one per line)",
    makeDraft: "Make a draft",
    draftNote: "Draft ready. Copy it and send it to the Saarthi team.",
    pickOne: "Pick at least one lesson.",
  },
  ta: {
    title: "பாடத் தொகுப்புகள்",
    intro: (n) => `சாரதி ${n}க்குக் கற்றுத்தரக்கூடிய பாடங்களின் தொகுப்புகள். நீங்கள் இயக்கும் வரை ஒவ்வொன்றும் அணைந்தே இருக்கும். சாரதி ${n}க்காக எதையும் பணம் செலுத்தவோ புக் செய்யவோ மாட்டார்.`,
    on: "இயக்கத்தில்",
    off: "அணைந்துள்ளது",
    turnOn: "இயக்கு",
    turnOff: "அணை",
    uses: (n) => `${n} முறை பயன்பட்டது`,
    lessons: "பாடங்கள்",
    tips: "சொல்லும் குறிப்புகள்",
    never: "சாரதி ஒருபோதும் செய்யாதவை",
    more: "உள்ளே என்ன உள்ளது",
    less: "மறை",
    empty: "இன்னும் பாடத் தொகுப்புகள் இல்லை.",
    makerTitle: "புதிய தொகுப்பைப் பரிந்துரைக்கவும்",
    makerIntro: "இது வரைவு மட்டுமே. சாரதி குழு சரிபார்த்துச் சேர்க்கும் வரை போனுக்குச் செல்லாது.",
    fTitle: "தொகுப்பின் பெயர்",
    fGoal: "என்ன கற்றுத்தர வேண்டும்?",
    fLessons: "தொகுப்பில் உள்ள பாடங்கள்",
    fNever: "சாரதி ஒருபோதும் செய்யக்கூடாதவை (வரிக்கு ஒன்று)",
    makeDraft: "வரைவு உருவாக்கு",
    draftNote: "வரைவு தயார். நகலெடுத்து சாரதி குழுவுக்கு அனுப்புங்கள்.",
    pickOne: "குறைந்தது ஒரு பாடத்தைத் தேர்ந்தெடுக்கவும்.",
  },
  hi: {
    title: "पाठ पैक",
    intro: (n) => `पाठों के समूह जो सारथी ${n} को सिखा सकता है। जब तक आप चालू न करें, हर पैक बंद रहता है। सारथी ${n} के लिए कभी पेमेंट या बुकिंग नहीं करता।`,
    on: "चालू",
    off: "बंद",
    turnOn: "चालू करें",
    turnOff: "बंद करें",
    uses: (n) => `${n} बार इस्तेमाल हुआ`,
    lessons: "पाठ",
    tips: "बोले जाने वाले सुझाव",
    never: "सारथी कभी नहीं करेगा",
    more: "अंदर क्या है देखें",
    less: "छिपाएँ",
    empty: "अभी कोई पाठ पैक नहीं है।",
    makerTitle: "नया पैक सुझाएँ",
    makerIntro: "यह सिर्फ़ ड्राफ्ट बनाता है। सारथी टीम के जाँचकर जोड़ने तक यह फ़ोन पर नहीं जाएगा।",
    fTitle: "पैक का नाम",
    fGoal: "यह क्या सिखाए?",
    fLessons: "पैक के पाठ",
    fNever: "सारथी कभी क्या न करे (हर पंक्ति में एक)",
    makeDraft: "ड्राफ्ट बनाएँ",
    draftNote: "ड्राफ्ट तैयार है। इसे कॉपी करके सारथी टीम को भेजें।",
    pickOne: "कम से कम एक पाठ चुनें।",
  },
  kn: {
    title: "ಪಾಠ ಸಂಗ್ರಹಗಳು",
    intro: (n) => `ಸಾರಥಿ ${n} ಅವರಿಗೆ ಕಲಿಸಬಹುದಾದ ಪಾಠಗಳ ಸಂಗ್ರಹಗಳು. ನೀವು ಆನ್ ಮಾಡುವವರೆಗೆ ಪ್ರತಿಯೊಂದೂ ಆಫ್ ಆಗಿರುತ್ತದೆ. ಸಾರಥಿ ${n} ಅವರಿಗಾಗಿ ಎಂದಿಗೂ ಹಣ ಪಾವತಿಸುವುದಿಲ್ಲ, ಏನನ್ನೂ ಬುಕ್ ಮಾಡುವುದಿಲ್ಲ.`,
    on: "ಆನ್",
    off: "ಆಫ್",
    turnOn: "ಆನ್ ಮಾಡಿ",
    turnOff: "ಆಫ್ ಮಾಡಿ",
    uses: (n) => `${n} ಸಲ ಬಳಸಲಾಗಿದೆ`,
    lessons: "ಪಾಠಗಳು",
    tips: "ಹೇಳುವ ಸಲಹೆಗಳು",
    never: "ಸಾರಥಿ ಎಂದಿಗೂ ಮಾಡದವು",
    more: "ಒಳಗೆ ಏನಿದೆ ನೋಡಿ",
    less: "ಮರೆಮಾಡಿ",
    empty: "ಇನ್ನೂ ಯಾವುದೇ ಪಾಠ ಸಂಗ್ರಹಗಳಿಲ್ಲ.",
    makerTitle: "ಹೊಸ ಸಂಗ್ರಹವನ್ನು ಸೂಚಿಸಿ",
    makerIntro: "ಇದು ಕರಡು ಮಾತ್ರ. ಸಾರಥಿ ತಂಡ ಪರಿಶೀಲಿಸಿ ಸೇರಿಸುವವರೆಗೆ ಏನೂ ಫೋನ್ ತಲುಪುವುದಿಲ್ಲ.",
    fTitle: "ಸಂಗ್ರಹದ ಹೆಸರು",
    fGoal: "ಇದು ಏನು ಕಲಿಸಬೇಕು?",
    fLessons: "ಸಂಗ್ರಹದಲ್ಲಿರುವ ಪಾಠಗಳು",
    fNever: "ಸಾರಥಿ ಎಂದಿಗೂ ಮಾಡಬಾರದವು (ಸಾಲಿಗೆ ಒಂದು)",
    makeDraft: "ಕರಡು ಮಾಡಿ",
    draftNote: "ಕರಡು ಸಿದ್ಧವಾಗಿದೆ. ಅದನ್ನು ನಕಲಿಸಿ ಸಾರಥಿ ತಂಡಕ್ಕೆ ಕಳುಹಿಸಿ.",
    pickOne: "ಕನಿಷ್ಠ ಒಂದು ಪಾಠವನ್ನು ಆರಿಸಿ.",
  },
  te: {
    title: "పాఠాల ప్యాక్‌లు",
    intro: (n) => `సారథి ${n} గారికి నేర్పగల పాఠాల సమూహాలు. మీరు ఆన్ చేసే వరకు ప్రతి ప్యాక్ ఆఫ్‌లోనే ఉంటుంది. సారథి ${n} గారి కోసం ఎప్పుడూ డబ్బు చెల్లించదు, ఏదీ బుక్ చేయదు.`,
    on: "ఆన్",
    off: "ఆఫ్",
    turnOn: "ఆన్ చేయండి",
    turnOff: "ఆఫ్ చేయండి",
    uses: (n) => `${n} సార్లు వాడారు`,
    lessons: "పాఠాలు",
    tips: "చెప్పే సూచనలు",
    never: "సారథి ఎప్పుడూ చేయనివి",
    more: "లోపల ఏముందో చూడండి",
    less: "దాచు",
    empty: "ఇంకా పాఠాల ప్యాక్‌లు లేవు.",
    makerTitle: "కొత్త ప్యాక్ సూచించండి",
    makerIntro: "ఇది డ్రాఫ్ట్ మాత్రమే. సారథి బృందం పరిశీలించి జోడించే వరకు ఏదీ ఫోన్‌కు చేరదు.",
    fTitle: "ప్యాక్ పేరు",
    fGoal: "ఇది ఏమి నేర్పాలి?",
    fLessons: "ప్యాక్‌లోని పాఠాలు",
    fNever: "సారథి ఎప్పుడూ చేయకూడనివి (ఒక్కో లైన్‌కు ఒకటి)",
    makeDraft: "డ్రాఫ్ట్ తయారు చేయండి",
    draftNote: "డ్రాఫ్ట్ సిద్ధం. దాన్ని కాపీ చేసి సారథి బృందానికి పంపండి.",
    pickOne: "కనీసం ఒక పాఠాన్ని ఎంచుకోండి.",
  },
  ml: {
    title: "പാഠ പാക്കുകൾ",
    intro: (n) => `സാരഥിക്ക് ${n}-നെ പഠിപ്പിക്കാവുന്ന പാഠങ്ങളുടെ കൂട്ടങ്ങൾ. നിങ്ങൾ ഓണാക്കുന്നതുവരെ ഓരോ പാക്കും ഓഫായിരിക്കും. സാരഥി ${n}-നുവേണ്ടി ഒരിക്കലും പണം അടയ്ക്കുകയോ ഒന്നും ബുക്ക് ചെയ്യുകയോ ഇല്ല.`,
    on: "ഓൺ",
    off: "ഓഫ്",
    turnOn: "ഓണാക്കുക",
    turnOff: "ഓഫാക്കുക",
    uses: (n) => `${n} തവണ ഉപയോഗിച്ചു`,
    lessons: "പാഠങ്ങൾ",
    tips: "പറഞ്ഞുകൊടുക്കുന്ന നുറുങ്ങുകൾ",
    never: "സാരഥി ഒരിക്കലും ചെയ്യാത്തവ",
    more: "ഉള്ളിൽ എന്താണെന്ന് കാണുക",
    less: "മറയ്ക്കുക",
    empty: "ഇതുവരെ പാഠ പാക്കുകളൊന്നുമില്ല.",
    makerTitle: "പുതിയ പാക്ക് നിർദ്ദേശിക്കുക",
    makerIntro: "ഇത് ഒരു കരട് മാത്രമാണ്. സാരഥി ടീം പരിശോധിച്ച് ചേർക്കുന്നതുവരെ ഒന്നും ഫോണിൽ എത്തില്ല.",
    fTitle: "പാക്കിന്റെ പേര്",
    fGoal: "ഇത് എന്ത് പഠിപ്പിക്കണം?",
    fLessons: "പാക്കിലെ പാഠങ്ങൾ",
    fNever: "സാരഥി ഒരിക്കലും ചെയ്യരുതാത്തവ (ഒരു വരിയിൽ ഒന്ന്)",
    makeDraft: "കരട് ഉണ്ടാക്കുക",
    draftNote: "കരട് തയ്യാർ. അത് പകർത്തി സാരഥി ടീമിന് അയയ്ക്കുക.",
    pickOne: "കുറഞ്ഞത് ഒരു പാഠമെങ്കിലും തിരഞ്ഞെടുക്കുക.",
  },
};

export function packWords(lang: string | null | undefined): PackWords {
  return PACK_WORDS[pick(lang)];
}

// ---- Chat dock on every page (Maga port E16). TA, HI, KN, TE and ML lines NEED NATIVE REVIEW.

export type DockWords = {
  placeholder: (name: string) => string;
  open: string;
  close: string;
  title: string;
  send: string;
  hello: (name: string) => string;
  thinking: string;
  offer: (lesson: string, name: string) => string;
  sendLesson: string;
  notNow: string;
  sent: (lesson: string, name: string) => string;
  noLesson: string;
  seeLessons: string;
  forName: (name: string) => string;
  fromRecords: string;
  cancelled: string;
};

export const DOCK_WORDS: Record<Lang, DockWords> = {
  en: {
    placeholder: (n) => `Ask about ${n}'s day, or send a lesson`,
    open: "Open chat",
    close: "Close chat",
    title: "Saarthi",
    send: "Send",
    hello: (n) =>
      `Ask how ${n} is doing, or ask me to teach ${n} something on the phone. Saarthi asks ${n} first, and every tap is ${n}'s own.`,
    thinking: "Saarthi is thinking",
    offer: (l, n) => `Send the lesson "${l}" to ${n}? Saarthi asks ${n} first.`,
    sendLesson: "Send lesson",
    notNow: "Not now",
    sent: (l, n) => `Sent. ${n} will be asked "${l}?" and chooses yes or no.`,
    noLesson: "Saarthi has no lesson for that yet.",
    seeLessons: "See all lessons",
    forName: (n) => `For ${n}.`,
    fromRecords: "From these records:",
    cancelled: "Not sent.",
  },
  ta: {
    placeholder: (n) => `${n}வின் நாளைப் பற்றிக் கேளுங்கள், அல்லது பாடம் அனுப்புங்கள்`,
    open: "அரட்டையைத் திற",
    close: "அரட்டையை மூடு",
    title: "சாரதி",
    send: "அனுப்பு",
    hello: (n) =>
      `${n} எப்படி இருக்கிறார் என்று கேளுங்கள், அல்லது போனில் ஏதாவது கற்றுத்தரச் சொல்லுங்கள். சாரதி முதலில் ${n}விடம் கேட்கும்; ஒவ்வொரு தொடுதலும் ${n}வுடையதே.`,
    thinking: "சாரதி யோசிக்கிறது",
    offer: (l, n) => `"${l}" பாடத்தை ${n}க்கு அனுப்பவா? சாரதி முதலில் ${n}விடம் கேட்கும்.`,
    sendLesson: "பாடம் அனுப்பு",
    notNow: "இப்போது வேண்டாம்",
    sent: (l, n) => `அனுப்பப்பட்டது. ${n}விடம் "${l}?" என்று கேட்கப்படும்; ஆம் அல்லது இல்லை என்று அவர் சொல்வார்.`,
    noLesson: "அதற்கு சாரதியிடம் இன்னும் பாடம் இல்லை.",
    seeLessons: "எல்லாப் பாடங்களும்",
    forName: (n) => `${n}க்காக.`,
    fromRecords: "இந்தப் பதிவுகளிலிருந்து:",
    cancelled: "அனுப்பப்படவில்லை.",
  },
  hi: {
    placeholder: (n) => `${n} के दिन के बारे में पूछें, या पाठ भेजें`,
    open: "चैट खोलें",
    close: "चैट बंद करें",
    title: "सारथी",
    send: "भेजें",
    hello: (n) =>
      `पूछें कि ${n} कैसे हैं, या फ़ोन पर कुछ सिखाने को कहें। सारथी पहले ${n} से पूछता है, और हर टैप ${n} का अपना होता है।`,
    thinking: "सारथी सोच रहा है",
    offer: (l, n) => `"${l}" पाठ ${n} को भेजें? सारथी पहले ${n} से पूछेगा।`,
    sendLesson: "पाठ भेजें",
    notNow: "अभी नहीं",
    sent: (l, n) => `भेज दिया। ${n} से पूछा जाएगा "${l}?" और वे हाँ या ना चुनेंगे।`,
    noLesson: "इसके लिए सारथी के पास अभी कोई पाठ नहीं है।",
    seeLessons: "सभी पाठ देखें",
    forName: (n) => `${n} के लिए।`,
    fromRecords: "इन रिकॉर्ड से:",
    cancelled: "नहीं भेजा।",
  },
  kn: {
    placeholder: (n) => `${n} ಅವರ ದಿನದ ಬಗ್ಗೆ ಕೇಳಿ, ಅಥವಾ ಪಾಠ ಕಳುಹಿಸಿ`,
    open: "ಚಾಟ್ ತೆರೆಯಿರಿ",
    close: "ಚಾಟ್ ಮುಚ್ಚಿ",
    title: "ಸಾರಥಿ",
    send: "ಕಳುಹಿಸಿ",
    hello: (n) =>
      `${n} ಅವರು ಹೇಗಿದ್ದಾರೆ ಎಂದು ಕೇಳಿ, ಅಥವಾ ಫೋನ್‌ನಲ್ಲಿ ಏನಾದರೂ ಕಲಿಸಲು ಹೇಳಿ. ಸಾರಥಿ ಮೊದಲು ${n} ಅವರನ್ನು ಕೇಳುತ್ತದೆ; ಪ್ರತಿಯೊಂದು ಟ್ಯಾಪ್ ${n} ಅವರದೇ.`,
    thinking: "ಸಾರಥಿ ಯೋಚಿಸುತ್ತಿದೆ",
    offer: (l, n) => `"${l}" ಪಾಠವನ್ನು ${n} ಅವರಿಗೆ ಕಳುಹಿಸಬೇಕೇ? ಸಾರಥಿ ಮೊದಲು ${n} ಅವರನ್ನು ಕೇಳುತ್ತದೆ.`,
    sendLesson: "ಪಾಠ ಕಳುಹಿಸಿ",
    notNow: "ಈಗ ಬೇಡ",
    sent: (l, n) => `ಕಳುಹಿಸಲಾಗಿದೆ. ${n} ಅವರನ್ನು "${l}?" ಎಂದು ಕೇಳಲಾಗುತ್ತದೆ; ಅವರು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಆರಿಸುತ್ತಾರೆ.`,
    noLesson: "ಅದಕ್ಕೆ ಸಾರಥಿಯ ಬಳಿ ಇನ್ನೂ ಪಾಠವಿಲ್ಲ.",
    seeLessons: "ಎಲ್ಲಾ ಪಾಠಗಳನ್ನು ನೋಡಿ",
    forName: (n) => `${n} ಅವರಿಗಾಗಿ.`,
    fromRecords: "ಈ ದಾಖಲೆಗಳಿಂದ:",
    cancelled: "ಕಳುಹಿಸಲಿಲ್ಲ.",
  },
  te: {
    placeholder: (n) => `${n} గారి రోజు గురించి అడగండి, లేదా పాఠం పంపండి`,
    open: "చాట్ తెరవండి",
    close: "చాట్ మూసివేయండి",
    title: "సారథి",
    send: "పంపండి",
    hello: (n) =>
      `${n} గారు ఎలా ఉన్నారో అడగండి, లేదా ఫోన్‌లో ఏదైనా నేర్పమని చెప్పండి. సారథి ముందుగా ${n} గారిని అడుగుతుంది; ప్రతి ట్యాప్ ${n} గారిదే.`,
    thinking: "సారథి ఆలోచిస్తోంది",
    offer: (l, n) => `"${l}" పాఠాన్ని ${n} గారికి పంపాలా? సారథి ముందుగా ${n} గారిని అడుగుతుంది.`,
    sendLesson: "పాఠం పంపండి",
    notNow: "ఇప్పుడు వద్దు",
    sent: (l, n) => `పంపాం. సారథి ${n} గారిని "${l}?" అని అడుగుతుంది; వారు అవును లేదా కాదు అని ఎంచుకుంటారు.`,
    noLesson: "దానికి సారథి దగ్గర ఇంకా పాఠం లేదు.",
    seeLessons: "అన్ని పాఠాలు చూడండి",
    forName: (n) => `${n} గారి కోసం.`,
    fromRecords: "ఈ రికార్డుల నుండి:",
    cancelled: "పంపలేదు.",
  },
  ml: {
    placeholder: (n) => `${n}-ന്റെ ദിവസത്തെക്കുറിച്ച് ചോദിക്കൂ, അല്ലെങ്കിൽ ഒരു പാഠം അയയ്ക്കൂ`,
    open: "ചാറ്റ് തുറക്കുക",
    close: "ചാറ്റ് അടയ്ക്കുക",
    title: "സാരഥി",
    send: "അയയ്ക്കുക",
    hello: (n) =>
      `${n} എങ്ങനെയുണ്ടെന്ന് ചോദിക്കൂ, അല്ലെങ്കിൽ ഫോണിൽ എന്തെങ്കിലും പഠിപ്പിക്കാൻ പറയൂ. സാരഥി ആദ്യം ${n}-നോട് ചോദിക്കും; ഓരോ ടാപ്പും ${n}-ന്റെ സ്വന്തമാണ്.`,
    thinking: "സാരഥി ആലോചിക്കുന്നു",
    offer: (l, n) => `"${l}" എന്ന പാഠം ${n}-ന് അയയ്ക്കട്ടെ? സാരഥി ആദ്യം ${n}-നോട് ചോദിക്കും.`,
    sendLesson: "പാഠം അയയ്ക്കുക",
    notNow: "ഇപ്പോൾ വേണ്ട",
    sent: (l, n) => `അയച്ചു. ${n}-നോട് "${l}?" എന്ന് ചോദിക്കും; അവർ അതെ അല്ലെങ്കിൽ ഇല്ല എന്ന് തിരഞ്ഞെടുക്കും.`,
    noLesson: "അതിന് സാരഥിയുടെ പക്കൽ ഇതുവരെ പാഠമില്ല.",
    seeLessons: "എല്ലാ പാഠങ്ങളും കാണുക",
    forName: (n) => `${n}-നുവേണ്ടി.`,
    fromRecords: "ഈ രേഖകളിൽ നിന്ന്:",
    cancelled: "അയച്ചില്ല.",
  },
};

export function dockWords(lang: string | null | undefined): DockWords {
  return DOCK_WORDS[pick(lang)];
}

// ---- Phone setup ticks on the pairing page (Maga port E19). TA, HI, KN, TE and ML lines NEED NATIVE REVIEW.

export type SetupWords = {
  title: (name: string) => string;
  steps: Record<"accessibility" | "overlay" | "mic" | "notifications" | "voice_test", string>;
  progress: (done: number, total: number) => string;
  waiting: (name: string) => string;
  done: string;
  notYet: string;
  hint: string;
};

export const SETUP_WORDS: Record<Lang, SetupWords> = {
  en: {
    title: (n) => `${n}'s phone setup`,
    steps: {
      accessibility: "Saarthi can see the screen to guide",
      overlay: "Saarthi can show hints over other apps",
      mic: "Microphone, to talk to Saarthi",
      notifications: "Notifications, for medicine reminders",
      voice_test: "Heard Saarthi's voice clearly",
    },
    progress: (d, t) => `${d} of ${t} done`,
    waiting: (n) => `Waiting for ${n}'s phone. Open Saarthi on it once; the ticks appear within a minute.`,
    done: "Done",
    notYet: "Not yet",
    hint: "If a step is not done, Saarthi on the phone shows it again the next time it opens.",
  },
  ta: {
    title: (n) => `${n}வின் போன் அமைப்பு`,
    steps: {
      accessibility: "வழிகாட்ட சாரதி திரையைப் பார்க்கலாம்",
      overlay: "மற்ற ஆப்களின் மேல் சாரதி குறிப்புகளைக் காட்டலாம்",
      mic: "சாரதியுடன் பேச மைக்ரோஃபோன்",
      notifications: "மருந்து நினைவூட்டல்களுக்கு அறிவிப்புகள்",
      voice_test: "சாரதியின் குரல் தெளிவாகக் கேட்டது",
    },
    progress: (d, t) => `${t}இல் ${d} முடிந்தது`,
    waiting: (n) => `${n}வின் போனுக்காகக் காத்திருக்கிறது. அதில் சாரதியை ஒருமுறை திறந்தால், ஒரு நிமிடத்தில் குறிகள் தெரியும்.`,
    done: "முடிந்தது",
    notYet: "இன்னும் இல்லை",
    hint: "ஒரு படி முடியவில்லை என்றால், அடுத்த முறை திறக்கும்போது போனில் சாரதி அதை மீண்டும் காட்டும்.",
  },
  hi: {
    title: (n) => `${n} के फ़ोन की सेटिंग`,
    steps: {
      accessibility: "गाइड करने के लिए सारथी स्क्रीन देख सकता है",
      overlay: "सारथी दूसरे ऐप्स के ऊपर संकेत दिखा सकता है",
      mic: "सारथी से बात करने के लिए माइक्रोफ़ोन",
      notifications: "दवा की याद के लिए नोटिफ़िकेशन",
      voice_test: "सारथी की आवाज़ साफ़ सुनाई दी",
    },
    progress: (d, t) => `${t} में से ${d} हो गए`,
    waiting: (n) => `${n} के फ़ोन का इंतज़ार है। उस पर सारथी एक बार खोलें; एक मिनट में निशान दिखेंगे।`,
    done: "हो गया",
    notYet: "अभी नहीं",
    hint: "अगर कोई कदम बाकी है, तो अगली बार खुलने पर फ़ोन पर सारथी उसे फिर दिखाएगा।",
  },
  kn: {
    title: (n) => `${n} ಅವರ ಫೋನ್ ಸಿದ್ಧತೆ`,
    steps: {
      accessibility: "ದಾರಿ ತೋರಿಸಲು ಸಾರಥಿ ಪರದೆಯನ್ನು ನೋಡಬಹುದು",
      overlay: "ಸಾರಥಿ ಇತರ ಆ್ಯಪ್‌ಗಳ ಮೇಲೆ ಸುಳಿವುಗಳನ್ನು ತೋರಿಸಬಹುದು",
      mic: "ಸಾರಥಿಯೊಂದಿಗೆ ಮಾತನಾಡಲು ಮೈಕ್ರೊಫೋನ್",
      notifications: "ಔಷಧಿ ಜ್ಞಾಪನೆಗಳಿಗಾಗಿ ಅಧಿಸೂಚನೆಗಳು",
      voice_test: "ಸಾರಥಿಯ ಧ್ವನಿ ಸ್ಪಷ್ಟವಾಗಿ ಕೇಳಿಸಿತು",
    },
    progress: (d, t) => `${t} ರಲ್ಲಿ ${d} ಮುಗಿದಿದೆ`,
    waiting: (n) => `${n} ಅವರ ಫೋನ್‌ಗಾಗಿ ಕಾಯಲಾಗುತ್ತಿದೆ. ಅದರಲ್ಲಿ ಸಾರಥಿಯನ್ನು ಒಮ್ಮೆ ತೆರೆಯಿರಿ; ಒಂದು ನಿಮಿಷದಲ್ಲಿ ಗುರುತುಗಳು ಕಾಣಿಸುತ್ತವೆ.`,
    done: "ಮುಗಿದಿದೆ",
    notYet: "ಇನ್ನೂ ಇಲ್ಲ",
    hint: "ಯಾವುದಾದರೂ ಹಂತ ಮುಗಿದಿಲ್ಲದಿದ್ದರೆ, ಮುಂದಿನ ಸಲ ತೆರೆದಾಗ ಫೋನ್‌ನಲ್ಲಿ ಸಾರಥಿ ಅದನ್ನು ಮತ್ತೆ ತೋರಿಸುತ್ತದೆ.",
  },
  te: {
    title: (n) => `${n} గారి ఫోన్ సెటప్`,
    steps: {
      accessibility: "దారి చూపడానికి సారథి స్క్రీన్‌ను చూడగలదు",
      overlay: "సారథి ఇతర యాప్‌ల పైన సూచనలు చూపగలదు",
      mic: "సారథితో మాట్లాడటానికి మైక్రోఫోన్",
      notifications: "మందుల రిమైండర్‌ల కోసం నోటిఫికేషన్లు",
      voice_test: "సారథి గొంతు స్పష్టంగా వినిపించింది",
    },
    progress: (d, t) => `${t} లో ${d} పూర్తయ్యాయి`,
    waiting: (n) => `${n} గారి ఫోన్ కోసం ఎదురుచూస్తున్నాం. అందులో సారథిని ఒకసారి తెరవండి; ఒక నిమిషంలో టిక్‌లు కనిపిస్తాయి.`,
    done: "పూర్తయింది",
    notYet: "ఇంకా లేదు",
    hint: "ఏదైనా దశ పూర్తి కాకపోతే, తదుపరిసారి తెరిచినప్పుడు ఫోన్‌లో సారథి దాన్ని మళ్ళీ చూపిస్తుంది.",
  },
  ml: {
    title: (n) => `${n}-ന്റെ ഫോൺ സജ്ജീകരണം`,
    steps: {
      accessibility: "വഴികാട്ടാൻ സാരഥിക്ക് സ്ക്രീൻ കാണാം",
      overlay: "മറ്റ് ആപ്പുകൾക്ക് മുകളിൽ സാരഥിക്ക് സൂചനകൾ കാണിക്കാം",
      mic: "സാരഥിയോട് സംസാരിക്കാൻ മൈക്രോഫോൺ",
      notifications: "മരുന്ന് ഓർമ്മപ്പെടുത്തലുകൾക്കായി അറിയിപ്പുകൾ",
      voice_test: "സാരഥിയുടെ ശബ്ദം വ്യക്തമായി കേട്ടു",
    },
    progress: (d, t) => `${t}-ൽ ${d} പൂർത്തിയായി`,
    waiting: (n) => `${n}-ന്റെ ഫോണിനായി കാത്തിരിക്കുന്നു. അതിൽ സാരഥി ഒരിക്കൽ തുറക്കൂ; ഒരു മിനിറ്റിനുള്ളിൽ ടിക്കുകൾ കാണാം.`,
    done: "പൂർത്തിയായി",
    notYet: "ഇതുവരെ ഇല്ല",
    hint: "ഏതെങ്കിലും ഘട്ടം പൂർത്തിയായില്ലെങ്കിൽ, അടുത്ത തവണ തുറക്കുമ്പോൾ ഫോണിലെ സാരഥി അത് വീണ്ടും കാണിക്കും.",
  },
};

export function setupWords(lang: string | null | undefined): SetupWords {
  return SETUP_WORDS[pick(lang)];
}

// ---- History (Maga port M2). TA, HI, KN, TE and ML lines NEED NATIVE REVIEW.

export type HistoryWords = {
  title: string;
  sub: (name: string) => string;
  filters: Record<"all" | "medicine" | "safety" | "lessons", string>;
  empty: (name: string) => string;
  older: string;
  noMore: string;
  filterLabel: string;
};

export const HISTORY_WORDS: Record<Lang, HistoryWords> = {
  en: {
    title: "History",
    sub: (n) => `Everything Saarthi told you about ${n}'s days, newest first.`,
    filters: { all: "Everything", medicine: "Medicines", safety: "Safety", lessons: "Lessons" },
    empty: (n) => `Nothing here yet. When ${n} takes a medicine, Saarthi stops a scam or a lesson is learned, it shows up here.`,
    older: "Show older",
    noMore: "That is everything.",
    filterLabel: "Show",
  },
  ta: {
    title: "வரலாறு",
    sub: (n) => `${n}வின் நாட்களைப் பற்றி சாரதி சொன்னவை எல்லாம், புதியது முதலில்.`,
    filters: { all: "எல்லாம்", medicine: "மருந்துகள்", safety: "பாதுகாப்பு", lessons: "பாடங்கள்" },
    empty: (n) => `இன்னும் எதுவும் இல்லை. ${n} மருந்து எடுத்தால், சாரதி மோசடியைத் தடுத்தால் அல்லது பாடம் கற்றால், இங்கே தெரியும்.`,
    older: "பழையவற்றைக் காட்டு",
    noMore: "அவ்வளவுதான்.",
    filterLabel: "காட்டு",
  },
  hi: {
    title: "इतिहास",
    sub: (n) => `${n} के दिनों के बारे में सारथी ने जो कुछ बताया, नया पहले।`,
    filters: { all: "सब कुछ", medicine: "दवाएँ", safety: "सुरक्षा", lessons: "पाठ" },
    empty: (n) => `अभी कुछ नहीं। जब ${n} दवा लेंगे, सारथी कोई धोखा रोकेगा या कोई पाठ सीखा जाएगा, यह यहाँ दिखेगा।`,
    older: "पुराने देखें",
    noMore: "बस इतना ही।",
    filterLabel: "दिखाएँ",
  },
  kn: {
    title: "ಇತಿಹಾಸ",
    sub: (n) => `${n} ಅವರ ದಿನಗಳ ಬಗ್ಗೆ ಸಾರಥಿ ಹೇಳಿದ್ದೆಲ್ಲ, ಹೊಸದು ಮೊದಲು.`,
    filters: { all: "ಎಲ್ಲವೂ", medicine: "ಔಷಧಿಗಳು", safety: "ಸುರಕ್ಷತೆ", lessons: "ಪಾಠಗಳು" },
    empty: (n) => `ಇನ್ನೂ ಇಲ್ಲಿ ಏನೂ ಇಲ್ಲ. ${n} ಅವರು ಔಷಧಿ ತೆಗೆದುಕೊಂಡಾಗ, ಸಾರಥಿ ವಂಚನೆಯನ್ನು ತಡೆದಾಗ ಅಥವಾ ಪಾಠ ಕಲಿತಾಗ, ಅದು ಇಲ್ಲಿ ಕಾಣಿಸುತ್ತದೆ.`,
    older: "ಹಳೆಯದನ್ನು ತೋರಿಸಿ",
    noMore: "ಇಷ್ಟೇ.",
    filterLabel: "ತೋರಿಸಿ",
  },
  te: {
    title: "చరిత్ర",
    sub: (n) => `${n} గారి రోజుల గురించి సారథి చెప్పినవన్నీ, కొత్తవి ముందు.`,
    filters: { all: "అన్నీ", medicine: "మందులు", safety: "భద్రత", lessons: "పాఠాలు" },
    empty: (n) => `ఇంకా ఇక్కడ ఏమీ లేదు. ${n} గారు మందు వేసుకున్నప్పుడు, సారథి మోసాన్ని ఆపినప్పుడు లేదా పాఠం నేర్చుకున్నప్పుడు, అది ఇక్కడ కనిపిస్తుంది.`,
    older: "పాతవి చూపించు",
    noMore: "అంతే.",
    filterLabel: "చూపించు",
  },
  ml: {
    title: "ചരിത്രം",
    sub: (n) => `${n}-ന്റെ ദിവസങ്ങളെക്കുറിച്ച് സാരഥി പറഞ്ഞതെല്ലാം, പുതിയത് ആദ്യം.`,
    filters: { all: "എല്ലാം", medicine: "മരുന്നുകൾ", safety: "സുരക്ഷ", lessons: "പാഠങ്ങൾ" },
    empty: (n) => `ഇതുവരെ ഇവിടെ ഒന്നുമില്ല. ${n} മരുന്ന് കഴിക്കുമ്പോഴോ, സാരഥി ഒരു തട്ടിപ്പ് തടയുമ്പോഴോ, ഒരു പാഠം പഠിക്കുമ്പോഴോ അത് ഇവിടെ കാണാം.`,
    older: "പഴയവ കാണിക്കുക",
    noMore: "ഇത്രയേ ഉള്ളൂ.",
    filterLabel: "കാണിക്കുക",
  },
};

export function historyWords(lang: string | null | undefined): HistoryWords {
  return HISTORY_WORDS[pick(lang)];
}
