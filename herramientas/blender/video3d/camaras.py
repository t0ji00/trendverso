"""CÁMARAS DE CINE con nombre. Cada función devuelve cam(s), lista para devolverla en una @toma. No toca el motor.
Uso:  from camaras import *      cam = acerca(t0, t1, cara)
t0, t1 = segundos de la toma · cara = punto que se mira (la cara de alguien de pie está cerca de z 1.68) · «desde» = dirección (x, y, z) en la que está la cámara, vista desde ese punto

  fija          quieta, con respiración mínima                     acerca      acercamiento lento: tensión, decisión
  aleja         empieza en la cara y descubre el lugar             orbita      giro alrededor: confrontación, triunfo
  sigue         acompaña a quien camina, con un poco de retraso    grua        sube o baja con un arco: llegada, final
  vertigo       el fondo se estira y la cara no cambia: revelación cambia_foco pasa la nitidez de una persona a otra
  sobre_hombro  conversación, un lado cada vez                     contrapicado / picado   desde abajo (poder) / desde arriba (vulnerable)
  recorrido     la cámara camina por el lugar y lo descubre: al presentar un sitio, 3 a 5 s, una o dos veces por video
Las distancias de fábrica dan un PLANO ABIERTO: la persona casi completa (cerca de la mitad del alto) y el lugar alrededor. Para la emoción clave o el gancho pide el primer plano: d=2.2, L=35
Capas que se ponen encima:  en_mano(cam)  inclina(cam, a, b)  barre(cam, t0, t1, dx)
Antes de dibujar:  revisa_cam(cam, t0, t1, {"ella": cara_ella})  avisa si una cabeza se corta, queda diminuta o la cámara baja del suelo"""
from movimiento import *

ALTO, ANCHO = 12., 6.75                 # media altura y medio ancho del cuadro (mm) para 9:16 con sensor de 24
CABEZA = .24                            # radio de la cabeza con pelo
def _cam(q, m, L, f=None, fs=4., gi=0): q, m = V(q), V(m); return (q, m, L, f or (q - m).length, fs, gi)
def _p(x, s): return V(x(s) if callable(x) else x)
def _dir(d): return V(d).normalized()
def cerca_min(L, aire=1.35): """distancia mínima para que quepa una cabeza con aire a los lados"""; return CABEZA * aire * L / ANCHO
def lejos_max(L, parte=.33): """distancia máxima para que una persona de pie ocupe al menos esa parte del alto"""; return 1.86 / parte * L / (2 * ALTO)
def ritmo(s, t0, t1, asienta=.25):
    """avance de 0 a 1: ya viene en marcha al cortar y se posa en la última parte; asienta=0 es velocidad constante"""
    u = lim((s - t0) / max(1e-6, t1 - t0)); a = lim(asienta, 0, .9)
    if not a: return u
    v = 1 / (1 - a / 2); return v * u if u < 1 - a else v * (1 - a) + v * ((u - 1 + a) - (u - 1 + a) ** 2 / (2 * a))
def _baja(d, L): """en un plano abierto la mira baja, para que se vean los pies y no sobre techo o cielo"""; return min(.55, max(0., 2 * ALTO * d / L - 2.) * .20)
def fija(cara, desde=(.35, -1, .02), d=4.6, L=28, fs=4., k=0): return lambda s: _cam(_p(cara, s) + _dir(desde) * max(d, cerca_min(L)) + vivo(s, k, .004), _p(cara, s) - V((0, 0, _baja(d, L))), L, d, fs)
def acerca(t0, t1, cara, desde=(.30, -1, .03), d0=5.6, d1=3.8, L=28, fs=4., baja=.0, asienta=.3):
    """baja = metros que la mira empieza por debajo de la cara (para arrancar con el cuerpo)"""
    d1 = max(d1, cerca_min(L))
    def cam(s): u = ritmo(s, t0, t1, asienta); d = d0 + (d1 - d0) * u; m = _p(cara, s) - V((0, 0, baja * (1 - u))); return _cam(m + _dir(desde) * d + vivo(s, 0, .003), m - V((0, 0, _baja(d, L))), L, d, fs)
    return cam
def aleja(t0, t1, cara, desde=(-.25, -1, .10), d0=3.0, d1=6.4, L=28, fs=4., sube=.35, abre=0., grande=False):
    """termina con la persona todavía legible; grande=True permite dejarla pequeña (final, soledad)"""
    d0 = max(d0, cerca_min(L)); d1 = d1 if grande else min(d1, lejos_max(L))
    def cam(s): u = ritmo(s, t0, t1, .35); m = _p(cara, s) + V((abre * u, 0, -.45 * u)); return _cam(m + _dir(desde) * (d0 + (d1 - d0) * u) + V((0, 0, sube * u)) + vivo(s, 0, .003), m, L, (_p(cara, s) - (m + _dir(desde) * (d0 + (d1 - d0) * u))).length, fs)
    return cam
