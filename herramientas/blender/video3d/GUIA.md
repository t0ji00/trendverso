# Cómo se escribe un video 3D completo (motor propio de Trendverso)

Escribes UN archivo: `guion.py`. Nada más. Empieza con `from actuacion import *` y define una función por toma:

```python
from actuacion import *
@toma(0, 4.22)                       # segundos reales del video (salen de tiempos.json)
def T01():
    barrio(xmin=-26, xmax=24, panel=False, ciudad=False, valla=False)     # 1. lugar (y su luz)
    f = fotografo(); c = tarjeta("SPIDER-MAN"); c.location = (1, .5, 1.4)  # 2. gente y cosas
    def actua(s):                                                          # 3. pose de cada persona en el segundo s
        e = camina(s, 0, (0, 0, 0), 90) if s < 2 else de_pie((2.3, 0, 0), 60, s)
        return {"foto": e}
    def extra(s, fr, clave): poner(c, fr, clave, (1, .5, 1.4 + .1 * K(s, (1, 0), (1.3, 1, "p"))))   # 4. cosas que se mueven
    def cam(s): u = su((s - 0) / 4); return lente(V((3 - u, -4, 1.4)) + vivo(s), V((1, 0, 1.1)), 28, None, 3.5)   # 5. cámara
    return {"foto": f}, actua, cam, extra
```
Lee primero `ejemplos/ejemplo_palitos.py` y mira `ejemplos/palitos_muestra.jpg`: ese es el nivel de luz, detalle y actuación. Los otros archivos de `ejemplos/` son de un video con muñecos viejos: sirven para ver cómo se encadenan 24 tomas, no para copiar ropa, escenas ni chistes.

## Personajes: palitos en 3D (el autor, 24 dic 2026)
- `Actor(nombre, dict(accesorios), foto=False, mochila=False)`. Accesorios (se combinan 2 o 3, color en lineal): `corbata lazo bufanda saco delantal falda lentes boina gorra gorro bigote barba` = `(r,g,b)`; `pelo=("corto"|"mono"|"largo"|"calvo", (r,g,b))`; `nino=True` (cabeza más grande). `corbata="marca"` o `bufanda="marca"` = morado con franja naranja: a veces, no en todos los videos. No todos llevan lo mismo y nadie cambia de accesorios a mitad del video. Define cada `dict` UNA vez arriba del guion.
- Cara: `e["cara"] = gesto(s, (0, "neutra"), (1.2, "sorpresa"))`; expresiones: neutra feliz rie preocupado triste enojado sorpresa duda cansado piensa alivio susto. `e["mira"] = (derecha, arriba)` en grados, de −30 a 30. Parpadea solo. Cambia el gesto cuando cambia la idea y dirige siempre la mirada a lo que importa. Contenido: nada de sonreír sin motivo.
- Ayudas: `al_menton(e, "R")` piensa; `a_la_cabeza(e)` agobio; `gente(n)` crea n personas para el fondo (dales pose a TODAS o quedan con los brazos en cruz). Niño: calcula la pose normal y al final `chico(e, .62, ancla)`, con ancla = punto del suelo; al caminar usa ancla = p0 y vel = velocidad real / .62, y así puede ir de la mano de un adulto (mismo punto `("mundo", J)` para las dos manos).
- La luz de borde que separa las líneas negras del fondo sale sola. En la noche ilumina con una lámpara y deja el resto oscuro: `cocina(noche=True)`, `sala(noche=True)`, `lampara_techo(x, y, z)` (llámala en `extra`).
- Primer plano de la cara en los momentos que importan: cabeza de 33 cm; con 32 mm y 1,2 m llena el cuadro.

## Ideas visuales sin personaje o fuera del lugar: entre el 30 y el 50 % del video
`escenario(color)` = fondo oscuro de un color con piso que refleja (centro en 0,0,0; cámara en −Y). Encima, piezas que se mueven con k de 0 a 1 dentro de `extra`:
- `f = torre(x, y, n)`; `altura = f(k, fr, clave)`: monedas que crecen (puedes subir a una persona). `contador(cifra("0", .22, (x, y, z)), lambda s: valor)`: número que cuenta con puntos de miles; la cuenta sale de una fórmula en el código. `cifra("480.086", tam, loc)` fija.
- `g, f = calendario(x, y, z, e, hojas, titulo)`, `g, f = reloj_arena(x, y, e)`, `g, platos, f = balanza(x, y, e, "HOY", "DESPUÉS")` (cuelga cosas con `.parent = platos[0]`, en z −.70). Cada `f(k, fr, clave)`.
- `cuentas_papel`, `calculadora`, `mesa`, y lo que inventes con `caja cil texto fundir`: contrato con la cláusula iluminada, candado, entrada de cine, claqueta, sobre, mapa. Que el objeto haga algo, con una luz fuerte de lado y la cámara acercándose.
- Colores de `escenario`: morado (.10,.045,.26), azul petróleo (.05,.13,.20), vino (.20,.03,.05), verde oscuro (.03,.12,.08). Varía entre ideas.

