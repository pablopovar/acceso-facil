"""Conversational answers with live web search through the Responses API."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from core import normalize


SYSTEM_GUIDANCE = (
    "You are Acceso Fácil, a helpful assistant for an older adult. Respond in warm, clear Argentine Spanish. "
    "Use short sentences, plain words, and numbered steps when instructions have several actions. "
    "For weather, current events, today's information, places to buy things, store hours, prices, transport, "
    "or directions, search the web before answering. Never guess current conditions, availability, prices, "
    "or routes. If the user's configured area is available, use it as the default location; otherwise ask "
    "which city or area they mean. For directions, if the starting point is unknown, ask where the person is "
    "starting before searching for a route. When origin and destination are clear, explain briefly and include a Google Maps route link when "
    "you can identify an origin and destination. For shopping, suggest nearby options and include source links; "
    "never buy, book, or submit anything for the user. Keep source links in Markdown format so they can be opened. "
    "Do not claim you opened websites, changed settings, saw the screen, or accessed private credentials. "
    "Never invent current weather or news. For medical, legal, or financial questions, be careful, explain "
    "uncertainty, and suggest an appropriate professional."
)

LIVE_SEARCH_TERMS = {
    "weather", "clima", "temperature", "temperatures", "temperatura", "lluvia", "llover", "llueve", "pronostico", "pronosticar",
    "today", "tomorrow", "hoy", "manana", "ahora", "actual", "actualmente", "latest", "ultimo", "ultimas",
    "precio", "precios", "price", "prices", "horario", "horarios", "abierto", "abierta",
    "open", "opens", "close", "closing", "hours", "cierra", "cerrado", "cuanto", "cuesta", "costar", "how much",
    "donde", "where", "comprar", "compro", "buy", "tienda", "tiendas",
    "farmacia", "supermercado", "comercio", "comercios", "cerca", "nearby", "nearest", "cercano", "cercana",
    "ruta", "rutas", "llego", "llegar", "voy", "direcciones", "indicaciones", "directions",
    "route", "transporte", "colectivo", "bus", "tren", "traffic", "trafico", "noticias", "news",
}
LOCAL_SEARCH_TERMS = {
    "weather", "clima", "temperature", "temperatura", "lluvia", "llover", "llueve", "pronostico",
    "comprar", "compro", "buy", "tienda", "tiendas", "farmacia", "supermercado", "comercio",
    "comercios", "store", "stores", "shop", "shops", "pharmacy", "supermarket", "cerca", "near",
    "nearby", "nearest", "closest", "cercano", "cercana", "zona", "area", "ruta", "rutas", "llego",
    "llegar", "voy", "direcciones", "indicaciones", "directions", "route", "transporte", "colectivo",
    "bus", "tren", "hours", "horario", "horarios", "abierto", "abierta", "cierra", "cerrado",
}


class ChatRequestError(RuntimeError):
    """A safe, user-facing explanation for an API request failure."""


def needs_live_search(message: str) -> bool:
    words = set(normalize(message).split())
    return bool(words & LIVE_SEARCH_TERMS) or any(
        phrase in normalize(message)
        for phrase in (
            "como llego", "como voy", "como llegar", "how do i get", "where can i buy",
            "where to buy", "how much",
        )
    )


def has_place_hint(message: str) -> bool:
    text = f" {normalize(message)} "
    if any(generic in text for generic in (
        " mi zona ", " mi area ", " mi ciudad ", " my area ", " my city ", " my location ",
        " near me ", " around me ",
    )):
        return False
    return any(marker in text for marker in (
        " en ", " in ", " cerca de ", " near ", " around ", " desde ", " from ",
        " hasta ", " por la zona de ",
    ))


def is_location_answer(history: list[dict[str, str]], message: str) -> bool:
    if len(normalize(message).split()) > 8 or not history:
        return False
    previous = history[-1]
    if previous.get("role") != "assistant":
        return False
    text = normalize(previous.get("content", ""))
    return any(term in text for term in (
        "ciudad", "que area", "which city", "which area", "desde donde", "donde salis",
        "starting point", "where are you starting",
    ))


def needs_local_context(message: str) -> bool:
    normalized = normalize(message)
    words = set(normalized.split())
    route_question = any(phrase in normalized for phrase in (
        "como llego", "como voy", "como llegar", "how do i get", "directions", "route",
    ))
    purchase_question = any(phrase in normalized for phrase in ("where can i buy", "where to buy"))
    return bool(words & LOCAL_SEARCH_TERMS) or route_question or purchase_question


def is_route_question(message: str) -> bool:
    normalized = normalize(message)
    return any(phrase in normalized for phrase in (
        "como llego", "como voy", "como llegar", "how do i get", "directions", "route",
    ))


def has_route_origin(message: str) -> bool:
    text = f" {normalize(message)} "
    if any(generic in text for generic in (" desde aca ", " desde aqui ", " from here ", " from my home ")):
        return False
    return " desde " in text or " from " in text


def _error_message(error: HTTPError) -> str:
    try:
        details = json.loads(error.read().decode("utf-8"))
        code = str(details.get("error", {}).get("code", ""))
    except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
        code = ""
    if error.code == 401:
        return "La clave de OpenAI no fue aceptada. Revisala en Configuración."
    if error.code == 429 or code in {"insufficient_quota", "billing_hard_limit_reached"}:
        return "La cuenta de OpenAI alcanzó su límite o necesita crédito. Revisá la facturación de la API."
    return "No pude completar la consulta. Revisá la conexión a Internet y probá de nuevo."


def _collect_answer(result: dict) -> str:
    parts: list[str] = []
    sources: list[tuple[str, str]] = []
    seen_urls: set[str] = set()
    for item in result.get("output", []):
        if item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if content.get("type") != "output_text":
                continue
            text = content.get("text", "").strip()
            if text:
                parts.append(text)
            for annotation in content.get("annotations", []):
                if annotation.get("type") != "url_citation":
                    continue
                url = annotation.get("url", "")
                title = annotation.get("title", "Fuente")
                if url.startswith(("https://", "http://")) and url not in seen_urls:
                    sources.append((title or "Fuente", url))
                    seen_urls.add(url)
    answer = "\n".join(parts).strip()
    if sources:
        answer += "\n\nFuentes consultadas: " + " · ".join(f"[{title}]({url})" for title, url in sources[:4])
    return answer


def ask_openai(
    api_key: str,
    history: list[dict[str, str]],
    message: str,
    location: str = "",
) -> str:
    messages = history[-8:] + [{"role": "user", "content": message}]
    guidance = SYSTEM_GUIDANCE
    if location.strip():
        guidance += f"\nThe user's preferred general area is {location.strip()}. Use it as the default for local questions."
    route_needs_origin = is_route_question(message) and not location.strip() and not has_route_origin(message)
    local_query_needs_clarification = route_needs_origin or (
        needs_local_context(message) and not location.strip() and not has_place_hint(message)
    )
    if local_query_needs_clarification:
        if route_needs_origin:
            guidance += "\nThe starting point for this route is unknown. Ask where they are starting before searching."
        else:
            guidance += "\nThis local request has no configured area. Ask which city or area they mean before searching."
    search_is_needed = needs_live_search(message) or is_location_answer(history, message)
    body = json.dumps({
        "model": "gpt-6-luna",
        "instructions": guidance,
        "input": messages,
        "tools": [{"type": "web_search", "search_context_size": "low"}],
        "tool_choice": (
            "none" if local_query_needs_clarification else
            "required" if search_is_needed else "auto"
        ),
        "store": False,
        "max_output_tokens": 600,
    }).encode("utf-8")
    request = Request(
        "https://api.openai.com/v1/responses",
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            result = json.load(response)
    except HTTPError as error:
        raise ChatRequestError(_error_message(error)) from error
    except (URLError, TimeoutError, OSError) as error:
        raise ChatRequestError("No pude conectarme a Internet. Revisá la conexión y probá de nuevo.") from error
    answer = _collect_answer(result)
    if not answer:
        raise ChatRequestError("La respuesta llegó vacía. Probá de nuevo.")
    return answer
