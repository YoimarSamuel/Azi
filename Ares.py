#--------------------------------------------------------------------------------------------------------------------------------------------------------------
#                                                 Ares - CON MUSICA (SI AUTOPLAY)
#--------------------------------------------------------------------------------------------------------------------------------------------------------------


import time
import pyttsx3
import speech_recognition as sr
from datetime import datetime
import pytz
import re
import threading
import signal
import psutil
import os

from Voz import hablar

from Vision import que_ve, cuantos_dedos

proceso_musica = None 
modo_playlist = False

playlist_local = []
playlist_index = 0
playlist_repeat = True 

import threading
playlist_lock = threading.Lock()


from Vision import aprender_objeto
from Vision import iniciar_vision, que_ve, aprender_rostro

iniciar_vision()  

from Cerebro import (
    reproducir_cancion_en_youtube,
    buscar_canciones_similares,
    cargar_playlist,
    guardar_playlist,
    agregar_a_playlist,
    quitar_de_playlist,
    obtener_siguiente_de_playlist
)

from Cerebro import (
    reproducir_cancion_en_youtube,
    buscar_canciones_similares,
    agregar_a_playlist,
    quitar_de_playlist,
    obtener_siguiente_de_playlist
)

from Modelo import resolver_problema_matematico

from Cerebro import reproducir_cancion_en_youtube
from Memoria import (
    cargar_memoria,
    guardar_memoria,
    buscar_en_memoria,
    generar_respuesta_memoria,
    aprender,
    actualizar,
    olvidar,
    recordar_respuesta,
    detectar_tema_pregunta,
    buscar_en_memoria_tema2,          
    limpiar_conectores_tema2, 
    extraer_tema_para_guardar  
)

tema_principal = None
tema_actual = None

# INICIAMOS LA VOZ DEL ASISTENTE
voz = pyttsx3.init()
voz.setProperty("rate", 192)
voz.setProperty("volume", 1.0)

# CARGAMOS EL ARCHIVO DE MEMORIA
memoria = cargar_memoria()

# ACTIVAMOS EL MICRO PARA QUE EL ASISTENTE ESCUCHE LA VOZ
r = sr.Recognizer()
mic = sr.Microphone(device_index=0)


ultimo_fragmento_memoria = None
ultima_pregunta = None
ultima_respuesta_llm = None
modo_autoplay_activo = False
ultima_pregunta_reconstruida = None


ultima_cancion_solicitada_manual = None
historial_autoplay = []
autoplay_permitido = True

contexto_conversacion = []  
max_contexto = 5         

import requests
from bs4 import BeautifulSoup
import urllib.parse

import json

estado_inicial = {"hablando": False}

with open("estado.json", "w", encoding="utf-8") as f:
    json.dump(estado_inicial, f, ensure_ascii=False, indent=4)

def set_hablando(valor):
    estado = {"hablando": valor}
    try:
        with open("estado.json", "w") as f:
            json.dump(estado, f)
    except Exception as e:
        print("Error en la animacion", e)

def set_pensando(valor):
    estado = {"pensando": valor}
    try:
        with open("estado.json", "w") as f:
            json.dump(estado, f)
    except Exception as e:
        print("Error en la animacion", e)

def set_bailando(valor):
    estado = {"bailando": valor}
    try:
        with open("estado.json", "w") as f:
            json.dump(estado, f)
    except Exception as e:
        print("Error en la animacion", e)

# FUNCION PARA ESCUCHAR LA VOZ
def escuchar():
    with mic as source:
        print("🎤 Escuchando...")
        r.energy_threshold = 300  
        audio = r.listen(source, phrase_time_limit=5)  
    try:
        texto = r.recognize_google(audio, language="es-ES")
        print(f"🗣️ Usuario: {texto}")
        return texto
    except:
        print("No entendí...")
        return ""

tema_principal = None

