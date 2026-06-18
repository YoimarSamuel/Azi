import requests
from bs4 import BeautifulSoup
import urllib.parse

def limpiar_pregunta(pregunta):
    comunes = {
        "cuál", "cual", "quién", "quien", "qué", "que", "es", "la", "el", "una", "un",
        "del", "los", "las", "lo", "artemis", "podría", "me", "podrias", "decir",
        "podrías", "dime", "hablame", "explicame", "sobre", "retoma", "su"
    }
    palabras = pregunta.lower().split()
    filtradas = [p for p in palabras if p not in comunes]
    return " ".join(filtradas).strip()


def extraer_texto(url):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0"
        }
        pagina = requests.get(url, headers=headers, timeout=5)
        if pagina.status_code != 200:
            return None

        soup = BeautifulSoup(pagina.text, "html.parser")
        contenido = soup.find("div", class_="mw-parser-output")
        if not contenido:
            return None

        for p in contenido.find_all("p"):
            texto = p.get_text(strip=True) 
            if len(texto) > 200:
                return texto[:500]

        return None

    except Exception:
        return None

def buscar_wikipedia(pregunta_filtrada):
    try:
        query = urllib.parse.quote_plus(pregunta_filtrada)
        url_busqueda = f"https://es.wikipedia.org/w/index.php?search={query}"
        print(f"🔍 Buscando en Wikipedia: {url_busqueda}")

        headers = {
            "User-Agent": "Mozilla/5.0"
        }

        resp = requests.get(url_busqueda, headers=headers, timeout=5, allow_redirects=True)

        if resp.status_code != 200:
            return None

        # ✅ Solo continuar si Wikipedia redirigió automáticamente a un artículo real
        if "/wiki/" in resp.url:
            print("📄 Página de artículo directo detectada.")
            return extraer_texto(resp.url)

        # ❌ Caso de página de búsqueda (no redirigido)
        print("📄 Wikipedia no devolvió un artículo directo.")
        return None

    except Exception:
        return None

# Modelo.py
from llama_cpp import Llama

modelo_llm = Llama(
    model_path="Asistente - IA/mistral-7b-instruct-v0.1.Q4_K_M.gguf",
    n_ctx=65,        # Menor contexto para más velocidad
    n_batch=520,      # Tokens procesados por paso
    n_threads=10,      # Ajusta según núcleos CPU
    verbose=False     # Menos salida en consola
)

def mistral_responder(pregunta):
    prompt = f"Pregunta: {pregunta}\nRespuesta breve y directa:"
    print(f"💬 Prompt enviado a Mistral:\n{prompt}\n")

    respuesta = modelo_llm(
        prompt,
        max_tokens=60,
        temperature=0.2,
        top_p=0.9,
        stop=["\n"]
    )
    return respuesta["choices"][0]["text"].strip()

# ----------------------------------------------------------------------------------
# Resolver cualquier problema matemático simbólico (básico o avanzado)
# ----------------------------------------------------------------------------------

import sympy as sp
from sympy.parsing.sympy_parser import parse_expr
import math

import re  # Asegúrate de tener esto en la parte superior del archivo

def resolver_problema_matematico(pregunta):
    try:
        pregunta = pregunta.lower().replace("^", "**")
        pregunta = pregunta.replace("raíz cuadrada", "sqrt")
        pregunta = pregunta.replace("raiz cuadrada", "sqrt")
        pregunta = pregunta.replace("seno", "sin")
        pregunta = pregunta.replace("coseno", "cos")
        pregunta = pregunta.replace("tangente", "tan")
        pregunta = pregunta.replace("pi", "pi")

        # Frases comunes que no deben formar parte de la expresión
        frases_ignorar = [
            "cuál es el resultado de", "cuanto es", "cuánto es",
            "resultado de", "qué es", "que es", "calcula", "resolver", 
            "resuelve", "dime", "y", "entonces", "luego"
        ]

        for frase in frases_ignorar:
            if pregunta.startswith(frase):
                pregunta = pregunta.replace(frase, "")

        pregunta = pregunta.strip()

        # Eliminar operadores sueltos al final (+, -, *, /, ^)
        pregunta = re.sub(r'[\+\-\*/\^]+$', '', pregunta).strip()

        from sympy import symbols, diff, integrate, Eq, solve, sympify
        from sympy.parsing.sympy_parser import parse_expr

        x, y, z = symbols('x y z')

        # Derivada
        if "deriva" in pregunta or "derivar" in pregunta:
            expresion = pregunta.split("de")[-1].strip()
            derivada = diff(expresion, x)
            return f"La derivada de {expresion} es: {derivada}"

        # Integral
        elif "integra" in pregunta or "integrar" in pregunta:
            expresion = pregunta.split("de")[-1].strip()
            integral = integrate(expresion, x)
            return f"La integral de {expresion} es: {integral} + C"

        # Ecuaciones
        elif "=" in pregunta:
            partes = pregunta.split("=")
            izquierda = parse_expr(partes[0])
            derecha = parse_expr(partes[1])
            solucion = solve(Eq(izquierda, derecha), x)
            return f"La solución es: {solucion}"

        # Evaluación directa
        else:
            resultado = sympify(pregunta)
            if resultado.is_Number:
                valor_decimal = float(resultado)
                valor_decimal_str = str(valor_decimal).rstrip('0').rstrip('.') if '.' in str(valor_decimal) else str(valor_decimal)

                if str(resultado) == valor_decimal_str:
                    return f"El resultado es: {valor_decimal_str}"
                else:
                    return f"El resultado es: {resultado} ≈ {valor_decimal_str}"
            else:
                return f"El resultado es: {resultado}"

    except Exception as e:
        return f"No pude resolver el problema matemático: {str(e)}"
