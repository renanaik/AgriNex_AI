"""
Comprehensive Regional-Language Localization (en, gu, hi, kn) for AgriNex Backend Outputs.

Covers:
1. Gradient Boosting nutrient deficiency recommended actions.
2. Combined Crop Advisory summaries, soil improvement steps, crop disclaimers.
3. Quantitative Fertilizer dosage stages, instructions, amendments & caveats.
4. Historical soil degradation alerts, trend labels & plain-language explanations.
5. ReportLab PDF headings, table labels, status badges & disclaimers.
6. User-facing FastAPI HTTP error details (exact HTTP codes/canonical codes preserved).

Always preserves canonical English enum codes (`predicted_category`, `overall_status`,
`predicted_soil_type`, `status`, `code`, `suitability`, units & field names) for API parity.
"""

import re
from typing import Any, Dict, List, Optional

from i18n_ai_content import (
    ADVISORY_PARAM_NOTE_TRANS,
    ADVISORY_PARAM_STATUS_TRANS,
    CROP_NAME_TRANS,
    CROP_NUTRIENT_REQ_TRANS,
    CROSS_SOURCE_EXACT_TRANS,
    DEFICIENCY_DISCLAIMER,
    DEFICIENCY_MODEL_LIMITATIONS,
    EXTRA_FUSION_ACTION_TRANS,
    FUSION_EXPLANATION,
    HOTSPOT_TRANSLATIONS,
    IMPROVEMENT_DETAIL_TRANS,
    PEDOGENIC_STRUCTURAL_ADVICE_TRANS,
    REGION_HORIZ_TRANSLATIONS,
    REGION_VERT_TRANSLATIONS,
    SEASON_IRRIGATION_TRANS,
    SHAP_CAUSAL_DISCLAIMER,
    SOIL_CLASSIFIER_DISCLAIMER,
    SOIL_LOCALIZED_INFO,
    THRESHOLD_FLAG_PREFIXES,
    UNCERTAINTY_EXACT_TRANS,
    VISUAL_OBS_STRING_TRANS,
)

SUPPORTED_LANGUAGES = {"en", "gu", "hi", "kn"}

_ACTION_TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "Apply split nitrogen doses (e.g., Neem-Coated Urea or ammonium sulphate) matched to crop growth stages.": {
        "gu": "પાકની વૃદ્ધિના તબક્કા મુજબ વિભાજિત માત્રામાં નાઇટ્રોજન (જેમ કે લીમડા કોટેડ યુરિયા અથવા એમોનિયમ સલ્ફેટ) આપો.",
        "hi": "फसल की वृद्धि अवस्थाओं के अनुसार विभाजित खुराक में नाइट्रोजन (जैसे नीम-लेपित यूरिया या अमोनियम सल्फेट) डालें।",
        "kn": "ಬೆಳೆಯ ಬೆಳವಣಿಗೆಯ ಹಂತಗಳಿಗೆ ಅನುಗುಣವಾಗಿ ವಿಭಜಿತ ಪ್ರಮಾಣದಲ್ಲಿ ಸಾರಜನಕ (ಬೇವು ಲೇಪಿತ ಯೂರಿಯಾ ಅಥವಾ ಅಮೋನಿಯಂ ಸಲ್ಫೇಟ್) ನೀಡಿ.",
    },
    "Incorporate green manure crops (Dhaincha, Sunhemp) or legume rotation to build biological nitrogen.": {
        "gu": "જૈવિક નાઇટ્રોજન વધારવા માટે લીલા ખાતરના પાકો (ઢૈંચા, શણ) અથવા કઠોળ પાકની ફેરબદલી કરો.",
        "hi": "जैविक नाइट्रोजन बढ़ाने के लिए हरी खाद (ढैंचा, सनई) या दलहनी फसल चक्र अपनाएँ।",
        "kn": "ಜೈವಿಕ ಸಾರಜನಕವನ್ನು ಹೆಚ್ಚಿಸಲು ಹಸಿರು ಗೊಬ್ಬರದ ಬೆಳೆಗಳು (ಡೈಂಚಾ, ಸೆಣಬು) ಅಥವಾ ದ್ವಿದಳ ಧಾನ್ಯ ಬೆಳೆ ಪರಿವರ್ತನೆ ಮಾಡಿ.",
    },
    "Add well-rotted FYM/compost to reduce leaching and sustain steady nitrogen mineralization.": {
        "gu": "નાઇટ્રોજનનું ધોવાણ ઘટાડવા અને સતત ઉપલબ્ધતા માટે સારી રીતે કોહવાયેલું છાણિયું ખાતર/કમ્પોસ્ટ ઉમેરો.",
        "hi": "नाइट्रोजन रिसाव कम करने और निरंतर उपलब्धता बनाए रखने के लिए अच्छी तरह सड़ी गोबर खाद/कम्पोस्ट मिलाएँ।",
        "kn": "ಸಾರಜನಕ ಸೋರಿಕೆ ಕಡಿಮೆ ಮಾಡಲು ಮತ್ತು ನಿರಂತರ ಲಭ್ಯತೆಗಾಗಿ ಚೆನ್ನಾಗಿ ಕೊಳೆತ ಕೊಟ್ಟಿಗೆ ಗೊಬ್ಬರ/ಕಾಂಪೋಸ್ಟ್ ಸೇರಿಸಿ.",
    },
    "Apply basal phosphatic fertilizer (DAP or Single Super Phosphate) near the root zone.": {
        "gu": "વાવણી સમયે મૂળના વિસ્તાર પાસે પાયાના ફોસ્ફેટિક ખાતર (DAP અથવા સિંગલ સુપર ફોસ્ફેટ) આપો.",
        "hi": "बुवाई के समय जड़ क्षेत्र के पास आधार फॉस्फेटिक उर्वरक (DAP या सिंगल सुपर फॉस्फेट) डालें।",
        "kn": "ಬಿತ್ತನೆಯ ಸಮಯದಲ್ಲಿ ಬೇರು ವಲಯದ ಬಳಿ ರಂಜಕಯುಕ್ತ ಗೊಬ್ಬರವನ್ನು (DAP ಅಥವಾ ಸಿಂಗಲ್ ಸೂಪರ್ ಫಾಸ್ಫೇಟ್) ಹಾಕಿ.",
    },
    "Use Phosphate Solubilizing Bacteria (PSB) biofertilizer with organic manure.": {
        "gu": "સેન્દ્રિય ખાતર સાથે ફોસ્ફેટ સોલ્યુબિલાઇઝિંગ બેક્ટેરિયા (PSB) જૈવિક ખાતરનો ઉપયોગ કરો.",
        "hi": "जैविक खाद के साथ फॉस्फेट घोलक जीवाणु (PSB) जैव उर्वरक का उपयोग करें।",
        "kn": "ಸಾವಯವ ಗೊಬ್ಬರದೊಂದಿಗೆ ರಂಜಕ ಕರಗಿಸುವ ಬ್ಯಾಕ್ಟೀರಿಯಾ (PSB) ಜೈವಿಕ ಗೊಬ್ಬರವನ್ನು ಬಳಸಿ.",
    },
    "Check soil pH; acid (<5.5) or alkaline (>8.2) soils lock up phosphorus and may need lime or gypsum.": {
        "gu": "જમીનનો pH તપાસો; અમ્લીય (<5.5) અથવા ક્ષારીય (>8.2) જમીન ફોસ્ફરસને જકડી રાખે છે અને ચૂનો કે જીપ્સમની જરૂર પડી શકે છે.",
        "hi": "मिट्टी का pH जाँचें; अम्लीय (<5.5) या क्षारीय (>8.2) मिट्टी फॉस्फोरस को बाँध देती है और चूना या जिप्सम की आवश्यकता हो सकती है।",
        "kn": "ಮಣ್ಣಿನ pH ಪರಿಶೀಲಿಸಿ; ಆಮ್ಲೀಯ (<5.5) ಅಥವಾ ಕ್ಷಾರೀಯ (>8.2) ಮಣ್ಣು ರಂಜಕವನ್ನು ಬಂಧಿಸುತ್ತದೆ ಮತ್ತು ಸುಣ್ಣ ಅಥವಾ ಜಿಪ್ಸಮ್ ಬೇಕಾಗಬಹುದು.",
    },
    "Apply Muriate of Potash (MOP) or Sulphate of Potash (SOP) based on crop sensitivity.": {
        "gu": "પાકની સંવેદનશીલતા મુજબ મ્યુરેટ ઓફ પોટાશ (MOP) અથવા સલ્ફેટ ઓફ પોટાશ (SOP) નો ઉપયોગ કરો.",
        "hi": "फसल की संवेदनशीलता के अनुसार म्यूरेट ऑफ पोटाश (MOP) या सल्फेट ऑफ पोटाश (SOP) का प्रयोग करें।",
        "kn": "ಬೆಳೆಯ ಸೂಕ್ಷ್ಮತೆಯನ್ನು ಆಧರಿಸಿ ಮ್ಯೂರಿಯೇಟ್ ಆಫ್ ಪೊಟ್ಯಾಶ್ (MOP) ಅಥವಾ ಸಲ್ಫೇಟ್ ಆಫ್ ಪೊಟ್ಯಾಶ್ (SOP) ಬಳಸಿ.",
    },
    "Recycle crop residues and composted biomass to replenish exchangeable potassium.": {
        "gu": "જમીનમાં પોટેશિયમ પુનઃસ્થાપિત કરવા પાકના અવશેષો અને કમ્પોસ્ટ કરેલ બાયોમાસનો પુનઃઉપયોગ કરો.",
        "hi": "उपलब्ध पोटैशियम की पूर्ति के लिए फसल अवशेष और कम्पोस्ट किए गए बायोमास को मिट्टी में मिलाएँ।",
        "kn": "ಲಭ್ಯವಿರುವ ಪೊಟ್ಯಾಸಿಯಮ್ ಮರುಪೂರಣಗೊಳಿಸಲು ಬೆಳೆ ಅವಶೇಷಗಳು ಮತ್ತು ಕಾಂಪೋಸ್ಟ್ ಜೈವಿಕ ದ್ರವ್ಯವನ್ನು ಮರುಬಳಕೆ ಮಾಡಿ.",
    },
    "Maintain adequate soil moisture so potassium can diffuse effectively to plant roots.": {
        "gu": "છોડના મૂળ સુધી પોટેશિયમ સરળતાથી પહોંચે તે માટે જમીનમાં પૂરતો ભેજ જાળવી રાખો.",
        "hi": "पौधों की जड़ों तक पोटैशियम के सुगम अवशोषण के लिए मिट्टी में पर्याप्त नमी बनाए रखें।",
        "kn": "ಸಸ್ಯದ ಬೇರುಗಳಿಗೆ ಪೊಟ್ಯಾಸಿಯಮ್ ಸುಲಭವಾಗಿ ತಲುಪಲು ಮಣ್ಣಿನಲ್ಲಿ ಸಾಕಷ್ಟು ತೇವಾಂಶವನ್ನು ಕಾಪಾಡಿಕೊಳ್ಳಿ.",
    },
    "Use balanced NPK fertilization guided by a Soil Health Card instead of single-nutrient urea dosing.": {
        "gu": "માત્ર યુરિયા વાપરવાને બદલે સોઇલ હેલ્થ કાર્ડ મુજબ સંતુલિત NPK ખાતરનો ઉપયોગ કરો.",
        "hi": "केवल यूरिया डालने के बजाय सॉइल हेल्थ कार्ड के अनुसार संतुलित NPK उर्वरक का उपयोग करें।",
        "kn": "ಕೇವಲ ಯೂರಿಯಾ ಬಳಸುವ ಬದಲು ಮಣ್ಣಿನ ಆರೋಗ್ಯ ಕಾರ್ಡ್ ಮಾರ್ಗದರ್ಶನದಂತೆ ಸಮತೋಲಿತ NPK ಗೊಬ್ಬರ ಬಳಸಿ.",
    },
    "Incorporate 4-5 tonnes/acre of well-decomposed FYM or vermicompost to rebuild multi-nutrient buffering.": {
        "gu": "પોષક તત્વોની ક્ષમતા વધારવા માટે એકર દીઠ 4-5 ટન કોહવાયેલું છાણિયું ખાતર અથવા અળસિયાનું ખાતર ઉમેરો.",
        "hi": "पोषक तत्व संतुलन सुधारने के लिए प्रति एकड़ 4-5 टन सड़ी गोबर खाद या वर्मीकम्पोस्ट मिलाएँ।",
        "kn": "ಬಹು-ಪೋಷಕಾಂಶಗಳ ಸಮತೋಲನಕ್ಕಾಗಿ ಎಕರೆಗೆ 4-5 ಟನ್ ಕೊಳೆತ ಕೊಟ್ಟಿಗೆ ಗೊಬ್ಬರ ಅಥವಾ ಎರೆಹುಳು ಗೊಬ್ಬರ ಸೇರಿಸಿ.",
    },
    "Correct extreme pH first (lime if <5.5, gypsum + organics if >8.2) so applied N, P, K remain plant-available.": {
        "gu": "અતિશય pH પહેલાં સુધારો (<5.5 હોય તો ચૂનો, >8.2 હોય તો જીપ્સમ અને સેન્દ્રિય ખાતર) જેથી N, P, K છોડને મળી રહે.",
        "hi": "पहले अत्यधिक pH को सुधारें (<5.5 होने पर चूना, >8.2 होने पर जिप्सम व जैविक खाद) ताकि N, P, K पौधों को मिल सके।",
        "kn": "ಮೊದಲು ತೀವ್ರ pH ಸರಿಪಡಿಸಿ (<5.5 ಇದ್ದರೆ ಸುಣ್ಣ, >8.2 ಇದ್ದರೆ ಜಿಪ್ಸಮ್ + ಸಾವಯವ ಗೊಬ್ಬರ) ಇದರಿಂದ N, P, K ಬೆಳೆಗೆ ಲಭ್ಯವಾಗುತ್ತದೆ.",
    },
    "Maintain current balanced NPK management and seasonal crop rotation (including legumes).": {
        "gu": "વર્તમાન સંતુલિત NPK વ્યવસ્થાપન અને કઠોળ સહિત મોસમી પાક ફેરબદલી ચાલુ રાખો.",
        "hi": "वर्तमान संतुलित NPK प्रबंधन और दलहन सहित मौसमी फसल चक्र जारी रखें।",
        "kn": "ಪ್ರಸ್ತುತ ಸಮತೋಲಿತ NPK ನಿರ್ವಹಣೆ ಮತ್ತು ದ್ವಿದಳ ಧಾನ್ಯಗಳನ್ನೊಳಗೊಂಡ ಋತುಮಾನದ ಬೆಳೆ ಪರಿವರ್ತನೆಯನ್ನು ಮುಂದುವರಿಸಿ.",
    },
    "Return crop residues or apply maintenance compost to preserve soil organic carbon.": {
        "gu": "જમીનમાં કાર્બનિક તત્વ જાળવવા માટે પાકના અવશેષો જમીનમાં ભેળવો અથવા જાળવણી કમ્પોસ્ટ આપો.",
        "hi": "मिट्टी में जैविक कार्बन बनाए रखने के लिए फसल अवशेष मिलाएँ या कम्पोस्ट डालें।",
        "kn": "ಮಣ್ಣಿನ ಸಾವಯವ ಇಂಗಾಲವನ್ನು ಉಳಿಸಿಕೊಳ್ಳಲು ಬೆಳೆ ಅವಶೇಷಗಳನ್ನು ಸೇರಿಸಿ ಅಥವಾ ಕಾಂಪೋಸ್ಟ್ ಹಾಕಿ.",
    },
    "Re-test soil before the next major cropping season to track nutrient drawdown.": {
        "gu": "પોષક તત્વોના ઘટાડા પર નજર રાખવા માટે આગામી મુખ્ય પાકની મોસમ પહેલાં ફરીથી માટી પરીક્ષણ કરાવો.",
        "hi": "पोषक तत्वों की स्थिति जानने के लिए अगली मुख्य फसल से पहले मिट्टी की पुनः जाँच कराएँ।",
        "kn": "ಪೋಷಕಾಂಶಗಳ ಬಳಕೆಯನ್ನು ಗಮನಿಸಲು ಮುಂದಿನ ಪ್ರಮುಖ ಬಿತ್ತನೆ ಋತುವಿನ ಮೊದಲು ಮಣ್ಣನ್ನು ಮರು-ಪರೀಕ್ಷಿಸಿ.",
    },
}

