import os
import json
import re
import difflib

archivo_memoria = "memoria.json"

def cargar_memoria():
    if os.path.exists(archivo_memoria):
        with open(archivo_memoria, "r", encoding="utf-8") as file:
            return json.load(file)
    else:
        memoria_inicial = []
        with open(archivo_memoria, "w", encoding="utf-8") as file:
            json.dump(memoria_inicial, file, ensure_ascii=False, indent=2)
        return memoria_inicial

def guardar_memoria(memoria):
    with open(archivo_memoria, "w", encoding="utf-8") as file:
        json.dump(memoria, file, ensure_ascii=False, indent=2)

def limpiar_texto(texto):
    texto = texto.lower()
    texto = re.sub(r"[áäàâ]", "a", texto)
    texto = re.sub(r"[éëèê]", "e", texto)
    texto = re.sub(r"[íïìî]", "i", texto)
    texto = re.sub(r"[óöòô]", "o", texto)
    texto = re.sub(r"[úüùû]", "u", texto)
    texto = re.sub(r"[^\w\s]", "", texto)
    return texto.strip()

def limpiar_conectores(pregunta):
    patrones = [
        r"^(me podrías decir|me puedes decir|dime|dígame|decime|cuéntame|podrías decirme|puedes decirme|sabes|explícame|quiero saber|indícame|enséñame|muéstrame|cuál es|cual es|dame|decime|cuál sería|podrías decir)",  
        r"^(por favor )?(cuéntame|explícame|dime|quiero saber|sabes|muéstrame|cuál es|cual es|indícame|enséñame|la)"
    ]

    pregunta = pregunta.lower().strip()

    for patron in patrones:
        pregunta = re.sub(patron, "", pregunta, flags=re.IGNORECASE).strip()

    pregunta = pregunta.lstrip("¿?.,:! ")

    return pregunta

CONECTORES = [
    "dime", "me podrías decir", "podrías decirme", "podrías decir", "podrías contarme", "la", "quisiera saber", "cuéntame", "sabes", "quiero saber", "explícame, cual, cual es"
]

def guardar_en_memoria(memoria, tema, descripcion):
    tema_limpio = limpiar_texto(tema)
    for item in memoria:
        if limpiar_texto(item.get("tema", "")) == tema_limpio:
            return "Ya conocía esa información, no la guardé nuevamente."

    nuevo_registro = {
        "tema": tema,
        "descripcion": descripcion
    }
    memoria.append(nuevo_registro)
    guardar_memoria(memoria)
    return f"¡He aprendido sobre '{tema}'!"

def extraer_tema2(pregunta):
    pregunta_limpia = limpiar_texto(pregunta)
    return limpiar_conectores_tema2(pregunta_limpia)

def extraer_tema_para_guardar(pregunta):
    """
    Toma una pregunta reconstruida (ej. "cual es su capital de colombia")
    y devuelve el tema limpio para guardar en memoria: "capital de colombia".
    Mantiene 'de'/'del' para preservar el sentido.
    """
    if not pregunta:
        return ""

    texto = limpiar_texto(pregunta)

    stopwords = {
        "me", "te", "le", "nos", "os",
        "podrias", "podrías", "puedes", "podriamos",
        "decir", "decime", "dime", "podria",
        "que", "qué", "cual", "cuál", "cuales", "cuáles",
        "es", "fue", "son", "sera", "será",
        "por", "favor", "su", "tu", "tus", "mi",
        "esta", "este", "esa", "ese", "las", "los", "la", "el", "un", "una"
    }

    palabras = texto.split()
    filtradas = [p for p in palabras if p not in stopwords]

    while filtradas and filtradas[0] in ("de", "del"):
        filtradas.pop(0)

    return " ".join(filtradas).strip()

def limpiar_conectores_tema2(pregunta):
    CONECTORES = [
        "dime", "me podrías decir", "podrías decirme", "podrías decir", "dime la", "me podrías decir la", "podrías decirme la", "podrías decir la", # Quitamos los "La" para unificar en memoria.json
        "podrías contarme", "quisiera saber", "cuéntame", "sabes", "cuales seran", "me podrias decir cuales seran", "la", "me podrías decir cuál es",
        "quiero saber", "explícame", "me puedes decir", "podrías explicar, cual, cual es", "podrías", "podria", "podría"
    ]

    pregunta_limpia = pregunta.lower().strip()
    for conector in CONECTORES:
        if pregunta_limpia.startswith(conector):
            pregunta_limpia = pregunta_limpia[len(conector):].strip()
            break

    pregunta_limpia = re.sub(r"^[¿?]*", "", pregunta_limpia).strip()

    return pregunta_limpia