def orbita(t0, t1, centro, r=4.8, a0=-28, a1=22, z=.05, L=28, fs=4., asienta=.25):
    """grados medidos desde el frente (−Y); positivo = hacia la derecha del cuadro. z = altura sobre el centro"""
    r = max(r, cerca_min(L))
    def cam(s): a = R(a0 + (a1 - a0) * ritmo(s, t0, t1, asienta)); c = _p(centro, s); return _cam(c + V((r * math.sin(a), -r * math.cos(a), z)), c - V((0, 0, _baja(r, L) * .6)), L, r, fs)
    return cam
def sigue(quien, desde=(.55, -1, .02), d=5.0, L=28, fs=4., retraso=.22, aire=(0, 0, 0)):
    """quien(s) = punto que se mueve. La cámara va al promedio de lo que acaba de pasar, así arranca y frena después. aire = desplaza la mira hacia donde camina"""
    n = 9; media = lambda s: sum((V(quien(s - 2 * retraso * i / (n - 1))) for i in range(n)), V((0, 0, 0))) / n
    def cam(s): c = media(s); q = c + _dir(desde) * d + vivo(s, 1, .008); return _cam(q, c + V(aire) - V((0, 0, _baja(d, L) * (0 if aire[2] else 1))), L, (V(quien(s)) - q).length, fs)
    return cam
def grua(t0, t1, mira0, mira1, q0, q1, L=28, fs=4., arco=.5):
    """q0→q1 posiciones. La mira viaja a la vez; arco = metros que se abre de lado a mitad de camino (sin arco parece un ascensor)"""
    def cam(s): u = su((s - t0) / (t1 - t0)); q = V(q0).lerp(V(q1), u) + V((arco * math.sin(math.pi * u), 0, 0)); return _cam(q, _p(mira0, s).lerp(_p(mira1, s), u), L, None, fs)
    return cam
def vertigo(t0, t1, cara, desde=(.12, -1, .02), d0=3.4, d1=1.45, L1=24, fs=5.6):
    """la cara mantiene su tamaño exacto y el fondo se aleja (d0 > d1) o se viene encima (d0 < d1). Una sola vez por video"""
    def cam(s): u = su((s - t0) / (t1 - t0)); d = d0 + (d1 - d0) * u; c = _p(cara, s); return _cam(c + _dir(desde) * d, c, L1 * d / d1, None, fs)
    return cam
def cambia_foco(cam, a, b, t, dur=.5, fs=2.):
    """cam = cualquier cámara. La nitidez pasa de a hasta b en t. Deja al menos 0.4 s quietos antes y después"""
    def c(s): q, m, L, _, _, gi = cam(s); u = su((s - t) / dur); eje = (m - q).normalized(); prof = lambda p: max(.2, (_p(p, s) - q).dot(eje)); return (q, m, L, prof(a) + (prof(b) - prof(a)) * u, fs, gi)
    return c
def sobre_hombro(de, a, lado=1, atras=1.5, L=34, fs=2.8, avanza=0., t0=0., t1=1.):
    """de = cara de quien da la espalda, a = cara de quien habla. Para el contraplano: intercambia de/a y pon −lado (así no se cruza el eje)"""
    def cam(s):
        p, h = _p(de, s), _p(a, s); e = h - p; e.z = 0; e.normalize(); r = V((e.y, -e.x, 0)); u = ritmo(s, t0, t1)
        q = p - e * (atras - avanza * u) + r * lado * .42 + V((0, 0, .10)) + vivo(s, 2, .003); return _cam(q, h - V((0, 0, .06)) - r * lado * .10, L, (h - q).length, fs)
    return cam
def contrapicado(cara, d=3.8, z=.55, lado=.35, L=28, fs=4., t0=0., t1=1., avanza=0.):
    """desde abajo: quien manda. z = altura de la cámara sobre el suelo donde está la persona (cara − 1.68)"""
    def cam(s): c = _p(cara, s); q = V((c.x + lado, c.y - d + avanza * ritmo(s, t0, t1), c.z - 1.68 + z)) + vivo(s, 3, .003); return _cam(q, c - V((0, 0, .22)), L, (c - q).length, fs)
    return cam
def picado(cara, d=3.4, sube=1.5, lado=-.5, L=28, fs=4., t0=0., t1=1., avanza=0.):
    """desde arriba: vulnerable, observado. En interiores comprueba que quepa bajo el techo"""
    def cam(s): c = _p(cara, s); q = c + V((lado, -d, sube)) * (1 - avanza * ritmo(s, t0, t1)) + vivo(s, 4, .003); return _cam(q, c - V((0, 0, .25)), L, (c - q).length, fs)
    return cam
def _curva(P, u):
    """punto de una curva suave que pasa por todos los P, a velocidad pareja (u de 0 a 1 = parte del camino)"""
    P = [V(p) for p in P]
    if len(P) == 1: return P[0]
    Q = [P[0] * 2 - P[1], *P, P[-1] * 2 - P[-2]]; k = 24; X = []
    for i in range(len(P) - 1):
        a, b, c, d = Q[i:i + 4]
        for j in range(k): v = j / k; X.append(.5 * (2 * b + (c - a) * v + (2 * a - 5 * b + 4 * c - d) * v * v + (3 * b - a - 3 * c + d) * v ** 3))
    X.append(P[-1]); D = [0.]
    for a, b in zip(X, X[1:]): D.append(D[-1] + (b - a).length)
    q = lim(u) * D[-1]; i = min(len(X) - 2, max(0, next((n for n, d in enumerate(D) if d >= q), 1) - 1)); return X[i].lerp(X[i + 1], (q - D[i]) / max(1e-6, D[i + 1] - D[i]))
