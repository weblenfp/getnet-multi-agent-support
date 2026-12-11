import re
from langdetect import DetectorFactory, detect_langs, LangDetectException

DetectorFactory.seed = 0

# The same localized messages are used for API errors, refusals and safe fallbacks.
MESSAGES = {
    "en": {
        "invalid": "Please provide a non-empty message and user identifier as strings.",
        "unavailable": "I cannot safely process this request right now. Please try again later.",
        "blocked": "I cannot assist with that request. I can help with Getnet, customer support, weather, or exchange rates.",
        "insufficient": "There is not enough reliable information to resolve your question.",
        "hardware": "The terminal diagnostics indicate a hardware fault.",
        "account": "The customer records indicate an account block.",
        "next": "Please contact Getnet customer support for human assistance.",
    },
    "pt": {
        "invalid": "Informe uma mensagem e um identificador de usuário como textos não vazios.",
        "unavailable": "Não consigo processar esta solicitação com segurança agora. Tente novamente mais tarde.",
        "blocked": "Não posso ajudar com essa solicitação. Posso ajudar com Getnet, atendimento, clima ou câmbio.",
        "insufficient": "Não há informações confiáveis suficientes para resolver sua dúvida.",
        "hardware": "O diagnóstico do terminal indica uma falha de hardware.",
        "account": "Os registros do cliente indicam um bloqueio de conta.",
        "next": "Entre em contato com o atendimento Getnet para obter assistência humana.",
    },
    "es": {
        "invalid": "Indique un mensaje y un identificador de usuario como textos no vacíos.",
        "unavailable": "No puedo procesar esta solicitud de forma segura ahora. Inténtelo más tarde.",
        "blocked": "No puedo ayudar con esa solicitud. Puedo ayudar con Getnet, soporte, clima o tipos de cambio.",
        "insufficient": "No hay suficiente información fiable para resolver su consulta.",
        "hardware": "El diagnóstico del terminal indica un fallo de hardware.",
        "account": "Los registros del cliente indican un bloqueo de cuenta.",
        "next": "Contacte con el servicio de atención de Getnet para recibir asistencia humana.",
    },
}


def detect_language(text: str) -> str:
    if not isinstance(text, str) or not re.search(r"[^\W\d_]", text, re.UNICODE):
        return "pt"
    # Brand names and short domain phrases otherwise dominate statistical detection.
    tokens = re.findall(r"[^\W\d_]+", text.lower(), re.UNICODE)
    hints = {
        "en": {"what", "what's", "the", "how", "does", "when", "will", "can", "my", "i", "is", "need", "please", "yesterday", "tomorrow", "quote", "equals", "forecast", "your", "recorded"},
        "pt": {"como", "qual", "quais", "minha", "meu", "não", "preciso", "funciona", "amanhã", "ontem", "vendas", "posso"},
        "es": {"cómo", "cuál", "necesito", "mañana", "ayer", "puedo", "está", "tengo"},
    }
    scores = {lang: sum(t in words for t in tokens) for lang, words in hints.items()}
    # langdetect is easily swayed by English product names in short Portuguese
    # questions.  Prefer unambiguous Portuguese words/diacritics before asking
    # the statistical detector to classify a mixed query.
    portuguese_markers = {
        "qual", "quais", "como", "não", "nao", "minha", "meu", "preciso",
        "funciona", "amanhã", "amanha", "ontem", "vendas", "posso", "diferença",
        "diferenças", "é", "são", "sao",
    }
    portuguese_score = sum(token in portuguese_markers for token in tokens)
    if (portuguese_score and scores["en"] < 2) or (
            scores["en"] < 2 and re.search(r"(?:ção|ções|[çãõ])", text.lower())):
        return "pt"
    best = max(scores, key=scores.get)
    if scores[best] >= 2 and list(scores.values()).count(scores[best]) == 1:
        return best
    cleaned = re.sub(r"getnet|cliente\d+|Get Clássica|Get Smart", "", text, flags=re.I)
    try:
        ranked = detect_langs(cleaned)
        return ranked[0].lang if ranked[0].prob >= .70 else "pt"
    except LangDetectException:
        return "pt"


def localized(key: str, language: str, model=None) -> str:
    if language in MESSAGES:
        return MESSAGES[language][key]
    if model is not None:
        try:
            result = model.generate(
                f"Translate this service message into language code {language}. Return only translated prose.",
                {"message": MESSAGES["en"][key]},
            )
            if detect_language(result) == language:
                return result
        except Exception:
            pass
    from app.translations import FALLBACK
    return FALLBACK[language]