_SUMMARY_TEMPLATES: Dict[str, Dict[str, str]] = {
    "Healthy": {
        "gu": "તમારી જમીનની સ્થિતિ સારી છે. સંતુલિત સેન્દ્રિય અને પોષક તત્વોનું વ્યવસ્થાપન ચાલુ રાખો.",
        "hi": "आपकी मिट्टी की स्थिति अच्छी है। संतुलित जैविक और पोषक तत्व प्रबंधन जारी रखें।",
        "kn": "ನಿಮ್ಮ ಮಣ್ಣಿನ ಆರೋಗ್ಯ ಉತ್ತಮವಾಗಿದೆ. ಸಮತೋಲಿತ ಸಾವಯವ ಮತ್ತು ಪೋಷಕಾಂಶಗಳ ನಿರ್ವಹಣೆಯನ್ನು ಮುಂದುವರಿಸಿ.",
    },
    "Needs Attention": {
        "gu": "જમીનમાં પોષક તત્વો અથવા pH માં સુધારાની જરૂર છે. નીચે આપેલ સુધારણા પગલાં અનુસરો.",
        "hi": "मिट्टी में कुछ पोषक तत्वों या pH में सुधार की आवश्यकता है। नीचे दिए गए सुधारात्मक कदम अपनाएँ।",
        "kn": "ಮಣ್ಣಿನಲ್ಲಿ ಕೆಲವು ಪೋಷಕಾಂಶಗಳು ಅಥವಾ pH ಸರಿಪಡಿಸುವ ಅಗತ್ಯವಿದೆ. ಕೆಳಗಿನ ಸುಧಾರಣಾ ಕ್ರಮಗಳನ್ನು ಅನುಸರಿಸಿ.",
    },
    "Moderate": {
        "gu": "જમીનની સ્થિતિ મધ્યમ છે; પાકના સારા ઉત્પાદન માટે નીચેના સુધારા પર ધ્યાન આપો.",
        "hi": "मिट्टी की स्थिति मध्यम है; बेहतर उपज के लिए नीचे दिए गए सुधारों पर ध्यान दें।",
        "kn": "ಮಣ್ಣಿನ ಆರೋಗ್ಯ ಮಧ್ಯಮವಾಗಿದೆ; ಉತ್ತಮ ಇಳುವರಿಗಾಗಿ ಕೆಳಗಿನ ಸುಧಾರಣೆಗಳತ್ತ ಗಮನಹರಿಸಿ.",
    },
    "Critical": {
        "gu": "જમીનમાં ગંભીર પોષક તત્વોની અસમાનતા છે. પાક વાવતા પહેલાં તરત જ સુધારણા પગલાં લો.",
        "hi": "मिट्टी में गंभीर पोषक असंतुलन है। बुवाई से पहले तुरंत सुधारात्मक उपचार करें।",
        "kn": "ಮಣ್ಣಿನಲ್ಲಿ ಗಂಭೀರ ಪೋಷಕಾಂಶ ಅಸಮತೋಲನವಿದೆ. ಬಿತ್ತನೆಯ ಮೊದಲು ತಕ್ಷಣ ಸರಿಪಡಿಸುವ ಕ್ರಮ ಕೈಗೊಳ್ಳಿ.",
    },
    "Poor": {
        "gu": "જમીનમાં ગંભીર પોષક તત્વોની અસમાનતા છે. પાક વાવતા પહેલાં તરત જ સુધારણા પગલાં લો.",
        "hi": "मिट्टी में गंभीर पोषक असंतुलन है। बुवाई से पहले तुरंत सुधारात्मक उपचार करें।",
        "kn": "ಮಣ್ಣಿನಲ್ಲಿ ಗಂಭೀರ ಪೋಷಕಾಂಶ ಅಸಮತೋಲನವಿದೆ. ಬಿತ್ತನೆಯ ಮೊದಲು ತಕ್ಷಣ ಸರಿಪಡಿಸುವ ಕ್ರಮ ಕೈಗೊಳ್ಳಿ.",
    },
}

_IMPROVEMENT_PROBLEM_TRANS: Dict[str, Dict[str, str]] = {
    "Low Organic Matter / Humus": {
        "gu": "ઓછો સેન્દ્રિય પદાર્થ / હ્યુમસ",
        "hi": "कम जैविक पदार्थ / ह्यूमस",
        "kn": "ಕಡಿಮೆ ಸಾವಯವ ಪದಾರ್ಥ / ಹ್ಯೂಮಸ್",
    },
    "Nitrogen Deficiency": {
        "gu": "નાઇટ્રોજનની ઉણપ",
        "hi": "नाइट्रोजन की कमी",
        "kn": "ಸಾರಜನಕದ ಕೊರತೆ",
    },
    "Excess Nitrogen": {
        "gu": "વધારે પડતો નાઇટ્રોજન",
        "hi": "अधिक नाइट्रोजन",
        "kn": "ಹೆಚ್ಚುವರಿ ಸಾರಜನಕ",
    },
    "Phosphorus Deficiency": {
        "gu": "ફોસ્ફરસની ઉણપ",
        "hi": "फॉस्फोरस की कमी",
        "kn": "ರಂಜಕದ ಕೊರತೆ",
    },
    "Excess Phosphorus": {
        "gu": "વધારે પડતો ફોસ્ફરસ",
        "hi": "अधिक फॉस्फोरस",
        "kn": "ಹೆಚ್ಚುವರಿ ರಂಜಕ",
    },
    "Potassium Deficiency": {
        "gu": "પોટેશિયમની ઉણપ",
        "hi": "पोटैशियम की कमी",
        "kn": "ಪೊಟ್ಯಾಸಿಯಮ್ ಕೊರತೆ",
    },
    "Excess Potassium": {
        "gu": "વધારે પડતો પોટેશિયમ",
        "hi": "अधिक पोटैशियम",
        "kn": "ಹೆಚ್ಚುವರಿ ಪೊಟ್ಯಾಸಿಯಮ್",
    },
    "Strongly Acidic Soil (Low pH)": {
        "gu": "અતિ અમ્લીય જમીન (ઓછો pH)",
        "hi": "अधिक अम्लीय मिट्टी (कम pH)",
        "kn": "ತೀವ್ರ ಆಮ್ಲೀಯ ಮಣ್ಣು (ಕಡಿಮೆ pH)",
    },
    "Strongly Alkaline Soil (High pH)": {
        "gu": "અતિ ક્ષારીય જમીન (ઊંચો pH)",
        "hi": "अधिक क्षारीय मिट्टी (उच्च pH)",
        "kn": "ತೀವ್ರ ಕ್ಷಾರೀಯ ಮಣ್ಣು (ಹೆಚ್ಚಿನ pH)",
    },
    "Low Soil Moisture": {
        "gu": "જમીનમાં ઓછો ભેજ",
        "hi": "मिट्टी में कम नमी",
        "kn": "ಮಣ್ಣಿನಲ್ಲಿ ಕಡಿಮೆ ತೇವಾಂಶ",
    },
    "Excess Soil Moisture / Drainage Concern": {
        "gu": "વધુ પડતો ભેજ / પાણી નિકાલની સમસ્યા",
        "hi": "अधिक नमी / जल निकासी की समस्या",
        "kn": "ಹೆಚ್ಚುವರಿ ತೇವಾಂಶ / ನೀರು ಬಸಿದುಹೋಗುವಿಕೆ ಸಮಸ್ಯೆ",
    },
    "Maintenance of Healthy Soil": {
        "gu": "તંદુરસ્ત જમીનની જાળવણી",
        "hi": "स्वस्थ मिट्टी का रखरखाव",
        "kn": "ಆರೋಗ್ಯಕರ ಮಣ್ಣಿನ ನಿರ್ವಹಣೆ",
    },
}

_STAGE_TRANS: Dict[str, Dict[str, Dict[str, str]]] = {
    "Pre-Sowing & Basal (0 DAS)": {
        "stage": {
            "gu": "વાવણી પહેલાં અને પાયાનો તબક્કો (0 દિવસ)",
            "hi": "बुवाई से पूर्व एवं आधार खुराक (0 दिन)",
            "kn": "ಬಿತ್ತನೆ ಪೂರ್ವ ಮತ್ತು ಮೂಲ ಹಂತ (0 ದಿನ)",
        },
        "timing": {
            "gu": "વાવણીના 2 અઠવાડિયા પહેલાં (છાણિયું ખાતર) અને વાવણી સમયે ચાસમાં (NPK)",
            "hi": "बुवाई से 2 सप्ताह पहले (कम्पोस्ट/गोबर खाद) और बुवाई के समय कतार में (NPK)",
            "kn": "ಬಿತ್ತನೆಗೆ 2 ವಾರ ಮೊದಲು (ಕಾಂಪೋಸ್ಟ್/FYM) ಮತ್ತು ಬಿತ್ತನೆ ಸಮಯದಲ್ಲಿ ಸಾಲಿನಲ್ಲಿ (NPK)",
        },
        "guidance": {
            "gu": "વાવણી સમયે મૂળ પાસે 100% DAP અને અડધો પોટાશ આપો; યુરિયાનો સીધો બીજ સાથે લાંબો સંપર્ક ટાળો.",
            "hi": "बुवाई के समय जड़ के पास 100% DAP व विभाजित पोटाश दें; सूखे बीज के साथ यूरिया का सीधा संपर्क टालें।",
            "kn": "ಬಿತ್ತನೆಯ ಸಮಯದಲ್ಲಿ ಬೇರು ವಲಯದ ಬಳಿ 100% DAP ಮತ್ತು ವಿಭಜಿತ ಪೊಟ್ಯಾಶ್ ಹಾಕಿ; ಬೀಜದೊಂದಿಗೆ ಯೂರಿಯಾ ನೇರ ಸಂಪರ್ಕ ತಪ್ಪಿಸಿ.",
        },
    },
    "Vegetative / Active Tillering (25–30 DAS)": {
        "stage": {
            "gu": "વનસ્પતિ વૃદ્ધિ / ફૂટનો તબક્કો (25–30 દિવસ)",
            "hi": "वानस्पतिक वृद्धि / कल्ले फूटने की अवस्था (25–30 दिन)",
            "kn": "ಬೆಳವಣಿಗೆ / ಟಿಸಿಲು ಒಡೆಯುವ ಹಂತ (25–30 ದಿನ)",
        },
        "timing": {
            "gu": "પ્રથમ નિંદામણ અને હળવા પિયત અથવા પૂરતા ભેજ પછી",
            "hi": "पहली निराई-गुड़ाई और हल्की सिंचाई या पर्याप्त नमी के बाद",
            "kn": "ಮೊದಲ ಕಳೆ ಕೀಳುವಿಕೆ ಮತ್ತು ಲಘು ನೀರಾವರಿ ಅಥವಾ ತೇವಾಂಶ ಪರಿಶೀಲನೆಯ ನಂತರ",
        },
        "guidance_legume": {
            "gu": "કઠોળ પાક મૂળની ગાંઠો દ્વારા નાઇટ્રોજન મેળવે છે; સામાન્ય રીતે ઉપરથી યુરિયાની જરૂર નથી.",
            "hi": "दलहनी फसलें राइज़ोबियम से नाइट्रोजन लेती हैं; सामान्यतः टॉप-ड्रेसिंग यूरिया की आवश्यकता नहीं होती।",
            "kn": "ದ್ವಿದಳ ಧಾನ್ಯ ಬೆಳೆಗಳು ರೈಜೋಬಿಯಂ ಮೂಲಕ ಸಾರಜನಕ ಪಡೆಯುತ್ತವೆ; ಸಾಮಾನ್ಯವಾಗಿ ಮೇಲುಗೊಬ್ಬರ ಯೂರಿಯಾ ಬೇಕಿಲ್ಲ.",
        },
        "guidance_nonlegume": {
            "gu": "ભેજવાળી જમીનમાં (સાંજે) યુરિયા આપો જેથી બાષ્પીભવનથી નુકસાન ન થાય.",
            "hi": "वाष्पीकरण नुकसान से बचने के लिए नम मिट्टी में (शाम के समय) यूरिया डालें।",
            "kn": "ಆವಿಯಾಗುವ ನಷ್ಟ ತಪ್ಪಿಸಲು ತೇವಾಂಶವುಳ್ಳ ಬೇರು ವಲಯದಲ್ಲಿ (ಸಂಜೆ ವೇಳೆ) ಯೂರಿಯಾ ಹಾಕಿ.",
        },
    },
    "Panicle Initiation / Pre-Flowering (45–55 DAS)": {
        "stage": {
            "gu": "ફૂલ / કંટી આવવાનો તબક્કો (45–55 દિવસ)",
            "hi": "बाली निकलने / पुष्पन पूर्व अवस्था (45–55 दिन)",
            "kn": "ಹೂವು / ತೆನೆ ಮೂಡುವ ಪೂರ್ವ ಹಂತ (45–55 ದಿನ)",
        },
        "timing": {
            "gu": "જમીનમાં પૂરતો ભેજ હોય ત્યારે ફૂલ આવવાની શરૂઆત પહેલાં",
            "hi": "पर्याप्त मिट्टी की नमी होने पर पुष्पन प्रारंभ के समय",
            "kn": "ಸಾಕಷ್ಟು ತೇವಾಂಶವಿರುವಾಗ ಹೂಬಿಡುವ ಹಂತದ ಆರಂಭದಲ್ಲಿ",
        },
        "guidance_legume": {
            "gu": "ફૂલ આવવાના તબક્કે સારું પાણી નિકાલ અને જરૂર મુજબ હળવું પિયત જાળવો.",
            "hi": "पुष्पन अवस्था में उचित जल निकासी और आवश्यकता अनुसार हल्की सिंचाई बनाए रखें।",
            "kn": "ಹೂಬಿಡುವ ಹಂತದಲ್ಲಿ ಸ್ವಚ್ಛ ನೀರು ಬಸಿದುಹೋಗುವಿಕೆ ಮತ್ತು ಅಗತ್ಯವಿದ್ದರೆ ರಕ್ಷಣಾತ್ಮಕ ನೀರಾವರಿ ನೀಡಿ.",
        },
        "guidance_nonlegume": {
            "gu": "જો પાન ઘેરા લીલા હોય અથવા ભેજની તીવ્ર અછત હોય તો આ હપ્તો છોડી દો.",
            "hi": "यदि पत्तियाँ गहरी हरी हों या गंभीर सूखा तनाव हो तो यह यूरिया खुराक न डालें।",
            "kn": "ಎಲೆಗಳು ಗಾಢ ಹಸಿರಾಗಿದ್ದರೆ ಅಥವಾ ತೀವ್ರ ತೇವಾಂಶದ ಕೊರತೆಯಿದ್ದರೆ ಯೂರಿಯಾ ಹಾಕುವುದನ್ನು ಬಿಡಿ.",
        },
    },
}

