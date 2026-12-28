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
Lee primero `ejemplos/ejemplo_palitos.py` y mira `ejemplos/palitos_muestra.jpg`: ese es el nivel de luz, detalle y actuación. `ejemplos/ejemplo_completo.py` muestra cómo se arma un video entero.

## Personajes: palitos en 3D (el autor, 24 dic 2026)
- `Actor(nombre, dict(accesorios), foto=False, mochila=False)`. Accesorios (se combinan 2 o 3, color en lineal): `corbata lazo bufanda saco delantal falda lentes boina gorra gorro bigote barba` = `(r,g,b)`; `pelo=("corto"|"mono"|"largo"|"calvo", (r,g,b))`; `nino=True` (cabeza más grande). `corbata="marca"` o `bufanda="marca"` = morado con franja naranja: a veces, no en todos los videos. No todos llevan lo mismo y nadie cambia de accesorios a mitad del video. Define cada `dict` UNA vez arriba del guion.
- Cara: `e["cara"] = gesto(s, (0, "neutra"), (1.2, "sorpresa"))`; expresiones: neutra feliz rie preocupado triste enojado sorpresa duda cansado piensa alivio susto. `e["mira"] = (derecha, arriba)` en grados, de −30 a 30. Parpadea solo. Cambia el gesto cuando cambia la idea y dirige siempre la mirada a lo que importa. Contenido: nada de sonreír sin motivo.
- Ayudas: `al_menton(e, "R")` piensa; `a_la_cabeza(e)` agobio; `gente(n)` crea n personas para el fondo (dales pose a TODAS o quedan con los brazos en cruz). Niño: calcula la pose normal y al final `chico(e, .62, ancla)`, con ancla = punto del suelo; al caminar usa ancla = p0 y vel = velocidad real / .62, y así puede ir de la mano de un adulto (mismo punto `("mundo", J)` para las dos manos).
- La luz de borde que separa las líneas negras del fondo sale sola. En la noche ilumina con una lámpara y deja el resto oscuro: `cocina(noche=True)`, `sala(noche=True)`, `lampara_techo(x, y, z)` (llámala en `extra`).
- PLANO UN POCO MÁS ALEJADO (el autor, 26 dic 2026; distancias en «CÁMARAS, PAISAJES Y AMBIENTE»): el plano normal muestra a la persona completa o de rodillas hacia arriba, con el lugar a la vista, profundidad y detalles que se mueven. La persona completa ocupa cerca de la mitad del alto del cuadro (nunca menos del 40 %) para que su gesto se lea en un teléfono en vertical. Los primeros planos quedan solo para el gancho o una emoción clave: tres como máximo en el video.
- RECORRIDOS DE CÁMARA (el autor, 26 dic 2026: «movimientos de cámaras que hagan recorridos en el escenario cuando quepa»): uno o dos por video, de 3 a 5 s cada uno, sobre todo al presentar un lugar: la cámara avanza por el escenario, pasa junto a objetos cercanos y llega a la persona. Usa `recorrido(...)` (sección «CÁMARAS, PAISAJES Y AMBIENTE»), o una ruta propia suave con salida y llegada lentas. Va dentro de su toma, sin alargarla; la cámara no atraviesa muebles, paredes ni gente, y termina con la persona bien encuadrada. Si no cabe por la frase, no lo fuerces.
- Primer plano de la cara, solo en el gancho o en una emoción clave: cabeza de 33 cm; con 32 mm y 1,2 m llena el cuadro.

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

