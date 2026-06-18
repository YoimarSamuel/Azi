import cv2
import threading
import time
import os
import json
import math
import uuid
import face_recognition
from ultralytics import YOLO
from deep_translator import GoogleTranslator
import numpy as np
import mediapipe as mp
import pyttsx3

try:
    tts_engine = pyttsx3.init()
    tts_engine.setProperty('rate', 150)
    tts_engine.setProperty('volume', 1.0)
except Exception:
    tts_engine = None

def hablar(texto:str): 
    try: 
        if tts_engine: 
           tts_engine.say(texto) 
           tts_engine.runAndWait() 
    except Exception as e: 
        print("⚠️ Error en TTS:", e)

mp_manos = mp.solutions.hands
mp_dibujo = mp.solutions.drawing_utils

ultima_imagen = None
descripcion_actual = "Todavía no he escaneado nada."
camara_activa = True
traductor = GoogleTranslator(source='en', target='es')


modelo = YOLO("yolov8n.pt")
dedos_detectados_actual = []

DIR_ROSTROS = "rostros_aprendidos"
DIR_OBJETOS_APRENDIDOS = "objetos_aprendidos"
OBJETOS_JSON = "objetos_aprendidos.json"

os.makedirs(DIR_ROSTROS, exist_ok=True)
os.makedirs(DIR_OBJETOS_APRENDIDOS, exist_ok=True)

# ======================== PERSISTENCIA ========================
def cargar_rostros(directorio=DIR_ROSTROS):
    conocidos, nombres = [], []
    if not os.path.exists(directorio):
        return conocidos, nombres
    for archivo in os.listdir(directorio):
        ruta = os.path.join(directorio, archivo)
        if os.path.isfile(ruta):
            try:
                imagen = face_recognition.load_image_file(ruta)
                codigos = face_recognition.face_encodings(imagen)
                if codigos:
                    conocidos.append(codigos[0])
                    nombres.append(os.path.splitext(archivo)[0])
            except Exception as e:
                print("⚠️ Error cargando rostro", ruta, e)
    return conocidos, nombres


def cargar_objetos():
    if os.path.exists(OBJETOS_JSON):
        try:
            with open(OBJETOS_JSON, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print("⚠️ Error leyendo objetos:", e)
            return {}
    return {}


def guardar_objetos(data):
    try:
        with open(OBJETOS_JSON, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("⚠️ Error guardando objetos:", e)


rostros_conocidos, nombres_rostros = cargar_rostros()
objetos_aprendidos = cargar_objetos()

# ======================== UTILIDADES ========================
def traducir(palabra:str) -> str:
    try:
        return traductor.translate(palabra).lower()
    except Exception:
        return palabra.lower()


def calcular_histograma(imagen):
    if imagen is None or imagen.size == 0:
        return None
    hsv = cv2.cvtColor(imagen, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [50, 60], [0, 180, 0, 256])
    cv2.normalize(hist, hist)
    return hist.flatten().tolist()


def hu_moments(imagen):
    try:
        gray = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5,5), 0)
        _, th = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY+cv2.THRESH_OTSU)
        cnts, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            return [0.0]*7, [], 0.0, 0.0
        cnt = max(cnts, key=cv2.contourArea)
        moments = cv2.moments(cnt)
        hu = cv2.HuMoments(moments).flatten()
        # Escala log para estabilidad
        hu = [ -1*math.copysign(1.0, h)*math.log10(abs(h)+1e-12) for h in hu ]
        epsilon = 0.02 * cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, epsilon, True)
        vertices = approx.reshape(-1, 2).tolist()
        area = float(cv2.contourArea(cnt))
        perim = float(cv2.arcLength(cnt, True))
        return hu, vertices, area, perim
    except Exception:
        return [0.0]*7, [], 0.0, 0.0


def orb_descriptores(imagen):
    try:
        gray = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
        orb = cv2.ORB_create(nfeatures=500)
        kp, des = orb.detectAndCompute(gray, None)
        if des is None:
            return []
        des = des[:300]
        return des.tolist()
    except Exception:
        return []


def comparar_histogramas(h1, h2):
    try:
        a = np.array(h1, dtype='float32')
        b = np.array(h2, dtype='float32')
        return float(cv2.compareHist(a, b, cv2.HISTCMP_CORREL))
    except Exception:
        return -1.0


