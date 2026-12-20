"use strict";
const LANGS={
en:{interface:"App language",connecting:"Connecting",heading:"Family recipes, made easy.",intro:"Save a cooking video, turn it into a simple recipe, and cook in your own language.",yourVideo:"Your cooking video",upload:"Choose a video",limit:"MP4 · up to 5 min / 50 MiB",tryExample:"Or try an example",vade:"Urad dal vade",dough:"Dough preparation",recipeLang:"Recipe language",make:"Make my recipe",recent:"Saved recipes",refresh:"Refresh",recipe:"Your recipe",download:"Save recipe",emptyTitle:"Cook with confidence.",emptyText:"Choose a video to get ingredients, simple instructions and tips for what to look for.",startCook:"Start cooking",changeLanguage:"Apply recipe language",print:"Print",ingredients:"Ingredients",steps:"Steps",questions:"Ask the cook",speech:"Spoken words",watch:"Watch the original",noVideo:"No video",videoEmpty:"Your cooking video will appear here",timeline:"Show video timeline",voice:"Voice",visual:"Visual",close:"Close",back:"Back",listen:"Read aloud",next:"Next",finish:"Finish",disclaimer:"AI-assisted recipe. Check unfamiliar ingredients, quantities and cooking cues with the original cook.",online:"Ready",busy:"Making a recipe",offline:"Not connected",sample:"Example video",local:"Your video",source:"Original video",mediaError:"Video unavailable",queued:"Getting started",preparing:"Preparing your video",transcribing:"Listening to the cook",fusing:"Putting the recipe together",completed:"Your recipe is ready",failed:"Could not make the recipe",working:"Please wait; you can leave this page open.",readyNote:"Check quantities, then start cooking.",badFile:"Choose a non-empty MP4 of at most 50 MiB.",problem:"Something went wrong. Try again or use your saved recipe.",noHistory:"No saved recipes yet.",historyError:"Could not load saved recipes.",unknown:"Ask the cook",unknownInfo:"Some amounts are not known. Ask the cook rather than guessing.",cue:"Look for",noCue:"The video has not established a reliable visual cue for this step.",gesture:"Hand movement",voiceDetails:"What the cook said (automatic text; action not confirmed)",seeSource:"See video at",heard:"Hear the cook at",noTime:"No verified action moment for this step.",transcriptNote:"Automatic speech text may contain mistakes or a translation. The original video is unchanged.",noSpeech:"No spoken text available.",notes:"Add your own answers before cooking. They are saved on this device for this recipe.",note:"Your answer (optional)",noQuestions:"No questions were suggested. Check uncertain details with the cook.",translationWait:"Translating your recipe…",translationReady:"Translated recipe. Check wording with the original video.",translationError:"Translation did not finish. Your original recipe is still available.",base:"Original generated recipe",voiceUnavailable:"A local voice for this language is not available on this device. You can read the step or watch the original.",timelineEmpty:"Voice marks show when someone was speaking; they do not confirm when an action happened.",timelineReady:"Voice and sampled visual observations. Compare them with the original video.",stepOf:"Step {i} of {n}",saved:"Saved recipe",noteLabel:"Your answer",sourceLanguage:"Detected speech language",unknownLanguage:"Unknown",viewSource:"Watch original",noSteps:"No cooking steps were generated.",sourceAmounts:"Original quantities are kept as written; no unit conversions are guessed.",speechUnavailable:"Audio unavailable",recipeEn:"English (base recipe)"},
hi:{interface:"ऐप की भाषा",connecting:"जुड़ रहा है",heading:"घर की रेसिपी, अब आसान।",intro:"खाना बनाने का वीडियो चुनें, आसान विधि पाएं और अपनी भाषा में पकाएं।",yourVideo:"खाना बनाने का वीडियो",upload:"वीडियो चुनें",limit:"MP4 · अधिकतम 5 मिनट / 50 MiB",tryExample:"या एक उदाहरण आज़माएं",vade:"उड़द दाल के वड़े",dough:"आटा गूंधना",recipeLang:"रेसिपी की भाषा",make:"मेरी रेसिपी बनाएं",recent:"सहेजी हुई रेसिपी",refresh:"फिर देखें",recipe:"आपकी रेसिपी",download:"रेसिपी सहेजें",emptyTitle:"आत्मविश्वास से पकाएं।",emptyText:"सामग्री, आसान विधि और पकाने के संकेत पाने के लिए वीडियो चुनें।",startCook:"पकाना शुरू करें",changeLanguage:"रेसिपी की भाषा बदलें",print:"प्रिंट करें",ingredients:"सामग्री",steps:"विधि",questions:"बनाने वाले से पूछें",speech:"बोली गई बातें",watch:"मूल वीडियो देखें",noVideo:"कोई वीडियो नहीं",videoEmpty:"आपका वीडियो यहां दिखेगा",timeline:"वीडियो की समयरेखा देखें",voice:"आवाज़",visual:"दृश्य",close:"बंद करें",back:"पिछला",listen:"सुनें",next:"अगला",finish:"पूरा हुआ",disclaimer:"यह एआई की मदद से बनी रेसिपी है। अनजान सामग्री, मात्रा और संकेत मूल बनाने वाले से पूछें।",online:"तैयार",busy:"रेसिपी बन रही है",offline:"कनेक्शन नहीं है",sample:"उदाहरण वीडियो",local:"आपका वीडियो",source:"मूल वीडियो",mediaError:"वीडियो उपलब्ध नहीं",queued:"शुरू कर रहे हैं",preparing:"वीडियो तैयार हो रहा है",transcribing:"बातें सुन रहे हैं",fusing:"रेसिपी बना रहे हैं",completed:"रेसिपी तैयार है",failed:"रेसिपी नहीं बन पाई",working:"कृपया प्रतीक्षा करें। यह पेज खुला रख सकते हैं।",readyNote:"मात्राएं जांचें, फिर पकाना शुरू करें।",badFile:"50 MiB तक की खाली न हो ऐसी MP4 फ़ाइल चुनें।",problem:"कुछ गड़बड़ हुई। फिर से कोशिश करें या सहेजी हुई रेसिपी देखें।",noHistory:"अभी कोई सहेजी हुई रेसिपी नहीं है।",historyError:"सहेजी हुई रेसिपी नहीं खुलीं।",unknown:"पूछें",unknownInfo:"कुछ मात्राएं पता नहीं हैं। अंदाज़ा लगाने के बजाय बनाने वाले से पूछें।",cue:"ऐसा दिखना चाहिए",noCue:"इस चरण का पक्का दृश्य संकेत वीडियो से नहीं मिला।",gesture:"हाथ का इशारा",voiceDetails:"बनी हुई शब्दावली (अपने आप लिखे शब्द; क्रिया की पुष्टि नहीं)",seeSource:"वीडियो देखें",heard:"यहां से सुनें",noTime:"इस चरण का सही समय तय नहीं है।",transcriptNote:"अपने आप लिखे शब्दों में गलती या अनुवाद हो सकता है। मूल वीडियो नहीं बदला है।",noSpeech:"बोले गए शब्द उपलब्ध नहीं हैं।",notes:"पकाने से पहले अपने उत्तर लिखें। ये इस रेसिपी के लिए इसी डिवाइस पर सहेजे जाएंगे।",note:"अपना उत्तर (वैकल्पिक)",noQuestions:"कोई सवाल नहीं सुझाया गया। संदेह हो तो बनाने वाले से पूछें।",translationWait:"रेसिपी का अनुवाद हो रहा है…",translationReady:"अनुवादित रेसिपी। मूल वीडियो से शब्दों की जांच करें।",translationError:"अनुवाद पूरा नहीं हुआ। मूल रेसिपी अब भी उपलब्ध है।",base:"मूल तैयार की गई रेसिपी",voiceUnavailable:"इस डिवाइस पर इस भाषा की स्थानीय आवाज़ उपलब्ध नहीं है। चरण पढ़ें या मूल वीडियो देखें।",timelineEmpty:"आवाज़ के निशान बोलने का समय बताते हैं, क्रिया की पुष्टि नहीं।",timelineReady:"आवाज़ और चुने हुए दृश्य संकेत। मूल वीडियो से मिलाएं।",stepOf:"चरण {i} / {n}",saved:"सहेजी हुई रेसिपी",noteLabel:"आपका उत्तर",sourceLanguage:"पहचानी गई बोली",unknownLanguage:"पता नहीं",viewSource:"मूल वीडियो देखें",noSteps:"पकाने की विधि नहीं मिली।",sourceAmounts:"मूल मात्राएं वैसे ही रखी हैं; इकाई नहीं बदली गई है।",speechUnavailable:"आवाज़ उपलब्ध नहीं",recipeEn:"English (मूल रेसिपी)"},
te:{interface:"యాప్ భాష",connecting:"కనెక్ట్ అవుతోంది",heading:"ఇంటి వంటలు, ఇప్పుడు సులభం.",intro:"వంట వీడియోను ఎంచుకోండి, సులభమైన వంటకం పొందండి, మీ భాషలో వండండి.",yourVideo:"మీ వంట వీడియో",upload:"వీడియో ఎంచుకోండి",limit:"MP4 · గరిష్ఠం 5 నిమిషాలు / 50 MiB",tryExample:"లేదా ఒక ఉదాహరణ చూడండి",vade:"మినప వడలు",dough:"పిండి కలపడం",recipeLang:"వంటకం భాష",make:"నా వంటకం తయారు చేయండి",recent:"దాచుకున్న వంటకాలు",refresh:"మళ్లీ చూడండి",recipe:"మీ వంటకం",download:"వంటకం దాచుకోండి",emptyTitle:"నమ్మకంగా వండండి.",emptyText:"పదార్థాలు, సులభమైన దశలు, వంట సూచనల కోసం వీడియోను ఎంచుకోండి.",startCook:"వంట మొదలుపెట్టండి",changeLanguage:"వంటకం భాష మార్చండి",print:"ప్రింట్",ingredients:"పదార్థాలు",steps:"తయారీ విధానం",questions:"వండిన వారిని అడగండి",speech:"చెప్పిన మాటలు",watch:"అసలు వీడియో చూడండి",noVideo:"వీడియో లేదు",videoEmpty:"మీ వంట వీడియో ఇక్కడ కనిపిస్తుంది",timeline:"వీడియో కాలరేఖ చూపండి",voice:"మాటలు",visual:"దృశ్యం",close:"మూసివేయండి",back:"వెనక్కి",listen:"చదివి వినిపించు",next:"తదుపరి",finish:"పూర్తయింది",disclaimer:"ఇది AI సహాయంతో తయారైన వంటకం. తెలియని పదార్థాలు, కొలతలు, సూచనలను వండిన వారితో నిర్ధారించుకోండి.",online:"సిద్ధం",busy:"వంటకం తయారవుతోంది",offline:"కనెక్షన్ లేదు",sample:"ఉదాహరణ వీడియో",local:"మీ వీడియో",source:"అసలు వీడియో",mediaError:"వీడియో అందుబాటులో లేదు",queued:"మొదలవుతోంది",preparing:"వీడియో సిద్ధమవుతోంది",transcribing:"వంట మాటలు వింటోంది",fusing:"వంటకం తయారవుతోంది",completed:"మీ వంటకం సిద్ధం",failed:"వంటకం తయారు కాలేదు",working:"దయచేసి వేచి ఉండండి. ఈ పేజీని తెరిచి ఉంచవచ్చు.",readyNote:"కొలతలు చూసి వంట మొదలుపెట్టండి.",badFile:"50 MiB లోపు ఖాళీ కాని MP4 వీడియోను ఎంచుకోండి.",problem:"సమస్య వచ్చింది. మళ్లీ ప్రయత్నించండి లేదా దాచుకున్న వంటకం చూడండి.",noHistory:"ఇంకా వంటకాలు దాచుకోలేదు.",historyError:"దాచుకున్న వంటకాలు తెరవలేకపోయాం.",unknown:"అడగండి",unknownInfo:"కొన్ని కొలతలు తెలియవు. ఊహించకుండా వండిన వారిని అడగండి.",cue:"ఇలా ఉండాలి",noCue:"ఈ దశకు నమ్మదగిన దృశ్య సూచన వీడియో నుంచి లభించలేదు.",gesture:"చేతి కదలిక",voiceDetails:"చెప్పిన మాటలు (స్వయంచాలక పాఠ్యం; చర్య నిర్ధారణ కాలేదు)",seeSource:"వీడియో చూడండి",heard:"ఇక్కడి నుంచి వినండి",noTime:"ఈ దశకు నిర్ధారించిన సమయం లేదు.",transcriptNote:"స్వయంచాలక పాఠ్యంలో తప్పులు లేదా అనువాదం ఉండవచ్చు. అసలు వీడియో మారలేదు.",noSpeech:"చెప్పిన మాటల పాఠ్యం అందుబాటులో లేదు.",notes:"వంటకు ముందు మీ సమాధానాలు రాయండి. ఈ పరికరంలో ఈ వంటకానికి దాచబడతాయి.",note:"మీ సమాధానం (ఐచ్ఛికం)",noQuestions:"ప్రశ్నలు సూచించలేదు. సందేహం ఉంటే వండిన వారిని అడగండి.",translationWait:"వంటకం అనువదించబడుతోంది…",translationReady:"అనువదించిన వంటకం. అసలు వీడియోతో మాటలను నిర్ధారించుకోండి.",translationError:"అనువాదం పూర్తికాలేదు. అసలు వంటకం అందుబాటులో ఉంది.",base:"మొదట తయారైన వంటకం",voiceUnavailable:"ఈ పరికరంలో ఈ భాషకు స్థానిక స్వరం లేదు. దశ చదవండి లేదా అసలు వీడియో చూడండి.",timelineEmpty:"మాటల గుర్తులు మాట్లాడిన సమయాన్ని చూపుతాయి; చర్యను నిర్ధారించవు.",timelineReady:"మాటలు, ఎంచుకున్న దృశ్య సూచనలు. అసలు వీడియోతో పోల్చండి.",stepOf:"దశ {i} / {n}",saved:"దాచుకున్న వంటకం",noteLabel:"మీ సమాధానం",sourceLanguage:"గుర్తించిన మాటల భాష",unknownLanguage:"తెలియదు",viewSource:"అసలు వీడియో చూడండి",noSteps:"వంట దశలు లభించలేదు.",sourceAmounts:"అసలు కొలతలు యథాతథంగా ఉన్నాయి; ఊహించి మార్చలేదు.",speechUnavailable:"ఆడియో అందుబాటులో లేదు",recipeEn:"English (మొదటి వంటకం)"}
};