_DEGRADATION_STATUS_TRANS: Dict[str, Dict[str, str]] = {
    "insufficient_data": {
        "gu": "અપૂરતો ઇતિહાસ (ઓછામાં ઓછા 2 પરીક્ષણ જરૂરી)",
        "hi": "अपर्याप्त इतिहास (कम से कम 2 परीक्षण आवश्यक)",
        "kn": "ಸಾಕಷ್ಟು ಇತಿಹಾಸವಿಲ್ಲ (ಕನಿಷ್ಠ 2 ಪರೀಕ್ಷೆಗಳು ಅಗತ್ಯ)",
    },
    "degrading": {
        "gu": "જમીનની ગુણવત્તામાં ઘટાડો નોંધાયો",
        "hi": "मिट्टी की गुणवत्ता में गिरावट पाई गई",
        "kn": "ಮಣ್ಣಿನ ಗುಣಮಟ್ಟ ಕುಸಿತ ಪತ್ತೆಯಾಗಿದೆ",
    },
    "watch": {
        "gu": "પ્રારંભિક ચેતવણી સંકેતો",
        "hi": "प्रारंभिक चेतावनी संकेत",
        "kn": "ಪ್ರಾಥಮಿಕ ಎಚ್ಚರಿಕೆ ಚಿಹ್ನೆಗಳು",
    },
    "mixed_changes": {
        "gu": "મિશ્ર ફળદ્રુપતા ફેરફારો",
        "hi": "मिश्रित उर्वरता परिवर्तन",
        "kn": "ಮಿಶ್ರ ಫಲವತ್ತತೆ ಬದಲಾವಣೆಗಳು",
    },
    "improving": {
        "gu": "ફળદ્રુપતામાં સુધારો",
        "hi": "उर्वरता में सुधार",
        "kn": "ಫಲವತ್ತತೆಯಲ್ಲಿ ಸುಧಾರಣೆ",
    },
    "stable": {
        "gu": "સ્થિર જમીન સ્થિતિ",
        "hi": "स्थिर मिट्टी स्थिति",
        "kn": "ಸ್ಥಿರ ಮಣ್ಣಿನ ಸ್ಥಿತಿ",
    },
}

_DEGRADATION_ALERT_TRANS: Dict[str, Dict[str, str]] = {
    "nitrogen_depletion": {
        "gu": "નાઇટ્રોજનમાં નોંધપાત્ર ઘટાડો",
        "hi": "नाइट्रोजन में भारी कमी",
        "kn": "ಸಾರಜನಕದ ತೀವ್ರ ಇಳಿಕೆ",
    },
    "nitrogen_decline_watch": {
        "gu": "નાઇટ્રોજન ઘટાડાનું વલણ",
        "hi": "नाइट्रोजन में गिरावट की प्रवृत्ति",
        "kn": "ಸಾರಜನಕ ಇಳಿಕೆಯ ಪ್ರವೃತ್ತಿ",
    },
    "phosphorus_depletion": {
        "gu": "ફોસ્ફરસ ઘટાડાની ચેતવણી",
        "hi": "फॉस्फोरस कमी की चेतावनी",
        "kn": "ರಂಜಕ ಕುಸಿತದ ಎಚ್ಚರಿಕೆ",
    },
    "phosphorus_decline_watch": {
        "gu": "ક્રમશઃ ફોસ્ફરસ ઘટાડો",
        "hi": "क्रमिक फॉस्फोरस गिरावट",
        "kn": "ಕ್ರಮೇಣ ರಂಜಕದ ಇಳಿಕೆ",
    },
    "potassium_depletion": {
        "gu": "પોટેશિયમ ઘટાડાનું જોખમ",
        "hi": "पोटैशियम कमी का जोखिम",
        "kn": "ಪೊಟ್ಯಾಸಿಯಮ್ ಕೊರತೆಯ ಅಪಾಯ",
    },
    "potassium_decline_watch": {
        "gu": "પોટેશિયમ ઘટાડાનું વલણ",
        "hi": "पोटैशियम में गिरावट की प्रवृत्ति",
        "kn": "ಪೊಟ್ಯಾಸಿಯಮ್ ಇಳಿಕೆಯ ಪ್ರವೃತ್ತಿ",
    },
    "organic_matter_loss": {
        "gu": "સેન્દ્રિય પદાર્થમાં ઘટાડો",
        "hi": "जैविक पदार्थ की हानि",
        "kn": "ಸಾವಯವ ಪದಾರ್ಥದ ನಷ್ಟ",
    },
    "organic_matter_watch": {
        "gu": "પ્રારંભિક સેન્દ્રિય પદાર્થ ઘટાડો",
        "hi": "जैविक पदार्थ में प्रारंभिक कमी",
        "kn": "ಸಾವಯವ ಪದಾರ್ಥದ ಆರಂಭಿಕ ಇಳಿಕೆ",
    },
    "ph_acidification_drift": {
        "gu": "જમીન અમ્લીય બનવાનું વલણ",
        "hi": "मिट्टी में अम्लीयता वृद्धि",
        "kn": "ಮಣ್ಣಿನ ಆಮ್ಲೀಯತೆ ಹೆಚ್ಚಳ",
    },
    "ph_alkalinization_drift": {
        "gu": "જમીન ક્ષારીય બનવાનું વલણ",
        "hi": "मिट्टी में क्षारीयता वृद्धि",
        "kn": "ಮಣ್ಣಿನ ಕ್ಷಾರೀಯತೆ ಹೆಚ್ಚಳ",
    },
    "moisture_deficit_trend": {
        "gu": "જમીનના ભેજમાં ઘટાડો",
        "hi": "मिट्टी की नमी में कमी",
        "kn": "ಮಣ್ಣಿನ ತೇವಾಂಶ ಇಳಿಕೆ",
    },
}

_PARAM_LABELS: Dict[str, Dict[str, str]] = {
    "nitrogen": {"en": "Nitrogen (N)", "gu": "નાઇટ્રોજન (N)", "hi": "नाइट्रोजन (N)", "kn": "ಸಾರಜನಕ (N)"},
    "phosphorus": {"en": "Phosphorus (P)", "gu": "ફોસ્ફરસ (P)", "hi": "फॉस्फोरस (P)", "kn": "ರಂಜಕ (P)"},
    "potassium": {"en": "Potassium (K)", "gu": "પોટેશિયમ (K)", "hi": "पोटैशियम (K)", "kn": "ಪೊಟ್ಯಾಸಿಯಮ್ (K)"},
    "ph": {"en": "Soil pH", "gu": "જમીનનો pH", "hi": "मिट्टी का pH", "kn": "ಮಣ್ಣಿನ pH"},
    "organic_matter": {"en": "Organic Matter", "gu": "સેન્દ્રિય પદાર્થ", "hi": "जैविक पदार्थ", "kn": "ಸಾವಯವ ಪದಾರ್ಥ"},
    "moisture": {"en": "Moisture", "gu": "ભેજ", "hi": "नमी", "kn": "ತೇವಾಂಶ"},
}

_ERROR_TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "Not authenticated": {
        "gu": "પ્રમાણિકરણ જરૂરી છે. કૃપા કરીને ફરી લોગિન કરો.",
        "hi": "प्रमाणीकरण आवश्यक है। कृपया पुनः लॉगिन करें।",
        "kn": "ದೃಢೀಕರಣ ಅಗತ್ಯವಿದೆ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಲಾಗಿನ್ ಮಾಡಿ.",
    },
    "Invalid email or password": {
        "gu": "ખોટો ઇમેઇલ અથવા પાસવર્ડ.",
        "hi": "अमान्य ईमेल या पासवर्ड।",
        "kn": "ಅಮಾನ್ಯ ಇಮೇಲ್ ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್.",
    },
    "Email already registered": {
        "gu": "આ ઇમેઇલ પહેલેથી નોંધાયેલ છે.",
        "hi": "यह ईमेल पहले से पंजीकृत है।",
        "kn": "ಈ ಇಮೇಲ್ ಈಗಾಗಲೇ ನೋಂದಾಯಿಸಲ್ಪಟ್ಟಿದೆ.",
    },
    "Farm not found": {
        "gu": "ખેતર મળ્યું નથી.",
        "hi": "खेत नहीं मिला।",
        "kn": "ಜಮೀನು ಕಂಡುಬಂದಿಲ್ಲ.",
    },
    "Farm not found or not owned by you.": {
        "gu": "ખેતર મળ્યું નથી અથવા તે તમારા ખાતાનું નથી.",
        "hi": "खेत नहीं मिला या आपके खाते से संबंधित नहीं है।",
        "kn": "ಜಮೀನು ಕಂಡುಬಂದಿಲ್ಲ ಅಥವಾ ನಿಮ್ಮ ಖಾತೆಗೆ ಸೇರಿಲ್ಲ.",
    },
    "Soil test not found": {
        "gu": "માટી પરીક્ષણ રેકોર્ડ મળ્યો નથી.",
        "hi": "मृदा परीक्षण रिकॉर्ड नहीं मिला।",
        "kn": "ಮಣ್ಣು ಪರೀಕ್ಷಾ ದಾಖಲೆ ಕಂಡುಬಂದಿಲ್ಲ.",
    },
    "Soil test not found or not owned by you": {
        "gu": "માટી પરીક્ષણ મળ્યું નથી અથવા તે તમારા ખાતાનું નથી.",
        "hi": "मृदा परीक्षण नहीं मिला या आपके खाते का नहीं है।",
        "kn": "ಮಣ್ಣು ಪರೀಕ್ಷೆ ಕಂಡುಬಂದಿಲ್ಲ ಅಥವಾ ನಿಮ್ಮದಲ್ಲ.",
    },
    "Soil test not found or not owned by you.": {
        "gu": "માટી પરીક્ષણ મળ્યું નથી અથવા તે તમારા ખાતાનું નથી.",
        "hi": "मृदा परीक्षण नहीं मिला या आपके खाते का नहीं है।",
        "kn": "ಮಣ್ಣು ಪರೀಕ್ಷೆ ಕಂಡುಬಂದಿಲ್ಲ ಅಥವಾ ನಿಮ್ಮದಲ್ಲ.",
    },
    "Image not found": {
        "gu": "તસવીર મળી નથી.",
        "hi": "छवि नहीं मिली।",
        "kn": "ಚಿತ್ರ ಕಂಡುಬಂದಿಲ್ಲ.",
    },
    "Advisory report not found or not owned by you.": {
        "gu": "સલાહ રિપોર્ટ મળ્યો નથી અથવા તે તમારા ખાતાનો નથી.",
        "hi": "सलाह रिपोर्ट नहीं मिली या आपके खाते से संबंधित नहीं है।",
        "kn": "ಸಲಹಾ ವರದಿ ಕಂಡುಬಂದಿಲ್ಲ ಅಥವಾ ನಿಮ್ಮ ಖಾತೆಗೆ ಸೇರಿಲ್ಲ.",
    },
    "Sarvam AI voice output is unavailable because SARVAM_API_KEY is not configured on the backend.": {
        "gu": "સર્વર પર SARVAM_API_KEY સેટ ન હોવાથી Sarvam AI વોઇસ સેવા ઉપલબ્ધ નથી.",
        "hi": "सर्वर पर SARVAM_API_KEY कॉन्फ़िगर न होने के कारण Sarvam AI वॉइस सेवा उपलब्ध नहीं है।",
        "kn": "ಸರ್ವರ್‌ನಲ್ಲಿ SARVAM_API_KEY ಕಾನ್ಫಿಗರ್ ಮಾಡದ ಕಾರಣ Sarvam AI ಧ್ವನಿ ಸೇವೆ ಲಭ್ಯವಿಲ್ಲ.",
    },
    "Text for speech synthesis must not be empty.": {
        "gu": "વાંચવા માટેનું લખાણ ખાલી હોઈ શકે નહીં.",
        "hi": "वॉइस आउटपुट के लिए पाठ खाली नहीं हो सकता।",
        "kn": "ಧ್ವನಿ ಪರಿವರ್ತನೆಗೆ ಪಠ್ಯವು ಖಾಲಿಯಾಗಿರಬಾರದು.",
    },
    "Uploaded file is empty": {
        "gu": "અપલોડ કરેલી ફાઇલ ખાલી છે.",
        "hi": "अपलोड की गई फ़ाइल खाली है।",
        "kn": "ಅಪ್‌ಲೋಡ್ ಮಾಡಿದ ಫೈಲ್ ಖಾಲಿಯಾಗಿದೆ.",
    },
    "Corrupted or invalid image file content.": {
        "gu": "તસવીર ફાઇલ ક્ષતિગ્રસ્ત અથવા અમાન્ય છે.",
        "hi": "छवि फ़ाइल खराब या अमान्य है।",
        "kn": "ಚಿತ್ರದ ಫೈಲ್ ಹಾನಿಗೊಳಗಾಗಿದೆ ಅಥವಾ ಅಮಾನ್ಯವಾಗಿದೆ.",
    },
}