def comparar_hu(hu1, hu2):
    try:
        a = np.array(hu1, dtype='float32')
        b = np.array(hu2, dtype='float32')
        d = float(np.linalg.norm(a-b))
        return 1.0 / (1.0 + d)
    except Exception:
        return 0.0


def contar_dedos(hand_landmarks, handedness_label=None):
    tips = [4, 8, 12, 16, 20]
    dedos = 0
    try:
        thumb_tip = hand_landmarks.landmark[4]
        thumb_ip = hand_landmarks.landmark[3]
        if handedness_label and handedness_label.lower().startswith('right'):
            if thumb_tip.x > thumb_ip.x: dedos += 1
        else:
            if thumb_tip.x < thumb_ip.x: dedos += 1
        for idx in tips[1:]:
            tip = hand_landmarks.landmark[idx]
            pip = hand_landmarks.landmark[idx - 2]
            if tip.y < pip.y: dedos += 1
    except Exception:
        return 0
    return dedos


def describir_objetos(objetos, personas):
    partes = []
    if personas:
        partes.append(", ".join([f"a {p}" for p in personas]))
    if objetos:
        descripciones = []
        for obj in objetos:
            articulo = "una" if obj.endswith("a") else "un"
            descripciones.append(f"{articulo} {obj}")
        partes.append(", ".join(descripciones))
    return "Veo " + " y ".join(partes) + "." if partes else "No veo nada."


def bbox_intersection_over_union(a, b):
    # a, b = (x1,y1,x2,y2)
    xA = max(a[0], b[0]); yA = max(a[1], b[1])
    xB = min(a[2], b[2]); yB = min(a[3], b[3])
    inter = max(0, xB-xA) * max(0, yB-yA)
    if inter == 0:
        return 0.0
    areaA = max(0, a[2]-a[0]) * max(0, a[3]-a[1])
    areaB = max(0, b[2]-b[0]) * max(0, b[3]-b[1])
    union = areaA + areaB - inter
    if union <= 0:
        return 0.0
    return inter/union


def hand_bbox_from_landmarks(hand_landmarks, w, h):
    xs = [int(l.x*w) for l in hand_landmarks.landmark]
    ys = [int(l.y*h) for l in hand_landmarks.landmark]
    return [min(xs), min(ys), max(xs), max(ys)]


def draw_grid(frame, rows=3, cols=3, highlight=None, color=(0,0,255)):
    h, w = frame.shape[:2]
    dy = h // rows
    dx = w // cols

    for r in range(1, rows):
        cv2.line(frame, (0, r*dy), (w, r*dy), (50,50,50), 1)
    for c in range(1, cols):
        cv2.line(frame, (c*dx, 0), (c*dx, h), (50,50,50), 1)
    if highlight is not None:
        x1, y1, x2, y2 = highlight
        cx = (x1+x2)//2; cy = (y1+y2)//2
        cell_x = cx // dx; cell_y = cy // dy
        hx1, hy1 = cell_x*dx, cell_y*dy
        hx2, hy2 = min(w-1, (cell_x+1)*dx), min(h-1, (cell_y+1)*dy)
        cv2.rectangle(frame, (hx1, hy1), (hx2, hy2), color, 2)

# ======================== MATCHING OBJETOS ========================
BF = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)


def puntuar_objeto(recorte, datos_guardados):
    """Devuelve score [0..1] mayor es mejor, usando hist, hu y ORB."""

    h_curr = calcular_histograma(recorte)
    s_hist = 0.0
    if h_curr and datos_guardados.get('hists'):
        scores = [comparar_histogramas(h_curr, h) for h in datos_guardados['hists']]
        s_hist = max(scores)  
        s_hist = max(0.0, min(1.0, (s_hist+1)/2)) 

    hu_curr, _, _, _ = hu_moments(recorte)
    s_hu = 0.0
    if datos_guardados.get('hu'):
        scores_hu = [comparar_hu(hu_curr, h) for h in datos_guardados['hu']]
        s_hu = max(scores_hu)

    s_orb = 0.0
    des_curr = orb_descriptores(recorte)
    if des_curr and datos_guardados.get('des'):

        best = 0
        for des_ref in datos_guardados['des']:
            try:
                matches = BF.match(np.array(des_curr, dtype=np.uint8), np.array(des_ref, dtype=np.uint8))
                matches = sorted(matches, key=lambda m: m.distance)
                if matches:

                    dists = [m.distance for m in matches[:50]]
                    score = 1.0 - (sum(dists)/len(dists))/100.0
                    best = max(best, score)
            except Exception:
                continue
        s_orb = max(0.0, min(1.0, best))

    score_final = 0.45*s_hist + 0.4*s_orb + 0.15*s_hu
    return float(max(0.0, min(1.0, score_final)))