## ESCENARIOS NUEVOS (el autor, 26 dic 2026: «creemos más escenarios, que sea mucho más profesional») — mira `ejemplos/escenarios_muestra.jpg` y `ejemplos/ejemplo_escenarios.py`
Añade `from escenarios import *` después de `from actuacion import *`. Se actúa alrededor de (0, 0), con la cámara en −Y mirando a +Y:
- `club(hora, cerca=True)`: terraza de un club privado con piscina, arcos, tumbonas y palmeras. `hora` = `"dia"`, `"atardecer"` o `"noche"`. Libre x −3.2…3.2, y −3…2.4; gente detrás en y 12.3 y 14.6.
- `entrada_club(hora)`: llegada con fuente, autos, carritos de golf y puesto de llaves. Mismas horas.
- `casa_ventanal()`: jardín de noche ante una casa moderna; lo que pasa adentro se ve desde afuera. Afuera: y −3…1.6, seto para esconderse en y=2.1. Adentro: x −3…3, y 7.2…9.4, con piso en z=.15 (usa `de_pie((x, y, .15), yaw, s, .15)`).
- `salon_gala("dia"|"noche")`: salón de fiestas con arañas, mesas vestidas, chimenea y piso que refleja. Libre: 2,4 m alrededor de (0, 0).
- `f = despacho("dia"|"noche")`: oficina de jefe; escritorio en (0, 1.1), quien manda se sienta en y=1.9 y el visitante va en y −.2. `f = apartamento(noche)`: apartamento de una pareja joven. Los dos devuelven `f(s, fr, clave)`, que hace girar el ventilador: llámala en `extra`.
- `vestidor()`: cuarto de empleados con casilleros, banca, máquina de bebidas, uniformes y avisos.
Piezas para otros lugares: `palmera(x, y, h, sem, luz=)`, `seto(x0, x1, y, alto)`, `maceton(x, y)`, `fuente(x, y)`, `carrito_golf(x, y, giro)`, `sombrilla(x, y)`, `tumbona(x, y, giro)`, `lampara_jardin(x, y)`, `piscina(x0, x1, y0, y1, noche)`, `arana(x, y, z)`, `mesa_vestida(x, y)`, `silla_gala(x, y, giro)`, `butaca(x, y, giro)`, `chimenea(x, y)`, `trofeo(x, y, z)`, `casillero(x, y, n)`, `perchero(x, y)`, `maquina_bebidas(x, y)`, `cama(x, y)`, `ventana_arco(x, y, w, z0, z1, hora)`, `ventilador(x, y, techo)`, `ajedrez(x0, x1, y0, y1, paso, color1, color2)` (piso a cuadros con brillo).
En vertical se ve poco ancho: a 5 m de la cámara, unos 2,7 m. Pon la cámara en diagonal para enseñar más del lugar y cambia de ángulo entre tomas. Son lugares inventados: no los presentes como los de una serie o película.