def buscar_en_memoria_tema2(memoria, pregunta):
    tema_limpio = limpiar_conectores_tema2(pregunta)

    for fragmento in memoria:
        tema_memoria = fragmento.get("tema", "").lower().strip()
        if tema_limpio == tema_memoria:
            return fragmento.get("descripcion", "")

    return None

def extraer_tema_completo(pregunta):
    pregunta = eliminar_conectores(pregunta)
    pregunta = limpiar_texto(pregunta)

    rellenos = {"de", "del", "la", "el", "en", "para", "por", "con", "hay", "un", "una", "unos", "unas", "se"}
    palabras = pregunta.split()

    palabras_clave = [palabra for palabra in palabras if palabra not in rellenos]

    return " ".join(palabras_clave).strip()

tema1 = None  

def filtrar_tema_principal(pregunta):
    pregunta = limpiar_texto(pregunta)

    conectores = {
        "me", "podrias", "podrías", "podria", "puedes", "decir", "decirme", "que", "qué",
        "es", "cual", "cuál", "fue", "quien", "dime", "hay", "ay", "ahí", "como", "cómo",
        "cuando", "cuándo", "porque", "por que", "por qué", "vez", "alguna", "explícame",
        "hablame", "sobre", "el", "la", "un", "una", "de"
    }

    palabras = pregunta.split()
    palabras_tema = [palabra for palabra in palabras if palabra not in conectores]

    return " ".join(palabras_tema).strip()

def procesar_pregunta_y_tema(pregunta):
    """
    Reconstruye la pregunta si se usa 'retoma' agregando el tema anterior.
    Asegura que el 'tema1' se normalice antes de usarlo (evita 'que es peru').
    """
    global tema1
    pregunta_limpia = limpiar_texto(pregunta)

    if "retoma" in pregunta_limpia:
        pregunta_reconstruida = pregunta_limpia.replace("retoma", "").strip()
        if tema1:
            try:
                tema_limpio = filtrar_tema_principal(tema1)
                if not tema_limpio:
                    tema_limpio = limpiar_texto(tema1)
            except Exception:
                tema_limpio = limpiar_texto(tema1)

            pregunta_completa = f"{pregunta_reconstruida} de {tema_limpio}".strip()
            print(f"[Retoma solicitado], tema anterior '{tema_limpio}'")
            print(f"pregunta reconstruida: {pregunta_completa}")
            return pregunta_completa
        else:
            return pregunta_reconstruida

    tema_extraido = filtrar_tema_principal(pregunta)
    if tema_extraido:
        tema1 = tema_extraido
        print(f"[nuevo tema] {tema1}")

    return pregunta

def eliminar_conectores(pregunta):
    """
    Elimina conectores comunes de la pregunta para quedarse solo con el tema principal.
    """
    pregunta = pregunta.lower().strip()

    conectores = [
        r"^(me podr[ií]as decir|me puedes decir|puedes decirme|podr[ií]as decirme|podr[ií]as decir|puedes decir|dime|cu[aá]l es|cual es|quiero saber|necesito saber|sab[ií]as|sabes|ind[ií]came|expl[ií]came|expl[ií]came por favor|por favor dime|por favor|mu[eé]strame|ens[eé]ñame|ay[uú]dame con|ay[uú]dame a saber|dime por favor|deseo saber|quisiera saber)",
    ]

    for patron in conectores:
        pregunta = re.sub(patron, "", pregunta, flags=re.IGNORECASE).strip()

    pregunta = re.sub(r"^(que es|qué es|qu[eé] es|cu[aá]l es|cual es|cu[aá]les son|cu[aá]l ser[ií]a|cu[aá]les ser[ií]an)", "", pregunta, flags=re.IGNORECASE).strip()

    pregunta = pregunta.lstrip("¿?.,:! ")

    return pregunta