_PDF_LABELS: Dict[str, Dict[str, str]] = {
    "en": {
        "soil_title": "AgriNex Soil Health & AI Analysis Report",
        "soil_subtitle": "AI Hybrid Soil Assessment System",
        "adv_title": "AgriNex Soil Health & Crop Advisory",
        "farmer": "Farmer",
        "farm_field": "Farm / Field",
        "location": "Location",
        "area": "Area",
        "status": "Status",
        "tested_at": "Tested At",
        "season": "Season",
        "irrigation": "Irrigation",
        "soil_type_ai": "AI Soil Type",
        "lab_readings": "Laboratory Soil Test Readings",
        "parameter": "Parameter",
        "measured": "Measured Value",
        "benchmark": "Reference Range",
        "deficiency_title": "AI Nutrient Deficiency Assessment (Gradient Boosting)",
        "pred_category": "Predicted Category",
        "confidence": "Confidence",
        "img_fusion_title": "Soil Image Classification & Hybrid Fusion",
        "img_class_label": "Image Classification (MobileNetV3-Small)",
        "fusion_tier_label": "Hybrid Decision Tier",
        "xai_title": "Model Explainability (Grad-CAM & SHAP)",
        "gradcam_box": "Grad-CAM Visual Attribution",
        "shap_box": "SHAP Nutrient Attribution",
        "shap_feature": "Feature",
        "shap_obs": "Observed",
        "shap_impact": "SHAP Impact (pct pts)",
        "shap_dir": "Direction",
        "fert_title": "Quantitative Fertilizer Dosage & Application Schedule",
        "fert_stage": "Stage",
        "fert_timing": "Timing",
        "fert_dose": "Per-Acre Dose",
        "fert_guidance": "Guidance",
        "history_title": "Historical Soil Trend & Degradation Analysis",
        "crop_title": "Recommended Crops Ranked by Soil & Season Fit",
        "crop": "Crop",
        "suitability": "Suitability",
        "water_need": "Water Need",
        "key_reason": "Key Reason",
        "plan_title": "Actionable Soil Improvement Plan",
        "disclaimer": (
            "Disclaimer: AI classifications, nutrient predictions, and fertilizer estimates are decision-support tools "
            "and must be verified with your local Soil Health Card laboratory or Krishi Vigyan Kendra (KVK)."
        ),
        "Healthy": "Healthy",
        "Needs Attention": "Needs Attention",
        "Moderate": "Moderate",
        "Critical": "Critical",
        "Poor": "Poor",
    },
    "gu": {
        "soil_title": "AgriNex માટી આરોગ્ય અને AI વિશ્લેષણ અહેવાલ",
        "soil_subtitle": "AI હાઇબ્રિડ જમીન મૂલ્યાંકન સિસ્ટમ",
        "adv_title": "AgriNex માટી આરોગ્ય અને પાક સલાહ અહેવાલ",
        "farmer": "ખેડૂત",
        "farm_field": "ખેતર / પ્લોટ",
        "location": "સ્થળ",
        "area": "વિસ્તાર",
        "status": "સ્થિતિ",
        "tested_at": "પરીક્ષણ તારીખ",
        "season": "મોસમ",
        "irrigation": "સિંચાઈ",
        "soil_type_ai": "AI જમીન પ્રકાર",
        "lab_readings": "પ્રયોગશાળા માટી પરીક્ષણ મૂલ્યો",
        "parameter": "માપદંડ",
        "measured": "માપાયેલું મૂલ્ય",
        "benchmark": "આદર્શ શ્રેણી",
        "deficiency_title": "AI પોષક તત્વોની ઉણપ મૂલ્યાંકન (Gradient Boosting)",
        "pred_category": "અનુમાનિત શ્રેણી",
        "confidence": "વિશ્વાસ સ્તર",
        "img_fusion_title": "જમીન તસવીર વર્ગીકરણ અને હાઇબ્રિડ ફ્યુઝન",
        "img_class_label": "તસવીર વર્ગીકરણ (MobileNetV3-Small)",
        "fusion_tier_label": "હાઇબ્રિડ નિર્ણય સ્તર",
        "xai_title": "મોડેલ સમજૂતી (Grad-CAM અને SHAP)",
        "gradcam_box": "Grad-CAM દ્રશ્ય વિશ્લેષણ",
        "shap_box": "SHAP પોષક તત્વ પ્રભાવ",
        "shap_feature": "માપદંડ",
        "shap_obs": "નોંધાયેલ મૂલ્ય",
        "shap_impact": "SHAP અસર (% પોઇન્ટ)",
        "shap_dir": "દિશા",
        "fert_title": "ખાતરની માત્રા અને તબક્કાવાર સમયપત્રક",
        "fert_stage": "તબક્કો",
        "fert_timing": "સમય",
        "fert_dose": "પ્રતિ એકર માત્રા",
        "fert_guidance": "માર્ગદર્શન",
        "history_title": "ઐતિહાસિક જમીન વલણ અને અવનતિ વિશ્લેષણ",
        "crop_title": "જમીન અને મોસમ મુજબ ભલામણ કરેલ પાકો",
        "crop": "પાક",
        "suitability": "અનુકૂળતા",
        "water_need": "પાણીની જરૂર",
        "key_reason": "મુખ્ય કારણ",
        "plan_title": "જમીન સુધારણા કાર્યયોજના",
        "disclaimer": (
            "સૂચના: AI વર્ગીકરણ અને ખાતર અંદાજ સહાયક માહિતી છે; કૃપા કરીને સ્થાનિક સોઇલ હેલ્થ કાર્ડ પ્રયોગશાળા "
            "અથવા કૃષિ વિજ્ઞાન કેન્દ્ર (KVK) સાથે ચકાસણી કરો."
        ),
        "Healthy": "તંદુરસ્ત (Healthy)",
        "Needs Attention": "ધ્યાન જરૂરી (Needs Attention)",
        "Moderate": "મધ્યમ (Moderate)",
        "Critical": "ગંભીર (Critical)",
        "Poor": "નબળું (Poor)",
    },
    "hi": {
        "soil_title": "AgriNex मृदा स्वास्थ्य एवं AI विश्लेषण रिपोर्ट",
        "soil_subtitle": "AI हाइब्रिड मृदा मूल्यांकन प्रणाली",
        "adv_title": "AgriNex मृदा स्वास्थ्य एवं फसल सलाह रिपोर्ट",
        "farmer": "किसान",
        "farm_field": "खेत / प्लॉट",
        "location": "स्थान",
        "area": "क्षेत्रफल",
        "status": "स्थिति",
        "tested_at": "परीक्षण तिथि",
        "season": "मौसम",
        "irrigation": "सिंचाई",
        "soil_type_ai": "AI मिट्टी श्रेणी",
        "lab_readings": "प्रयोगशाला मृदा परीक्षण मान",
        "parameter": "मापदंड",
        "measured": "मापा गया मान",
        "benchmark": "मानक सीमा",
        "deficiency_title": "AI पोषक तत्व कमी आकलन (Gradient Boosting)",
        "pred_category": "अनुमानित श्रेणी",
        "confidence": "विश्वास स्तर",
        "img_fusion_title": "मृदा छवि वर्गीकरण एवं हाइब्रिड फ्यूज़न",
        "img_class_label": "छवि वर्गीकरण (MobileNetV3-Small)",
        "fusion_tier_label": "हाइब्रिड निर्णय स्तर",
        "xai_title": "मॉडल व्याख्या (Grad-CAM एवं SHAP)",
        "gradcam_box": "Grad-CAM दृश्य विश्लेषण",
        "shap_box": "SHAP पोषक तत्व योगदान",
        "shap_feature": "मापदंड",
        "shap_obs": "मापित मान",
        "shap_impact": "SHAP प्रभाव (% अंक)",
        "shap_dir": "दिशा",
        "fert_title": "उर्वरक मात्रा एवं चरणबद्ध समय-सारणी",
        "fert_stage": "चरण",
        "fert_timing": "समय",
        "fert_dose": "प्रति एकड़ खुराक",
        "fert_guidance": "मार्गदर्शन",
        "history_title": "ऐतिहासिक मृदा रुझान एवं क्षरण विश्लेषण",
        "crop_title": "मिट्टी व मौसम के अनुसार अनुशंसित फसलें",
        "crop": "फसल",
        "suitability": "उपयुक्तता",
        "water_need": "जल आवश्यकता",
        "key_reason": "मुख्य कारण",
        "plan_title": "मृदा सुधार कार्ययोजना",
        "disclaimer": (
            "अस्वीकरण: AI वर्गीकरण व उर्वरक अनुमान निर्णय-सहायता उपकरण हैं; कृपया स्थानीय सॉइल हेल्थ कार्ड "
            "प्रयोगशाला या कृषि विज्ञान केंद्र (KVK) से सत्यापित करें।"
        ),
        "Healthy": "स्वस्थ (Healthy)",
        "Needs Attention": "सुधार आवश्यक (Needs Attention)",
        "Moderate": "मध्यम (Moderate)",
        "Critical": "गंभीर (Critical)",
        "Poor": "कमज़ोर (Poor)",
    },
    "kn": {
        "soil_title": "AgriNex ಮಣ್ಣಿನ ಆರೋಗ್ಯ ಮತ್ತು AI ವಿಶ್ಲೇಷಣಾ ವರದಿ",
        "soil_subtitle": "AI ಹೈಬ್ರಿಡ್ ಮಣ್ಣು ಮೌಲ್ಯಮಾಪನ ವ್ಯವಸ್ಥೆ",
        "adv_title": "AgriNex ಮಣ್ಣಿನ ಆರೋಗ್ಯ ಮತ್ತು ಬೆಳೆ ಸಲಹಾ ವರದಿ",
        "farmer": "ರೈತ",
        "farm_field": "ಜಮೀನು / ಕ್ಷೇತ್ರ",
        "location": "ಸ್ಥಳ",
        "area": "ವಿಸ್ತೀರ್ಣ",
        "status": "ಸ್ಥಿತಿ",
        "tested_at": "ಪರೀಕ್ಷಾ ದಿನಾಂಕ",
        "season": "ಋತು",
        "irrigation": "ನೀರಾವರಿ",
        "soil_type_ai": "AI ಮಣ್ಣಿನ ವಿಧ",
        "lab_readings": "ಪ್ರಯೋಗಾಲಯ ಮಣ್ಣು ಪರೀಕ್ಷಾ ಫಲಿತಾಂಶಗಳು",
        "parameter": "ನಿಯತಾಂಕ",
        "measured": "ಅಳತೆ ಮಾಡಿದ ಮೌಲ್ಯ",
        "benchmark": "ಆದರ್ಶ ವ್ಯಾಪ್ತಿ",
        "deficiency_title": "AI ಪೋಷಕಾಂಶ ಕೊರತೆ ಮೌಲ್ಯಮಾಪನ (Gradient Boosting)",
        "pred_category": "ಅಂದಾಜು ವರ್ಗ",
        "confidence": "ವಿಶ್ವಾಸ ಮಟ್ಟ",
        "img_fusion_title": "ಮಣ್ಣಿನ ಚಿತ್ರ ವರ್ಗೀಕರಣ ಮತ್ತು ಹೈಬ್ರಿಡ್ ಫ್ಯೂಷನ್",
        "img_class_label": "ಚಿತ್ರ ವರ್ಗೀಕರಣ (MobileNetV3-Small)",
        "fusion_tier_label": "ಹೈಬ್ರಿಡ್ ನಿರ್ಧಾರ ಮಟ್ಟ",
        "xai_title": "ಮಾದರಿ ವಿವರಣೆ (Grad-CAM ಮತ್ತು SHAP)",
        "gradcam_box": "Grad-CAM ದೃಶ್ಯ ವಿವರಣೆ",
        "shap_box": "SHAP ಪೋಷಕಾಂಶ ಪ್ರಭಾವ",
        "shap_feature": "ನಿಯತಾಂಕ",
        "shap_obs": "ಅಳತೆ ಮೌಲ್ಯ",
        "shap_impact": "SHAP ಪ್ರಭಾವ (% ಅಂಕ)",
        "shap_dir": "ದಿಕ್ಕು",
        "fert_title": "ರಸಗೊಬ್ಬರ ಪ್ರಮಾಣ ಮತ್ತು ಹಂತವಾರು ವೇಳಾಪಟ್ಟಿ",
        "fert_stage": "ಹಂತ",
        "fert_timing": "ಸಮಯ",
        "fert_dose": "ಪ್ರತಿ ಎಕರೆ ಪ್ರಮಾಣ",
        "fert_guidance": "ಮಾರ್ಗದರ್ಶನ",
        "history_title": "ಐತಿಹಾಸಿಕ ಮಣ್ಣಿನ ಪ್ರವೃತ್ತಿ ಮತ್ತು ಸವಕಳಿ ವಿಶ್ಲೇಷಣೆ",
        "crop_title": "ಮಣ್ಣು ಮತ್ತು ಋತುವಿಗೆ ಸೂಕ್ತವಾದ ಬೆಳೆಗಳು",
        "crop": "ಬೆಳೆ",
        "suitability": "ಸೂಕ್ತತೆ",
        "water_need": "ನೀರಿನ ಅಗತ್ಯ",
        "key_reason": "ಪ್ರಮುಖ ಕಾರಣ",
        "plan_title": "ಮಣ್ಣು ಸುಧಾರಣಾ ಕ್ರಿಯಾ ಯೋಜನೆ",
        "disclaimer": (
            "ಸೂಚನೆ: AI ವರ್ಗೀಕರಣ ಮತ್ತು ರಸಗೊಬ್ಬರ ಅಂದಾಜುಗಳು ಮಾರ್ಗದರ್ಶಿ ಮಾಹಿತಿಯಾಗಿದ್ದು, ಸ್ಥಳೀಯ ಮಣ್ಣು ಪರೀಕ್ಷಾ "
            "ಪ್ರಯೋಗಾಲಯ ಅಥವಾ ಕೃಷಿ ವಿಜ್ಞಾನ ಕೇಂದ್ರದ (KVK) ಸಲಹೆಯೊಂದಿಗೆ ದೃಢೀಕರಿಸಿ."
        ),
        "Healthy": "ಆರೋಗ್ಯಕರ (Healthy)",
        "Needs Attention": "ಗಮನ ಅಗತ್ಯ (Needs Attention)",
        "Moderate": "ಮಧ್ಯಮ (Moderate)",
        "Critical": "ಗಂಭೀರ (Critical)",
        "Poor": "ದುರ್ಬಲ (Poor)",
    },
}


def normalize_lang(lang: Optional[str]) -> str:
    if not lang:
        return "en"
    code = lang.split(",")[0].split("-")[0].strip().lower()
    return code if code in SUPPORTED_LANGUAGES else "en"


def get_pdf_labels(lang: Optional[str]) -> Dict[str, str]:
    code = normalize_lang(lang)
    return _PDF_LABELS.get(code, _PDF_LABELS["en"])


def localize_error_detail(detail: Any, lang: Optional[str]) -> Any:
    code = normalize_lang(lang)
    if code == "en" or not isinstance(detail, str):
        return detail
    if detail in _ERROR_TRANSLATIONS:
        return _ERROR_TRANSLATIONS[detail].get(code, detail)
    if detail.startswith("Unsupported TTS language"):
        return {
            "gu": f"અમાન્ય ભાષા પસંદગી. માન્ય ભાષાઓ: en, gu, hi, kn. ({detail})",
            "hi": f"अमान्य भाषा कोड। समर्थित भाषाएँ: en, gu, hi, kn। ({detail})",
            "kn": f"ಅಮಾನ್ಯ ಭಾಷಾ ಕೋಡ್. ಬೆಂಬಲಿತ ಭಾಷೆಗಳು: en, gu, hi, kn. ({detail})",
        }.get(code, detail)
    return detail