def responder(pregunta):
    """
    Comportamiento solicitado:
    - Si la pregunta es 'retoma': primero tema2 (exacto) y, si no hay match, usar SOLO aquí el fallback local (fuzzy) sobre memoria.json → 'ares (memoria - fallback)'.
    - Si NO es 'retoma': intentar tema2 (exacto) y, si no hay match, intentar la búsqueda exacta clásica (sin conectores) pero reportarla como 'ares (memoria tema2)'.
      En preguntas NO-retoma NUNCA activar el fuzzy.
    - Si no hay memoria: Wikipedia → Mistral.
    """
    global ultimo_fragmento_memoria, ultima_pregunta, ultima_respuesta_llm, tema_principal, ultima_pregunta_reconstruida

    set_pensando(True)
    set_bailando(False)

    import time
    import difflib
    import Memoria as Memoria_mod

    from Memoria import (
        cargar_memoria,
        procesar_pregunta_y_tema,  
        buscar_en_memoria,        
        generar_respuesta_memoria,
        buscar_en_memoria_tema2,   
        detectar_tema_pregunta,
        guardar_memoria
    )

    from Modelo import buscar_wikipedia, mistral_responder

    pregunta = (pregunta or "").strip()
    if not pregunta:
        return

    memoria = cargar_memoria()
    pregunta_lower = pregunta.lower()
    es_retoma = "retoma" in pregunta_lower

    # -----------------------------
    #Reconstrucción si es 'retoma'

    pregunta_para_tema2 = pregunta
    pregunta_reconstruida_sin_retoma = None
    if es_retoma:
        # Esto también actualiza Memoria.tema1 internamente si corresponde
        pregunta_reconstruida = procesar_pregunta_y_tema(pregunta)
        pregunta_reconstruida_sin_retoma = pregunta_reconstruida.replace("retoma", "").strip()
        pregunta_para_tema2 = pregunta_reconstruida_sin_retoma
        ultima_pregunta_reconstruida = pregunta_reconstruida_sin_retoma
    else:
        # Para no duplicar logs de retoma más tarde
        ultima_pregunta_reconstruida = None
        # Actualizamos el tema1 para futuras 'retoma'
        try:
            _ = procesar_pregunta_y_tema(pregunta)
        except Exception:
            pass

    # -----------------------------
    # 2) Buscar en memoria TEMA2 (exacto) SIEMPRE (retoma o no)
    try:
        respuesta_memoria_tema2 = buscar_en_memoria_tema2(memoria, pregunta_para_tema2)
    except Exception:
        respuesta_memoria_tema2 = None

    if respuesta_memoria_tema2:
        # Actualizar tema global (para futuros 'retoma')
        tema_detectado = detectar_tema_pregunta(pregunta_para_tema2)
        if tema_detectado:
            tema_principal = tema_detectado
            try:
                Memoria_mod.tema1 = tema_detectado
            except Exception:
                pass

        # Intentamos marcar uso y preparar 'ultimo_fragmento_memoria'
        try:
            tema_cmp = Memoria_mod.limpiar_conectores_tema2(pregunta_para_tema2)
            for frag in memoria:
                if frag.get("tema", "").lower().strip() == tema_cmp:
                    frag["uso"] = frag.get("uso", 0) + 1
                    guardar_memoria(memoria)
                    ultimo_fragmento_memoria = frag.get("descripcion", "")
                    break
        except Exception:
            pass

        print(f"🤖 Ares (memoria tema2): {respuesta_memoria_tema2}")
        set_pensando(False)
        set_hablando(True)
        hablar(respuesta_memoria_tema2)
        
        set_hablando(False)
        ultima_respuesta_llm = respuesta_memoria_tema2
        ultima_pregunta = pregunta
        return

    # -----------------------------
    # 3) NO 'retoma' → prueba búsqueda exacta clásica (sin conectores), pero NO fuzzy
    # -----------------------------
    if not es_retoma:
        fragmentos = buscar_en_memoria(memoria, pregunta)  # esta función limpia conectores tipo "qué es", "cuál es", etc.
        respuesta_memoria = generar_respuesta_memoria(fragmentos)

        if respuesta_memoria:
            print(f"🤖 Ares (memoria tema2): {respuesta_memoria}")
            set_pensando(False)
            set_hablando(True)
            hablar(respuesta_memoria)
            
            set_hablando(False)
            ultimo_fragmento_memoria = fragmentos[0] if fragmentos else None
            ultima_respuesta_llm = respuesta_memoria
            ultima_pregunta = pregunta
            return
        # Si no hubo memoria exacta, seguimos a Wikipedia/Mistral (sin fuzzy)

    # -----------------------------
    # 4) SOLO en 'retoma' → activar FALLBACK local (fuzzy) sobre memoria.json
    # -----------------------------
    if es_retoma:
        try:
            tema_pregunta_norm = Memoria_mod.limpiar_texto(
                Memoria_mod.eliminar_conectores(pregunta_para_tema2)
            )
        except Exception:
            tema_pregunta_norm = Memoria_mod.limpiar_texto(pregunta_para_tema2)

        mejor = None
        mejor_score = 0.0

        for hecho in memoria:
            tema_memoria_norm = Memoria_mod.limpiar_texto(hecho.get("tema", ""))
            if not tema_pregunta_norm:
                continue

            # coincidencia fuerte (igualdad / substring)
            if (tema_pregunta_norm == tema_memoria_norm or
                tema_pregunta_norm in tema_memoria_norm or
                tema_memoria_norm in tema_pregunta_norm):
                mejor = hecho
                mejor_score = 1.0
                break

            # fuzzy
            score = difflib.SequenceMatcher(None, tema_pregunta_norm, tema_memoria_norm).ratio()
            if score > mejor_score:
                mejor_score = score
                mejor = hecho

        # umbral prudente para aceptar la coincidencia fuzzy
        if mejor and (mejor_score >= 0.70):
            # incrementar uso y guardar
            mejor["uso"] = mejor.get("uso", 0) + 1
            try:
                guardar_memoria(memoria)
            except Exception:
                pass

            descripcion = Memoria_mod.ajustar_a_primera_persona(mejor.get("descripcion", ""))
            if descripcion and not descripcion.endswith("."):
                descripcion = descripcion + "."
            print(f"🤖 Ares (memoria - fallback): {descripcion}")
            set_pensando(False)
            set_hablando(True)
            hablar(descripcion)
            
            set_hablando(False)

            ultima_respuesta_llm = descripcion
            ultimo_fragmento_memoria = mejor.get("descripcion", None)
            ultima_pregunta = pregunta
            return
        # Si tampoco hubo fallback, seguimos a Wikipedia/Mistral

    # -----------------------------
    # 5) No está en memoria → Wikipedia y respaldo Mistral
    # -----------------------------
    ultimo_fragmento_memoria = None
    inicio = time.time()

    # Preparar texto para Wikipedia
    def preparar_busqueda_wiki(p):
        rellenos = {"cual", "cuál", "es", "su", "el", "la", "los", "las",
                    "me", "podrias", "podrías", "decir", "retoma", "que"}
        palabras = [w for w in (p or "").lower().split() if w not in rellenos]
        return " ".join(palabras).strip()

    base_para_wiki = pregunta_reconstruida_sin_retoma if es_retoma else pregunta
    pregunta_wiki = preparar_busqueda_wiki(base_para_wiki)
    print(f"pregunta filtrada solo para wikipedia: {pregunta_wiki}")

    try:
        resultado_wiki = buscar_wikipedia(pregunta_wiki)
    except Exception:
        resultado_wiki = None

    duracion = time.time() - inicio

    if resultado_wiki:
        print(f"🤖 Ares (Wikipedia): {resultado_wiki}")
        set_pensando(False)
        set_hablando(True)
        hablar(resultado_wiki)
        
        set_hablando(False)
        ultima_respuesta_llm = resultado_wiki
    else:
        print("📄 Wikipedia no devolvió un artículo directo.")
        print("💬 Usando Mistral como respaldo...")
        set_pensando(True)
        try:
            prompt_mistral = base_para_wiki
            respuesta_llm = mistral_responder(prompt_mistral)
        except Exception:
            respuesta_llm = None

        if not respuesta_llm:
            respuesta_llm = "No encontré una respuesta clara."

        print(f"🤖 Ares (Mistral): {respuesta_llm}")
        set_pensando(False)
        set_hablando(True)
        hablar(respuesta_llm)
        
        set_hablando(False)
        ultima_respuesta_llm = respuesta_llm

    print(f"⏱️ Tiempo: {duracion:.2f}s")
    ultima_pregunta = pregunta