Object.assign(LANGS.en,{share:"Share recipe",shared:"Recipe copied. You can paste it into a message.",originalAmount:"Original amount"});
Object.assign(LANGS.hi,{share:"रेसिपी भेजें",shared:"रेसिपी कॉपी हो गई। संदेश में चिपकाएं।",originalAmount:"मूल मात्रा"});
Object.assign(LANGS.te,{share:"వంటకం పంచుకోండి",shared:"వంటకం కాపీ అయింది. సందేశంలో పేస్ట్ చేయండి.",originalAmount:"అసలు కొలత"});

// Context-aware labels and separate count phrases.
Object.assign(LANGS.en,{
  ingredientCount:"{n} ingredients",ingredientCountOne:"1 ingredient",
  stepCount:"{n} steps",stepCountOne:"1 step",currentLanguage:"Recipe shown in",
  recipeLang:"Language for new recipe",resultLang:"Read this recipe in",changeLanguage:"Apply",
  noCue:"Cooking cue not confirmed in the video.",noTime:"Video moment not confirmed.",
  missingMoments:"Video moments are not confirmed for {n} of {total} steps.",
  transcriptNote:"Automatically recognized speech may contain mistakes or translations. Listen to the original video to check.",
  voiceDetails:"Words from the video (automatically recognized; action not confirmed)",
  recipeEn:"English",base:"Original generated recipe (English)",
  translationReady:"Translated recipe. Check details against the original video."
});
Object.assign(LANGS.hi,{
  ingredientCount:"{n} सामग्रियाँ",ingredientCountOne:"1 सामग्री",
  stepCount:"{n} चरण",stepCountOne:"1 चरण",currentLanguage:"रेसिपी की वर्तमान भाषा",
  recipeLang:"नई रेसिपी किस भाषा में चाहिए?",resultLang:"यह रेसिपी किस भाषा में पढ़ें?",
  changeLanguage:"लागू करें",steps:"बनाने की विधि",questions:"सवाल पूछें",speech:"वीडियो में कही गई बातें",
  heading:"घर के व्यंजन सीखना अब आसान।",make:"रेसिपी बनाएं",download:"रेसिपी सहेजें",
  noCue:"वीडियो से इस चरण का संकेत पक्का नहीं हुआ।",noTime:"वीडियो में इस चरण का सही समय नहीं मिला।",
  missingMoments:"{total} में से {n} चरणों का सही वीडियो समय अभी नहीं मिला है।",
  unknown:"मात्रा पता नहीं",unknownInfo:"जिन चीज़ों की मात्रा पता नहीं है, उनकी जानकारी बनाने वाले से लें।",
  voiceDetails:"वीडियो में कही गई बातें (AI से लिखी गई; क्रिया की पुष्टि नहीं हुई)",
  transcriptNote:"AI से लिखी गई बातों में गलतियाँ या अनुवाद हो सकते हैं। मूल वीडियो सुनकर जाँचें।",
  recipeEn:"English",base:"मूल तैयार की गई रेसिपी (अंग्रेज़ी)",readLanguage:"रेसिपी की भाषा",
  sourceLanguage:"पहचानी गई बोलने की भाषा",sourceAmounts:"मूल मात्राएँ नहीं बदली गई हैं।",
  translationReady:"अनुवाद तैयार है। मूल वीडियो से जानकारी की जाँच करें।"
});
Object.assign(LANGS.te,{
  interface:"యాప్ భాష",connecting:"కనెక్ట్ అవుతోంది",
  heading:"ఇంటి వంటలు నేర్చుకోవడం ఇక సులువు.",
  intro:"వంట వీడియోను ఎంచుకోండి. మీకు నచ్చిన భాషలో కావలసిన పదార్థాలు, తయారీ విధానం తెలుసుకోండి.",
  yourVideo:"వంట వీడియో",upload:"వీడియో ఎంచుకోండి",limit:"MP4 వీడియో · 5 నిమిషాలు / 50 MiB వరకు",
  tryExample:"లేదా ఈ ఉదాహరణల్లో ఒకటి ఎంచుకోండి",vade:"మినప వడలు",dough:"పిండి ముద్ద చేయడం",
  recipeLang:"కొత్త వంట విధానం ఏ భాషలో కావాలి?",make:"వంట విధానం పొందండి",
  recent:"భద్రపరిచిన వంటకాలు",refresh:"మళ్లీ లోడ్ చేయండి",recipe:"వంట విధానం",
  download:"వంట విధానం భద్రపరచండి",emptyTitle:"వంట నేర్చుకుందాం.",
  emptyText:"వీడియోను ఎంచుకుంటే కావలసిన పదార్థాలు, తయారీ విధానం, వంటలో గమనించాల్సిన విషయాలు తెలుస్తాయి.",
  startCook:"వంట మొదలుపెట్టండి",changeLanguage:"భాష మార్చండి",print:"ప్రింట్ చేయండి",
  ingredients:"కావలసిన పదార్థాలు",steps:"తయారీ విధానం",questions:"సందేహాలు",speech:"వీడియోలోని మాటలు",
  watch:"అసలు వీడియో చూడండి",noVideo:"వీడియో లేదు",videoEmpty:"మీ వీడియో ఇక్కడ కనిపిస్తుంది",
  timeline:"వీడియోలోని ముఖ్యమైన భాగాలు",voice:"మాటలు",visual:"దృశ్యాలు",
  close:"మూసివేయండి",back:"మునుపటి దశ",listen:"చదివి వినిపించండి",next:"తదుపరి దశ",finish:"ముగించండి",
  disclaimer:"ఈ వంట విధానం AI సహాయంతో రూపొందింది. సందేహం ఉంటే అసలు వీడియో చూడండి లేదా వండిన వారిని అడగండి.",
  online:"సిద్ధంగా ఉంది",busy:"వంట విధానం రూపొందుతోంది",offline:"కనెక్షన్ లేదు",
  sample:"ఉదాహరణ వీడియో",local:"మీ వీడియో",source:"అసలు వీడియో",mediaError:"వీడియో తెరవలేకపోయాం",
  queued:"ప్రారంభిస్తున్నాం",preparing:"వీడియోను సిద్ధం చేస్తున్నాం",transcribing:"వీడియోలోని మాటలను గుర్తిస్తున్నాం",
  fusing:"వంట విధానాన్ని రూపొందిస్తున్నాం",completed:"వంట విధానం సిద్ధంగా ఉంది",failed:"వంట విధానం రూపొందించలేకపోయాం",
  working:"కొద్దిసేపు వేచి ఉండండి. ఈ పేజీని మూసివేయకండి.",readyNote:"ముందు మోతాదులు చూసుకోండి. తర్వాత వంట మొదలుపెట్టండి.",
  badFile:"50 MiB లోపు, ఖాళీ కాని MP4 వీడియోను ఎంచుకోండి.",
  problem:"ఏదో సమస్య వచ్చింది. మళ్లీ ప్రయత్నించండి లేదా భద్రపరిచిన వంటకం తెరవండి.",
  noHistory:"ఇంకా ఏ వంటకాన్నీ భద్రపరచలేదు.",historyError:"భద్రపరిచిన వంటకాలను తెరవలేకపోయాం.",
  unknown:"మోతాదు తెలియదు",unknownInfo:"కొన్ని పదార్థాల మోతాదులు తెలియవు. ఊహించకుండా వండిన వారిని అడగండి.",
  cue:"గమనించాల్సినది",noCue:"ఈ దశకు సరైన దృశ్య సూచన ఇంకా గుర్తించలేదు.",gesture:"చేతి కదలిక",
  voiceDetails:"వీడియోలోని మాటలు (AI రాసినవి; వంట చర్య నిర్ధారణ కాలేదు)",
  seeSource:"ఇక్కడ వీడియో చూడండి",heard:"ఇక్కడి నుంచి వినండి",
  noTime:"ఈ దశ వీడియోలో ఎప్పుడు జరిగిందో ఇంకా గుర్తించలేదు.",
  transcriptNote:"వీడియోలోని మాటలను AI రాసింది. తప్పులు లేదా అనువాదం ఉండవచ్చు. నిర్ధారించుకోవడానికి అసలు వీడియో వినండి.",
  noSpeech:"వీడియోలోని మాటల పాఠ్యం అందుబాటులో లేదు.",
  notes:"వంటకు ముందు వండిన వారిని అడిగి సమాధానాలు ఇక్కడ రాయండి. అవి ఈ పరికరంలోనే భద్రపరచబడతాయి.",
  note:"మీ సమాధానం (రాయాలనుకుంటే)",noQuestions:"సూచించిన ప్రశ్నలు లేవు. సందేహం ఉంటే వండిన వారిని అడగండి.",
  translationWait:"మీ భాషలోకి అనువదిస్తున్నాం…",translationReady:"అనువాదం సిద్ధమైంది. అసలు వీడియోతో వివరాలను నిర్ధారించుకోండి.",
  translationError:"అనువాదం పూర్తికాలేదు. అసలు వంట విధానం అందుబాటులో ఉంది.",base:"అసలు రూపొందించిన వంట విధానం (ఆంగ్లం)",
  voiceUnavailable:"ఈ భాషను చదివి వినిపించే స్వరం ఈ పరికరంలో లేదు. దశను చదవండి లేదా అసలు వీడియో చూడండి.",
  timelineEmpty:"మాటల గుర్తులు మాట్లాడిన సమయాన్ని మాత్రమే చూపుతాయి; వంట చర్యను నిర్ధారించవు.",
  timelineReady:"మాటలు, వీడియోలో గుర్తించిన దృశ్యాలు. అసలు వీడియోతో పోల్చి చూడండి.",
  stepOf:"దశ {i} / {n}",saved:"భద్రపరిచిన వంటకం",noteLabel:"మీ సమాధానం",
  sourceLanguage:"గుర్తించిన మాట్లాడే భాష",unknownLanguage:"తెలియదు",viewSource:"అసలు వీడియో చూడండి",
  noSteps:"తయారీ దశలను గుర్తించలేకపోయాం.",sourceAmounts:"అసలు మోతాదులను మార్చలేదు.",
  speechUnavailable:"ఆడియో అందుబాటులో లేదు",recipeEn:"English",
  share:"వంట విధానం పంచుకోండి",shared:"వంట విధానం కాపీ అయింది. దాన్ని సందేశంలో పేస్ట్ చేయవచ్చు.",
  originalAmount:"అసలు మోతాదు",
  ingredientCount:"{n} పదార్థాలు",ingredientCountOne:"1 పదార్థం",
  stepCount:"{n} దశలు",stepCountOne:"1 దశ",
  currentLanguage:"ప్రస్తుతం చూపిస్తున్న భాష",resultLang:"ఈ వంట విధానం ఏ భాషలో చదవాలి?",
  missingMoments:"{total} దశల్లో {n} దశలు వీడియోలో ఎప్పుడు జరిగాయో ఇంకా గుర్తించలేదు."
});

