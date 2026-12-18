import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

const translations = {
  en: {
    common: {
      language: "Language",
      signOut: "Sign out",
      backToFarm: "Back to farm",
      farmWorkspace: "Farm workspace",
      save: "Save",
      cancel: "Cancel",
      loading: "Loading...",
      optional: "optional",
      refresh: "Refresh",
    },
    nav: {
      cropHealth: "Crop health",
      weather: "Weather",
      marketProfit: "Market & profit",
      equipment: "Equipment marketplace",
      transport: "Transport services",
    },
    auth: {
      welcome: "Welcome to your farm workspace",
      title: "Plan your crop, one step at a time.",
      intro: "Save your farm details first. Then choose a crop and keep its progress in one place.",
      farmer: "Farmer",
      owner: "Equipment owner",
      expert: "Agricultural expert",
      signIn: "Sign in",
      createFarmer: "Create your farmer account",
      applyOwner: "Apply as an equipment owner",
      checkOwner: "Check your owner application",
      applyExpert: "Apply as an agricultural expert",
      checkExpert: "Check your expert application",
      enterDetails: "Enter your details to get started.",
      ownerHelp: "Send your details for review. Owner access is enabled only after approval.",
      expertHelp: "Submit your qualifications for review. Expert access is enabled only after approval.",
      applicationHelp: "Use the same mobile number or email and password from your application.",
      signInHelp: "Sign in to open your workspace.",
      fullName: "Full name",
      mobile: "Mobile number",
      email: "Email address",
      password: "Password",
      preferredLanguage: "Preferred language",
      terms: "I agree to the terms and privacy notice.",
      createAccount: "Create farmer account",
      submitOwner: "Submit owner application",
      submitExpert: "Submit expert application",
      checkApplication: "Check application",
      checkOwnerLink: "Check owner application",
      checkExpertLink: "Check expert application",
      backToSignIn: "Back to sign in",
    },
    farm: {
      workspace: "Farmer workspace",
      heading: "Your farm, your progress.",
      intro: "Start with your field details. You can add more farms whenever you need.",
      addFarm: "Add another farm",
      step: "Tell us about your farm",
      stepHelp: "We only need these details to get started.",
      soil: "What type of soil do you have?",
      selectSoil: "Select soil type",
      water: "What is your water source?",
      selectWater: "Select water source",
      location: "Where is your farm located?",
      village: "Village",
      mandal: "Mandal / Taluk",
      district: "District",
      state: "State",
      saveFarm: "Save farm details",
      yourFarms: "Your farms",
      farmLocations: "Farm locations",
      chooseCrop: "Which crop are you growing?",
      chooseCropHelp: "Select the crop you want to track for this farm.",
      crop: "Crop",
      variety: "Variety",
      season: "Growing season",
      cultivationDate: "Cultivation date",
      expectedHarvest: "Expected harvest date",
      startCrop: "Start crop progress",
      cropProgress: "Crop progress",
      noFarms: "No farm details saved yet",
      addCrop: "Add a crop",
      noCrops: "No crop records for this farm yet.",
      redSoil: "Red soil",
      blackSoil: "Black soil",
      sandySoil: "Sandy soil",
      redSandySoil: "Red and sandy",
      claySoil: "Clay soil",
      other: "Other",
      borewell: "Borewell",
      canal: "Canal",
      rainwater: "Rainwater",
      river: "River",
      lakePond: "Lake or pond",
      kharif: "Kharif",
      rabi: "Rabi",
      zaid: "Zaid",
      perennial: "Perennial",
      notSure: "Not sure",
    },
    crops: { paddy: "Paddy", cotton: "Cotton", maize: "Maize", chilli: "Chilli", groundnut: "Groundnut", turmeric: "Turmeric", sugarcane: "Sugarcane", pulses: "Pulses", vegetables: "Vegetables", other: "Other" },
    profile: { ownerType: "Owner type", individual: "Individual", business: "Business", cooperative: "Cooperative", businessName: "Business name", registrationReference: "Registration reference", specialization: "Specialization", qualification: "Qualification", institution: "Institution", registrationNumber: "Professional registration number", serviceArea: "Where do you provide services?", phoneNote: "Phone verification will be connected when the SMS provider is configured." },
  },
  te: {
    common: {
      language: "భాష",
      signOut: "సైన్ అవుట్",
      backToFarm: "వ్యవసాయ పేజీకి తిరిగి",
      farmWorkspace: "వ్యవసాయ డ్యాష్‌బోర్డ్",
      save: "సేవ్ చేయండి",
      cancel: "రద్దు చేయండి",
      loading: "లోడ్ అవుతోంది...",
      optional: "ఐచ్ఛికం",
      refresh: "రిఫ్రెష్",
    },
    nav: {
      cropHealth: "పంట ఆరోగ్యం",
      weather: "వాతావరణం",
      marketProfit: "మార్కెట్ & లాభం",
      equipment: "వ్యవసాయ పరికరాలు",
      transport: "రవాణా సేవలు",
    },
    auth: {
      welcome: "మీ వ్యవసాయ డ్యాష్‌బోర్డ్‌కు స్వాగతం",
      title: "మీ పంటను ఒక్కో దశగా ప్రణాళిక చేయండి.",
      intro: "ముందుగా మీ పొలం వివరాలను నమోదు చేయండి. తర్వాత పంటను ఎంచుకుని దాని పురోగతిని ఒకే చోట చూడండి.",
      farmer: "రైతు",
      owner: "పరికరాల యజమాని",
      expert: "వ్యవసాయ నిపుణుడు",
      signIn: "లాగిన్",
      createFarmer: "రైతు ఖాతా సృష్టించండి",
      applyOwner: "పరికరాల యజమానిగా దరఖాస్తు",
      checkOwner: "యజమాని దరఖాస్తు స్థితి",
      applyExpert: "వ్యవసాయ నిపుణుడిగా దరఖాస్తు",
      checkExpert: "నిపుణుడి దరఖాస్తు స్థితి",
      enterDetails: "ప్రారంభించడానికి మీ వివరాలను నమోదు చేయండి.",
      ownerHelp: "మీ వివరాలను పరిశీలన కోసం పంపండి. ఆమోదం తర్వాతే యజమాని ఖాతా పనిచేస్తుంది.",
      expertHelp: "మీ అర్హతల వివరాలను పరిశీలనకు పంపండి. ఆమోదం తర్వాతే నిపుణుడి ఖాతా పనిచేస్తుంది.",
      applicationHelp: "దరఖాస్తులో ఇచ్చిన అదే మొబైల్ నంబర్ లేదా ఇమెయిల్, పాస్‌వర్డ్ ఉపయోగించండి.",
      signInHelp: "మీ ఖాతాలోకి ప్రవేశించండి.",
      fullName: "పూర్తి పేరు",
      mobile: "మొబైల్ నంబర్",
      email: "ఇమెయిల్ చిరునామా",
      password: "పాస్‌వర్డ్",
      preferredLanguage: "మీకు కావలసిన భాష",
      terms: "నిబంధనలు మరియు గోప్యతా సమాచారాన్ని అంగీకరిస్తున్నాను.",
      createAccount: "రైతు ఖాతా సృష్టించండి",
      submitOwner: "యజమాని దరఖాస్తు పంపండి",
      submitExpert: "నిపుణుడి దరఖాస్తు పంపండి",
      checkApplication: "దరఖాస్తు స్థితి చూడండి",
      checkOwnerLink: "యజమాని దరఖాస్తు చూడండి",
      checkExpertLink: "నిపుణుడి దరఖాస్తు చూడండి",
      backToSignIn: "లాగిన్‌కు తిరిగి",
    },
    farm: {
      workspace: "రైతు డ్యాష్‌బోర్డ్",
      heading: "మీ పొలం, మీ పురోగతి.",
      intro: "ముందుగా పొలం వివరాలు నమోదు చేయండి. అవసరమైతే మరిన్ని పొలాలను జోడించవచ్చు.",
      addFarm: "మరొక పొలం జోడించండి",
      step: "మీ పొలం గురించి చెప్పండి",
      stepHelp: "ప్రారంభించడానికి ఈ వివరాలు చాలు.",
      soil: "మీ పొలం నేల రకం ఏమిటి?",
      selectSoil: "నేల రకాన్ని ఎంచుకోండి",
      water: "మీ నీటి వనరు ఏది?",
      selectWater: "నీటి వనరును ఎంచుకోండి",
      location: "మీ పొలం ఎక్కడ ఉంది?",
      village: "గ్రామం",
      mandal: "మండలం / తాలూకా",
      district: "జిల్లా",
      state: "రాష్ట్రం",
      saveFarm: "పొలం వివరాలు సేవ్ చేయండి",
      yourFarms: "మీ పొలాలు",
      farmLocations: "పొలం ప్రాంతాలు",
      chooseCrop: "మీరు ఏ పంట సాగు చేస్తున్నారు?",
      chooseCropHelp: "ఈ పొలంలో మీరు సాగు చేస్తున్న పంటను ఎంచుకోండి.",
      crop: "పంట",
      variety: "రకం",
      season: "సాగు కాలం",
      cultivationDate: "సాగు ప్రారంభ తేదీ",
      expectedHarvest: "అంచనా కోత తేదీ",
      startCrop: "పంట పురోగతిని ప్రారంభించండి",
      cropProgress: "పంట పురోగతి",
      noFarms: "ఇంకా పొలం వివరాలు నమోదు కాలేదు",
      addCrop: "పంటను జోడించండి",
      noCrops: "ఈ పొలానికి ఇంకా పంట వివరాలు లేవు.",
      redSoil: "ఎర్ర నేల",
      blackSoil: "నల్ల నేల",
      sandySoil: "ఇసుక నేల",
      redSandySoil: "ఎర్ర మరియు ఇసుక నేల",
      claySoil: "బంకమట్టి నేల",
      other: "ఇతర",
      borewell: "బోర్‌వెల్",
      canal: "కాలువ",
      rainwater: "వర్షపు నీరు",
      river: "నది",
      lakePond: "చెరువు / కుంట",
      kharif: "ఖరీఫ్",
      rabi: "రబీ",
      zaid: "జైద్",
      perennial: "ఏడాది పొడవునా",
      notSure: "తెలియదు",
    },
    crops: { paddy: "వరి", cotton: "పత్తి", maize: "మొక్కజొన్న", chilli: "మిరప", groundnut: "వేరుశెనగ", turmeric: "పసుపు", sugarcane: "చెరకు", pulses: "పప్పుధాన్యాలు", vegetables: "కూరగాయలు", other: "ఇతర" },
    profile: { ownerType: "యజమాని రకం", individual: "వ్యక్తిగతం", business: "వ్యాపారం", cooperative: "సహకార సంఘం", businessName: "వ్యాపారం పేరు", registrationReference: "రిజిస్ట్రేషన్ వివరాలు", specialization: "ప్రత్యేకత", qualification: "విద్యార్హత", institution: "సంస్థ", registrationNumber: "వృత్తి నమోదు సంఖ్య", serviceArea: "మీరు ఏ ప్రాంతాల్లో సేవలు అందిస్తారు?", phoneNote: "SMS సేవను అనుసంధానించిన తర్వాత ఫోన్ ధృవీకరణ ప్రారంభమవుతుంది." },
  },
  hi: {
    common: {
      language: "भाषा",
      signOut: "साइन आउट",
      backToFarm: "खेत पर वापस जाएँ",
      farmWorkspace: "किसान डैशबोर्ड",
      save: "सहेजें",
      cancel: "रद्द करें",
      loading: "लोड हो रहा है...",
      optional: "वैकल्पिक",
      refresh: "रीफ़्रेश करें",
    },
    nav: {
      cropHealth: "फसल स्वास्थ्य",
      weather: "मौसम",
      marketProfit: "बाज़ार और लाभ",
      equipment: "कृषि उपकरण",
      transport: "परिवहन सेवाएँ",
    },
    auth: {
      welcome: "आपके किसान डैशबोर्ड में स्वागत है",
      title: "अपनी फसल की योजना एक-एक कदम करके बनाएँ।",
      intro: "पहले अपने खेत की जानकारी सहेजें। फिर फसल चुनें और उसकी प्रगति एक ही जगह देखें।",
      farmer: "किसान",
      owner: "उपकरण मालिक",
      expert: "कृषि विशेषज्ञ",
      signIn: "साइन इन",
      createFarmer: "किसान खाता बनाएँ",
      applyOwner: "उपकरण मालिक के रूप में आवेदन करें",
      checkOwner: "उपकरण मालिक आवेदन की स्थिति देखें",
      applyExpert: "कृषि विशेषज्ञ के रूप में आवेदन करें",
      checkExpert: "विशेषज्ञ आवेदन की स्थिति देखें",
      enterDetails: "शुरू करने के लिए अपनी जानकारी भरें।",
      ownerHelp: "अपनी जानकारी समीक्षा के लिए भेजें। स्वीकृति के बाद ही मालिक का खाता सक्रिय होगा।",
      expertHelp: "अपनी योग्यता की जानकारी समीक्षा के लिए भेजें। स्वीकृति के बाद ही विशेषज्ञ खाता सक्रिय होगा।",
      applicationHelp: "आवेदन में दिया गया वही मोबाइल नंबर या ईमेल और पासवर्ड इस्तेमाल करें।",
      signInHelp: "अपना कार्यक्षेत्र खोलने के लिए साइन इन करें।",
      fullName: "पूरा नाम",
      mobile: "मोबाइल नंबर",
      email: "ईमेल पता",
      password: "पासवर्ड",
      preferredLanguage: "पसंदीदा भाषा",
      terms: "मैं नियमों और गोपनीयता सूचना से सहमत हूँ।",
      createAccount: "किसान खाता बनाएँ",
      submitOwner: "मालिक का आवेदन भेजें",
      submitExpert: "विशेषज्ञ का आवेदन भेजें",
      checkApplication: "आवेदन की स्थिति देखें",
      checkOwnerLink: "मालिक आवेदन देखें",
      checkExpertLink: "विशेषज्ञ आवेदन देखें",
      backToSignIn: "साइन इन पर वापस जाएँ",
    },
    farm: {
      workspace: "किसान डैशबोर्ड",
      heading: "आपका खेत, आपकी प्रगति।",
      intro: "पहले खेत की जानकारी भरें। ज़रूरत पड़ने पर और खेत जोड़ सकते हैं।",
      addFarm: "एक और खेत जोड़ें",
      step: "अपने खेत के बारे में बताएँ",
      stepHelp: "शुरू करने के लिए हमें बस ये जानकारी चाहिए।",
      soil: "आपके खेत की मिट्टी किस प्रकार की है?",
      selectSoil: "मिट्टी का प्रकार चुनें",
      water: "आपके पानी का स्रोत क्या है?",
      selectWater: "पानी का स्रोत चुनें",
      location: "आपका खेत कहाँ स्थित है?",
      village: "गाँव",
      mandal: "मंडल / तालुका",
      district: "ज़िला",
      state: "राज्य",
      saveFarm: "खेत की जानकारी सहेजें",
      yourFarms: "आपके खेत",
      farmLocations: "खेत के स्थान",
      chooseCrop: "आप कौन-सी फसल उगा रहे हैं?",
      chooseCropHelp: "इस खेत के लिए उगाई जा रही फसल चुनें।",
      crop: "फसल",
      variety: "किस्म",
      season: "बुवाई का मौसम",
      cultivationDate: "बुवाई की तारीख",
      expectedHarvest: "अनुमानित कटाई की तारीख",
      startCrop: "फसल की प्रगति शुरू करें",
      cropProgress: "फसल की प्रगति",
      noFarms: "अभी खेत की जानकारी नहीं जोड़ी गई है",
      addCrop: "फसल जोड़ें",
      noCrops: "इस खेत के लिए अभी फसल का रिकॉर्ड नहीं है।",
      redSoil: "लाल मिट्टी",
      blackSoil: "काली मिट्टी",
      sandySoil: "रेतीली मिट्टी",
      redSandySoil: "लाल और रेतीली मिट्टी",
      claySoil: "चिकनी मिट्टी",
      other: "अन्य",
      borewell: "बोरवेल",
      canal: "नहर",
      rainwater: "बारिश का पानी",
      river: "नदी",
      lakePond: "तालाब",
      kharif: "खरीफ",
      rabi: "रबी",
      zaid: "ज़ायद",
      perennial: "साल भर",
      notSure: "पता नहीं",
    },
    crops: { paddy: "धान", cotton: "कपास", maize: "मक्का", chilli: "मिर्च", groundnut: "मूँगफली", turmeric: "हल्दी", sugarcane: "गन्ना", pulses: "दालें", vegetables: "सब्ज़ियाँ", other: "अन्य" },
    profile: { ownerType: "मालिक का प्रकार", individual: "व्यक्तिगत", business: "व्यवसाय", cooperative: "सहकारी समिति", businessName: "व्यवसाय का नाम", registrationReference: "पंजीकरण संदर्भ", specialization: "विशेषज्ञता", qualification: "योग्यता", institution: "संस्थान", registrationNumber: "व्यावसायिक पंजीकरण संख्या", serviceArea: "आप किन क्षेत्रों में सेवाएँ देते हैं?", phoneNote: "SMS सेवा जुड़ने के बाद फ़ोन सत्यापन शुरू होगा।" },
  },
};