_SUITABILITY_LABELS: Dict[str, Dict[str, str]] = {
    "High": {"en": "High", "gu": "ઉચ્ચ", "hi": "उच्च", "kn": "ಹೆಚ್ಚಿನ"},
    "Moderate": {"en": "Moderate", "gu": "મધ્યમ", "hi": "मध्यम", "kn": "ಮಧ್ಯಮ"},
    "Low": {"en": "Low", "gu": "ઓછી", "hi": "कम", "kn": "ಕಡಿಮೆ"},
}


def localize_soil_name(soil_type: Optional[str], lang: Optional[str]) -> str:
    if not soil_type:
        return ""
    code = normalize_lang(lang)
    entry = SOIL_LOCALIZED_INFO.get(soil_type)
    if entry and code in entry.get("name", {}):
        return entry["name"][code]
    return soil_type.replace("_", " ")


def localize_soil_info(
    soil_info: Optional[Dict[str, Any]],
    soil_type: Optional[str],
    lang: Optional[str],
) -> Optional[Dict[str, Any]]:
    if not soil_info and not soil_type:
        return soil_info
    code = normalize_lang(lang)
    out = dict(soil_info or {})
    entry = SOIL_LOCALIZED_INFO.get(soil_type or "")
    if entry:
        out["name_en"] = entry["name"]["en"]
        out["name_gu"] = entry["name"]["gu"]
        out["name_hi"] = entry["name"]["hi"]
        out["name_kn"] = entry["name"]["kn"]
        if code != "en":
            out["description"] = entry["description"].get(code, out.get("description", ""))
            out["typical_crops"] = entry["typical_crops"].get(code, out.get("typical_crops", ""))
            out["characteristics"] = entry["characteristics"].get(code, out.get("characteristics", ""))
    return out


def localize_soil_analysis(analysis: Dict[str, Any], lang: Optional[str]) -> Dict[str, Any]:
    if not analysis:
        return analysis
    code = normalize_lang(lang)
    out = dict(analysis)
    soil_type = out.get("predicted_soil_type") or out.get("predicted_soil")
    if soil_type:
        out["soil_info"] = localize_soil_info(out.get("soil_info"), soil_type, code)
        if code != "en":
            out["predicted_soil_name"] = localize_soil_name(soil_type, code)

    if code != "en":
        out["disclaimer"] = SOIL_CLASSIFIER_DISCLAIMER.get(code, out.get("disclaimer"))
        conf = out.get("confidence")
        if out.get("confidence_warning"):
            soil_disp = localize_soil_name(soil_type, code)
            out["confidence_warning"] = {
                "gu": f"મધ્યમ દ્રશ્ય વર્ગીકરણ વિશ્વાસ ({conf}%). પ્રકાશની સ્થિતિમાં {soil_disp} અન્ય સમાન જમીન જેવી દેખાઈ શકે છે — સચોટ ખાતર નિર્ણય માટે લેબ પરીક્ષણ સાથે જોડો.",
                "hi": f"मध्यम दृश्य वर्गीकरण विश्वास ({conf}%)। कुछ प्रकाश स्थितियों में {soil_disp} अन्य समान मिट्टियों जैसी दिख सकती है — सटीक जांच हेतु प्रयोगशाला परीक्षण से मिलाएँ।",
                "kn": f"ಮಧ್ಯಮ ದೃಶ್ಯ ವರ್ಗೀಕರಣ ವಿಶ್ವಾಸ ({conf}%). ಬೆಳಕಿನ ಪರಿಸ್ಥಿತಿಯಲ್ಲಿ {soil_disp} ಇತರ ಮಣ್ಣಿನಂತೆ ಕಾಣಬಹುದು — ನಿಖರ ನಿರ್ಧಾರಕ್ಕೆ ಪ್ರಯೋಗಾಲಯ ಪರೀಕ್ಷೆಯೊಂದಿಗೆ ಬಳಸಿ.",
            }.get(code, out.get("confidence_warning"))
        if out.get("quality_warning"):
            out["quality_warning"] = {
                "gu": "તસવીરની ગુણવત્તા કે પ્રકાશ મધ્યમ છે. વધુ સ્પષ્ટ પરિણામ માટે સારા પ્રકાશમાં નજીકથી ફોટો લો.",
                "hi": "छवि गुणवत्ता या प्रकाश मध्यम है। बेहतर सटीकता के लिए साफ रोशनी में स्पष्ट तस्वीर लें।",
                "kn": "ಚಿತ್ರದ ಗುಣಮಟ್ಟ ಅಥವಾ ಬೆಳಕು ಮಧ್ಯಮವಾಗಿದೆ. ಉತ್ತಮ ನಿಖರತೆಗಾಗಿ ಸ್ಪಷ್ಟ ಬೆಳಕಿನಲ್ಲಿ ಫೋಟೋ ತೆಗೆಯಿರಿ.",
            }.get(code, out.get("quality_warning"))
    return out


def _translate_threshold_flag(flag: str, code: str) -> str:
    if code == "en" or not flag:
        return flag
    m = re.match(r"^([A-Za-z ]+?)\s*\((.+)\)$", flag.strip())
    if not m:
        return flag
    prefix, inner = m.group(1).strip(), m.group(2).strip()
    loc_prefix = THRESHOLD_FLAG_PREFIXES.get(prefix, {}).get(code)
    if not loc_prefix:
        return flag
    unit_mg = {"gu": "mg/kg", "hi": "mg/kg", "kn": "mg/kg"}.get(code, "mg/kg")
    inner_loc = inner.replace("mg/kg", unit_mg)
    return f"{loc_prefix} ({inner_loc})"


def localize_deficiency_prediction(pred: Dict[str, Any], lang: Optional[str]) -> Dict[str, Any]:
    code = normalize_lang(lang)
    if code == "en" or not pred:
        return pred
    out = dict(pred)
    actions = out.get("recommended_actions") or []
    out["recommended_actions"] = [
        _ACTION_TRANSLATIONS.get(a, {}).get(code, a) for a in actions
    ]
    flags = out.get("agronomic_threshold_flags") or []
    out["agronomic_threshold_flags"] = [_translate_threshold_flag(f, code) for f in flags]
    if out.get("disclaimer"):
        out["disclaimer"] = DEFICIENCY_DISCLAIMER.get(code, out["disclaimer"])
    return out


def localize_deficiency_model_info(meta: Optional[Dict[str, Any]], lang: Optional[str]) -> Optional[Dict[str, Any]]:
    code = normalize_lang(lang)
    if code == "en" or not meta:
        return meta
    out = dict(meta)
    if out.get("limitations"):
        out["limitations"] = DEFICIENCY_MODEL_LIMITATIONS.get(code, out["limitations"])
    return out


def _translate_hotspot(hotspot: str, code: str) -> str:
    if code == "en" or not hotspot:
        return hotspot
    if hotspot in HOTSPOT_TRANSLATIONS:
        return HOTSPOT_TRANSLATIONS[hotspot].get(code, hotspot)
    m = re.match(r"^(upper|central|lower)-(left|center|right)\s+soil region$", hotspot)
    if m:
        v = REGION_VERT_TRANSLATIONS.get(m.group(1), {}).get(code, m.group(1))
        h = REGION_HORIZ_TRANSLATIONS.get(m.group(2), {}).get(code, m.group(2))
        suffix = {"gu": "માટી વિસ્તાર", "hi": "मिट्टी क्षेत्र", "kn": "ಮಣ್ಣಿನ ಪ್ರದೇಶ"}.get(code, "soil region")
        return f"{v}-{h} {suffix}"
    return hotspot


def localize_gradcam_output(gradcam: Dict[str, Any], lang: Optional[str]) -> Dict[str, Any]:
    code = normalize_lang(lang)
    if code == "en" or not gradcam:
        return gradcam
    out = dict(gradcam)
    soil_type = out.get("predicted_soil")
    if soil_type:
        out["predicted_soil_name"] = localize_soil_name(soil_type, code)
    loc_hotspot = _translate_hotspot(out.get("hotspot_region", ""), code)
    out["hotspot_region"] = loc_hotspot
    out["explanation"] = {
        "gu": f"પ્રકાશિત વિસ્તારો દર્શાવે છે કે મોડેલના અનુમાન પર કયા ભાગોએ અસર કરી. સૌથી વધુ દ્રશ્ય ધ્યાન '{loc_hotspot}' આસપાસ રહ્યું.",
        "hi": f"हाइलाइट किए गए क्षेत्र दिखाते हैं कि मॉडल के अनुमान पर किन हिस्सों का प्रभाव पड़ा। सबसे अधिक ध्यान '{loc_hotspot}' पर केंद्रित रहा।",
        "kn": f"ಹೈಲೈಟ್ ಮಾಡಿದ ಪ್ರದೇಶಗಳು ಮಾದರಿಯ ಮುನ್ಸೂಚನೆಯ ಮೇಲೆ ಯಾವ ಭಾಗಗಳು ಪ್ರಭಾವ ಬೀರಿವೆ ಎಂಬುದನ್ನು ತೋರಿಸುತ್ತವೆ. ಅತಿ ಹೆಚ್ಚು ಗಮನ '{loc_hotspot}' ಸುತ್ತ ಕೇಂದ್ರೀಕೃತವಾಗಿದೆ.",
    }.get(code, out.get("explanation", ""))
    return out


def localize_shap_output(shap_res: Dict[str, Any], lang: Optional[str]) -> Dict[str, Any]:
    code = normalize_lang(lang)
    if code == "en" or not shap_res:
        return shap_res
    out = dict(shap_res)
    contribs = []
    strongest_item = None
    for idx, c in enumerate(out.get("feature_contributions") or []):
        c_copy = dict(c)
        feat = c_copy.get("feature", "")
        if feat in _PARAM_LABELS:
            c_copy["label"] = _PARAM_LABELS[feat].get(code, c_copy.get("label", feat))
        if idx == 0:
            strongest_item = c_copy
        contribs.append(c_copy)
    out["feature_contributions"] = contribs

    if strongest_item:
        dir_phrase = {
            "positive": {"gu": "વધાર્યો", "hi": "बढ़ाया", "kn": "ಹೆಚ್ಚಿಸಿದೆ"},
            "negative": {"gu": "ઘટાડ્યો", "hi": "घटाया", "kn": "ಕಡಿಮೆ ಮಾಡಿದೆ"},
            "neutral": {"gu": "ખાસ બદલ્યો નહીં", "hi": "विशेष नहीं बदला", "kn": "ಹೆಚ್ಚಾಗಿ ಬದಲಾಯಿಸಲಿಲ್ಲ"},
        }.get(strongest_item.get("direction", "neutral"), {}).get(code, "")
        eff_val = f"{strongest_item.get('effective_value', '')} {strongest_item.get('unit', '')}".strip()
        prob = out.get("explained_class_probability", out.get("confidence", ""))
        pts = strongest_item.get("shap_pct_points", 0.0)
        lbl = strongest_item.get("label", "")
        out["explanation_summary"] = {
            "gu": f"આ વર્ગીકરણ ({prob}% સંભાવના) માટે '{lbl}' ({eff_val}) નો SHAP પ્રભાવ સૌથી વધુ રહ્યો અને તેણે સંભાવના {pts:+.2f} ટકા પોઇન્ટ {dir_phrase}.",
            "hi": f"इस वर्ग ({prob}% संभावना) के लिए '{lbl}' ({eff_val}) का SHAP प्रभाव सबसे अधिक रहा और इसने संभावना को {pts:+.2f} प्रतिशत अंक {dir_phrase}।",
            "kn": f"ಈ ವರ್ಗೀಕರಣಕ್ಕೆ ({prob}% ಸಂಭವನೀಯತೆ) '{lbl}' ({eff_val}) ಅತಿ ದೊಡ್ಡ SHAP ಪ್ರಭಾವ ಬೀರಿದ್ದು ಸಂಭವನೀಯತೆಯನ್ನು {pts:+.2f} ಶೇಕಡಾ ಅಂಶಗಳಷ್ಟು {dir_phrase}.",
        }.get(code, out.get("explanation_summary", ""))

    out["causal_disclaimer"] = SHAP_CAUSAL_DISCLAIMER.get(code, out.get("causal_disclaimer", ""))
    return out