# ======================== ESTADO POR FRAME ========================
# Seguimiento simple por proximidad de centroides para saber si estaba en mano y luego lo soltó

objetos_estado = {} 
frame_idx = 0


def asociar_bboxes(prev, curr, max_dist=80):
    """Asocia bboxes por distancia de centroides."""
    asignaciones = {}
    usados = set()
    for oid, odata in prev.items():
        cx, cy = odata['centroid']
        best = None
        bestd = 1e9
        for i,(x1,y1,x2,y2) in enumerate(curr):
            if i in usados: continue
            cxi, cyi = (x1+x2)//2, (y1+y2)//2
            d = math.hypot(cx-cxi, cy-cyi)
            if d < bestd:
                bestd = d; best = i
        if best is not None and bestd <= max_dist:
            asignaciones[oid] = best
            usados.add(best)
    # crear nuevos ids para los no asignados
    nuevos = [i for i in range(len(curr)) if i not in usados]
    return asignaciones, nuevos

# ======================== LOOP PRINCIPAL ========================

def escanear_entorno():
    global descripcion_actual, rostros_conocidos, nombres_rostros, ultima_imagen
    global dedos_detectados_actual, objetos_estado, frame_idx

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        descripcion_actual = "No pude abrir la cámara."
        print(descripcion_actual)
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    with mp_manos.Hands(static_image_mode=False, max_num_hands=2, min_detection_confidence=0.5) as hands:
        while camara_activa:
            ret, frame = cap.read()
            if not ret:
                descripcion_actual = "No estoy recibiendo imagen."
                time.sleep(0.1)
                continue

            frame_idx += 1
            ultima_imagen = frame.copy()
            h, w = frame.shape[:2]

            objetos_detectados = []  
            personas = []
            hand_bboxes = []

            # -------- YOLO OBJETOS --------
            try:
                resultados = modelo.predict(frame, imgsz=320, conf=0.4, verbose=False)
                for r in resultados:
                    for box in r.boxes:
                        try:
                            clase = int(box.cls[0])
                            nombre_yolo = modelo.names.get(clase, str(clase)).lower()
                        except:
                            nombre_yolo = "objeto"

                        if "person" in nombre_yolo:
                            continue

                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        x1, y1 = max(0, x1), max(0, y1)
                        x2, y2 = min(w-1, x2), min(h-1, y2)
                        if x2 <= x1 or y2 <= y1:
                            continue

                        recorte = frame[y1:y2, x1:x2]

                        # Matching contra objetos aprendidos
                        mejor_label = None
                        mejor_score = 0.0
                        for label, datos in objetos_aprendidos.items():
                            try:
                                score = puntuar_objeto(recorte, datos)
                            except Exception:
                                score = 0.0
                            if score > mejor_score:
                                mejor_score, mejor_label = score, label

                        UMBRAL_RECONOCIMIENTO = 0.52  # ajustable | recomendable: 0.60
                        desconocido = True
                        nombre_final = traducir(nombre_yolo)

                        if mejor_label and mejor_score >= UMBRAL_RECONOCIMIENTO:
                            desconocido = False
                            nombre_final = mejor_label

                        objetos_detectados.append(((x1,y1,x2,y2), nombre_final, mejor_score, desconocido))
            except Exception as e:
                print("⚠️ Error en YOLO:", e)

            # -------- RECONOCIMIENTO FACIAL --------
            try:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                ubicaciones = face_recognition.face_locations(rgb)
                codigos = face_recognition.face_encodings(rgb, ubicaciones)

                for (top, right, bottom, left), encoding in zip(ubicaciones, codigos):
                    nombre = "Desconocido"
                    if rostros_conocidos:
                        coincidencias = face_recognition.compare_faces(rostros_conocidos, encoding, tolerance=0.45)
                        if True in coincidencias:
                            idx = coincidencias.index(True)
                            nombre = nombres_rostros[idx]
                    personas.append(nombre)
                    cv2.rectangle(frame, (left, top), (right, bottom), (255,0,0), 2)
                    cv2.putText(frame, nombre, (left, top-10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255,0,0),2)
            except Exception as e:
                print("⚠️ Error en face_recognition:", e)

            # -------- MANOS --------
            manos_detectadas = []
            try:
                rgb_for_hands = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                resultado_manos = hands.process(rgb_for_hands)
                if resultado_manos and resultado_manos.multi_hand_landmarks:
                    for idx, hand_landmarks in enumerate(resultado_manos.multi_hand_landmarks):
                        handedness_label = None
                        try:
                            if resultado_manos.multi_handedness:
                                handedness_label = resultado_manos.multi_handedness[idx].classification[0].label
                        except:
                            handedness_label = None
                        dedos = contar_dedos(hand_landmarks, handedness_label)
                        manos_detectadas.append(dedos)
                        mp_dibujo.draw_landmarks(frame, hand_landmarks, mp_manos.HAND_CONNECTIONS)
                        hand_bboxes.append(hand_bbox_from_landmarks(hand_landmarks, w, h))
            except Exception as e:
                print("⚠️ Error en Mediapipe manos:", e)

            dedos_detectados_actual = manos_detectadas

            # -------- DIBUJO + ESTADO EN-MANO / DESCONOCIDOS --------
            # Asociar objetos con estado previo
            prev_estado = objetos_estado.copy()
            prev_ids = list(prev_estado.keys())
            curr_bboxes = [o[0] for o in objetos_detectados]
            asign, nuevos = asociar_bboxes(prev_estado, curr_bboxes)

            usados_ids = set()
            # Actualizar asignados
            for oid, idx_bbox in asign.items():
                x1,y1,x2,y2 = curr_bboxes[idx_bbox]
                c = ((x1+x2)//2, (y1+y2)//2)
                objetos_estado[oid]['centroid'] = c
                objetos_estado[oid]['last'] = frame_idx
                label = objetos_detectados[idx_bbox][1]
                objetos_estado[oid]['label'] = label
                usados_ids.add(oid)

            # Crear nuevos
            for idx_bbox in nuevos:
                x1,y1,x2,y2 = curr_bboxes[idx_bbox]
                c = ((x1+x2)//2, (y1+y2)//2)
                oid = str(uuid.uuid4())[:8]
                objetos_estado[oid] = {'centroid': c, 'in_hand': False, 'label': objetos_detectados[idx_bbox][1], 'last': frame_idx}
                usados_ids.add(oid)

            # Marcar "en mano" si iou con alguna mano
            for oid in usados_ids:

                cx, cy = objetos_estado[oid]['centroid']

                best_i = None; best_d = 1e9
                for i,(x1,y1,x2,y2) in enumerate(curr_bboxes):
                    cxi, cyi = (x1+x2)//2, (y1+y2)//2
                    d = math.hypot(cx-cxi, cy-cyi)
                    if d < best_d: best_d, best_i = d, i
                if best_i is None: continue
                obb = curr_bboxes[best_i]
                in_hand_now = False
                for hb in hand_bboxes:
                    if bbox_intersection_over_union(obb, hb) > 0.10:  
                        in_hand_now = True
                        break

                if objetos_estado[oid]['in_hand'] and not in_hand_now:
                    pass
                objetos_estado[oid]['in_hand'] = in_hand_now

            descripcion_list = []
            for (bbox, nombre, score, desconocido) in objetos_detectados:
                x1,y1,x2,y2 = bbox
                color = (0,255,0) if not desconocido else (0,0,255)
                cv2.rectangle(frame, (x1,y1), (x2,y2), color, 2)
                etiqueta = f"{nombre}" if not desconocido else "Objeto desconocido"
                if not desconocido:
                    etiqueta += f" ({score:.2f})"
                cv2.putText(frame, etiqueta, (x1, max(20, y1-8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

                if desconocido:
                    draw_grid(frame, 3, 3, highlight=bbox, color=(0,0,255))
                descripcion_list.append(nombre)

            descripcion_actual = describir_objetos(descripcion_list, personas)
            if manos_detectadas:
                descripcion_actual += " También veo manos mostrando " + \
                    ", ".join([f"{d} dedos" for d in manos_detectadas]) + "."

            try:
                cv2.imshow("Visión de Ares", frame)
            except Exception:
                pass

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

            time.sleep(0.03)

    cap.release()
    try:
        cv2.destroyAllWindows()
    except Exception:
        pass
    descripcion_actual = "Cámara apagada."

# ======================== API PÚBLICA ========================

def que_ve():
    return descripcion_actual


def iniciar_vision():
    hilo = threading.Thread(target=escanear_entorno, daemon=True)
    hilo.start()


def detener_vision():
    global camara_activa
    camara_activa = False


def aprender_rostro(nombre, frame_actual):
    global rostros_conocidos, nombres_rostros
    if frame_actual is None:
        return "No tengo imagen para aprender el rostro."
    ruta = os.path.join(DIR_ROSTROS, f"{nombre}.jpg")
    cv2.imwrite(ruta, frame_actual)
    rostros_conocidos, nombres_rostros = cargar_rostros()
    return f"He aprendido cómo se ve {nombre}."

# ======================== APRENDIZAJE DE OBJETO ========================

def aprender_objeto_multifotos(nombre, frame_inicial=None, fotos_por_objeto=5, delay=2):
    """
    Aprende un objeto tomando varias fotos desde distintos ángulos y guarda
   :
      - histogramas HSV
      - momentos de Hu + vértices aproximados + geometría (área, perímetro, aspect ratio)
      - descriptores ORB
      - recortes (ROI) por foto
    """
    global objetos_aprendidos, ultima_imagen

    if frame_inicial is None:
        if ultima_imagen is None:
            return "No tengo imagen para aprender el objeto."
        frame_inicial = ultima_imagen

    ruta_objeto = os.path.join(DIR_OBJETOS_APRENDIDOS, nombre)
    os.makedirs(ruta_objeto, exist_ok=True)

    hists, hus, dess, fotos_guardadas = [], [], [], []
    geom_areas, geom_perims, geom_aspects = [], [], []
    vertices_rep = []

    for i in range(fotos_por_objeto):
        frame_actual = ultima_imagen.copy() if ultima_imagen is not None else frame_inicial

        if i > 0:
            msg = f"Movamos el objeto para otra toma ({i+1}/{fotos_por_objeto})"
            print(msg)
            hablar(msg)
            time.sleep(delay)

        resultados = modelo.predict(frame_actual, imgsz=320, conf=0.4, verbose=False)
        recorte = None
        for r in resultados:
            for box in r.boxes:
                clase = int(box.cls[0])
                if modelo.names.get(clase, "").lower() == "person":
                    continue
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                h, w = frame_actual.shape[:2]
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w-1, x2), min(h-1, y2)
                if x2 <= x1 or y2 <= y1:
                    continue
                recorte = frame_actual[y1:y2, x1:x2]
                break
            if recorte is not None:
                break

        if recorte is None:
            return f"No pude detectar el objeto '{nombre}' en la foto {i+1}."

        # Guardar recorte
        foto_path = os.path.join(ruta_objeto, f"{i+1}.jpg")
        cv2.imwrite(foto_path, recorte)
        fotos_guardadas.append(foto_path)

        # Descriptores
        hst = calcular_histograma(recorte)
        if hst is not None:
            hists.append(hst)

        hu, verts, area, perim = hu_moments(recorte)
        hus.append(hu)
        if verts and not vertices_rep:
            vertices_rep = verts  # primera captura con buenos contornos
        if area > 0 and perim > 0:
            geom_areas.append(area)
            geom_perims.append(perim)
            aspect = (recorte.shape[1] / max(1, recorte.shape[0]))
            geom_aspects.append(float(aspect))

        des = orb_descriptores(recorte)
        if des:
            # limitar para no inflar JSON
            dess.append(des[:300])

        time.sleep(0.3)

    if not hists:
        return "No se pudo calcular información suficiente del objeto."

    # Agregar/actualizar base
    objetos_aprendidos[nombre] = {
        'hists': hists,
        'hu': hus,
        'des': dess,
        'geom': {
            'area': float(np.mean(geom_areas)) if geom_areas else 0.0,
            'perim': float(np.mean(geom_perims)) if geom_perims else 0.0,
            'aspect': float(np.mean(geom_aspects)) if geom_aspects else 0.0,
        },
        'vertices': vertices_rep,
        'fotos': fotos_guardadas
    }

    guardar_objetos(objetos_aprendidos)
    return f"He aprendido '{nombre}' con {len(fotos_guardadas)} fotos y descriptores."


# Alias para compatibilidad
aprender_objeto = aprender_objeto_multifotos

# ======================== DEDOS ========================

def cuantos_dedos():
    global dedos_detectados_actual
    if not dedos_detectados_actual:
        return "No veo ninguna mano ahora."
    if len(dedos_detectados_actual) == 1:
        return f"Veo {dedos_detectados_actual[0]} dedos."
    else:
        return " ".join([f"mano {i+1} con {d} dedos" for i, d in enumerate(dedos_detectados_actual)])