def recorrido(t0, t1, puntos, miras, L=28, fs=5.6, asienta=.35, paso=.006):
    """la cámara camina por el lugar: pasa por `puntos` (x, y, z) con una curva suave y mira a `miras` (un punto, una función o una lista que recorre a la vez). Termina en el plano donde sigue la escena.
    Altura humana: z de 1.2 a 1.8; para subir y descubrir, hasta 3. Velocidad: de 0.6 a 1.6 m por segundo; si se pasa, falla. Revísala con choques.revisa_toma antes de dibujar"""
    largo = sum((_curva(puntos, (i + 1) / 60) - _curva(puntos, i / 60)).length for i in range(60)); vel = largo / (t1 - t0)
    if vel > 1.75: raise ValueError("recorrido: %.1f m en %.1f s son %.1f m/s; acorta el camino o alarga la toma (máximo 1.75)" % (largo, t1 - t0, vel))
    M = miras if isinstance(miras, (list, tuple)) and not isinstance(miras[0], (int, float)) else [miras]
    def cam(s):
        u = ritmo(s, t0, t1, asienta); q = _curva(puntos, u); f = 2 * math.pi * 1.7 * (s - t0); k = 1 - .8 * u; q = q + V((.5 * paso * math.sin(f / 2), 0, paso * math.sin(f))) * k; return _cam(q, _curva([_p(m, s) for m in M], su(u)), L, None, fs)
    cam.largo = largo; return cam
def en_mano(cam, a=.012, giro=.35, k=0):
    """cámara al hombro: deriva lenta más pulso. a .008 documental · .02 discusión · .035 pánico"""
    f = lambda s, w: .6 * math.sin(s * 2.1 + w) + .3 * math.sin(s * 5.3 + 2.4 * w) + .1 * math.sin(s * 11.7 + 4.1 * w)
    def c(s): q, m, L, fo, fs, gi = cam(s); return (q + V((f(s, k), f(s, k + 1.7), f(s, k + 3.1))) * a, m + V((f(s, k + 5), 0, f(s, k + 7))) * a * 1.4, L, fo, fs, gi + giro * f(s, k + 9))
    return c
def inclina(cam, a=0., b=6., t0=0., t1=1.):
    """horizonte torcido (grados): algo anda mal. Más de 10 marea"""
    def c(s): q, m, L, fo, fs, gi = cam(s); return (q, m, L, fo, fs, gi + a + (b - a) * su((s - t0) / (t1 - t0)))
    return c
def barre(cam, t0=None, t1=None, dx=1.1):
    """barrido al entrar (t0) y/o salir (t1), en radianes: usa el mismo signo en la toma siguiente"""
    def c(s):
        q, m, L, fo, fs, gi = cam(s); k = 0
        if t0 is not None and s < t0 + .16: k = -(1 - sale((s - t0) / .16))
        if t1 is not None and s > t1 - .13: k = cae((s - t1 + .13) / .13)
        return (q, q + Matrix.Rotation(-k * dx, 3, "Z") @ (m - q), L, fo, fs, gi)
    return c
def en_cuadro(c, p):
    """(x, y, distancia) de un punto en el cuadro: −1..1 son los bordes"""
    q, m, L = c[:3]; r = (q - m).to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(R(c[5]), 3, "Z"); e = r.transposed() @ (V(p) - q); d = -e.z; return (e.x * L / (d * ANCHO), e.y * L / (d * ALTO), d) if d > .01 else (9, 9, d)
def revisa_cam(cam, t0, t1, caras, piso=0., techo=None, minimo=.022, barrido=.18):
    """lista de problemas, sin dibujar. minimo = radio de la cabeza como parte del alto del cuadro. No mira las puntas, donde puede haber barrido"""
    mal = {}; n = max(2, int((t1 - t0) * 10))
    for i in range(n + 1):
        s = t0 + barrido + (t1 - t0 - 2 * barrido) * i / n; c = cam(s)
        if c[0].z < piso + .08: mal.setdefault("la cámara baja del suelo", s)
        if techo and c[0].z > techo - .1: mal.setdefault("la cámara atraviesa el techo", s)
        for nom, p in caras.items():
            x, y, d = en_cuadro(c, _p(p, s))
            if d < .35: mal.setdefault(f"{nom}: la cámara está encima o detrás", s); continue
            rx, ry = CABEZA * c[2] / (d * ANCHO), CABEZA * c[2] / (d * ALTO)
            if abs(x) + rx > 1 or abs(y) + ry > 1: mal.setdefault(f"{nom}: cabeza cortada", s)
            if ry / 2 < minimo: mal.setdefault(f"{nom}: se ve diminuta", s)
    return [f"{k} (segundo {s:.2f})" for k, s in mal.items()]