def _translate_fusion_finding(text: str, code: str, soil_disp: str) -> str:
    if text.startswith("Colour vs. Nutrient Check:"):
        return {
            "gu": "રંગ અને પોષક તત્વોની ચકાસણી: તસવીર મોડેલે કાળી જમીન ઓળખી છે, છતાં માટી પરીક્ષણ ઓછો નાઇટ્રોજન/સેન્દ્રિય પદાર્થ દર્શાવે છે. માત્ર ઘેરો રંગ પૂરતી ફળદ્રુપતા દર્શાવતો નથી.",
            "hi": "रंग बनाम पोषक जाँच: छवि मॉडल ने काली मिट्टी पहचानी है, फिर भी मृदा परीक्षण कम नाइट्रोजन/जैविक पदार्थ दर्शाता है। गहरा रंग पर्याप्त उर्वरता का प्रमाण नहीं है।",
            "kn": "ಬಣ್ಣ ಮತ್ತು ಪೋಷಕಾಂಶ ಪರಿಶೀಲನೆ: ಚಿತ್ರ ಮಾದರಿ ಕಪ್ಪು ಮಣ್ಣನ್ನು ಗುರುತಿಸಿದ್ದರೂ, ಮಣ್ಣು ಪರೀಕ್ಷೆಯಲ್ಲಿ ಕಡಿಮೆ ಸಾರಜನಕ/ಸಾವಯವ ಪದಾರ್ಥ ಕಂಡುಬಂದಿದೆ. ಗಾಢ ಬಣ್ಣವು ಸಾಕಷ್ಟು ಫಲವತ್ತತೆಯನ್ನು ಸೂಚಿಸುವುದಿಲ್ಲ.",
        }.get(code, text)
    if text.startswith("Soil Chemistry Alignment:"):
        return {
            "gu": f"જમીન રસાયણ સંયોજન: {soil_disp} માં લોહ/એલ્યુમિનિયમ ઓક્સાઇડ ફોસ્ફરસને જકડી શકે છે; તમારા પરીક્ષણ મુજબ ફોસ્ફરસ વ્યવસ્થાપન સાથે pH અને સેન્દ્રિય ખાતર સંતુલન જરૂરી છે.",
            "hi": f"मृदा रसायन मिलान: {soil_disp} में लौह/एल्यूमीनियम फॉस्फोरस को बाँध सकते हैं; आपके परीक्षण के अनुसार फॉस्फोरस के साथ pH व जैविक सुधार आवश्यक है।",
            "kn": f"ಮಣ್ಣು ರಸಾಯನಶಾಸ್ತ್ರ ಹೊಂದಾಣಿಕೆ: {soil_disp} ನಲ್ಲಿ ಕಬ್ಬಿಣ/ಅಲ್ಯೂಮಿನಿಯಂ ರಂಜಕವನ್ನು ಬಂಧಿಸುವ ಪ್ರವೃತ್ತಿ ಹೊಂದಿದೆ; ನಿಮ್ಮ ಪರೀಕ್ಷೆಯಂತೆ ರಂಜಕದ ಜೊತೆಗೆ pH ಮತ್ತು ಸಾವಯವ ಪದಾರ್ಥ ಸಮತೋಲನ ಅಗತ್ಯ.",
        }.get(code, text)
    if text.startswith("Leaching & Moisture Interaction:"):
        return {
            "gu": f"ધોવાણ અને ભેજ અસર: {soil_disp} માં પાણી ઝડપથી નીચે ઉતરે છે, જેનાથી પોષક તત્વોના ધોવાણનું જોખમ વધે છે — વિભાજિત ખાતર માત્રા આપો.",
            "hi": f"रिसाव और नमी प्रभाव: {soil_disp} में पानी तेजी से निकलता है, जिससे पोषक रिसाव का जोखिम बढ़ता है — विभाजित उर्वरक खुराक अपनाएँ।",
            "kn": f"ಸೋರಿಕೆ ಮತ್ತು ತೇವಾಂಶ ಪ್ರಭಾವ: {soil_disp} ನಲ್ಲಿ ನೀರು ಬೇಗ ಹರಿದುಹೋಗುವುದರಿಂದ ಪೋಷಕಾಂಶ ಸೋರಿಕೆ ಅಪಾಯ ಹೆಚ್ಚಿದೆ — ವಿಭಜಿತ ಗೊಬ್ಬರ ಪ್ರಮಾಣ ನೀಡಿ.",
        }.get(code, text)
    if text.startswith("Visual Surface Cues:"):
        return {
            "gu": "દ્રશ્ય સપાટી સંકેતો: OpenCV તપાસમાં સપાટી પર સૂકાપણું અથવા પોપડી/દબાણના સંકેતો નોંધાયા છે.",
            "hi": "दृश्य सतह संकेत: OpenCV जाँच में सतह पर सूखेपन या पपड़ी/सघनता के संकेत मिले हैं।",
            "kn": "ದೃಶ್ಯ ಮೇಲ್ಮೈ ಸುಳಿವುಗಳು: OpenCV ತಪಾಸಣೆಯಲ್ಲಿ ಮೇಲ್ಮೈ ಒಣಗುವಿಕೆ ಅಥವಾ ಪದರ ಗಟ್ಟಿಯಾಗುವಿಕೆಯ ಸುಳಿವುಗಳು ಕಂಡುಬಂದಿವೆ.",
        }.get(code, text)
    if text.startswith("Consistent Profile:"):
        return {
            "gu": f"સુસંગત પ્રોફાઇલ: દ્રશ્ય જમીન પ્રકાર ({soil_disp}) પૂરતા NPK અને pH સ્તર સાથે સુસંગત છે.",
            "hi": f"सुसंगत प्रोफ़ाइल: दृश्य मिट्टी प्रकार ({soil_disp}) पर्याप्त NPK और pH स्तरों से पूरी तरह मेल खाता है।",
            "kn": f"ಹೊಂದಾಣಿಕೆಯ ಪ್ರೊಫೈಲ್: ದೃಶ್ಯ ಮಣ್ಣಿನ ಪ್ರಕಾರ ({soil_disp}) ಸಾಕಷ್ಟು NPK ಮತ್ತು pH ಮಟ್ಟಗಳೊಂದಿಗೆ ಉತ್ತಮವಾಗಿ ಹೊಂದುತ್ತದೆ.",
        }.get(code, text)
    if text.startswith("Complementary Findings:"):
        return {
            "gu": f"પૂરક તારણો: તસવીર મોડેલ જમીનનો પ્રકાર ({soil_disp}) જણાવે છે, જ્યારે માટી પરીક્ષણ ચોક્કસ પોષક ઉણપ ઓળખે છે.",
            "hi": f"पूरक निष्कर्ष: छवि मॉडल मिट्टी का प्रकार ({soil_disp}) बताता है, जबकि मृदा परीक्षण सटीक पोषक कमी को चिह्नित करता है।",
            "kn": f"ಪೂರಕ ಅಂಶಗಳು: ಚಿತ್ರ ಮಾದರಿ ಮಣ್ಣಿನ ಪ್ರಕಾರವನ್ನು ({soil_disp}) ತಿಳಿಸುತ್ತದೆ ಮತ್ತು ಮಣ್ಣು ಪರೀಕ್ಷೆ ನಿಖರ ಪೋಷಕಾಂಶ ಕೊರತೆಯನ್ನು ಗುರುತಿಸುತ್ತದೆ.",
        }.get(code, text)
    if text.startswith("Image-Only Assessment:"):
        return {
            "gu": f"માત્ર તસવીર મૂલ્યાંકન: દ્રશ્ય મોડેલે {soil_disp} ઓળખી છે. માટી પરીક્ષણના આંકડા આપેલ ન હોવાથી રાસાયણિક NPK ઉણપનું અનુમાન કરવામાં આવ્યું નથી.",
            "hi": f"केवल छवि आकलन: दृश्य मॉडल ने {soil_disp} की पहचान की है। मृदा परीक्षण डेटा न होने से रासायनिक NPK कमी का अनुमान नहीं लगाया गया।",
            "kn": f"ಚಿತ್ರ-ಮಾತ್ರ ಮೌಲ್ಯಮಾಪನ: ದೃಶ್ಯ ಮಾದರಿ {soil_disp} ಗುರುತಿಸಿದೆ. ಮಣ್ಣು ಪರೀಕ್ಷಾ ಮೌಲ್ಯಗಳಿಲ್ಲದ ಕಾರಣ ರಾಸಾಯನಿಕ NPK ಕೊರತೆ ಅಂದಾಜಿಸಲಾಗಿಲ್ಲ.",
        }.get(code, text)
    if text.startswith("Typical Profile Consideration:"):
        return {
            "gu": f"સામાન્ય જમીન લક્ષણ: {soil_disp} ના ગુણધર્મો મુજબ ભેજ અને પોષક વ્યવસ્થાપન પર ધ્યાન આપો.",
            "hi": f"सामान्य प्रोफ़ाइल विचार: {soil_disp} की प्रकृति के अनुसार नमी व पोषक संरक्षण पर ध्यान दें।",
            "kn": f"ಸಾಮಾನ್ಯ ಪ್ರೊಫೈಲ್ ಗಮನ: {soil_disp} ಗುಣಲಕ್ಷಣಗಳಿಗೆ ಅನುಗುಣವಾಗಿ ತೇವಾಂಶ ಮತ್ತು ಪೋಷಕಾಂಶ ನಿರ್ವಹಣೆಗೆ ಗಮನ ಕೊಡಿ.",
        }.get(code, text)
    if text.startswith("Structured-Data-Only Assessment:"):
        return {
            "gu": "માત્ર માટી પરીક્ષણ મૂલ્યાંકન: માટીના આંકડાઓ પરથી Gradient Boosting વિશ્લેષણ પૂર્ણ થયું. ફોટો ન હોવાથી જમીનનો પ્રકાર અને Grad-CAM વિશ્લેષણ તૈયાર થયા નથી.",
            "hi": "केवल परीक्षण डेटा आकलन: मृदा आँकड़ों से Gradient Boosting विश्लेषण किया गया। तस्वीर न होने से मिट्टी प्रकार व Grad-CAM उत्पन्न नहीं हुए।",
            "kn": "ಪರೀಕ್ಷಾ ದತ್ತಾಂಶ-ಮಾತ್ರ ಮೌಲ್ಯಮಾಪನ: ಮಣ್ಣು ಪರೀಕ್ಷೆಯ ಆಧಾರದಲ್ಲಿ Gradient Boosting ವಿಶ್ಲೇಷಣೆ ಮಾಡಲಾಗಿದೆ. ಫೋಟೋ ಇಲ್ಲದ ಕಾರಣ ಮಣ್ಣಿನ ಪ್ರಕಾರ ಮತ್ತು Grad-CAM ರಚಿಸಲಾಗಿಲ್ಲ.",
        }.get(code, text)
    return text


def localize_hybrid_fusion(fusion: Dict[str, Any], lang: Optional[str]) -> Dict[str, Any]:
    code = normalize_lang(lang)
    if code == "en" or not fusion:
        return fusion
    out = dict(fusion)
    soil_type = out.get("predicted_soil_type")
    soil_disp = localize_soil_name(soil_type, code) if soil_type else ""
    if soil_type:
        out["predicted_soil_name"] = soil_disp
        out["soil_info"] = localize_soil_info(out.get("soil_info"), soil_type, code)

    flags = out.get("agronomic_threshold_flags") or []
    out["agronomic_threshold_flags"] = [_translate_threshold_flag(f, code) for f in flags]

    fused = dict(out.get("fused_assessment") or {})
    mode = out.get("mode", "hybrid")
    img_conf = out.get("image_confidence")
    nutr_conf = out.get("nutrient_confidence")

    if mode == "hybrid":
        fused["summary"] = {
            "gu": f"સંયુક્ત મૂલ્યાંકન {soil_disp} ({img_conf}% તસવીર વિશ્વાસ) અને પોષક પરીક્ષણ ({nutr_conf}% મોડેલ વિશ્વાસ) ને જોડે છે. તસવીર રચના અને પાણી સંગ્રહ દર્શાવે છે જ્યારે પરીક્ષણ ચોક્કસ NPK પૂર્તિ નક્કી કરે છે.",
            "hi": f"संयुक्त आकलन {soil_disp} ({img_conf}% छवि विश्वास) और मृदा परीक्षण विश्लेषण ({nutr_conf}% मॉडल विश्वास) को जोड़ता है। छवि मिट्टी की बनावट बताती है जबकि परीक्षण सटीक NPK पूर्ति निर्धारित करता है।",
            "kn": f"ಸಂಯೋಜಿತ ಮೌಲ್ಯಮಾಪನವು {soil_disp} ({img_conf}% ಚಿತ್ರ ವಿಶ್ವಾಸ) ಮತ್ತು ಮಣ್ಣು ಪರೀಕ್ಷಾ ವಿಶ್ಲೇಷಣೆಯನ್ನು ({nutr_conf}% ಮಾದರಿ ವಿಶ್ವಾಸ) ಒಟ್ಟುಗೂಡಿಸುತ್ತದೆ. ಚಿತ್ರವು ಮಣ್ಣಿನ ರಚನೆ ತೋರಿಸಿದರೆ ಪರೀಕ್ಷೆಯು ನಿಖರ NPK ಪೂರೈಕೆಯನ್ನು ಮಾರ್ಗದರ್ಶಿಸುತ್ತದೆ.",
        }.get(code, fused.get("summary", ""))
    elif mode == "image_only":
        fused["summary"] = {
            "gu": f"દ્રશ્ય તપાસમાં {soil_disp} ({img_conf}% વિશ્વાસ) ઓળખાઈ છે. સંપૂર્ણ પોષક ઉણપ અનુમાન માટે N, P, K અને pH મૂલ્યો ઉમેરો.",
            "hi": f"दृश्य आकलन ने {soil_disp} ({img_conf}% विश्वास) की पहचान की है। पूर्ण पोषक तत्व कमी विश्लेषण के लिए N, P, K और pH मान दर्ज करें।",
            "kn": f"ದೃಶ್ಯ ಮೌಲ್ಯಮಾಪನವು {soil_disp} ({img_conf}% ವಿಶ್ವಾಸ) ಗುರುತಿಸಿದೆ. ಸಂಪೂರ್ಣ ಪೋಷಕಾಂಶ ಕೊರತೆ ವಿಶ್ಲೇಷಣೆಗಾಗಿ N, P, K ಮತ್ತು pH ಮೌಲ್ಯಗಳನ್ನು ನಮೂದಿಸಿ.",
        }.get(code, fused.get("summary", ""))
    else:
        fused["summary"] = {
            "gu": f"માટી પરીક્ષણ વિશ્લેષણ પૂર્ણ થયું ({nutr_conf}% વિશ્વાસ). ભૌતિક જમીન પ્રકાર અને Grad-CAM જોવા માટે જમીનનો ફોટો અપલોડ કરો.",
            "hi": f"मृदा परीक्षण विश्लेषण पूर्ण हुआ ({nutr_conf}% विश्वास)। भौतिक मिट्टी प्रकार व Grad-CAM के लिए मिट्टी की तस्वीर अपलोड करें।",
            "kn": f"ಮಣ್ಣು ಪರೀಕ್ಷಾ ವಿಶ್ಲೇಷಣೆ ಪೂರ್ಣಗೊಂಡಿದೆ ({nutr_conf}% ವಿಶ್ವಾಸ). ಭೌತಿಕ ಮಣ್ಣಿನ ಪ್ರಕಾರ ಮತ್ತು Grad-CAM ನೋಡಲು ಮಣ್ಣಿನ ಫೋಟೋ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ.",
        }.get(code, fused.get("summary", ""))

    fused["cross_modal_findings"] = [
        _translate_fusion_finding(f, code, soil_disp)
        for f in (fused.get("cross_modal_findings") or [])
    ]
    fused["integrated_actions"] = [
        _ACTION_TRANSLATIONS.get(
            a,
            PEDOGENIC_STRUCTURAL_ADVICE_TRANS.get(a, EXTRA_FUSION_ACTION_TRANS.get(a, {})),
        ).get(code, a)
        for a in (fused.get("integrated_actions") or [])
    ]
    mod = dict(fused.get("modality_contributions") or {})
    if mod:
        mod["explanation"] = FUSION_EXPLANATION["modality_explanation"].get(code, mod.get("explanation", ""))
        fused["modality_contributions"] = mod
    fused["scientific_validation_note"] = FUSION_EXPLANATION["scientific_validation"].get(
        code, fused.get("scientific_validation_note", "")
    )
    out["fused_assessment"] = fused

    if out.get("gradcam"):
        out["gradcam"] = localize_gradcam_output(out["gradcam"], code)
    if out.get("shap_explanation"):
        out["shap_explanation"] = localize_shap_output(out["shap_explanation"], code)
    return out