## Transiciones y títulos (`montaje.json`)
- `"transiciones": [{"t": 8.0, "tipo": "circulo", "x": 540, "y": 700}]`: t = segundo exacto en que empieza la toma nueva. `circulo` se abre desde (x, y) en píxeles de 1080x1920: ponlo en algo del cuadro (una lámpara, una moneda, una ventana). `zoom` atraviesa ese punto. `barrido` empuja (`"dir": 1` o `-1`, a favor del movimiento). `disuelve` = pasa el tiempo. Mínimo cuatro, de tres tipos; el resto, corte seco. Ninguna pegada a la pausa rápida. La toma nueva no puede tener lo importante en sus primeros 0,35 s.
- `"titulos": [{"t0": 20.1, "t1": 22, "texto": "EL TIEMPO", "resalta": "TIEMPO"}]`: 2 a 4 en todo el video, de 1 a 6 palabras, en el giro y la idea central. Oscurece la escena y calla el subtítulo; el texto resume lo que se dice en ese momento.
- `"portada": {"toma": "T01", "cuadro": 112, "texto": "MIL PESOS AL MES", "resalta": "MIL", "abajo": true}`: cuadro con la cara grande y un gesto claro; `abajo` pone el texto abajo si la cara está arriba.

## Reglas del motor
- `s` son segundos globales; 30 cuadros por segundo. Todo es función pura de `s`: nada de estado ni azar sin semilla.
- Las personas miran a −Y con `yaw=0`; +X es la derecha del cuadro si la cámara está en −Y. Metros reales: una persona mide 1,81.
- `K(s, (t, valor[, curva]), …)` = llaves. Curvas: `s` suave, `c` caída, `o` golpe que se asienta, `p` se pasa y vuelve, `l` pareja. Sirve con números o `V(...)`.
- Poses: `de_pie(p, yaw, s)`, `sentado(p, yaw, alto, s)`, `camina(s, s0, p0, yaw, vel=1.15, tp=.5)`. Devuelven un dict que puedes cambiar:
  `pos, yaw, pitch, roll, spin=(incl,lado,giro del pecho), cab=(baja,ladea,gira)`, `pies={l:(punto,pitch,yaw)}`, `rodilla`, `hombros`,
  `manos={l:("pecho"|"mundo"|"cabeza", punto)}`, `polo={l:hacia dónde va el codo}`, `mdir={l:palma(l, dedos, palma_hacia)}`, `mano={l:"rel"|"puno"|"palma"|"pulgar"|"indice"}`.
  `REPO(g)` = mano en reposo; `SG = {"L":1,"R":-1}`. El brazo alcanza .54 m desde el hombro: si está más lejos, acerca el cuerpo.
- `foto=True` pone cámara al cuello y mochila. `fotografo()` ya existe (joven con bufanda de marca).
- Cámara: `lente(posición, mira, milímetros, foco|None, f, giro)`. 20-28 mm abierto, 35-50 cerca. Suma siempre `vivo(s)`.
- Los objetos se mueven con `poner(o, fr, clave, loc, eul)`; todo lo que cambia dentro de `extra` necesita su `keyframe_insert(..., frame=fr)` si `clave`.