// Speech recognition and recipe translation are independent selections.
Object.assign(LANGS.en,{spokenLang:"Language spoken in the video",autoDetect:"Auto-detect",spokenLangHelp:"Choose the spoken language if automatic recognition gets it wrong."});
Object.assign(LANGS.hi,{spokenLang:"वीडियो में बोली जाने वाली भाषा",autoDetect:"अपने आप पहचानें",spokenLangHelp:"अगर भाषा सही नहीं पहचानी गई, तो वीडियो की भाषा चुनें।"});
Object.assign(LANGS.te,{spokenLang:"వీడియోలో మాట్లాడే భాష",autoDetect:"స్వయంచాలకంగా గుర్తించు",spokenLangHelp:"భాష సరిగ్గా గుర్తించకపోతే, వీడియోలో మాట్లాడే భాషను ఎంచుకోండి."});

// V2.6: keep evidence available without repeating technical disclaimers.
Object.assign(LANGS.en,{voiceDetails:"What the cook said",speechOrVideo:"Some steps come from the spoken instructions.",basedOnSpeech:"From the cook’s spoken instructions.",sourceAmounts:"Check the original video for approximate amounts.",unknown:"Check amount",unknownInfo:"Ask the cook about any missing amounts."});
Object.assign(LANGS.hi,{voiceDetails:"बनाने वाले ने क्या कहा",speechOrVideo:"कुछ चरण बताई गई विधि पर आधारित हैं।",basedOnSpeech:"बनाने वाले की बताई विधि।",sourceAmounts:"अंदाज़े से बताई गई मात्रा के लिए मूल वीडियो देखें।",unknown:"मात्रा पूछें",unknownInfo:"जिन चीज़ों की मात्रा नहीं दी गई है, उनके बारे में बनाने वाले से पूछें।"});
Object.assign(LANGS.te,{voiceDetails:"వండిన వారు చెప్పిన మాటలు",speechOrVideo:"కొన్ని దశలు వండిన వారు చెప్పిన విధానం ఆధారంగా ఉన్నాయి.",basedOnSpeech:"వండిన వారు చెప్పిన విధానం.",sourceAmounts:"అంచనా మోతాదుల కోసం అసలు వీడియో చూడండి.",unknown:"మోతాదు తెలుసుకోండి",unknownInfo:"మోతాదులు ఇవ్వని పదార్థాల గురించి వండిన వారిని అడగండి."});
