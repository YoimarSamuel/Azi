import cv2
import mediapipe as mp
import pyautogui
import math
import speech_recognition as sr
import threading

# ============================
# Inicializamos Mediapipe
# ============================
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.7)

# Obtenemos tamaño de pantalla
screen_w, screen_h = pyautogui.size()
cap = cv2.VideoCapture(0)

# --- Parámetros de control ---
sensitivity = 3.0   # cuanto más alto, menos debes mover la mano
alpha = 0.2         # suavizado (0.1 = muy suave, 0.5 = más rápido)
dead_zone = 0.01    # zona muerta en coordenadas normalizadas

prev = [None, None]

# ============================
# Reconocimiento de voz
# ============================
recognizer = sr.Recognizer()
mic = sr.Microphone()

def procesar_audio(recognizer, audio):
    """Callback que se llama cada vez que detecta voz"""
    try:
        texto = recognizer.recognize_google(audio, language="es-ES").lower()
        print("👉 Escuchado:", texto)

        if texto.startswith("escribe"):
            mensaje = texto.replace("escribe", "", 1).strip()
            if mensaje:
                print("✍️ Escribiendo:", mensaje)
                pyautogui.typewrite(mensaje)

    except sr.UnknownValueError:
        print("⚠️ No entendí lo que dijiste")
    except sr.RequestError as e:
        print(f"⚠️ Error en el servicio de reconocimiento: {e}")

def iniciar_escucha_continua():
    """Lanza el micrófono en segundo plano"""
    with mic as source:
        recognizer.adjust_for_ambient_noise(source)
    stop_listening = recognizer.listen_in_background(mic, procesar_audio)
    return stop_listening

# Iniciar escucha continua en un hilo aparte
threading.Thread(target=iniciar_escucha_continua, daemon=True).start()

# ============================
# Detección de gesto
# ============================
def detectar_gesto(landmarks):
    """Detecta si la mano está en puño o palma abierta"""
    dedos_ext = 0
    tips = [8, 12, 16, 20]  # puntas de los dedos

    for tip in tips:
        if landmarks[tip].y < landmarks[tip - 2].y:  # dedo extendido
            dedos_ext += 1

    if dedos_ext == 0:
        return "puño"
    elif dedos_ext == 4:
        return "palma"
    return "otro"

# ============================
# Loop principal
# ============================
while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame = cv2.flip(frame, 1)  # espejo
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb)

    if results.multi_hand_landmarks:
        for hand_landmarks, handedness in zip(results.multi_hand_landmarks, results.multi_handedness):
            if handedness.classification[0].label == "Right":
                # Coordenadas normalizadas [0..1]
                x = hand_landmarks.landmark[9].x
                y = hand_landmarks.landmark[9].y

                # Diferencia respecto al centro de la cámara
                dx = (x - 0.5) * sensitivity
                dy = (y - 0.5) * sensitivity

                target_x = int((0.5 + dx) * screen_w)
                target_y = int((0.5 + dy) * screen_h)
                target_x = min(max(target_x, 0), screen_w - 1)
                target_y = min(max(target_y, 0), screen_h - 1)

                if prev[0] is None or prev[1] is None:
                    prev[0], prev[1] = target_x, target_y

                # Suavizado
                mouse_x = int((1 - alpha) * prev[0] + alpha * target_x)
                mouse_y = int((1 - alpha) * prev[1] + alpha * target_y)

                # Movimiento del mouse
                dx_px = mouse_x - prev[0]
                dy_px = mouse_y - prev[1]
                if math.hypot(dx_px, dy_px) > 1:
                    pyautogui.moveTo(mouse_x, mouse_y)

                prev[0], prev[1] = mouse_x, mouse_y

                # Gesto
                gesto = detectar_gesto(hand_landmarks.landmark)
                if gesto == "puño":
                    pyautogui.click(button="left")
                elif gesto == "palma":
                    pyautogui.click(button="right")

            mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

    cv2.imshow("Control con la mano", frame)
    if cv2.waitKey(1) & 0xFF == 27:  # ESC para salir
        break

cap.release()
cv2.destroyAllWindows()
