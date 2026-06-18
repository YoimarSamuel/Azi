from TTS.api import TTS
import sounddevice as sd
from num2words import num2words
import re

tts = TTS("tts_models/es/css10/vits")

def convertir_numeros_a_palabras(texto: str) -> str:

    def reemplazo(match):
        numero = int(match.group())
        return num2words(numero, lang="es")
    
    return re.sub(r"\d+", reemplazo, texto)

def hablar(texto: str):

    try:

        texto_convertido = convertir_numeros_a_palabras(texto)
        print("📝 Texto convertido:", texto_convertido)

        audio = tts.tts(text=texto_convertido)
        sample_rate = tts.synthesizer.output_sample_rate

        sd.play(audio, samplerate=sample_rate)
        sd.wait()

    except Exception as e:
        print(f"Error al hablar: {e}")
