"""Hindi voices read Roman Hinglish badly ('guna' becomes an English-sounding word). For the VOICE we write the Hindi
words in Devanagari and keep the English words in Latin letters (a Hindi voice pronounces those correctly).
The captions on screen are not touched - they stay in Roman Hinglish."""
import re

HINDI = {
    "ye": "ये", "yeh": "ये", "ke": "के", "ki": "की", "ka": "का", "ko": "को", "liye": "लिए", "hai": "है", "hain": "हैं", "ho": "हो", "hoga": "होगा",
    "se": "से", "mein": "में", "par": "पर", "aur": "और", "bhi": "भी", "hi": "ही", "to": "तो", "nahi": "नहीं", "nahin": "नहीं", "mat": "मत",
    "kitna": "कितना", "kya": "क्या", "kaise": "कैसे", "kaun": "कौन", "upar": "ऊपर", "neeche": "नीचे", "baaki": "बाकी", "sirf": "सिर्फ़",
    "ek": "एक", "do": "दो", "teen": "तीन", "chaar": "चार", "paanch": "पाँच", "das": "दस", "pehla": "पहला", "doosra": "दूसरा",
    "dekho": "देखो", "dekhna": "देखना", "bolo": "बोलो", "likho": "लिखो", "karo": "करो", "kar": "कर", "rakho": "रखो", "bhejo": "भेजो",
    "jodo": "जोड़ो", "yaad": "याद", "seekho": "सीखो", "samjho": "समझो", "uthana": "उठाना", "aayega": "आएगा", "banta": "बनता", "bana": "बना",
    "dibbon": "डिब्बों", "dibbe": "डिब्बे", "yaani": "यानी", "guna": "गुना", "barabar": "बराबर", "ab": "अब", "tez": "तेज़", "shuru": "शुरू",
    "wala": "वाला", "sawaal": "सवाल", "tumhari": "तुम्हारी", "tumhara": "तुम्हारा", "baari": "बारी", "bina": "बिना", "bas": "बस",
    "dimaag": "दिमाग", "namaste": "नमस्ते", "dosto": "दोस्तो", "aaj": "आज", "kamaal": "कमाल", "jaldi": "जल्दी", "tum": "तुम", "aap": "आप",
    "bhool": "भूल", "jao": "जाओ", "abhi": "अभी", "phir": "फिर", "lekin": "लेकिन", "kyunki": "क्योंकि", "agar": "अगर", "toh": "तो",
}

_WORD = re.compile(r"[A-Za-z']+")

def convert(text):
    """Hindi words -> Devanagari; English words stay as they are."""
    return _WORD.sub(lambda m: HINDI.get(m.group().lower(), m.group()), text)
