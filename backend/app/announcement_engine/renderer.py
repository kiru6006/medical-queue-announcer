"""Announcement text renderer respecting privacy rules and regional templates."""

from app.domain.privacy_masker import MaskedPatientView

TOKEN_ONLY_TEMPLATES: dict[str, str] = {
    "en-IN": "Attention please. Token {token}, please proceed to {room}. Thank you.",
    "ta-IN": "கவனத்திற்கு. வரிசை எண் {token}, தயவுசெய்து {room}க்கு செல்லவும். நன்றி.",
    "kn-IN": "ದಯವಿಟ್ಟು ಗಮನಿಸಿ. ಸರದಿ ಸಂಖ್ಯೆ {token}, ದಯವಿಟ್ಟು {room}ಕ್ಕೆ ಬನ್ನಿ. ಧನ್ಯವಾದಗಳು.",
    "hi-IN": "कृपया ध्यान दें। टोकन संख्या {token}, कृपया {room} में जाएं। धन्यवाद।",
    "te-IN": "దయచేసి గమనించండి. టోకెన్ నంబర్ {token}, దయచేసి {room}కి వెళ్ళండి. ధన్యవాదాలు.",
    "ml-IN": "ദയവായി ശ്രദ്ധിക്കുക. ടോക്കൺ നമ്പർ {token}, ദയവായി {room}ലേക്ക് പോകുക. നന്ദി.",
}

NAME_AND_TOKEN_TEMPLATES: dict[str, str] = {
    "en-IN": (
        "Attention please. Patient {name}, appointment number {token}, "
        "please proceed to {room}. Thank you."
    ),
    "ta-IN": (
        "கவனத்திற்கு. நோயாளர் {name}, உங்கள் வரிசை எண் {token}. "
        "தயவுசெய்து {room}க்கு செல்லவும். நன்றி."
    ),
    "kn-IN": (
        "ದಯವಿಟ್ಟು ಗಮನಿಸಿ. ರೋಗಿ {name}, ನಿಮ್ಮ ಸರದಿ ಸಂಖ್ಯೆ {token}. "
        "ದಯವಿಟ್ಟು {room}ಕ್ಕೆ ಬನ್ನಿ. ಧನ್ಯವಾದಗಳು."
    ),
    "hi-IN": (
        "कृपया ध्यान दें। रोगी {name}, टोकन संख्या {token}, कृपया {room} में जाएं। धन्यवाद।"
    ),
    "te-IN": (
        "దయచేసి గమనించండి. రోగి {name}, టోకెన్ నంబర్ {token}, దయచేసి {room}కి వెళ్ళండి. ధన్యవాదాలు."
    ),
    "ml-IN": (
        "ദയവായി ശ്രദ്ധിക്കുക. രോഗി {name}, ടോക്കൺ നമ്പർ {token}, ദയവായി {room}ലേക്ക് പോകുക. നന്ദി."
    ),
}


def render_announcement_text(
    *,
    masked: MaskedPatientView,
    room_label: str,
    language_code: str = "en-IN",
    is_recall: bool = False,
) -> str:
    lang = language_code if language_code in TOKEN_ONLY_TEMPLATES else "en-IN"
    if masked.display_name:
        template = NAME_AND_TOKEN_TEMPLATES[lang]
        text = template.format(
            name=masked.display_name,
            token=masked.token_number,
            room=room_label,
        )
    else:
        template = TOKEN_ONLY_TEMPLATES[lang]
        text = template.format(token=masked.token_number, room=room_label)
    if is_recall and lang == "en-IN":
        return f"Recall. {text}"
    return text