from Vision import que_ve

descripcion = que_ve()

import re
match = re.search(r"Veo a ([\w\s]+)", descripcion)

if match:
    nombre_detectado = match.group(1).strip()
    if nombre_detectado.lower() == "desconocido":
        saludo = "Hola. Desconocido, ¿en qué puedo ayudarte?"
    else:
        saludo = f"Hola {nombre_detectado}, ¿en qué puedo ayudarte?"
elif "No veo nada" in descripcion or "Todavía no he escaneado nada" in descripcion:
    saludo = "Hola, ¿en qué puedo ayudarte?"
else:
    saludo = "Hola. ¿En qué puedo ayudarte?"

print(f"🤖 Ares: {saludo}")
set_hablando(True)
hablar(saludo)
set_hablando(False)

modo_aprendizaje = False
modo_actualizacion = False
modo_reproduccion = False
pregunta_aprendizaje = ""
esperando_pregunta = False
esperando_respuesta = False

import random

# Lista de palabras comunes que no queremos guardar como tema
STOPWORDS = {"me", "podrias", "podrías", "decir", "su", "cual", "cuál", "que", "es", "dime", "la", "el", "un", "una"}

def limpiar_pregunta(pregunta: str) -> str:
    """
    Limpia la pregunta eliminando stopwords para dejar solo el tema.
    """
    palabras = pregunta.lower().split()
    filtradas = [p for p in palabras if p not in STOPWORDS]
    return " ".join(filtradas).strip()


