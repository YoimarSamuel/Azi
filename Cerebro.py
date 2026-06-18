import requests
from bs4 import BeautifulSoup
import yt_dlp
import subprocess
import os
import time
from Memoria import limpiar_texto

def limpiar_texto(texto):
    import re
    texto = texto.lower().strip()
    texto = re.sub(r"[^\w\s]", "", texto) 
    texto = re.sub(r"\s+", " ", texto) 
    return texto

def buscar_en_web(pregunta):
    query = pregunta.replace(" ", "+")
    url = f"https://html.duckduckgo.com/html/?q={query}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        res = requests.get(url, headers=headers, timeout=5)
        soup = BeautifulSoup(res.text, 'html.parser')
        resultados = soup.find_all("a", class_="result__a", limit=2)
        texto = ""
        for r in resultados:
            texto += r.get_text() + ". "
        return texto.strip() or "No encontré resultados útiles en la web."
    except Exception as e:
        return f"Error al buscar en la web: {str(e)}"

def esperar_liberacion_archivo(path, intentos=10, espera=0.5):
    for _ in range(intentos):
        try:
            with open(path, "rb"):
                return True
        except Exception:
            time.sleep(espera)
    return False

def reproducir_cancion_en_youtube(nombre_cancion):
    print(f"🎵 Buscando: {nombre_cancion}")
    query = f"ytsearch1:{nombre_cancion}"
    output_path = "cancion_temp.mp3"

    if os.path.exists(output_path):
        if esperar_liberacion_archivo(output_path):
            try:
                os.remove(output_path)
                print("🗑️ Archivo temporal eliminado.")
            except Exception as e:
                print(f"❌ Error al eliminar archivo: {e}")
        else:
            print("⏳ No se pudo liberar el archivo, se usará el existente.")

    ydl_opts = {
        'format': 'bestaudio[ext=m4a]/bestaudio/best',
        'quiet': True,
        'noplaylist': True,
        'outtmpl': 'cancion_temp.%(ext)s',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'user_agent': 'Mozilla/5.0',
        'retries': 3,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(query, download=True)
            if 'entries' in info:
                info = info['entries'][0]

            canal = info.get('uploader', None)
            titulo = info.get('title', nombre_cancion)

            print(f"▶️ Reproduciendo: {titulo} del canal {canal}")

        if os.path.exists(output_path) and os.path.getsize(output_path) > 10000:
            proceso = subprocess.Popen(['ffplay', '-nodisp', '-autoexit', output_path],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return proceso, canal, titulo
        else:
            print("❌ El archivo descargado está vacío o no existe.")
    except Exception as e:
        print("❌ Error al reproducir:", e)

    return None, None, None

def buscar_canciones_similares(titulo_base, historial):
    query = f"ytsearch10:{titulo_base} música"
    try:
        with yt_dlp.YoutubeDL({
            'quiet': True,
            'format': 'bestaudio[ext=m4a]/bestaudio/best',
            'noplaylist': True,
            'user_agent': 'Mozilla/5.0'
        }) as ydl:
            resultados = ydl.extract_info(query, download=False)
            if 'entries' not in resultados:
                return None, None

            for entrada in resultados['entries']:
                titulo = entrada.get('title', '').strip()
                canal = entrada.get('uploader', 'desconocido')

                titulo_limpio = limpiar_texto(titulo)
                canal_limpio = limpiar_texto(canal)

                if any(
                    titulo_limpio in limpiar_texto(hist) or canal_limpio in limpiar_texto(hist)
                    for hist in historial
                ):
                    continue  

                print(f"🎧 Intentando con: {titulo} del canal {canal}")

                proceso, canal_validado, titulo_validado = reproducir_cancion_en_youtube(titulo)
                if proceso:
                    return titulo_validado, canal_validado
                else:
                    print(f"❌ Falló la reproducción de '{titulo}' - intentando con otra canción...")

            print("❌ No encontré canciones nuevas que funcionen.")
    except Exception as e:
        print("❌ Error buscando similares:", e)

    return None, None

def buscar_siguiente_cancion_simple(titulo_base, historial):
    query = f"ytsearch10:{titulo_base}"
    try:
        with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
            resultados = ydl.extract_info(query, download=False)
            if 'entries' not in resultados:
                return None, None
            for entrada in resultados['entries']:
                titulo = entrada.get('title', '').lower().strip()
                if not titulo or titulo in historial:
                    continue
                canal = entrada.get('uploader', 'desconocido')
                return titulo, canal
    except Exception as e:
        print("❌ Error en búsqueda simple:", e)
    return None, None

import json
import os

PLAYLIST_FILE = "playlist.json"

def cargar_playlist():
    if not os.path.exists(PLAYLIST_FILE):
        return []
    try:
        with open(PLAYLIST_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def guardar_playlist(playlist):
    with open(PLAYLIST_FILE, "w", encoding="utf-8") as f:
        json.dump(playlist, f, indent=2, ensure_ascii=False)

def agregar_a_playlist(cancion):
    playlist = cargar_playlist()
    playlist.append(cancion)
    guardar_playlist(playlist)
    return f"'{cancion}' fue añadida a la playlist."

def quitar_de_playlist(cancion):
    playlist = cargar_playlist()
    filtrada = [c for c in playlist if c.lower().strip() != cancion.lower().strip()]
    if len(filtrada) == len(playlist):
        return f"⚠️ No encontré '{cancion}' en la playlist."
    guardar_playlist(filtrada)
    return f"🗑️ '{cancion}' fue eliminada de la playlist."

PLAYLIST_FILE = "playlist.json"
PROGRESO_FILE = "playlist_pos.txt"  

def obtener_siguiente_de_playlist():
    playlist = cargar_playlist()
    if not playlist:
        return None, "⚠️ La playlist está vacía."

    pos = 0
    if os.path.exists(PROGRESO_FILE):
        try:
            with open(PROGRESO_FILE, "r") as f:
                pos = int(f.read().strip())
        except:
            pos = 0

    if pos >= len(playlist):
        # 🔁 Reinicia al principio en lugar de parar
        pos = 0

    siguiente = playlist[pos]

    # Guardar avance
    with open(PROGRESO_FILE, "w") as f:
        f.write(str(pos + 1))

    return siguiente, None

