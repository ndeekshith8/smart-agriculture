import { useEffect, useRef, useState } from "react";
import { useLanguage } from "./i18n.jsx";

const cropTerms = [
  ["Paddy", ["paddy", "rice", "వరి", "धान"]],
  ["Cotton", ["cotton", "పత్తి", "कपास"]],
  ["Maize", ["maize", "corn", "మొక్కజొన్న", "मक्का"]],
  ["Chilli", ["chilli", "chili", "మిరప", "मिर्च"]],
  ["Groundnut", ["groundnut", "peanut", "వేరుశెనగ", "मूंगफली"]],
  ["Turmeric", ["turmeric", "పసుపు", "हल्दी"]],
  ["Sugarcane", ["sugarcane", "చెరకు", "गन्ना"]],
  ["Pulses", ["pulses", "పప్పు", "दाल"]],
  ["Vegetables", ["vegetables", "కూరగాయలు", "सब्ज़ियाँ"]],
];

function findCrop(text) {
  const normalized = text.toLocaleLowerCase();
  return cropTerms.find(([, terms]) => terms.some((term) => normalized.includes(term)))?.[0] || "";
}

function findLocation(text) {
  const cleaned = text
    .replace(/weather|forecast|వాతావరణం|వర్షం|मौसम|बारिश/gi, "")
    .replace(/^(show|open|check|చూపించు|చూడండి|दिखाएँ|बताएँ)\s+/i, "")
    .trim();
  return cleaned
    .replace(/^(?:in|near|at|లో|దగ్గర|में|के पास)\s+/i, "")
    .replace(/(?:లో|में|के पास|का)$/i, "")
    .trim();
}

export default function VoiceCommandBar({ onCommand }) {
  const { language, t } = useLanguage();
  const [commandText, setCommandText] = useState("");
  const [listening, setListening] = useState(false);
  const [message, setMessage] = useState("");
  const recognitionRef = useRef(null);

  useEffect(() => () => {
    if (recognitionRef.current) recognitionRef.current.stop();
  }, []);

  function executeCommand(value) {
    const text = value.trim().toLocaleLowerCase();
    if (!text) return;
    const crop = findCrop(text);
    if (["weather", "forecast", "వాతావరణం", "వర్షం", "मौसम", "बारिश"].some((word) => text.includes(word))) {
      onCommand("weather", findLocation(value));
    } else if (["profit", "లాభం", "మిగులు", "लाभ", "मुनाफा"].some((word) => text.includes(word))) {
      onCommand("profit", crop);
    } else if (["market", "price", "ధర", "మార్కెట్", "భావం", "बाज़ार", "भाव", "कीमत"].some((word) => text.includes(word))) {
      onCommand("market", crop);
    } else if (["disease", "crop health", "పంట ఆరోగ్యం", "వ్యాధి", "పంట సమస్య", "रोग", "फसल स्वास्थ्य"].some((word) => text.includes(word))) {
      onCommand("disease", "");
    } else if (["transport", "vehicle booking", "book vehicle", "రవాణా", "వాహనం", "వాహనం బుక్", "परिवहन", "गाड़ी", "गाड़ी बुक", "बुकिंग"].some((word) => text.includes(word))) {
      onCommand("transport", "");
    } else if (["equipment", "tractor", "పరికరాలు", "ట్రాక్టర్", "उपकरण", "ट्रैक्टर"].some((word) => text.includes(word))) {
      onCommand("equipment", "");
    } else {
      setMessage(t("voice.unknown"));
      return;
    }
    setMessage(t("voice.opening"));
  }

  function startListening() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setMessage(t("voice.unsupported"));
      return;
    }
    setMessage("");
    const recognition = new SpeechRecognition();
    recognition.lang = language === "te" ? "te-IN" : language === "hi" ? "hi-IN" : "en-IN";
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.onstart = () => setListening(true);
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      setCommandText(transcript);
      executeCommand(transcript);
    };
    recognition.onerror = () => setMessage(t("voice.error"));
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      setListening(false);
      setMessage(t("voice.error"));
    }
  }

  function stopListening() {
    recognitionRef.current?.stop();
    setListening(false);
  }

  return (
    <section className="voice-command-card">
      <div className="voice-command-heading"><div><p className="eyebrow">{t("voice.title")}</p><h2>{t("voice.intro")}</h2></div><span className="voice-command-icon">◖</span></div>
      <form className="voice-command-controls" onSubmit={(event) => {event.preventDefault();executeCommand(commandText);}}>
        <input value={commandText} onChange={(event) => setCommandText(event.target.value)} placeholder={t("voice.placeholder")} maxLength={160} />
        {listening
          ? <button type="button" className="secondary-button" onClick={stopListening}>{t("voice.stop")}</button>
          : <button type="button" className="secondary-button" onClick={startListening}>{t("voice.listen")}</button>}
        <button type="submit" className="primary-button" disabled={!commandText.trim()}>{t("voice.run")}</button>
      </form>
      {message && <p className="voice-command-message" role="status">{message}</p>}
      <p className="voice-command-privacy">{t("voice.privacy")}</p>
    </section>
  );
}