## CÁMARAS, PAISAJES Y AMBIENTE (el autor, 26 dic 2026: «Puedes agregar todo») — mira `ejemplos/paisajes_muestra.jpg` y `ejemplos/ejemplo_completo.py`
Añade `from camaras import *`, `from gestos import *`, `from ambiente import *` y `from paisajes import *`, después de `from escenarios import *`. El video sigue durando de 60 a 70 s: una cámara lenta o un paisaje van dentro de su toma, no la alargan.
- **Cámaras** (devuelven la función `cam`): `fija`, `acerca`, `aleja`, `orbita`, `sigue`, `grua`, `sobre_hombro`, `contrapicado` (quien manda), `picado` (quien pierde), `cambia_foco`, `vertigo` (una vez por video). Encima: `en_mano(cam)`, `inclina(cam)`, `barre(cam, t0, t1)`. Un movimiento por toma y con motivo. Antes de dibujar, `revisa_cam(cam, t0, t1, {"ella": cara})` dice si se corta alguna cara.
- **Distancias** (el autor, 26 dic 2026: «una vista un poco más alejada, con el fin de poner todo el empeño en los detalles de los escenarios, los movimientos y el realismo»): el plano normal es ABIERTO, con la persona casi completa y el lugar alrededor. Con L=28 son de 4,4 a 5 m de la cara; dos personas, 4,8 m; si camina, 5 m. Los valores de fábrica ya son esos: no los acerques sin motivo. Primer plano (`d=2.2, L=35`, o `vertigo`) solo en el gancho y en la emoción clave, dos o tres tomas por video. Más de 6,5 m solo para cerrar. Como se ven los pies y el fondo, revisa que los pies pisen el suelo y que algo se mueva atrás.
- **La cámara sigue la voz** (el autor, 27 dic 2026): se pone sola encima de tu cámara, con los tiempos de "voz" en tiempos.json. En un susurro se acerca hasta 1,3 veces a quien está en cuadro; en un grito se aleja un poco y da una sacudida corta. No la programes ni agregues otra sacudida en esos segundos. En las tomas con susurro deja a la persona sola, bien a la vista y con aire alrededor (de 4,5 a 5,5 m), y los letreros importantes cerca del centro. El gesto acompaña: en el susurro, un gesto pequeño (se inclina, mira de lado); en el grito, uno grande.
- **Recorridos** (el autor: «movimientos de cámaras que hagan recorridos en el escenario cuando quepa»): `recorrido(t0, t1, [(x, y, z), …], [mira0, mira1], L=26)`. La cámara camina por esos puntos y termina en el plano donde sigue la escena. Cabe al presentar un lugar o al cambiar de escena: de 3 a 5 segundos, uno o dos por video, dentro de los 60 a 70 segundos. Altura de 1.2 a 1.8; hasta 3 si sube para descubrir. Unos 1 a 1,4 m por segundo. Ejemplo, en `salon_gala()`: `[(2.9, -5.6, 1.4), (1.9, -4.7, 1.5), (.2, -4.5, 1.65)]`, mirando de `(1.2, 3, 1.6)` a `(0, 0, 1.35)`. `revisa_cam` puede avisar de una cabeza cortada al inicio: es normal, la persona entra al cuadro después.
- **Actuación:** `voltea`, `sobresalto`, `suspira`, `asiente`, `niega`, `escucha` (quien no habla también vive), `habla`.
- **Paisajes:** `playa(hora)`, `mirador(hora)`, `parque(hora)`, `montana(hora)`, `mercado(hora, 0)`. El espacio libre para actuar está en la descripción de cada función.
- **Ambiente** (en `extra`, juntos con `a_la_vez(...)`): `viento()`, `pajaros()`, `cruza(t["g"], y=…, ruedas=[(r, .34) for r in t["ruedas"]])` con `t = taxi()`, `polvo()`, `multitud(n, t0, x, y)` a más de 4 m de la cámara. Aparte: `espia(cam, s)` y `ondea()`.
- **Acabado:** `efectos(resplandor, grano, vineta, niebla=dict(...))`. La niebla, solo de noche o donde haya haces de luz.
- **Reglas que no se rompen** (el autor, 26 dic 2026: «La fuente no tiene movimiento y el taxi pasa por encima»):
  1. **Nada atraviesa nada.** Antes de mover un auto o una persona, escribe su recorrido completo (x inicial y final, y, ancho) y compáralo con cada objeto del lugar: fuente, piscina, autos parados, mesas, puestos, setos, troncos, paredes y las otras personas. Un auto ocupa 4,5 m de largo y 1,8 de ancho; deja 0,3 m libres a cada lado. Una persona ocupa 0,6 m. `cruza()` y `multitud()`, llamadas en `extra` con el lugar ya armado, esquivan solas lo que hay y avisan con RECORRIDO o MULTITUD; lee esos avisos. Los personajes principales los colocas tú. Antes de dibujar, `from choques import revisa_toma` y `revisa_toma(fn, t0, t1)` devuelve la lista de choques de la toma: tiene que salir vacía. También avisa si la cámara toca o atraviesa algo.
  2. En `entrada_club()` la fuente está en (1.3, 8.2) y ocupa de y 5.8 a 10.6: los autos pasan por detrás, en `cruza(..., y=12.7)`. En `club()` la piscina va de y 3.6 a 9.4: la gente camina de y 11 en adelante. En `mercado()` la gente camina con x entre −1.9 y 1.9.
  3. **El agua siempre se mueve.** `fuente()`, `piscina()`, el estanque de `parque()` y el fuego de `chimenea()` se mueven solos en el motor. El de `playa()` también, y su orilla si devuelves su función en `extra`. Si creas agua nueva, ponle `m["agua"] = [.06, 1., 0.]` al material. No dejes quietos fuego, humo, cortinas, hojas o ventiladores que se vean cerca.
  4. **Continuidad** (el autor, 26 dic 2026: «Al inicio el cielo se ve diferente, hay que cuidar los detalles»): el mismo lugar y la misma hora llevan el mismo cielo, la misma luz y el mismo color en todas sus tomas. Define cada lugar una sola vez, arriba del guion: `PLAYA = escena(playa, "atardecer")`, y usa `PLAYA` en todas sus tomas. Si pides el mismo lugar con otra hora, falla. Si la historia salta en el tiempo, dilo: `escena(playa, "noche", cambio="esa noche")`, y que se entienda en la narración. Compara siempre el primer cuadro de cada toma con el último de la anterior.
  5. **Luces:** 8 luces de punto por toma como máximo y solo 1 con sombra. De noche llama siempre a `junta_luces()` al final de la toma. Muchas luces pesan más que todos los efectos juntos.
  6. **Mira la toma en movimiento, no tres cuadros sueltos:** revisa al menos un cuadro de cada 10, de principio a fin, y busca cuerpos que se cruzan y cosas quietas.