const LanguageContext = createContext(null);

export function LanguageProvider({ children }) {
  const [language, setLanguageState] = useState(() => {
    const saved = typeof sessionStorage !== "undefined" ? sessionStorage.getItem("sa_language") : null;
    return ["te", "hi", "en"].includes(saved) ? saved : "te";
  });

  const setLanguage = useCallback((value) => {
    if (["te", "hi", "en"].includes(value)) setLanguageState(value);
  }, []);

  useEffect(() => {
    if (typeof sessionStorage !== "undefined") sessionStorage.setItem("sa_language", language);
    if (typeof document !== "undefined") document.documentElement.lang = language;
  }, [language]);

  const t = useCallback((key) => {
    const parts = key.split(".");
    let value = translations[language];
    for (const part of parts) value = value?.[part];
    if (typeof value === "string") return value;
    value = translations.en;
    for (const part of parts) value = value?.[part];
    return typeof value === "string" ? value : key;
  }, [language]);

  const context = useMemo(() => ({ language, setLanguage, t }), [language, setLanguage, t]);
  return <LanguageContext.Provider value={context}>{children}</LanguageContext.Provider>;
}

export function useLanguage() {
  const context = useContext(LanguageContext);
  if (!context) throw new Error("useLanguage must be used inside LanguageProvider.");
  return context;
}

export function LanguageSwitcher({ onChange }) {
  const { language, setLanguage, t } = useLanguage();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function changeLanguage(event) {
    const next = event.target.value;
    const previous = language;
    setLanguage(next);
    setError("");
    if (!onChange || next === previous) return;
    setSaving(true);
    try {
      await onChange(next);
    } catch {
      setLanguage(previous);
      setError(language === "te" ? "భాషను సేవ్ చేయలేకపోయాం" : language === "hi" ? "भाषा सहेजी नहीं जा सकी" : "Could not save language");
    } finally {
      setSaving(false);
    }
  }

  return (
    <label className="language-switcher">
      <span>{t("common.language")}</span>
      <select aria-label={t("common.language")} value={language} onChange={changeLanguage} disabled={saving}>
        <option value="te">తెలుగు</option>
        <option value="hi">हिन्दी</option>
        <option value="en">English</option>
      </select>
      {error && <small role="alert">{error}</small>}
    </label>
  );
}