def hilo_reproduccion(cancion, es_autoplay=False):
    global proceso_musica, modo_autoplay_activo, ultima_cancion_solicitada_manual
    global historial_autoplay, modo_playlist, autoplay_permitido
    global playlist_local, playlist_index, playlist_repeat, playlist_lock

    proceso_musica, canal, titulo_real = reproducir_cancion_en_youtube(cancion)
    
    if proceso_musica:
        set_bailando(True)
        if es_autoplay and titulo_real:
            titulo_limpio = titulo_real.lower().strip()
            if titulo_limpio not in historial_autoplay:
                historial_autoplay.append(titulo_limpio)
                print(f"📌 Añadida al historial: {titulo_limpio}")

            print("📜 Historial actualizado:")
            for i, c in enumerate(historial_autoplay, 1):
                print(f"  {i}. {c}")

        # esperamos al proceso (puede ser interrumpido)
        try:
            proceso_musica.wait()
        except Exception as e:
            # si fue matado desde otro hilo, no queremos crash
            print("⚠️ Reproducción interrumpida:", e)

        # siempre dejamos de bailar al terminar/reventar
        set_bailando(False)

        # limpieza de archivo temporal
        time.sleep(1)
        try:
            if os.path.exists("cancion_temp.mp3"):
                os.remove("cancion_temp.mp3")
                print("🧹 Archivo temporal eliminado al finalizar.")
        except Exception as ex:
            print("❌ Error al borrar el archivo temporal al final:", ex)

        proceso_musica = None

        # ---------- manejo de playlist ----------
        if modo_playlist:
            # Si tenemos playlist_local cargada, la usamos (con loop)
            try:
                with playlist_lock:
                    # si alguien vació la lista mientras tanto:
                    if not playlist_local:
                        siguiente_local = None
                    else:
                        # avanzar índice (wrap-around si playlist_repeat=True)
                        playlist_index += 1
                        if playlist_index >= len(playlist_local):
                            if playlist_repeat:
                                playlist_index = 0
                            else:
                                # terminar playlist si no se quiere repetir
                                print("✅ La playlist ha terminado.")
                                set_bailando(False)
                                set_hablando(True)
                                hablar("Tu playlist ha terminado.")
                                
                                set_hablando(False)
                                modo_playlist = False
                                # limpiar estado local
                                playlist_local.clear()
                                playlist_index = 0
                                return

                        siguiente_local = playlist_local[playlist_index]

                # Si conseguimos un siguiente en la playlist local, lanzarlo
                if siguiente_local:
                    print(f"▶️ Playlist (local): reproduciendo {siguiente_local}")
                    threading.Thread(target=hilo_reproduccion, args=(siguiente_local,), daemon=True).start()
                    return

            except Exception as e:
                print("❌ Error manejando playlist_local:", e)

            # Fallback: si no hay playlist_local, usamos la función original de Cerebro
            siguiente = None
            try:
                siguiente = obtener_siguiente_de_playlist()
            except Exception as e:
                print("⚠️ obtener_siguiente_de_playlist falló:", e)

            if siguiente:
                print(f"▶️ Playlist: reproduciendo {siguiente}")
                threading.Thread(target=hilo_reproduccion, args=(siguiente,), daemon=True).start()
            else:
                print("✅ La playlist ha terminado.")
                set_hablando(True)
                hablar("Tu playlist ha terminado.")
                
                set_hablando(False)
                modo_playlist = False  
            return

        # ---------- autoplay normal (ya existente) ----------
        if canal and not es_autoplay and cancion == ultima_cancion_solicitada_manual and autoplay_permitido:
            modo_autoplay_activo = True
            print(f"🔁 Activando autoplay con música de: {canal}")
            nueva_busqueda = f"musica de {canal}"
            threading.Thread(target=hilo_reproduccion, args=(nueva_busqueda, True), daemon=True).start()

        elif canal and es_autoplay and modo_autoplay_activo:
            print(f"🔁 Buscando música relacionada sin repetir (canal: {canal})")
            nueva_cancion, nuevo_canal = buscar_canciones_similares(f"musica de {canal}", historial_autoplay)

            if nueva_cancion:
                threading.Thread(target=hilo_reproduccion, args=(nueva_cancion, True), daemon=True).start()
            else:
                print("🚫 No encontré más canciones nuevas para reproducir.")
                modo_autoplay_activo = False

        else:
            modo_autoplay_activo = False