### Pasto (el autor, 26 dic 2026: «el pasto puede mejorar»)
- Cada video donde se vea pasto lo mejora en algo concreto respecto al anterior. Mira antes `mejoras_logradas.md`, conserva lo ya ganado y escribe ahí qué cambió. Si la historia no pide pasto, no lo metas.
- Hoy se nota de un solo color, parejo y pegado al piso como una alfombra. Por dónde mejorarlo, de lo que más se ve a lo que menos:
  1. Hojas de distinto alto, ancho e inclinación, en matas con claros de tierra entre ellas; nunca una alfombra pareja.
  2. Color que varía por zonas: verde vivo, seco y oscuro en la base; las puntas dejan pasar la luz a contraluz.
  3. Más denso y con hojas más finas cerca de la cámara; más ralo y suave a lo lejos, sin una línea donde termina.
  4. Viento en ondas que recorren el campo con `ondea()`, no todas las hojas a la vez.
  5. Detalles sueltos: tréboles, flores pequeñas, hojas caídas, piedras. Las hojas se apartan alrededor de los pies y no los atraviesan.
- Compruébalo en un cuadro de cerca y en uno abierto, y mide cuánto tarda: si la toma se dibuja mucho más lento, baja la cantidad de hojas lejanas.

### Ropa (el autor, 26 dic 2026: «la ropa de mujeres en todas las escenas»)
- Prendas nuevas en `Actor`, con su color: `vestido`, `blusa`, `falda`, `pantalon`, `abrigo`. Opcionales: `largo=True` (vestido de noche o falda larga), `manga="sin"|"corta"|"larga"|"campana"`, `estampado="flores"|"lunares"|"rayas"`, `cinto=(r,g,b)`.
- Ejemplos: calle `dict(blusa=(.62,.56,.46), falda=(.12,.18,.32))` · oficina `dict(blusa=(.20,.34,.44), pantalon=(.10,.10,.13))` · playa `dict(vestido=(.62,.42,.12), estampado="flores", manga="sin")` · gala `dict(vestido=(.05,.16,.13), largo=True)` · frío `dict(abrigo=(.46,.30,.14), pantalon=(.06,.06,.07), bufanda=(.50,.14,.10))`.
- `falda` sola ya trae blusa. `delantal` en una mujer (pelo largo o moño) sale como vestido sin mangas sobre blusa; en un hombre, como mandil sobre camisa.
- La ropa va con el lugar y el clima, y dos mujeres de una misma toma no llevan lo mismo. Con vestido largo, mejor quieta o a paso corto.
- `multitud(...)` viste sola a la gente según el lugar; si hace falta, `clima="diario"|"gala"|"calor"|"frio"`.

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
- Subtítulos en y≈1400 px (los pone el montaje; no escribas subtítulos). La marca de agua la pone el programa: cambia sola de sitio y busca lugares despejados. Nada importante en y<210: ahí van los botones de las redes.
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
- (el autor, 26 dic 2026) La fuente no tenía movimiento: el agua, el fuego, las banderas y las ruedas siempre se mueven.
- (el autor, 26 dic 2026) Un taxi pasaba por encima de la fuente: carros y gente rodean los obstáculos. Compara el camino con el sitio y el radio de cada objeto.
- (el autor, 26 dic 2026) El cielo del inicio se veía diferente: el mismo lugar a la misma hora usa la misma función de escenario, con los mismos valores, en todas sus tomas.
- DETALLES DEL LUGAR Y ROPA (el autor, 26 dic 2026: «Los detalles en la sala, cómo las ventanas, el cuadro vacío, la ropa de mujeres en todas las escenas»): ventanas con marco, vidrio y algo detrás; ningún cuadro, pantalla o cartel vacío; ropa de mujer bien hecha, sin partes atravesadas, la misma dentro de una escena y sin repetirla entre personajes.
- **Nada vacío ni sin terminar a la vista.** Ningún marco, pantalla, cartel o ventana en blanco o de un solo color. `ventana_arco` y `ventana_cuarto` ya traen marco, vidrio, cortinas y algo detrás; las ventanas encendidas de `fachada_club` muestran un cuarto. En la revisión, amplía cada marco y cada ventana.