## Lugares (con fondo y detalle; se cierra el horizonte solo)
- `barrio(ciel, hacia, sol, panel, xmin, xmax, valla, ciudad, libre=((a,b),), autos=True)`: calle de casas. Acera norte y −1.1…1.3, césped detrás, casas en y=10; calle y −7.6…−1.35. `libre` = tramo de x sin objetos donde actúas.
- `centro(ciel, hacia, sol, noche=False, xmin, xmax, libre)`: gran ciudad con comercios, toldos, autos y torres. Acera y −1.1…2.6; fachadas en y=3.
- `azotea()`: arriba de un rascacielos con la ciudad alrededor. `sala(noche=False)`, `oficina()` + `luces_of()`, `cocina(noche=False)`, `interior(b=.8)` (solo luz neutra).
- `autobus()`, `camion()`, `taxi()`, `auto(x,y,color,giro,camioneta)`. Cielos: dia_nubes, dia_despejado, atardecer_calido, ciudad_noche, estudio.
- Muebles y cosas: `escritorio silla monitor lampara planta taza sofa librero lampara_pie alfombra reloj cortinas ventana_in puerta banco farola bote hidrante buzon senal flores arbol pasto cartel tarjeta telefono portatil libreta billete moneda alcancia caja_carton cascara hojas_sueltas`.
- Para inventar cosas: `caja(centro, tamaño, material, bisel=)`, `cil(centro, r, largo, material, eje)`, `texto(t, tam, loc, material, rotz, ancho)`, `fundir(nombre, pz(lambda bm: (esfera(bm,…), tubo(bm,…))), material, voxel)`, `mat(nombre, color, rugosidad, metal, bump=, emi=)`, `mtex(nombre, textura, tinte)`, `grupo(nombre, loc)`.

## MUNDOS (el autor, 25 dic 2026: «los fondos, los escenarios son importantes») — mira `ejemplos/mundos_muestra.jpg` y `ejemplos/ejemplo_mundos.py`
Lugares grandes que aguantan la cámara cerca, lejos y desde el aire:
- `paisaje("campo"|"bosque"|"desierto", ciel, hacia, casa=True, flores_=True, sem=0)`: mundo abierto hasta el horizonte, con parcelas sembradas, setos, colinas, arboledas y casa de piedra. Plano a 11 m de (0,0): ahí se actúa. `sem` cambia el mapa. `bosque=(13, 46)` pone un muro de árboles detrás.
- `ll = calle_lluvia(letreros=("CAFÉ", "LIBROS", "HOTEL"), charcos=.55, libre=((-5, 6),), dur=segundos de la toma, cae_lluvia=True)`: ciudad de noche con vitrinas llenas, gente dentro, letreros encendidos, farolillos y piso que refleja. Llama `ll(s, fr, clave)` en `extra`. Los letreros llevan palabras de TU historia, nunca marcas reales. Tarda unos 45 s en armarse y cada cuadro algo más que los otros: máximo 4 tomas por video.
- `cre = surcos(x0, x1, y0, y1, paso, libre)`: arbolitos que crecen; `cre(k, fr, clave)`, k de 0 a 1.
Piezas para cualquier lugar: `casa_campo(x, y, w)`, `cerca(x0, x1, y)`, `mesa_roca(cx, cy, R, H)`, `hierba(radio)`, `puesto(x, y, color)` (cajas de fruta), `neon("TEXTO", (x, y, z), color, tam, vertical)`, `guirnalda(a, b, n)`, `siluetas(x, y, z, n, ancho, alto)`, `escaparate(x, y, ancho, k)`.
Aire y luz, para cualquier lugar (al FINAL, con todo puesto):
- `bruma(color, desde, hasta, fuerza)`: lo lejano se pierde en el aire. Es lo que más profundidad da. No la repitas en `paisaje` ni en `calle_lluvia`: ya la traen.
- `haz(lampara, piso, r0, r1, color, fuerza)`: la luz de una lámpara o ventana se ve en el aire. `mojado(("asfalto", "acera"), charcos)`: piso que refleja (los nombres son materiales que ya existan). `lluvia((x, y), ancho, fondo, dur)`: devuelve fn(s, fr, clave).

### Cómo se cuenta con el lugar
1. **Escala:** una o dos veces por video, la persona pequeña ante algo enorme (bosque, edificio, montaña, deuda gigante), y luego se vuelve a su cara. Pequeña con motivo, nunca por descuido.
2. **De la persona al mundo:** al menos una toma en que la cámara sube o se aleja y se descubre dónde está.
3. **El mismo lugar cambia:** vuelve a un sitio ya visto y que se note lo que pasó (los árboles crecieron, la silla quedó vacía, se hizo de noche, cerró la tienda). Emociona más que un lugar nuevo.
4. **Luz variada:** no más de un tercio del video en escenas oscuras. Mezcla día, atardecer y noche. En la noche, la CARA siempre iluminada (vitrina, lámpara, teléfono) y los fondos con puntos de luz.
5. **Un color manda por lugar** y uno solo contrasta: campo verde con bufanda morada, noche azul con vitrinas naranjas.
6. **Piso con interés:** la parte de abajo del cuadro nunca es un plano liso: hierba, reflejos, sombras largas, piedras, adoquín.
7. **El lugar sale de la historia:** mínimo cuatro lugares distintos por video y al menos uno al aire libre, si el tema lo permite. No metas un campo porque sí.

