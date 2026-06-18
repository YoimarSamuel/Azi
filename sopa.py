import random

def generar_sopa(palabras, filas, columnas):
    # Crear matriz vacía
    sopa = [[" " for _ in range(columnas)] for _ in range(filas)]

    # Direcciones posibles (horizontal, vertical, diagonal)
    direcciones = [(0,1),(1,0),(1,1),(-1,1)]

    for palabra in palabras:
        colocada = False
        intentos = 0
        while not colocada and intentos < 1000:
            intentos += 1
            dir_f, dir_c = random.choice(direcciones)
            f = random.randint(0, filas-1)
            c = random.randint(0, columnas-1)

            # Verificar si cabe
            if 0 <= f + dir_f*(len(palabra)-1) < filas and 0 <= c + dir_c*(len(palabra)-1) < columnas:
                puede_colocar = True
                for i in range(len(palabra)):
                    if sopa[f + dir_f*i][c + dir_c*i] not in (" ", palabra[i]):
                        puede_colocar = False
                        break

                # Colocar palabra
                if puede_colocar:
                    for i in range(len(palabra)):
                        sopa[f + dir_f*i][c + dir_c*i] = palabra[i]
                    colocada = True

    # Rellenar espacios vacíos con letras aleatorias
    letras = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for f in range(filas):
        for c in range(columnas):
            if sopa[f][c] == " ":
                sopa[f][c] = random.choice(letras)

    return sopa

def imprimir_sopa(sopa):
    for fila in sopa:
        print(" ".join(fila))

# Ejemplo de uso
palabras = ["INTELIGENCIA", "ARTIFICIAL", "ALGORITMO", "DATOS", "RED", "ROBOT", "CODIGO", "CHIP", "SISTEMA", "VOZ"]
sopa = generar_sopa(palabras, 600, 600)  # aquí decides el tamaño (600x600)
imprimir_sopa(sopa)