def localize_fertilizer_schedule(plan: Dict[str, Any], lang: Optional[str]) -> Dict[str, Any]:
    code = normalize_lang(lang)
    if code == "en" or not plan:
        return plan
    out = dict(plan)

    if not out.get("ready"):
        out["message"] = {
            "gu": "જરૂરી N, P, K મૂલ્યો ખૂટે છે; ખાતર માત્રા ગણતરી માટે પહેલાં ત્રણેય NPK મૂલ્યો દાખલ કરો.",
            "hi": "आवश्यक N, P, K मान अनुपलब्ध हैं; उर्वरक मात्रा की गणना के लिए पहले तीनों NPK मान दर्ज करें।",
            "kn": "ಅಗತ್ಯವಿರುವ N, P, K ಮೌಲ್ಯಗಳು ಲಭ್ಯವಿಲ್ಲ; ರಸಗೊಬ್ಬರ ಪ್ರಮಾಣ ಲೆಕ್ಕಹಾಕಲು ಮೊದಲು ಮೂರೂ NPK ಮೌಲ್ಯಗಳನ್ನು ನಮೂದಿಸಿ.",
        }.get(code, out.get("message"))

    localized_schedule: List[Dict[str, Any]] = []
    for st in out.get("application_schedule") or []:
        st_copy = dict(st)
        raw_stage = st.get("stage", "")
        meta = _STAGE_TRANS.get(raw_stage)
        if meta:
            st_copy["stage"] = meta["stage"].get(code, raw_stage)
            st_copy["timing"] = meta["timing"].get(code, st.get("timing"))
            raw_guid = st.get("guidance", "")
            if "guidance_legume" in meta and "Rhizobium" in raw_guid or "drainage and protective" in raw_guid:
                st_copy["guidance"] = meta.get("guidance_legume", meta.get("guidance", {})).get(code, raw_guid)
            else:
                st_copy["guidance"] = meta.get("guidance_nonlegume", meta.get("guidance", {})).get(code, raw_guid)
        localized_schedule.append(st_copy)
    out["application_schedule"] = localized_schedule

    localized_amendments: List[Dict[str, Any]] = []
    for am in out.get("amendments") or []:
        am_copy = dict(am)
        name = am.get("name", "")
        if "FYM" in name:
            am_copy["name"] = {
                "gu": "સડેલું છાણિયું ખાતર / કમ્પોસ્ટ",
                "hi": "सड़ी गोबर खाद / कम्पोस्ट",
                "kn": "ಚೆನ್ನಾಗಿ ಕೊಳೆತ ಕೊಟ್ಟಿಗೆ ಗೊಬ್ಬರ / ಕಾಂಪೋಸ್ಟ್",
            }.get(code, name)
            am_copy["rationale"] = {
                "gu": "જમીનમાં સેન્દ્રિય કાર્બન અને ભેજ જાળવણી સુધારવા માટે વાવણી પહેલાં ભેળવો.",
                "hi": "मिट्टी में जैविक कार्बन और जल धारण क्षमता बढ़ाने के लिए बुवाई से पहले मिलाएँ।",
                "kn": "ಮಣ್ಣಿನ ಸಾವಯವ ಇಂಗಾಲ ಮತ್ತು ತೇವಾಂಶ ಧಾರಣ ಸಾಮರ್ಥ್ಯ ಹೆಚ್ಚಿಸಲು ಬಿತ್ತನೆಗೆ ಮೊದಲು ಸೇರಿಸಿ.",
            }.get(code, am.get("rationale"))
        elif "Lime" in name:
            am_copy["name"] = {
                "gu": "કૃષિ ચૂનો (લાઇમ)",
                "hi": "कृषि चूना (लाइम)",
                "kn": "ಕೃಷಿ ಸುಣ್ಣ (ಲೈಮ್)",
            }.get(code, name)
            am_copy["status"] = {
                "gu": "પ્રયોગશાળા બફર-pH પરીક્ષણ જરૂરી",
                "hi": "प्रयोगशाला बफ़र-pH परीक्षण आवश्यक",
                "kn": "ಪ್ರಯೋಗಾಲಯ ಬಫರ್-pH ಪರೀಕ್ಷೆ ಅಗತ್ಯ",
            }.get(code, am.get("status"))
            am_copy["rationale"] = {
                "gu": "અમ્લીય pH (<5.5) સુધારવા ચૂનો આપતાં પહેલાં લેબ બફર-pH પરીક્ષણ કરાવો.",
                "hi": "अम्लीय pH (<5.5) सुधारने के लिए चूना डालने से पहले प्रयोगशाला बफ़र-pH जाँच कराएँ।",
                "kn": "ಆಮ್ಲೀಯ pH (<5.5) ಸರಿಪಡಿಸಲು ಸುಣ್ಣ ಹಾಕುವ ಮೊದಲು ಪ್ರಯೋಗಾಲಯ ಬಫರ್-pH ಪರೀಕ್ಷೆ ಮಾಡಿಸಿ.",
            }.get(code, am.get("rationale"))
        elif "Gypsum" in name:
            am_copy["name"] = {
                "gu": "કૃષિ જીપ્સમ + સેન્દ્રિય ખાતર",
                "hi": "कृषि जिप्सम + जैविक खाद",
                "kn": "ಕೃಷಿ ಜಿಪ್ಸಮ್ + ಸಾವಯವ ಗೊಬ್ಬರ",
            }.get(code, name)
            am_copy["status"] = {
                "gu": "પ્રયોગશાળા EC / ESP પરીક્ષણ જરૂરી",
                "hi": "प्रयोगशाला EC / ESP परीक्षण आवश्यक",
                "kn": "ಪ್ರಯೋಗಾಲಯ EC / ESP ಪರೀಕ್ಷೆ ಅಗತ್ಯ",
            }.get(code, am.get("status"))
            am_copy["rationale"] = {
                "gu": "ઊંચા ક્ષારીય pH (>8.2) માં જીપ્સમની માત્રા નક્કી કરતા પહેલાં EC અને ESP તપાસ કરાવો.",
                "hi": "उच्च क्षारीय pH (>8.2) में जिप्सम की मात्रा तय करने से पहले EC और ESP की जाँच कराएँ।",
                "kn": "ಹೆಚ್ಚಿನ ಕ್ಷಾರೀಯ pH (>8.2) ಗೆ ಜಿಪ್ಸಮ್ ಪ್ರಮಾಣ ನಿರ್ಧರಿಸುವ ಮೊದಲು EC ಮತ್ತು ESP ಪರೀಕ್ಷಿಸಿ.",
            }.get(code, am.get("rationale"))
        localized_amendments.append(am_copy)
    out["amendments"] = localized_amendments

    out["disclaimer"] = {
        "gu": "વૈજ્ઞાનિક મર્યાદા: આ ખાતર માત્રા અંદાજ પ્રાથમિક માર્ગદર્શન માટે છે. અંતિમ માત્રા માટે સ્થાનિક કૃષિ વિજ્ઞાન કેન્દ્ર (KVK) અથવા કૃષિ નિષ્ણાતની સલાહ લો.",
        "hi": "वैज्ञानिक सीमा: यह उर्वरक गणना प्रारंभिक मार्गदर्शन के लिए है। अंतिम मात्रा के लिए स्थानीय कृषि विज्ञान केंद्र (KVK) या कृषि विशेषज्ञ से परामर्श लें।",
        "kn": "ವೈಜ್ಞಾನಿಕ ಮಿತಿ: ಈ ರಸಗೊಬ್ಬರ ಲೆಕ್ಕಾಚಾರವು ಪ್ರಾಥಮಿಕ ಮಾರ್ಗದರ್ಶನಕ್ಕಾಗಿ ಮಾತ್ರ. ಅಂತಿಮ ಪ್ರಮಾಣಕ್ಕಾಗಿ ಸ್ಥಳೀಯ ಕೃಷಿ ವಿಜ್ಞಾನ ಕೇಂದ್ರ (KVK) ಅಥವಾ ಕೃಷಿ ತಜ್ಞರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
    }.get(code, out.get("disclaimer"))

    return out


def localize_degradation_analysis(deg: Dict[str, Any], lang: Optional[str]) -> Dict[str, Any]:
    code = normalize_lang(lang)
    if code == "en" or not deg:
        return deg
    out = dict(deg)

    status_key = out.get("status", "stable")
    if status_key in _DEGRADATION_STATUS_TRANS:
        out["status_label"] = _DEGRADATION_STATUS_TRANS[status_key].get(code, out.get("status_label"))

    if not out.get("has_sufficient_data"):
        cnt = out.get("test_count", 0)
        if cnt == 0:
            out["insufficient_message"] = {
                "gu": "આ ખેતર માટે હજી સુધી કોઈ માટી પરીક્ષણ નોંધાયેલ નથી. વલણ અને ઘટાડો ટ્રેક કરવા અલગ-અલગ તારીખના ઓછામાં ઓછા 2 પરીક્ષણ નોંધો.",
                "hi": "इस खेत के लिए अभी तक कोई मृदा परीक्षण दर्ज नहीं है। गिरावट और रुझान देखने के लिए कम से कम 2 परीक्षण दर्ज करें।",
                "kn": "ಈ ಜಮೀನಿಗೆ ಇನ್ನೂ ಯಾವುದೇ ಮಣ್ಣು ಪರೀಕ್ಷೆ ದಾಖಲಾಗಿಲ್ಲ. ಸವಕಳಿ ಪ್ರವೃತ್ತಿಯನ್ನು ಗಮನಿಸಲು ಕನಿಷ್ಠ 2 ಪರೀಕ್ಷೆಗಳನ್ನು ದಾಖಲಿಸಿ.",
            }.get(code, out.get("insufficient_message"))
        else:
            out["insufficient_message"] = {
                "gu": "હાલમાં ફક્ત 1 માટી પરીક્ષણ નોંધાયેલ છે. પોષક તત્વોની ઘટ કે pH ફેરફાર માપવા ઓછામાં ઓછા 2 પરીક્ષણ જરૂરી છે.",
                "hi": "वर्तमान में केवल 1 मृदा परीक्षण दर्ज है। पोषक तत्व हानि या pH बदलाव मापने के लिए कम से कम 2 परीक्षण आवश्यक हैं।",
                "kn": "ಪ್ರಸ್ತುತ ಕೇವಲ 1 ಮಣ್ಣು ಪರೀಕ್ಷೆ ದಾಖಲಾಗಿದೆ. ಪೋಷಕಾಂಶ ಇಳಿಕೆ ಅಥವಾ pH ಬದಲಾವಣೆ ಅಳೆಯಲು ಕನಿಷ್ಠ 2 ಪರೀಕ್ಷೆಗಳು ಅಗತ್ಯ.",
            }.get(code, out.get("insufficient_message"))
        out["summary"] = out["insufficient_message"]
        return out

    params = {}
    for k, pdata in (out.get("parameters") or {}).items():
        p_copy = dict(pdata)
        if k in _PARAM_LABELS:
            p_copy["label"] = _PARAM_LABELS[k].get(code, p_copy.get("label"))
        params[k] = p_copy
    out["parameters"] = params

    localized_alerts = []
    for al in out.get("alerts") or []:
        al_copy = dict(al)
        al_code = al.get("code", "")
        if al_code in _DEGRADATION_ALERT_TRANS:
            al_copy["title"] = _DEGRADATION_ALERT_TRANS[al_code].get(code, al_copy.get("title"))
        p_key = al.get("parameter", "")
        p_info = params.get(p_key, {})
        if p_info.get("earliest_value") is not None and p_info.get("latest_value") is not None:
            p_lbl = _PARAM_LABELS.get(p_key, {}).get(code, p_key)
            unit = p_info.get("unit", "")
            unit_sp = f" {unit}".rstrip()
            al_copy["explanation"] = {
                "gu": f"{p_lbl} {p_info['earliest_value']}{unit_sp} થી બદલાઈને {p_info['latest_value']}{unit_sp} થયું (ફેરફાર: {p_info.get('delta')}).",
                "hi": f"{p_lbl} {p_info['earliest_value']}{unit_sp} से बदलकर {p_info['latest_value']}{unit_sp} हो गया (अंतर: {p_info.get('delta')})।",
                "kn": f"{p_lbl} {p_info['earliest_value']}{unit_sp} ರಿಂದ {p_info['latest_value']}{unit_sp} ಗೆ ಬದಲಾಗಿದೆ (ವ್ಯತ್ಯಾಸ: {p_info.get('delta')}).",
            }.get(code, al_copy.get("explanation"))
        localized_alerts.append(al_copy)
    out["alerts"] = localized_alerts

    span_days = (out.get("period") or {}).get("span_days", 0)
    test_cnt = out.get("test_count", 0)
    if localized_alerts:
        alert_titles = ", ".join(a["title"] for a in localized_alerts[:3])
        out["summary"] = {
            "gu": f"{test_cnt} પરીક્ષણો ({span_days} દિવસ) માં {len(localized_alerts)} ચેતવણી મળી: {alert_titles}.",
            "hi": f"{test_cnt} परीक्षणों ({span_days} दिन) में {len(localized_alerts)} चेतावनी संकेत मिले: {alert_titles}।",
            "kn": f"{test_cnt} ಪರೀಕ್ಷೆಗಳಲ್ಲಿ ({span_days} ದಿನಗಳು) {len(localized_alerts)} ಎಚ್ಚರಿಕೆಗಳು ಕಂಡುಬಂದಿವೆ: {alert_titles}.",
        }.get(code, out.get("summary"))
    else:
        out["summary"] = {
            "gu": f"{test_cnt} પરીક્ષણો ({span_days} દિવસ) માં કોઈ મોટો પોષક ઘટાડો કે અસામાન્ય pH ફેરફાર નોંધાયો નથી.",
            "hi": f"{test_cnt} परीक्षणों ({span_days} दिन) में कोई गंभीर पोषक तत्व हानि या प्रतिकूल pH बदलाव नहीं पाया गया।",
            "kn": f"{test_cnt} ಪರೀಕ್ಷೆಗಳಲ್ಲಿ ({span_days} ದಿನಗಳು) ಪ್ರಮುಖ ಪೋಷಕಾಂಶ ನಷ್ಟ ಅಥವಾ ಪ್ರತಿಕೂಲ pH ಬದಲಾವಣೆ ಕಂಡುಬಂದಿಲ್ಲ.",
        }.get(code, out.get("summary"))

    return out