while True:

    from Memoria import limpiar_conectores_tema2, guardar_en_memoria

    entrada = escuchar()
    if not entrada:
        continue

    entrada_lower = entrada.lower().strip()

    if re.match(r"^(ares|arez|aries)[\s,.:]*", entrada_lower):
        entrada_lower = re.sub(r"^(artes|artez|aries)[\s,.:]*", "ares ", entrada_lower)

    if re.fullmatch(r"(ares|arez|arte)[\s,.:]*", entrada_lower):
        ignorado = "¿Qué pregunta deseas hacer?"
        print(ignorado)
        hablar(ignorado)
        
        continue

    if not (modo_aprendizaje or modo_actualizacion or esperando_pregunta or esperando_respuesta or modo_reproduccion) and not re.match(r"^ares[\s,.:]", entrada_lower):
        print("No dijiste mi nombre...")
        continue

    entrada_limpia = (entrada_lower if (modo_aprendizaje or modo_actualizacion or esperando_pregunta or esperando_respuesta)
                    else re.sub(r"^ares[\s,.:]*", "", entrada_lower, count=1).strip())

    if not entrada_limpia:
        print("Ignorado:")
        continue

    if any(palabra in entrada_limpia for palabra in ["quítala", "detente"]) and proceso_musica:
        if proceso_musica.poll() is None:
            modo_autoplay_activo = False  
            autoplay_permitido = False  
            modo_playlist = False
            historial_autoplay.clear() 
            
            with playlist_lock:
                playlist_local.clear()
                playlist_index = 0
  
            try:
                parent = psutil.Process(proceso_musica.pid)
                for child in parent.children(recursive=True):
                    child.kill()
                parent.kill()
                proceso_musica = None
                hablar("He detenido la música.")
                
                set_bailando(False)
            except Exception as e:
                print("❌ No pude detener la música:", e)
        else:
            proceso_musica = None
        continue

    if any(comando in entrada_limpia for comando in ["siguiente", "pon otra", "otra canción", "cambia la canción"]) and proceso_musica:
        try:
            parent = psutil.Process(proceso_musica.pid)
            for child in parent.children(recursive=True):
                child.kill()
            parent.kill()
            proceso_musica = None
            print("🎵 Canción actual detenida. Buscando la siguiente...")
            hablar("Buscando otra canción.")
            

            if historial_autoplay:
                ultima = historial_autoplay[-1]
                from Cerebro import buscar_siguiente_cancion_simple
                nueva_cancion, nuevo_canal = buscar_siguiente_cancion_simple(f"musica de {ultima}", historial_autoplay)
                if nueva_cancion:
                    threading.Thread(target=hilo_reproduccion, args=(nueva_cancion, True), daemon=True).start()
                else:
                    hablar("No encontré más canciones nuevas.")
                    
                    modo_autoplay_activo = False
        except Exception as e:
            print("❌ Error al intentar pasar a la siguiente canción:", e)
        continue
        
    match_reproduccion = re.match(r"ares reproduce (.+)", entrada_lower)
    if match_reproduccion:
        cancion = match_reproduccion.group(1)
        ultima_cancion_solicitada_manual = cancion  
        modo_autoplay_activo = False
        autoplay_permitido = True  

        # Si hay una canción sonando, detenerla
        if proceso_musica:
            try:
                parent = psutil.Process(proceso_musica.pid)
                for child in parent.children(recursive=True):
                    child.kill()
                parent.kill()
                proceso_musica = None
            except Exception as e:
                print("❌ No pude detener la música anterior:", e)

        # Eliminar archivo temporal anterior
        try:
            if os.path.exists("cancion_temp.mp3"):
                os.remove("cancion_temp.mp3")
                print("🗑️ Archivo anterior eliminado.")
        except Exception as e:
            print("❌ Error al eliminar el archivo anterior:", e)

        # Guardar la canción manual en el historial para no repetirla en autoplay
        cancion_limpia = cancion.lower().strip()
        if cancion_limpia not in historial_autoplay:
            historial_autoplay.append(cancion_limpia)
            print(f"📝 Añadida canción manual al historial: {cancion_limpia}")

        # Reproducir la nueva canción
        hablar(f"Reproduciendo {cancion}")
        

        threading.Thread(target=hilo_reproduccion, args=(cancion,), daemon=True).start()
        continue

    if esperando_pregunta:
        pregunta_aprendizaje = entrada_limpia
        hablar("¿Qué quieres que aprenda sobre eso?")
        
        esperando_pregunta = False
        esperando_respuesta = True
        continue

    from Memoria import limpiar_conectores_tema2, guardar_en_memoria

    if esperando_respuesta:
        if entrada_limpia:
            # Procesar el tema para guardarlo igual que 'recuérdalo'
            tema_procesado = limpiar_conectores_tema2(pregunta_aprendizaje)
            resultado = aprender(memoria, entrada_limpia, tema_procesado)
            hablar(resultado)
            
        else:
            hablar("No escuché nada para aprender.")
            
        
        esperando_respuesta = False
        pregunta_aprendizaje = ""
        continue

    if modo_aprendizaje:
        hablar("¿De qué pregunta?")
        
        esperando_pregunta = True
        modo_aprendizaje = False
        continue

    if modo_actualizacion:
        if ultimo_fragmento_memoria:
            resultado = actualizar(memoria, entrada_limpia, ultimo_fragmento_memoria)
        else:
            resultado = "No tengo un dato reciente de memoria para actualizar."
        hablar(resultado)
        
        modo_actualizacion = False
        continue

    if "salir" in entrada_limpia:
    # Detener música si está sonando
        if proceso_musica:
            try:
                if proceso_musica.poll() is None:
                    modo_autoplay_activo = False
                    autoplay_permitido = False
                    modo_playlist = False
                    historial_autoplay.clear()

                    parent = psutil.Process(proceso_musica.pid)
                    for child in parent.children(recursive=True):
                        child.kill()
                    parent.kill()
                    proceso_musica = None
                    print("🎵 Música detenida al salir.")
            except Exception as e:
                print("❌ No pude detener la música al salir:", e)

        # Eliminar cualquier archivo mp3 temporal
        try:
            if os.path.exists("cancion_temp.mp3"):
                os.remove("cancion_temp.mp3")
                print("🗑️ Archivo mp3 eliminado al salir.")
        except Exception as e:
            print("❌ Error al eliminar el archivo mp3 al salir:", e)

        hablar("Chao, fue un placer ayudarte.")
        
        break

    elif "anda" in entrada_limpia:
        hablar("Muchas gracias por dejarme moverme un poco.")
        

    elif "aplaude" in entrada_limpia:
        hablar("¡Yeee! ¿Por qué aplaudimos?")
        

    elif "aprende" in entrada_limpia:
        modo_aprendizaje = True
        hablar("¿De qué pregunta?")
        
        esperando_pregunta = True
        modo_aprendizaje = False

    elif any(comando in entrada_limpia for comando in ["actualiza", "actualizalo", "actualízalo", "actualizar"]):
        hablar("¿Qué debo actualizar?")
        
        modo_actualizacion = True

    elif entrada_limpia in ("recuérdalo", "recuerdalo") and ultima_pregunta and ultima_respuesta_llm:
        # 1) Preferimos el tema extraído de la pregunta reconstruida por 'retoma'
        if ultima_pregunta_reconstruida:
            # ej: "cual es su capital de colombia" -> "capital de colombia"
            tema_aprendido = extraer_tema_para_guardar(ultima_pregunta_reconstruida)
        else:
            # 2) Si no hubo 'retoma', usamos la lógica previa con la última pregunta original
            tema_aprendido = limpiar_conectores_tema2(ultima_pregunta)

        if not tema_aprendido:
            tema_aprendido = "tema"

        resultado = guardar_en_memoria(memoria, tema_aprendido, ultima_respuesta_llm)

        # Evitar reuso accidental
        ultima_pregunta_reconstruida = None

        hablar(resultado)
        

    elif "olvidalo" in entrada_limpia and ultimo_fragmento_memoria:
        resultado = olvidar(memoria, ultimo_fragmento_memoria)
        hablar(resultado)
        
        ultimo_fragmento_memoria = None

    elif "hora" in entrada_limpia:
        import pytz
        from datetime import datetime
        zona_colombia = pytz.timezone("America/Bogota")
        ahora = datetime.now(zona_colombia)
        hora_formateada = ahora.strftime("Son las %I:%M %p")
        print(f"🕒 {hora_formateada}")
        hablar(hora_formateada)

    elif "saluda" in entrada_limpia: 
        print(f"🤖 Ares: {saludo}")
        hablar(saludo)
        
    
    # Qué está viendo
    if "qué ves" in entrada_limpia or "que ves" in entrada_limpia:
        from Vision import que_ve
        descripcion = que_ve()
        hablar(descripcion)
        
        continue

    # Aprender rostro de una persona
    if "reconoce persona" in entrada_limpia:
        nombre = entrada_limpia.replace("reconoce persona", "").strip()

        if not nombre:
            hablar("¿Cómo se llama la persona?")
            
            nombre = escuchar().strip()

        from Vision import ultima_imagen, aprender_rostro

        if ultima_imagen is not None:
            mensaje = aprender_rostro(nombre, ultima_imagen.copy())
            hablar(mensaje)
            
        else:
            hablar("No he podido ver a la persona claramente.")
            

    if ("dedos" in entrada_limpia or 
        "cuantos dedos" in entrada_limpia or 
        "cuántos dedos" in entrada_limpia):
        resp = cuantos_dedos()
        print(f"🤖 Ares: {resp}")
        hablar(resp)
        
        continue

    if entrada_limpia.startswith("agrega "):
        cancion_a_agregar = entrada_limpia.replace("agrega ", "").strip()
        if cancion_a_agregar:
            resultado = agregar_a_playlist(cancion_a_agregar)
            print(resultado)
            hablar(resultado)
            
        continue

    if entrada_limpia.startswith("elimina "):
        cancion_a_quitar = entrada_limpia.replace("elimina ", "").strip()
        if cancion_a_quitar:
            resultado = quitar_de_playlist(cancion_a_quitar)
            print(resultado)
            hablar(resultado)
            
        continue

    if entrada_limpia == "pon mi playlist":
        playlist = cargar_playlist()
        if not playlist:
            hablar("Tu playlist está vacía")
            
        else:
            modo_playlist = True
            # Inicializamos la playlist local y el índice
            with playlist_lock:
                playlist_local = list(playlist)  
                playlist_index = 0
            primera = playlist_local[playlist_index]
            print(f"▶️ Reproduciendo playlist: {primera}")
            threading.Thread(target=hilo_reproduccion, args=(primera,), daemon=True).start()
        continue

    if "reconoce objeto" in entrada_limpia:
        nombre = entrada_limpia.replace("reconoce objeto", "").strip()

        if not nombre:
            hablar("¿Cómo se llama el objeto?")
            
            nombre = escuchar().strip()

        from Vision import ultima_imagen, aprender_objeto

        if ultima_imagen is not None:
            mensaje = aprender_objeto(nombre, fotos_por_objeto=5, delay=2)

            hablar(mensaje)
            
        else:
            hablar("No he podido ver el objeto claramente.")
            

    else:
            # FILTRAR COMANDOS QUE NO SON PREGUNTAS
        comandos_especiales = ["recuérdalo", "olvídalo", "aprende", "actualiza", "actualizalo", "actualízalo", "actualizar", "reproduce",
                            "salir", "aplaude", "anda", "qué ves", "que ves", "reconoce persona", "reconoce objeto", "reconoce", "agrega",
                            "hora", "saluda", "detente", "quítala", "siguiente", "pon otra", "otra canción", "cambia la canción"]

        if any(comando in entrada_limpia for comando in comandos_especiales):
            continue

        if proceso_musica:
            try:
                parent = psutil.Process(proceso_musica.pid)
                for child in parent.children(recursive=True):
                    child.kill()
                parent.kill()
                proceso_musica = None
                print("🎵 Música detenida para atender la nueva pregunta.")
            except Exception as e:
                print("❌ No pude detener la música:", e)
        modo_autoplay_activo = False  
        autoplay_permitido = False 
        modo_playlist = False

        if any(palabra in entrada_limpia for palabra in [
            "cuánto", "cuanto", "resuelve", "resultado", "calcula", "resolver", "deriva", "derivar",
            "integra", "integrar", "raíz", "raiz", "seno", "coseno", "tangente", "elevado", "logaritmo", "="
        ]):
            respuesta_mate = resolver_problema_matematico(entrada_limpia)
            print(f"🧮 ares (math): {respuesta_mate}")
            hablar(respuesta_mate)
            
            continue

        if re.match(r"^[\d\s\+\-\*/\^\(\)\.]+$", entrada_limpia):
            respuesta_mate = resolver_problema_matematico(entrada_limpia)
            print(f"🧮 ares (math): {respuesta_mate}")
            hablar(respuesta_mate)
            
            continue

        responder(entrada_limpia)