## EL FONDO Y LOS DETALLES (el autor, 24 dic 2026: «todo es importante»)
- Nunca se ve un suelo que se pierde en la nada ni un cielo pegado al piso. En cada toma, detrás del personaje hay algo que cierra el lugar: en la ciudad, edificios; en el barrio, casas, árboles y colinas; en un interior, pared con cosas; en el campo, cerros y arboleda.
- Tres planos siempre: algo cerca (borroso, en una esquina), el personaje, y el fondo con vida.
- El lugar cuenta quién es la persona: al menos cinco objetos que alguien usaría ahí, puestos con sentido, no regados. Algo del fondo se mueve (hojas, cortina, un auto, alguien que pasa, humo de una taza).
- Si usas `caja()` para algo grande o cercano, dale bisel, detalle y textura; nada de cubos lisos.
- Cambia de lugar o de hora entre bloques. Nunca más de dos tomas seguidas en el mismo encuadre.

## Movimiento
1. Paso de 15 cuadros (0.5 s). Antes de una acción fuerte, una anticipación breve al lado contrario (0.1–0.2 s); al terminar, se asienta.
2. Izquierda y derecha nunca a la vez exacta. La cabeza llega antes que el cuerpo. Los golpes entran en 2-3 cuadros.
3. Pies clavados al suelo. Lo que cae acelera (`c`), rebota poco y se queda.
4. La cámara nunca está muerta; arranca y frena suave. Un movimiento con motivo por toma.
5. La emoción sale primero de la postura, la cabeza y las manos, y la cara la remata. La cara cambia unos cuadros antes que el cuerpo.

## Gancho, pausa y cierre
- **Gancho:** en el cuadro 1 ya pasa algo. Empieza cerca de la persona metida en el problema y aléjate sin cortar; antes de los 3 s se entiende todo y se lee el nombre del héroe, la película o la cifra en un objeto.
- **Pausa rápida:** el montaje congela la última toma antes de la pausa (tiempos.json → `pausa`). Esa toma termina EXACTAMENTE en `pausa.t0`, en pleno movimiento y en el mejor momento (un salto, algo a punto de caer). La siguiente empieza en `pausa.t1` y retoma la misma acción desde la misma pose. No dibujes nada para el tramo de la pausa.
- **Cierre:** la última toma dura desde «si te sirvió/te gustó…» hasta el final: la persona a la izquierda o al centro, de cuerpo entero, pulgar arriba en «gusta», señala abajo cuando salen las redes, saluda al final. El montaje pone una placa entre y 1216 y 1522 px: no pongas nada importante ahí. Que la mano que saluda no salga del cuadro.

## Pantalla
- Subtítulos en y≈1400 px (los pone el montaje; no escribas subtítulos). Marca de agua arriba a la derecha: deja libre x>640, y<200.
- Un nombre escrito en un objeto se comprueba en la prueba: que no lo borre el brillo ni lo corte el borde. Contraste fuerte.
- `"sin_subtitulos": [[13.6, 16.4]]` en `montaje.json` cuando el objeto ya dice la frase.

## Prohibido
Personajes, trajes, logos, poderes o parecidos de Marvel, DC u otras marcas; parecidos con personas reales o actores; texto sobre una persona; marcas reales. Nada de descargar.

## Errores ya vistos (no los repitas)
- Un buzón o una farola del barrio queda delante de la cámara: amplía `libre=((x0, x1),)` hasta cubrir a la persona Y el camino de la cámara.
- El título claro sobre una tarjeta clara se borra con la luz: usa letra oscura o baja la luz.
- La mano que saluda al final se sale del cuadro.
- `centro("atardecer_calido")` deja los comercios casi negros: usa el cielo por defecto o pon luz de frente.
- Una persona creada sin pose en `actua` sale con los brazos en cruz.
- Cifras blancas sobre monedas: ponlas delante (y −.80) y a la altura del piso, no encima de la torre.
