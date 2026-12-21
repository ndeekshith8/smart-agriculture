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
      forgotPassword: "Forgot password?",
      resetPassword: "Reset password",
      resetHelp: "Enter the verified mobile number linked to your account.",
      resetCodeHelp: "Enter the six-digit code sent to your verified mobile number and choose a new password.",
      sendResetCode: "Send reset code",
      resetCode: "Six-digit reset code",
      newPassword: "New password",
      passwordResetSent: "If an account with a verified phone number exists, a reset code will be sent.",
      passwordResetDone: "Password updated. Sign in again with your new password."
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
    profile: { ownerType: "Owner type", individual: "Individual", business: "Business", cooperative: "Cooperative", businessName: "Business name", registrationReference: "Registration reference", specialization: "Specialization", qualification: "Qualification", institution: "Institution", registrationNumber: "Professional registration number", serviceArea: "Where do you provide services?", phoneNote: "Phone verification is available when an SMS provider is configured.", phoneVerification: "Account security", phoneVerifiedTitle: "Phone number verified", phoneNotVerified: "Verify your phone number", verified: "Verified", pending: "Not verified", phoneVerificationHelp: "A one-time code will be sent to this number. Your code is never displayed in this app.", sendPhoneCode: "Send verification code", phoneCode: "Six-digit verification code", phoneCodeExpiry: "The code expires after five minutes. You have up to five attempts.", verifyPhoneCode: "Verify phone number", resendPhoneCode: "Resend code", phoneCodeSent: "The verification code was sent by SMS.", phoneVerified: "Phone number verified successfully." },
    market: {
      title: "Check prices. Plan your sale.", intro: "Compare reported market prices and estimate what may remain after selling costs.",
      searchTitle: "Find crop prices", crop: "Crop", district: "District", state: "State", find: "Find prices",
      minimum: "Minimum", modal: "Modal", maximum: "Maximum", recent: "Recent record", older: "Older record",
      useModal: "Use modal price", noPrices: "No market records found", noPricesHelp: "Try a different crop or location.",
      profitTitle: "Calculate expected profit", quantity: "Quantity (quintals)", sellingPrice: "Selling price per quintal",
      transport: "Transport cost", loading: "Loading / unloading", mandi: "Mandi fees", weighing: "Weighing charges",
      toll: "Toll charges", spoilage: "Spoilage / loss", otherCosts: "Other costs", calculate: "Calculate estimate",
      gross: "Gross revenue", totalCosts: "Total costs", net: "Estimated net profit", breakeven: "Break-even price / quintal",
      stale: "This record is more than seven days old. Check a current source before deciding where to sell.",
      disclaimer: "Market prices are reported records, not guaranteed offers. Confirm the current price before transporting your crop."
    },
    weatherCodes: { clear: "Clear sky", partly: "Mainly clear or partly cloudy", overcast: "Overcast", fog: "Fog", drizzle: "Drizzle", rain: "Rain", snow: "Snow", thunderstorm: "Thunderstorm", unknown: "Weather conditions" },
    weather: {
      title: "Weather near your farm.", intro: "Check current conditions and the seven-day outlook for a location you select.",
      location: "Choose a location", locationLabel: "Village, district or state", find: "Find location",
      current: "Current conditions", sevenDays: "Next seven days", forecast: "Daily forecast",
      feels: "Feels like", humidity: "Humidity", rain: "Rain now", wind: "Wind",
      noMatch: "No matching Indian location was found. Check the village or district spelling.",
      loading: "Loading forecast for the selected location...", updated: "Provider update time"
    },
    disease: {
      title: "Report a crop problem.", intro: "Share a clear photo of the affected plant and choose the crop record it belongs to.",
      uploadTitle: "Upload a crop photo", crop: "Which crop has the problem?", image: "Crop photo",
      notes: "What did you notice?", submit: "Submit crop report", history: "Crop issue history",
      noReports: "No crop issue reports yet", photoSaved: "Private photo saved", viewPhoto: "View photo",
      share: "Share with expert", stopSharing: "Stop expert sharing",
      consent: "I agree to share this photo, my notes and the crop location with a verified agricultural expert. This is optional.",
      noDiagnosis: "Automated assessment is not configured. No diagnosis has been made.",
      disclaimer: "This first version securely stores your photo and report. It does not identify diseases or recommend pesticides."
    },
    expert: {
      title: "Assigned crop consultations.", intro: "Review only reports shared by farmers and assigned to your verified account.",
      cases: "Your assigned reports", noCases: "No assigned reports yet", farmerNotes: "Farmer's observations",
      viewPhoto: "View crop photo", guidance: "Guidance for the farmer", outcome: "Review outcome",
      close: "Guidance provided — close report", followUp: "Needs follow-up", send: "Send guidance",
      previous: "Your previous guidance", note: "Do not prescribe pesticide products or dosage through this screen."
    },
    marketplace: {
      title: "Equipment marketplace", intro: "Find equipment and services listed by owners in your area.",
      transport: "Transport services", back: "Back to marketplace", search: "Search", category: "Equipment type",
      location: "Location", price: "Price", availability: "Availability", request: "Request booking",
      contactYouAgreed: "You agreed to share your phone number.",
      contactYouNotAgreed: "You have not agreed to share your phone number.",
      contactOtherAgreed: "The other party agreed to share their phone number.",
      contactOtherNotAgreed: "The other party has not agreed yet.",
      contactAgree: "Agree to share my phone",
      contactWithdraw: "Withdraw contact consent",
      contactView: "View contact details",
      contactFarmer: "Farmer",
      contactOwner: "Owner",
      contactPrivacy: "Phone numbers stay private until a booking is accepted and both parties agree. Either party can withdraw consent.",
      contactGrantedNotice: "You agreed to share your phone number for this accepted booking.",
      contactRevokedNotice: "Your contact-sharing consent has been withdrawn."
    },
    voice: { title: "Voice help", intro: "Say or type what you want to open.", placeholder: "Try: weather in Bapatla or market price for paddy", listen: "Speak", stop: "Stop", run: "Open", unsupported: "Voice input is not available in this browser. You can type a command instead.", error: "Could not hear that clearly. Please try again or type your command.", opening: "Opening the requested section. Review the details before submitting anything.", unknown: "I could not match that command. Try weather, market price, profit, crop health, equipment or transport.", privacy: "Your browser may process voice input using its speech service. The app does not save audio. Voice commands only open a section; they never submit a booking." },
    admin: {
      expertApps: "Pending expert applications", reports: "Crop reports awaiting expert assignment",
      assign: "Assign report", chooseExpert: "Assign to verified expert", approve: "Approve expert",
      reject: "Reject", credentialCheck: "I have checked the original qualification, identity and professional registration documents.",
      reviewNote: "Review note", noExperts: "There are no currently verified experts available for assignment.",
      auditTitle: "Recent audit activity", auditIntro: "Latest 50 recorded account, verification, consultation and booking actions.",
      auditLoading: "Loading audit activity...", auditEmpty: "No audit events yet", auditEmptyHelp: "Recorded security and workflow actions will appear here."
    },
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
      forgotPassword: "పాస్‌వర్డ్ మర్చిపోయారా?",
      resetPassword: "పాస్‌వర్డ్ మార్చండి",
      resetHelp: "మీ ఖాతాకు అనుసంధానమైన ధృవీకరించిన మొబైల్ నంబర్ నమోదు చేయండి.",
      resetCodeHelp: "మీ ధృవీకరించిన మొబైల్‌కు వచ్చిన ఆరు అంకెల కోడ్‌ను నమోదు చేసి కొత్త పాస్‌వర్డ్ ఎంచుకోండి.",
      sendResetCode: "రీసెట్ కోడ్ పంపండి",
      resetCode: "ఆరు అంకెల రీసెట్ కోడ్",
      newPassword: "కొత్త పాస్‌వర్డ్",
      passwordResetSent: "ధృవీకరించిన ఫోన్ నంబర్‌తో ఖాతా ఉంటే రీసెట్ కోడ్ పంపబడుతుంది.",
      passwordResetDone: "పాస్‌వర్డ్ మార్చబడింది. కొత్త పాస్‌వర్డ్‌తో మళ్లీ లాగిన్ అవ్వండి."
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
    profile: { ownerType: "యజమాని రకం", individual: "వ్యక్తిగతం", business: "వ్యాపారం", cooperative: "సహకార సంఘం", businessName: "వ్యాపారం పేరు", registrationReference: "రిజిస్ట్రేషన్ వివరాలు", specialization: "ప్రత్యేకత", qualification: "విద్యార్హత", institution: "సంస్థ", registrationNumber: "వృత్తి నమోదు సంఖ్య", serviceArea: "మీరు ఏ ప్రాంతాల్లో సేవలు అందిస్తారు?", phoneNote: "SMS సేవను అనుసంధానించిన తర్వాత ఫోన్ ధృవీకరణ అందుబాటులో ఉంటుంది.", phoneVerification: "ఖాతా భద్రత", phoneVerifiedTitle: "ఫోన్ నంబర్ ధృవీకరించబడింది", phoneNotVerified: "మీ ఫోన్ నంబర్‌ను ధృవీకరించండి", verified: "ధృవీకరించబడింది", pending: "ధృవీకరించలేదు", phoneVerificationHelp: "ఈ నంబర్‌కు ఒకసారి మాత్రమే ఉపయోగించే కోడ్ పంపబడుతుంది. మీ కోడ్ యాప్‌లో చూపబడదు.", sendPhoneCode: "ధృవీకరణ కోడ్ పంపండి", phoneCode: "ఆరు అంకెల ధృవీకరణ కోడ్", phoneCodeExpiry: "కోడ్ ఐదు నిమిషాల్లో గడువు ముగుస్తుంది. ఐదు ప్రయత్నాలు చేయవచ్చు.", verifyPhoneCode: "ఫోన్ నంబర్ ధృవీకరించండి", resendPhoneCode: "కోడ్ మళ్లీ పంపండి", phoneCodeSent: "ధృవీకరణ కోడ్ SMS ద్వారా పంపబడింది.", phoneVerified: "ఫోన్ నంబర్ విజయవంతంగా ధృవీకరించబడింది." },
    market: {
      title: "ధరలు తెలుసుకోండి. అమ్మకాన్ని ప్రణాళిక చేయండి.", intro: "మార్కెట్ ధరలను పోల్చి, అమ్మకపు ఖర్చుల తర్వాత మిగిలే మొత్తాన్ని అంచనా వేయండి.",
      searchTitle: "పంట ధరలను వెతకండి", crop: "పంట", district: "జిల్లా", state: "రాష్ట్రం", find: "ధరలు వెతకండి",
      minimum: "కనిష్ఠ ధర", modal: "మోడల్ ధర", maximum: "గరిష్ఠ ధర", recent: "ఇటీవలి నమోదు", older: "పాత నమోదు",
      useModal: "మోడల్ ధరను ఉపయోగించండి", noPrices: "మార్కెట్ ధరలు లభించలేదు", noPricesHelp: "మరో పంట లేదా ప్రాంతాన్ని ప్రయత్నించండి.",
      profitTitle: "అంచనా లాభాన్ని లెక్కించండి", quantity: "పరిమాణం (క్వింటాళ్లు)", sellingPrice: "క్వింటాల్‌కు అమ్మకపు ధర",
      transport: "రవాణా ఖర్చు", loading: "లోడింగ్ / అన్‌లోడింగ్", mandi: "మార్కెట్ ఫీజు", weighing: "తూకం ఖర్చు",
      toll: "టోల్ ఖర్చు", spoilage: "నష్టం / పాడైన పంట", otherCosts: "ఇతర ఖర్చులు", calculate: "అంచనా లెక్కించండి",
      gross: "మొత్తం ఆదాయం", totalCosts: "మొత్తం ఖర్చులు", net: "అంచనా నికర లాభం", breakeven: "క్వింటాల్‌కు కనీస ధర",
      stale: "ఈ ధర నమోదు ఏడు రోజుల కంటే పాతది. అమ్మకం నిర్ణయానికి ముందు తాజా ధరను నిర్ధారించండి.",
      disclaimer: "ఇవి నమోదు చేసిన ధరలు మాత్రమే; ఖచ్చితమైన ఆఫర్లు కావు. పంటను తరలించే ముందు ప్రస్తుత ధరను నిర్ధారించండి."
    },
    weatherCodes: { clear: "ఆకాశం నిర్మలంగా ఉంది", partly: "పాక్షికంగా మేఘావృతం", overcast: "మేఘావృతం", fog: "పొగమంచు", drizzle: "చినుకులు", rain: "వర్షం", snow: "మంచు", thunderstorm: "ఉరుములతో కూడిన వర్షం", unknown: "వాతావరణ పరిస్థితులు" },
    weather: {
      title: "మీ పొలం దగ్గర వాతావరణం.", intro: "మీరు ఎంచుకున్న ప్రాంతానికి ప్రస్తుత పరిస్థితులు మరియు ఏడు రోజుల అంచనాను చూడండి.",
      location: "ప్రాంతాన్ని ఎంచుకోండి", locationLabel: "గ్రామం, జిల్లా లేదా రాష్ట్రం", find: "ప్రాంతాన్ని వెతకండి",
      current: "ప్రస్తుత పరిస్థితులు", sevenDays: "తదుపరి ఏడు రోజులు", forecast: "రోజువారీ అంచనా",
      feels: "అనిపించే ఉష్ణోగ్రత", humidity: "తేమ", rain: "ప్రస్తుత వర్షం", wind: "గాలి",
      noMatch: "భారతదేశంలో సరిపోలే ప్రాంతం దొరకలేదు. గ్రామం లేదా జిల్లా పేరును తనిఖీ చేయండి.",
      loading: "ఎంచుకున్న ప్రాంతానికి వాతావరణం లోడ్ అవుతోంది...", updated: "సమాచారం నవీకరించిన సమయం"
    },
    disease: {
      title: "పంట సమస్యను నివేదించండి.", intro: "ప్రభావిత మొక్క ఫోటోను జోడించి, అది ఏ పంటకు సంబంధించినదో ఎంచుకోండి.",
      uploadTitle: "పంట ఫోటోను జోడించండి", crop: "ఏ పంటకు సమస్య ఉంది?", image: "పంట ఫోటో",
      notes: "మీరు ఏమి గమనించారు?", submit: "పంట నివేదిక పంపండి", history: "పంట సమస్యల చరిత్ర",
      noReports: "ఇంకా పంట సమస్య నివేదికలు లేవు", photoSaved: "ఫోటో ప్రైవేట్‌గా సేవ్ చేయబడింది", viewPhoto: "ఫోటో చూడండి",
      share: "నిపుణుడితో పంచుకోండి", stopSharing: "నిపుణుడితో పంచుకోవడం ఆపండి",
      consent: "ఈ ఫోటో, నా గమనికలు మరియు పొలం ప్రాంత వివరాలను ధృవీకరించిన వ్యవసాయ నిపుణుడితో పంచుకోవడానికి అంగీకరిస్తున్నాను. ఇది ఐచ్ఛికం.",
      noDiagnosis: "ఆటోమేటిక్ వ్యాధి గుర్తింపు ఇంకా సిద్ధంగా లేదు. ఎలాంటి నిర్ధారణ చేయలేదు.",
      disclaimer: "ఈ దశలో ఫోటో మరియు నివేదికను సురక్షితంగా నిల్వ చేస్తాం. వ్యాధిని గుర్తించడం లేదా పురుగుమందులు సూచించడం జరగదు."
    },
    expert: {
      title: "మీకు కేటాయించిన పంట సంప్రదింపులు.", intro: "రైతు పంచుకున్న మరియు మీ ధృవీకరించిన ఖాతాకు కేటాయించిన నివేదికలను మాత్రమే చూడండి.",
      cases: "మీకు కేటాయించిన నివేదికలు", noCases: "ఇంకా నివేదికలు కేటాయించబడలేదు", farmerNotes: "రైతు గమనికలు",
      viewPhoto: "పంట ఫోటో చూడండి", guidance: "రైతుకు సూచనలు", outcome: "సమీక్ష ఫలితం",
      close: "సూచనలు ఇచ్చాం — నివేదిక ముగించండి", followUp: "మరింత పరిశీలన అవసరం", send: "సూచనలు పంపండి",
      previous: "మీ గత సూచనలు", note: "ఈ పేజీలో పురుగుమందుల ఉత్పత్తులు లేదా మోతాదులను సూచించవద్దు."
    },
    marketplace: {
      title: "వ్యవసాయ పరికరాల మార్కెట్", intro: "మీ ప్రాంతంలోని యజమానులు జాబితా చేసిన పరికరాలు మరియు సేవలను వెతకండి.",
      transport: "రవాణా సేవలు", back: "మార్కెట్‌కు తిరిగి", search: "వెతకండి", category: "పరికరాల రకం",
      location: "ప్రాంతం", price: "ధర", availability: "అందుబాటు", request: "బుకింగ్ కోరండి",
      contactYouAgreed: "మీ ఫోన్ నంబర్ పంచుకోవడానికి అంగీకరించారు.",
      contactYouNotAgreed: "మీ ఫోన్ నంబర్ పంచుకోవడానికి ఇంకా అంగీకరించలేదు.",
      contactOtherAgreed: "మరో వ్యక్తి తన ఫోన్ నంబర్ పంచుకోవడానికి అంగీకరించారు.",
      contactOtherNotAgreed: "మరో వ్యక్తి ఇంకా అంగీకరించలేదు.",
      contactAgree: "నా ఫోన్ నంబర్ పంచుకోవడానికి అంగీకరిస్తున్నాను",
      contactWithdraw: "ఫోన్ పంచుకునే అంగీకారాన్ని ఉపసంహరించండి",
      contactView: "సంప్రదింపు వివరాలు చూడండి",
      contactFarmer: "రైతు",
      contactOwner: "యజమాని",
      contactPrivacy: "బుకింగ్ ఆమోదం పొంది ఇద్దరూ అంగీకరించే వరకు ఫోన్ నంబర్లు గోప్యంగా ఉంటాయి. ఎవరైనా తమ అంగీకారాన్ని ఉపసంహరించుకోవచ్చు.",
      contactGrantedNotice: "ఈ ఆమోదించిన బుకింగ్ కోసం మీ ఫోన్ నంబర్ పంచుకోవడానికి అంగీకరించారు.",
      contactRevokedNotice: "మీ సంప్రదింపు వివరాల పంచుకునే అంగీకారం ఉపసంహరించబడింది."
    },
    voice: { title: "వాయిస్ సహాయం", intro: "మీకు కావలసిన విభాగం పేరు చెప్పండి లేదా టైప్ చేయండి.", placeholder: "ఉదాహరణ: బాపట్లలో వాతావరణం లేదా వరి మార్కెట్ ధర", listen: "మాట్లాడండి", stop: "ఆపండి", run: "తెరవండి", unsupported: "ఈ బ్రౌజర్‌లో వాయిస్ ఇన్‌పుట్ లేదు. బదులుగా టైప్ చేయండి.", error: "మీ మాట స్పష్టంగా వినిపించలేదు. మళ్లీ ప్రయత్నించండి లేదా టైప్ చేయండి.", opening: "మీరు కోరిన విభాగాన్ని తెరుస్తున్నాం. ఏదైనా సమర్పించే ముందు వివరాలను తనిఖీ చేయండి.", unknown: "ఆ ఆదేశం అర్థం కాలేదు. వాతావరణం, మార్కెట్ ధర, లాభం, పంట ఆరోగ్యం, పరికరాలు లేదా రవాణా అని ప్రయత్నించండి.", privacy: "వాయిస్‌ను మీ బ్రౌజర్ స్పీచ్ సేవ ప్రాసెస్ చేయవచ్చు. ఈ యాప్ ఆడియోను నిల్వ చేయదు. వాయిస్ ఆదేశం విభాగాన్ని మాత్రమే తెరుస్తుంది; బుకింగ్‌ను సమర్పించదు." },
    admin: {
      expertApps: "పరిశీలనలో ఉన్న నిపుణుల దరఖాస్తులు", reports: "నిపుణుడి కేటాయింపు కోసం పంట నివేదికలు",
      assign: "నివేదిక కేటాయించండి", chooseExpert: "ధృవీకరించిన నిపుణుడిని ఎంచుకోండి", approve: "నిపుణుడిని ఆమోదించండి",
      reject: "తిరస్కరించండి", credentialCheck: "అసలు విద్యార్హత, గుర్తింపు మరియు వృత్తి నమోదు పత్రాలను పరిశీలించాను.",
      reviewNote: "సమీక్ష గమనిక", noExperts: "ప్రస్తుతం కేటాయించడానికి ధృవీకరించిన నిపుణులు లేరు.",
      auditTitle: "ఇటీవలి ఆడిట్ కార్యకలాపాలు", auditIntro: "ఇటీవలి 50 ఖాతా, ధృవీకరణ, సంప్రదింపు మరియు బుకింగ్ చర్యలు.",
      auditLoading: "ఆడిట్ వివరాలు లోడ్ అవుతున్నాయి...", auditEmpty: "ఇంకా ఆడిట్ వివరాలు లేవు", auditEmptyHelp: "భద్రత మరియు పని విధాన చర్యలు ఇక్కడ కనిపిస్తాయి."
    },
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
      forgotPassword: "पासवर्ड भूल गए?",
      resetPassword: "पासवर्ड रीसेट करें",
      resetHelp: "अपने खाते से जुड़े सत्यापित मोबाइल नंबर को दर्ज करें।",
      resetCodeHelp: "अपने सत्यापित मोबाइल पर भेजा गया छह अंकों का कोड दर्ज करें और नया पासवर्ड चुनें।",
      sendResetCode: "रीसेट कोड भेजें",
      resetCode: "छह अंकों का रीसेट कोड",
      newPassword: "नया पासवर्ड",
      passwordResetSent: "यदि सत्यापित फोन नंबर वाला खाता मौजूद है, तो रीसेट कोड भेजा जाएगा।",
      passwordResetDone: "पासवर्ड अपडेट हो गया है। नए पासवर्ड से फिर साइन इन करें।"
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
    profile: { ownerType: "मालिक का प्रकार", individual: "व्यक्तिगत", business: "व्यवसाय", cooperative: "सहकारी समिति", businessName: "व्यवसाय का नाम", registrationReference: "पंजीकरण संदर्भ", specialization: "विशेषज्ञता", qualification: "योग्यता", institution: "संस्थान", registrationNumber: "व्यावसायिक पंजीकरण संख्या", serviceArea: "आप किन क्षेत्रों में सेवाएँ देते हैं?", phoneNote: "SMS सेवा कॉन्फ़िगर होने पर फ़ोन सत्यापन उपलब्ध होगा।", phoneVerification: "खाता सुरक्षा", phoneVerifiedTitle: "फ़ोन नंबर सत्यापित है", phoneNotVerified: "अपना फ़ोन नंबर सत्यापित करें", verified: "सत्यापित", pending: "सत्यापित नहीं", phoneVerificationHelp: "इस नंबर पर एक बार उपयोग होने वाला कोड भेजा जाएगा। कोड ऐप में नहीं दिखाया जाएगा।", sendPhoneCode: "सत्यापन कोड भेजें", phoneCode: "छह अंकों का सत्यापन कोड", phoneCodeExpiry: "कोड पाँच मिनट में समाप्त हो जाएगा। अधिकतम पाँच प्रयास हैं।", verifyPhoneCode: "फ़ोन नंबर सत्यापित करें", resendPhoneCode: "कोड फिर भेजें", phoneCodeSent: "SMS सेवा उपलब्ध होने पर सत्यापन कोड भेजा गया है।", phoneVerified: "फ़ोन नंबर सफलतापूर्वक सत्यापित हुआ।" },
    market: {
      title: "भाव देखें। बिक्री की योजना बनाएँ।", intro: "बाज़ार के दर्ज भावों की तुलना करें और बिक्री खर्च के बाद बची राशि का अनुमान लगाएँ।",
      searchTitle: "फसल के भाव खोजें", crop: "फसल", district: "ज़िला", state: "राज्य", find: "भाव खोजें",
      minimum: "न्यूनतम", modal: "मॉडल भाव", maximum: "अधिकतम", recent: "हाल का रिकॉर्ड", older: "पुराना रिकॉर्ड",
      useModal: "मॉडल भाव इस्तेमाल करें", noPrices: "बाज़ार का रिकॉर्ड नहीं मिला", noPricesHelp: "दूसरी फसल या स्थान आज़माएँ।",
      profitTitle: "अनुमानित लाभ की गणना करें", quantity: "मात्रा (क्विंटल)", sellingPrice: "प्रति क्विंटल बिक्री मूल्य",
      transport: "परिवहन खर्च", loading: "लोडिंग / अनलोडिंग", mandi: "मंडी शुल्क", weighing: "तौल खर्च",
      toll: "टोल खर्च", spoilage: "खराबी / नुकसान", otherCosts: "अन्य खर्च", calculate: "अनुमान निकालें",
      gross: "कुल बिक्री राशि", totalCosts: "कुल खर्च", net: "अनुमानित शुद्ध लाभ", breakeven: "प्रति क्विंटल लागत मूल्य",
      stale: "यह रिकॉर्ड सात दिन से पुराना है। बिक्री का निर्णय लेने से पहले ताज़ा भाव जाँचें।",
      disclaimer: "ये दर्ज किए गए भाव हैं, पक्के ऑफर नहीं। फसल ले जाने से पहले मौजूदा भाव की पुष्टि करें।"
    },
    weatherCodes: { clear: "साफ़ आसमान", partly: "आंशिक रूप से बादल", overcast: "बादल छाए हुए", fog: "कोहरा", drizzle: "बूँदाबाँदी", rain: "बारिश", snow: "बर्फ़", thunderstorm: "गरज के साथ बारिश", unknown: "मौसम की स्थिति" },
    weather: {
      title: "आपके खेत के पास का मौसम।", intro: "चुने हुए स्थान के लिए मौजूदा मौसम और अगले सात दिनों का अनुमान देखें।",
      location: "स्थान चुनें", locationLabel: "गाँव, ज़िला या राज्य", find: "स्थान खोजें",
      current: "अभी का मौसम", sevenDays: "अगले सात दिन", forecast: "दैनिक अनुमान",
      feels: "महसूस होने वाला तापमान", humidity: "नमी", rain: "अभी बारिश", wind: "हवा",
      noMatch: "भारत में यह स्थान नहीं मिला। गाँव या ज़िले की वर्तनी जाँचें।",
      loading: "चुने हुए स्थान का मौसम लोड हो रहा है...", updated: "मौसम अपडेट का समय"
    },
    disease: {
      title: "फसल की समस्या दर्ज करें।", intro: "प्रभावित पौधे की साफ़ तस्वीर जोड़ें और उससे जुड़ी फसल चुनें।",
      uploadTitle: "फसल की तस्वीर जोड़ें", crop: "किस फसल में समस्या है?", image: "फसल की तस्वीर",
      notes: "आपने क्या देखा?", submit: "फसल रिपोर्ट भेजें", history: "फसल समस्या का इतिहास",
      noReports: "अभी कोई फसल समस्या रिपोर्ट नहीं है", photoSaved: "तस्वीर निजी रूप से सहेजी गई", viewPhoto: "तस्वीर देखें",
      share: "विशेषज्ञ से साझा करें", stopSharing: "विशेषज्ञ के साथ साझा करना रोकें",
      consent: "मैं यह तस्वीर, अपनी टिप्पणी और खेत का स्थान सत्यापित कृषि विशेषज्ञ से साझा करने के लिए सहमत हूँ। यह वैकल्पिक है।",
      noDiagnosis: "स्वचालित रोग पहचान अभी उपलब्ध नहीं है। कोई निदान नहीं किया गया है।",
      disclaimer: "इस चरण में तस्वीर और रिपोर्ट सुरक्षित रखी जाती है। बीमारी की पहचान या कीटनाशक की सलाह नहीं दी जाती।"
    },
    expert: {
      title: "आपको सौंपे गए फसल परामर्श।", intro: "केवल वही रिपोर्ट देखें जिन्हें किसान ने साझा किया है और आपके सत्यापित खाते को सौंपा गया है।",
      cases: "आपको सौंपी गई रिपोर्ट", noCases: "अभी कोई रिपोर्ट नहीं सौंपी गई", farmerNotes: "किसान की जानकारी",
      viewPhoto: "फसल की तस्वीर देखें", guidance: "किसान के लिए सुझाव", outcome: "समीक्षा का परिणाम",
      close: "सुझाव दिया — रिपोर्ट बंद करें", followUp: "आगे जाँच आवश्यक", send: "सुझाव भेजें",
      previous: "आपके पिछले सुझाव", note: "इस स्क्रीन पर कीटनाशक उत्पाद या उनकी मात्रा न लिखें।"
    },
    marketplace: {
      title: "कृषि उपकरण बाज़ार", intro: "अपने क्षेत्र में मालिकों द्वारा सूचीबद्ध उपकरण और सेवाएँ खोजें।",
      transport: "परिवहन सेवाएँ", back: "बाज़ार पर वापस", search: "खोजें", category: "उपकरण का प्रकार",
      location: "स्थान", price: "कीमत", availability: "उपलब्धता", request: "बुकिंग का अनुरोध करें",
      contactYouAgreed: "आपने अपना फ़ोन नंबर साझा करने की सहमति दी है।",
      contactYouNotAgreed: "आपने अभी अपना फ़ोन नंबर साझा करने की सहमति नहीं दी है।",
      contactOtherAgreed: "दूसरे पक्ष ने अपना फ़ोन नंबर साझा करने की सहमति दी है।",
      contactOtherNotAgreed: "दूसरे पक्ष ने अभी सहमति नहीं दी है।",
      contactAgree: "अपना फ़ोन नंबर साझा करने की सहमति दें",
      contactWithdraw: "सहमति वापस लें",
      contactView: "संपर्क विवरण देखें",
      contactFarmer: "किसान",
      contactOwner: "मालिक",
      contactPrivacy: "बुकिंग स्वीकार होने और दोनों पक्षों की सहमति मिलने तक फ़ोन नंबर निजी रहेंगे। कोई भी पक्ष अपनी सहमति वापस ले सकता है।",
      contactGrantedNotice: "आपने इस स्वीकृत बुकिंग के लिए अपना फ़ोन नंबर साझा करने की सहमति दी है।",
      contactRevokedNotice: "आपने संपर्क विवरण साझा करने की सहमति वापस ले ली है।"
    },
    voice: { title: "आवाज़ से मदद", intro: "जिस सुविधा को खोलना है, उसका नाम बोलें या लिखें।", placeholder: "उदाहरण: बापटला का मौसम या धान का बाज़ार भाव", listen: "बोलें", stop: "रोकें", run: "खोलें", unsupported: "इस ब्राउज़र में वॉइस इनपुट उपलब्ध नहीं है। आप कमांड लिख सकते हैं।", error: "आपकी बात साफ़ सुनाई नहीं दी। फिर से बोलें या कमांड लिखें।", opening: "आपकी चुनी हुई सुविधा खोली जा रही है। कुछ भी भेजने से पहले जानकारी जाँचें।", unknown: "यह कमांड समझ नहीं आया। मौसम, बाज़ार भाव, लाभ, फसल स्वास्थ्य, उपकरण या परिवहन कहें।", privacy: "आपका ब्राउज़र अपनी स्पीच सेवा से आवाज़ को प्रोसेस कर सकता है। ऐप ऑडियो सेव नहीं करता। वॉइस कमांड केवल पेज खोलता है, बुकिंग सबमिट नहीं करता।" },
    admin: {
      expertApps: "समीक्षा के लिए विशेषज्ञ आवेदन", reports: "विशेषज्ञ को सौंपने के लिए फसल रिपोर्ट",
      assign: "रिपोर्ट सौंपें", chooseExpert: "सत्यापित विशेषज्ञ चुनें", approve: "विशेषज्ञ को स्वीकृत करें",
      reject: "अस्वीकार करें", credentialCheck: "मैंने मूल योग्यता, पहचान और पेशेवर पंजीकरण दस्तावेज़ जाँच लिए हैं।",
      reviewNote: "समीक्षा टिप्पणी", noExperts: "अभी कोई सत्यापित विशेषज्ञ उपलब्ध नहीं है।",
      auditTitle: "हाल की ऑडिट गतिविधि", auditIntro: "खाता, सत्यापन, परामर्श और बुकिंग की नवीनतम 50 दर्ज कार्रवाइयाँ।",
      auditLoading: "ऑडिट गतिविधि लोड हो रही है...", auditEmpty: "अभी कोई ऑडिट घटना नहीं है", auditEmptyHelp: "दर्ज सुरक्षा और कार्यप्रवाह गतिविधियाँ यहाँ दिखाई देंगी।"
    },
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