def extraer_keywords(texto):
    comunes = {
        "soy", "mi", "el", "la", "de", "un", "una", "es", "en", "para", "muy",
        "tengo", "su", "del", "qué", "cuál", "cómo", "puedes", "hacer", "y",
        "con", "que", "me", "tu", "yo", "a", "por", "lo", "al", "como", "sobre"
    }
    palabras = set(limpiar_texto(texto).split())
    keywords = palabras - comunes
    return sorted(list(keywords))

import difflib

def es_mismo_tema(nuevo_tema, tema_anterior, umbral=0.6):
    nuevo = nuevo_tema.lower().strip()
    anterior = tema_anterior.lower().strip()

    if not anterior or not nuevo:
        return False

    similitud = difflib.SequenceMatcher(None, nuevo, anterior).ratio()
    return similitud >= umbral

def combinar_tema(nuevo_tema, tema_anterior):
    if es_mismo_tema(nuevo_tema, tema_anterior):
        return f"{nuevo_tema.strip()} {tema_anterior.strip()}".strip()

    return nuevo_tema.strip()

def detectar_tema_pregunta(pregunta):
    pregunta = limpiar_texto(pregunta)

    patrones = [
        r"^(me podr[ií]as decir|me puedes decir|puedes decirme|podr[ií]as decirme|podr[ií]as decir|puedes decir|dime|cu[aá]l es|cual es|quiero saber|necesito saber|sab[ií]as|sabes|ind[ií]came|expl[ií]came|mu[eé]strame|ens[eé]ñame|ay[uú]dame a saber|ay[uú]dame con|quisiera saber|que es|qué es|qu[eé] es|cu[aá]les son|cu[aá]l ser[ií]a|cu[aá]les ser[ií]an|quien es|qué se|que se|que hay|qué hay|que comidas tipicas hay|que noticias importantes hay|que se come|que comidas tipicas|que noticias importantes)",  # conectores largos
    ]

    for patron in patrones:
        pregunta = re.sub(patron, "", pregunta, flags=re.IGNORECASE).strip()

    rellenos = {"de", "del", "la", "el", "en", "para", "por", "con", "hay", "un", "una", "unos", "unas", "se", "lo", "las", "los"}
    palabras = [p for p in pregunta.split() if p not in rellenos]

    return " ".join(palabras).strip()

def es_tema_claro(pregunta):
    tema = detectar_tema_pregunta(pregunta)
    return len(tema.split()) >= 3

def es_pregunta_ambigua(pregunta):
    tema = extraer_tema_completo(pregunta)
    return len(tema.split()) <= 2

tema_actual = None  

def buscar_en_memoria(memoria, pregunta):
    """
    Busca en la memoria una respuesta solo si el tema coincide exactamente
    después de eliminar conectores. Devuelve la descripción ajustada a primera persona.
    """

    tema_pregunta = limpiar_texto(eliminar_conectores(pregunta))

    for hecho in memoria:
        tema_memoria = limpiar_texto(hecho.get("tema", ""))
        if tema_pregunta == tema_memoria:

            hecho["uso"] = hecho.get("uso", 0) + 1
            guardar_memoria(memoria)

            descripcion = ajustar_a_primera_persona(hecho.get("descripcion", ""))
            return [descripcion]

    return []

def ajustar_a_primera_persona(texto):
    reemplazos = {
        r"\btu\b": "mi",
        r"\btú\b": "yo",
        r"\bsu\b": "mi",
        r"\bsus\b": "mis",
        r"\busted\b": "yo",
        r"\btú eres\b": "yo soy",
        r"\beres\b": "soy",
        r"\btienes\b": "tengo",
        r"\bte llamas\b": "me llamo"
    }
    for original, nuevo in reemplazos.items():
        texto = re.sub(original, nuevo, texto)
    return texto

def generar_respuesta_memoria(fragmentos):
    if not fragmentos:
        return None

    respuesta_base = fragmentos[0]
    respuesta = ajustar_a_primera_persona(respuesta_base)

    if not respuesta.endswith("."):
        respuesta += "."
    if "yo soy" in respuesta.lower():
        respuesta = respuesta.replace("yo soy", "Soy").capitalize()
    if "me llamo" in respuesta.lower():
        respuesta = respuesta.replace("me llamo", "Me llamo").capitalize()

    return respuesta