def _translate_crop_supporting(s: str, code: str) -> str:
    if s.startswith("Predicted ") and "matches preferred soil profile" in s:
        return {"gu": "અનુમાનિત જમીન પ્રકાર આ પાક માટે ઉત્તમ છે.", "hi": "अनुमानित मिट्टी का प्रकार इस फसल के लिए अनुकूल है।", "kn": "ಅಂದಾಜಿಸಿದ ಮಣ್ಣಿನ ಪ್ರಕಾರವು ಈ ಬೆಳೆಗೆ ಸೂಕ್ತವಾಗಿದೆ."}.get(code, s)
    if s.startswith("Measured pH"):
        return {"gu": "માપાયેલ pH આ પાક માટે આદર્શ શ્રેણીમાં છે.", "hi": "मापा गया pH इस फसल की आदर्श श्रेणी में है।", "kn": "ಅಳೆಯಲಾದ pH ಈ ಬೆಳೆಗೆ ಆದರ್ಶ ವ್ಯಾಪ್ತಿಯಲ್ಲಿದೆ."}.get(code, s)
    if s.startswith("Available Nitrogen"):
        return {"gu": "ઉપલબ્ધ નાઇટ્રોજન પાકની પ્રાથમિક જરૂરિયાત પૂરી કરે છે.", "hi": "उपलब्ध नाइट्रोजन फसल की आधारभूत आवश्यकता पूरी करता है।", "kn": "ಲಭ್ಯವಿರುವ ಸಾರಜನಕವು ಬೆಳೆಯ ಮೂಲ ಅಗತ್ಯವನ್ನು ಪೂರೈಸುತ್ತದೆ."}.get(code, s)
    if s.startswith("Phosphorus ("):
        return {"gu": "ફોસ્ફરસ મૂળના પ્રારંભિક વિકાસમાં મદદ કરે છે.", "hi": "फॉस्फोरस प्रारंभिक जड़ विकास में सहायक है।", "kn": "ರಂಜಕವು ಆರಂಭಿಕ ಬೇರು ಬೆಳವಣಿಗೆಗೆ ಸಹಕರಿಸುತ್ತದೆ."}.get(code, s)
    if s.startswith("Potassium ("):
        return {"gu": "પોટેશિયમ પાકની સહનશક્તિ અને ગુણવત્તા વધારે છે.", "hi": "पोटैशियम फसल की सहनशीलता और गुणवत्ता बढ़ाता है।", "kn": "ಪೊಟ್ಯಾಸಿಯಮ್ ಬೆಳೆಯ ಸಹಿಷ್ಣುತೆ ಮತ್ತು ಗುಣಮಟ್ಟವನ್ನು ಹೆಚ್ಚಿಸುತ್ತದೆ."}.get(code, s)
    if s.startswith("Matches selected "):
        return {"gu": "પસંદ કરેલ મોસમ સાથે બંધબેસે છે.", "hi": "चयनित फसल मौसम के अनुकूल है।", "kn": "ಆಯ್ಕೆ ಮಾಡಿದ ಬೆಳೆ ಋತುವಿಗೆ ಹೊಂದಿಕೆಯಾಗುತ್ತದೆ."}.get(code, s)
    if "rainfed/limited-water" in s:
        return {"gu": "ઓછા પાણીની જરૂરિયાત હોવાથી મર્યાદિત પિયત કે વરસાદ આધારિત ખેતી માટે યોગ્ય.", "hi": "कम जल आवश्यकता वर्षा-आधारित या सीमित सिंचाई के लिए उपयुक्त है।", "kn": "ಕಡಿಮೆ ನೀರಿನ ಅವಶ್ಯಕತೆಯು ಮಳೆಯಾಧಾರಿತ ಅಥವಾ ಸೀಮಿತ ನೀರಾವರಿಗೆ ಸೂಕ್ತವಾಗಿದೆ."}.get(code, s)
    if s == "General adaptability to regional farming systems.":
        return {"gu": "પ્રાદેશિક ખેતી પદ્ધતિઓ સાથે સામાન્ય અનુકૂળતા.", "hi": "क्षेत्रीय कृषि प्रणालियों के साथ सामान्य अनुकूलता।", "kn": "ಪ್ರಾದೇಶಿಕ ಕೃಷಿ ಪದ್ಧತಿಗಳಿಗೆ ಸಾಮಾನ್ಯ ಹೊಂದಾಣಿಕೆ."}.get(code, s)
    return s


def localize_advisory_output(adv: Dict[str, Any], lang: Optional[str]) -> Dict[str, Any]:
    code = normalize_lang(lang)
    if code == "en" or not adv:
        return adv

    report_data = dict(adv.get("report_data") or {})

    # Soil Overview
    ov = dict(report_data.get("soil_overview") or {})
    if ov:
        if ov.get("season") in SEASON_IRRIGATION_TRANS:
            ov["season"] = SEASON_IRRIGATION_TRANS[ov["season"]].get(code, ov["season"])
        if ov.get("irrigation_available") in SEASON_IRRIGATION_TRANS:
            ov["irrigation_available"] = SEASON_IRRIGATION_TRANS[ov["irrigation_available"]].get(
                code, ov["irrigation_available"]
            )
        report_data["soil_overview"] = ov

    # Image Observations
    vis = dict(report_data.get("image_observations") or {})
    if vis:
        for k in (
            "colour_appearance",
            "surface_texture",
            "moisture_visual_cue",
            "crusting_compaction_cue",
            "debris_stones_cue",
            "limitation_note",
        ):
            if vis.get(k) in VISUAL_OBS_STRING_TRANS:
                vis[k] = VISUAL_OBS_STRING_TRANS[vis[k]].get(code, vis[k])
        if vis.get("predicted_soil_type"):
            vis["predicted_soil_name"] = localize_soil_name(vis["predicted_soil_type"], code)
        report_data["image_observations"] = vis

    # Soil Test Interpretation
    interp = dict(report_data.get("soil_test_interpretation") or {})
    if interp:
        params_loc = {}
        for p_key, p_info in (interp.get("parameters") or {}).items():
            pi = dict(p_info)
            st = pi.get("status", "")
            nt = pi.get("note", "")
            if st in ADVISORY_PARAM_STATUS_TRANS:
                pi["status"] = ADVISORY_PARAM_STATUS_TRANS[st].get(code, st)
            if nt in ADVISORY_PARAM_NOTE_TRANS:
                pi["note"] = ADVISORY_PARAM_NOTE_TRANS[nt].get(code, nt)
            params_loc[p_key] = pi
        if params_loc:
            interp["parameters"] = params_loc
        if interp.get("reference_note"):
            interp["reference_note"] = {
                "gu": "સામાન્ય ICAR સોઇલ હેલ્થ કાર્ડ અને FAO માપદંડો પર આધારિત (N, P, K: mg/kg; સેન્દ્રિય પદાર્થ અને ભેજ: %).",
                "hi": "सामान्य ICAR सॉइल हेल्थ कार्ड एवं FAO मानदंडों पर आधारित (N, P, K: mg/kg; जैविक पदार्थ व नमी: %)।",
                "kn": "ಸಾಮಾನ್ಯ ICAR ಮಣ್ಣಿನ ಆರೋಗ್ಯ ಕಾರ್ಡ್ ಮತ್ತು FAO ಮಾನದಂಡಗಳನ್ನು ಆಧರಿಸಿದೆ (N, P, K: mg/kg; ಸಾವಯವ ಪದಾರ್ಥ ಮತ್ತು ತೇವಾಂಶ: %).",
            }.get(code, interp["reference_note"])
        report_data["soil_test_interpretation"] = interp

    if report_data.get("ml_nutrient_deficiency"):
        report_data["ml_nutrient_deficiency"] = localize_deficiency_prediction(
            report_data["ml_nutrient_deficiency"], code
        )

    if report_data.get("fertilizer_schedule"):
        report_data["fertilizer_schedule"] = localize_fertilizer_schedule(
            report_data["fertilizer_schedule"], code
        )

    # Combined Assessment (Summary + Cross-Source + Uncertainties)
    combined = dict(report_data.get("combined_assessment") or {})
    status_key = adv.get("overall_status") or "Needs Attention"
    localized_intro = _SUMMARY_TEMPLATES.get(status_key, {}).get(code)
    problem_cnt = len(report_data.get("identified_problems") or combined.get("problems") or [])
    if localized_intro:
        issue_line = {
            "gu": f"કુલ {problem_cnt} મુદ્દા ઓળખાયા છે.",
            "hi": f"कुल {problem_cnt} मुख्य बिंदु चिह्नित किए गए हैं।",
            "kn": f"ಒಟ್ಟು {problem_cnt} ಪ್ರಮುಖ ಅಂಶಗಳು ಗುರುತಿಸಲ್ಪಟ್ಟಿವೆ.",
        }.get(code, "")
        combined["summary"] = f"{localized_intro} {issue_line}".strip()
    if combined.get("cross_source_synthesis"):
        combined["cross_source_synthesis"] = [
            CROSS_SOURCE_EXACT_TRANS.get(n, {}).get(
                code,
                (
                    {
                        "gu": "જમીન પ્રકાર અને pH સંયોજન: લાલ/પડખાઉ જમીન સાથે અમ્લીય pH હોવાથી ફોસ્ફરસ જકડાવાની શક્યતા છે.",
                        "hi": "मिट्टी व pH मिलान: लाल/लैटेराइट मिट्टी के साथ अम्लीय pH होने से फॉस्फोरस बंधन की संभावना रहती है।",
                        "kn": "ಮಣ್ಣು ಮತ್ತು pH ಹೊಂದಾಣಿಕೆ: ಕೆಂಪು/ಲ್ಯಾಟರೈಟ್ ಮಣ್ಣಿನಲ್ಲಿ ಆಮ್ಲೀಯ pH ಇದ್ದರೆ ರಂಜಕ ಬಂಧನವಾಗುವ ಸಾಧ್ಯತೆಯಿದೆ.",
                    }.get(code, n)
                    if n.startswith("Soil Type & pH Alignment:")
                    else n
                ),
            )
            for n in combined["cross_source_synthesis"]
        ]
    report_data["combined_assessment"] = combined

    # Additional Info Needed / Uncertainties
    if report_data.get("additional_info_needed"):
        report_data["additional_info_needed"] = [
            UNCERTAINTY_EXACT_TRANS.get(u, {}).get(code, u)
            for u in report_data["additional_info_needed"]
        ]

    # Improvement Plan
    localized_plan = []
    for item in report_data.get("soil_improvement_plan") or []:
        it = dict(item)
        prob_en = item.get("problem", "")
        if prob_en in _IMPROVEMENT_PROBLEM_TRANS:
            it["problem"] = _IMPROVEMENT_PROBLEM_TRANS[prob_en].get(code, prob_en)
        det = IMPROVEMENT_DETAIL_TRANS.get(prob_en)
        if det:
            for field in ("what_to_do", "how_it_helps", "when_to_do", "precautions"):
                if field in det:
                    it[field] = det[field].get(code, it.get(field, ""))
        localized_plan.append(it)
    if localized_plan:
        report_data["soil_improvement_plan"] = localized_plan

    # Recommended Crops
    crops_block = report_data.get("recommended_crops")
    if isinstance(crops_block, dict):
        cb_copy = dict(crops_block)
        loc_crops = []
        for cr in cb_copy.get("crops") or []:
            c_copy = dict(cr)
            raw_crop = cr.get("crop_name", "")
            if raw_crop in CROP_NAME_TRANS:
                c_copy["crop_name"] = CROP_NAME_TRANS[raw_crop].get(code, raw_crop)
            raw_req = cr.get("nutrient_requirements", "")
            if raw_req in CROP_NUTRIENT_REQ_TRANS:
                c_copy["nutrient_requirements"] = CROP_NUTRIENT_REQ_TRANS[raw_req].get(code, raw_req)
            supp = [_translate_crop_supporting(s, code) for s in (cr.get("supporting_characteristics") or [])]
            c_copy["supporting_characteristics"] = supp
            suit_lbl = _SUITABILITY_LABELS.get(cr.get("suitability", "Moderate"), {}).get(code, cr.get("suitability", ""))
            top_reasons = ", ".join(supp[:2])
            if top_reasons:
                c_copy["why_suitable"] = {
                    "gu": f"{suit_lbl} યોગ્યતા: {top_reasons}",
                    "hi": f"{suit_lbl} उपयुक्तता: {top_reasons}",
                    "kn": f"{suit_lbl} ಸೂಕ್ತತೆ: {top_reasons}",
                }.get(code, cr.get("why_suitable", ""))
            loc_crops.append(c_copy)
        if loc_crops:
            cb_copy["crops"] = loc_crops
        cb_copy["disclaimer"] = {
            "gu": "પાકની યોગ્યતા વર્તમાન માટી પરીક્ષણ અને દ્રશ્ય અવલોકન પર આધારિત છે; સ્થાનિક હવામાન અને બિયારણ પણ ઉત્પાદન પર અસર કરે છે.",
            "hi": "फसल उपयुक्तता वर्तमान मृदा परीक्षण व दृश्य अवलोकन पर आधारित है; स्थानीय मौसम और बीज भी उपज को प्रभावित करते हैं।",
            "kn": "ಬೆಳೆ ಸೂಕ್ತತೆಯು ಪ್ರಸ್ತುತ ಮಣ್ಣು ಪರೀಕ್ಷೆ ಮತ್ತು ದೃಶ್ಯ ಪರಿಶೀಲನೆಯ ಆಧಾರದಲ್ಲಿದೆ; ಸ್ಥಳೀಯ ಹವಾಮಾನ ಮತ್ತು ಬೀಜಗಳೂ ಇಳುವರಿಯನ್ನು ನಿರ್ಧರಿಸುತ್ತವೆ.",
        }.get(code, cb_copy.get("disclaimer"))
        report_data["recommended_crops"] = cb_copy

    out = dict(adv)
    out["report_data"] = report_data
    return out


def localize_farm_history(history: Dict[str, Any], lang: Optional[str]) -> Dict[str, Any]:
    code = normalize_lang(lang)
    if code == "en" or not history:
        return history
    out = dict(history)
    loc_timeline = []
    for item in out.get("timeline") or []:
        it = dict(item)
        details = it.get("details") or {}
        if it.get("type") == "soil_test":
            tid = details.get("test_id", "")
            st = details.get("status", "")
            st_lbl = _PDF_LABELS.get(code, {}).get(st, st)
            it["title"] = {
                "gu": f"માટી પરીક્ષણ #{tid} - સ્થિતિ: {st_lbl}",
                "hi": f"मृदा परीक्षण #{tid} - स्थिति: {st_lbl}",
                "kn": f"ಮಣ್ಣು ಪರೀಕ್ಷೆ #{tid} - ಸ್ಥಿತಿ: {st_lbl}",
            }.get(code, it.get("title", ""))
        elif it.get("type") == "image_analysis":
            aid = details.get("analysis_id", "")
            stype = details.get("predicted_soil_type", "")
            sdisp = localize_soil_name(stype, code)
            conf = round(float(details.get("confidence", 0)), 1)
            it["title"] = {
                "gu": f"AI જમીન વર્ગીકરણ #{aid} - {sdisp}",
                "hi": f"AI मृदा वर्गीकरण #{aid} - {sdisp}",
                "kn": f"AI ಮಣ್ಣು ವರ್ಗೀಕರಣ #{aid} - {sdisp}",
            }.get(code, it.get("title", ""))
            it["summary"] = {
                "gu": f"{conf}% વિશ્વાસ સાથે {sdisp} અનુમાન ({details.get('model_name', '')})",
                "hi": f"{conf}% विश्वास के साथ {sdisp} अनुमान ({details.get('model_name', '')})",
                "kn": f"{conf}% ವಿಶ್ವಾಸದೊಂದಿಗೆ {sdisp} ಅಂದಾಜು ({details.get('model_name', '')})",
            }.get(code, it.get("summary", ""))
        loc_timeline.append(it)
    out["timeline"] = loc_timeline
    if out.get("degradation_analysis"):
        out["degradation_analysis"] = localize_degradation_analysis(out["degradation_analysis"], code)
    return out