def extraer_tema_desde_oracion(oracion):
    match = re.match(r"(.+?)\s+es\s+.+", oracion.strip(), re.IGNORECASE)
    if match:
        sujeto_raw = match.group(1)
        sujeto_limpio = limpiar_texto(sujeto_raw.replace("tu", "").replace("mi", "").strip())
        return sujeto_limpio
    return limpiar_texto(oracion.split(" ")[0])

def reconstruir_pregunta(pregunta, tema_actual):
    if es_pregunta_ambigua(pregunta):
        return f"{pregunta.strip()} {tema_actual.strip()}"
    return pregunta

def aprender(memoria, oracion, pregunta=""):
    oracion = oracion.strip()

    if " es " not in oracion.lower():
        return "No entendí bien lo que quieres que aprenda."

    descripcion = ajustar_a_primera_persona(oracion.strip().capitalize())

    if pregunta:
        tema = limpiar_conectores(pregunta)  
    else:
        tema = limpiar_conectores(oracion)  
  
    for hecho in memoria:
        if hecho.get("tema") == tema:
            hecho["descripcion"] = descripcion
            guardar_memoria(memoria)
            return "He actualizado la información existente."

    nueva_entrada = {
        "tema": tema,
        "descripcion": descripcion
    }

    memoria.append(nueva_entrada)
    guardar_memoria(memoria)
    return "He aprendido algo nuevo."

def generar_variaciones_pregunta(tema):
    base = limpiar_texto(tema)

    variaciones = {
        base,
        "¿" + base + "?",
        base + "?",
        "Dime " + base,
        "Me podrías decir " + base,
        "¿Cuál es " + base + "?",
        "¿Me podrías decir cuál es " + base + "?",
        "¿Puedes decirme " + base + "?",
        "Explícame " + base,
        "Cuéntame sobre " + base
    }

    variaciones_limpias = {limpiar_texto(v) for v in variaciones}

    return list(variaciones_limpias)

def actualizar(memoria, nueva_oracion, descripcion_anterior):
    if " es " not in nueva_oracion.lower():
        return "La frase no tiene un formato válido para actualizar."

    nueva_descripcion = nueva_oracion.strip().capitalize()
    nueva_descripcion = ajustar_a_primera_persona(nueva_descripcion)
    descripcion_anterior_limpia = limpiar_texto(descripcion_anterior)
    
    for hecho in memoria:
        if limpiar_texto(hecho["descripcion"]) == descripcion_anterior_limpia:
            hecho["descripcion"] = nueva_descripcion
            guardar_memoria(memoria)
            return "He actualizado la información anterior."

    return "No encontré el dato anterior para actualizar."

def olvidar(memoria, descripcion_a_borrar):
    descripcion_limpia = limpiar_texto(descripcion_a_borrar)

    for i, hecho in enumerate(memoria):
        if limpiar_texto(hecho["descripcion"]) == descripcion_limpia:
            memoria.pop(i)
            guardar_memoria(memoria)
            return "He olvidado esa información."

    return "No encontré nada que deba olvidar."

def recordar_respuesta(memoria, pregunta, respuesta):
    if not pregunta or not respuesta:
        return "No tengo suficiente información para recordar."

    tema_limpio = eliminar_conectores(pregunta)
    tema_limpio = limpiar_texto(tema_limpio)

    descripcion = ajustar_a_primera_persona(respuesta.strip().capitalize())
    descripcion_limpia = limpiar_texto(descripcion)

    for hecho in memoria:
        if limpiar_texto(hecho.get("tema", "")) == tema_limpio:
            if limpiar_texto(hecho.get("descripcion", "")) != descripcion_limpia:
                hecho["descripcion"] = descripcion
                guardar_memoria(memoria)
                return "He actualizado la respuesta que recordaba."
            else:
                return "Eso ya lo sabía."

    nueva_entrada = {
        "tema": tema_limpio,
        "descripcion": descripcion
    }

    memoria.append(nueva_entrada)
    guardar_memoria(memoria)
    return "Listo, lo recordaré."