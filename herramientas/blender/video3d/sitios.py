"""Más lugares y cosas de uso diario, con detalle. sala(), oficina(), cocina(), centro(); tarjeta(), telefono(), portatil(), libreta(), billete(), moneda(), alcancia(), caja_carton(), puerta()"""
from lugares import *
def _v(c): return tuple(float(x) for x in c)
def _g(q, loc=(0, 0, 0), rz=0., n="cosa"):
    g = grupo(n, loc); g.rotation_euler.z = R(rz)
    for o in q: o.parent = g
    return g
def ventana_in(x, y, z, an=1.8, al=1.6, vista="ciudad", g=0., cort=True, c=(.42, .46, .44)):
    """ventana de interior (mira a -Y) con vista, marco, repisa y cortinas"""
    G = []; a = G.append; nc = vista == "noche"; cie = mat("cielo_v" + "n" * nc, (.42, .64, .92) if not nc else (.012, .026, .085), .4, emi=1.25); cie2 = mat("cielo_v2" + "n" * nc, (.72, .82, .92) if not nc else (.05, .06, .15), .4, emi=1.25); r = np.random.default_rng(int(abs(x) * 10) + 4)
    a(caja((0, .03, 0), (an, .02, al), cie, bisel=0)); a(caja((0, .018, -al * .28), (an, .004, al * .44), cie2, bisel=0))
    if nc:
        lz = mat("ven_luz", (1, .62, .24), .4, emi=2.2)
        for j, hh in enumerate((.72, .48)):
            q = -an / 2
            while q < an / 2 - .02:
                w = min(r.uniform(.12, .24), an / 2 - q); h = al * hh * r.uniform(.6, 1.05); a(caja((q + w / 2, .010 - j * .006, -al / 2 + h / 2), (w - .004, .004, h), mat("ed_n%d" % j, ((.020, .030, .065), (.010, .014, .032))[j], .8), bisel=0)); [a(caja((q + .025 + u * .032, .006 - j * .006, -al / 2 + h - .035 - v_ * .045), (.015, .002, .022), lz, bisel=0)) for u in range(int((w - .02) / .032)) for v_ in range(int((h - .03) / .045)) if r.random() < .40]; q += w
    elif vista == "ciudad":
        for j, (k, hh) in enumerate(((.55, .62), (.25, .42))):
            q = -an / 2
            while q < an / 2 - .02:
                w = min(r.uniform(.14, .30), an / 2 - q); h = al * hh * r.uniform(.6, 1.05); col = mezc((.16, .22, .30), (.62, .72, .84), k); a(caja((q + w / 2, .010 - j * .006, -al / 2 + h / 2), (w - .004, .004, h), ventanas("vfach%d_%d" % (j, r.integers(3)), _v(col), _v(mezc((.75, .62, .35), col, .45)), .032, .040, .6, 0, .010), bisel=0)); q += w
    else:
        bm = bmesh.new()
        for i in range(16): esfera(bm, (r.uniform(-an / 2 + .12, an / 2 - .12), .008, -al / 2 + r.uniform(.02, al * .34)), (r.uniform(.10, .2), .004, r.uniform(.10, .2)), 2)
        me = bpy.data.meshes.new("v"); bm.to_mesh(me); bm.free(); me.materials.append(mat("verde_v", (.16, .30, .10), .9)); o = bpy.data.objects.new("v", me); COL.objects.link(o); a(o)
    for s in (-1, 1): a(caja((s * (an / 2 + .05), -.02, 0), (.10, .10, al + .2), BLA)); a(caja((0, -.024, s * (al / 2 + .05)), (an + .19, .10, .10), BLA))
    a(caja((0, -.025, 0), (.045, .05, al), BLA)); a(caja((0, -.025, al * .12), (an, .05, .035), BLA)); a(caja((0, -.09, -al / 2 - .10), (an + .34, .22, .045), BLA)); o = _g(G, (x, y - .045, z), 0, "ventana"); o.rotation_euler.z = g
    if cort: cortinas(x, y - .07, an + .1, z - al / 2 - .55, z + al / 2 + .12, c, g)
    return o
def cuadro_p(x, y, z, w, h, i=0):
    c = PAR[i % 6]; c2 = PAR[(i + 3) % 6]; L = [caja((x, y - .015, z), (w + .07, .03, h + .07), NEG), caja((x, y - .032, z), (w, .006, h), PAP, bisel=0), caja((x, y - .037, z - h * .16), (w * .8, .004, h * .42), c, bisel=0), cil((x + w * .16, y - .037, z + h * .16), h * .13, .005, c2, "Y", bisel=False)]; bm = bmesh.new(); [esfera(bm, (x + q * w * .22, y - .040, z - h * .05), (w * .2, .002, h * (.16 - .03 * abs(q))), 2) for q in (-1, 0, 1)]
    me = bpy.data.meshes.new("m"); bm.to_mesh(me); bm.free(); me.materials.append(c2); o = bpy.data.objects.new("m", me); COL.objects.link(o); return L + [o]
def sofa(x, y, g=0., c=(.22, .30, .30), w=1.9):
    m = mat("sofa%d" % int(c[1] * 99), c, .95, bump=.5, esc=140); q = [caja((0, 0, .24), (w, .86, .26), m, bisel=.05, seg=4), caja((0, .33, .60), (w, .24, .62), m, bisel=.10, seg=5)] + [caja((s * (w / 2 - .02), 0, .42), (.22, .88, .46), m, bisel=.09, seg=5) for s in (-1, 1)] + [caja((s * (w - .4) / 4, -.06, .44), ((w - .42) / 2, .68, .18), m, bisel=.06, seg=4) for s in (-1, 1)] + [caja((s * w * .32, .16, .68), (.40, .14, .38), mat("cojin", (.60, .36, .14), .95, bump=.5, esc=140), bisel=.07, seg=4) for s in (-1, 1)] + [cil((a * (w / 2 - .1), b * .34, .055), .025, .11, NEG) for a in (-1, 1) for b in (-1, 1)]; return _g(q, (x, y, 0), g, "sofa")
def piso_y_muros(x0, x1, y0, y1, z=2.75, muro=(.46, .50, .46), piso="piso_madera", tinte=(.75, .62, .52), lado=-1):
    mu = mat("muro%d" % int(sum(muro) * 99), muro, .9, bump=.15, esc=30); suelo(x0, x1, y0, y1, -.05, 0, mtex(piso, piso, tinte), "piso"); caja(((x0 + x1) / 2, y1 + .05, z / 2), (x1 - x0, .1, z), mu, bisel=0); xl = x0 if lado < 0 else x1; caja((xl + lado * .05, (y0 + y1) / 2, z / 2), (.1, y1 - y0, z), mu, bisel=0); caja(((x0 + x1) / 2, (y0 + y1) / 2, z + .03), (x1 - x0, y1 - y0, .06), mat("techo", (.72, .71, .67), .95), bisel=0)
    caja((xl - lado * .015, (y0 + y1) / 2, .06), (.03, y1 - y0, .12), BLA); caja((xl - lado * .03, (y0 + y1) / 2, z - .05), (.06, y1 - y0, .10), BLA)
def sala(luz=1., noche=False, ventana=True):
    """sala de casa. Libre para actuar: x -1.5..1.5, y -2..1.2 (el fondo está en y=2.2)"""
    piso_y_muros(-3.2, 3.4, -4, 2.2); remate(-3.2, 3.4, 2.2, 2.75, cosas="librero"); lampara_pie(-2.75, 1.75, 26 * (2 if noche else 1)); alfombra(0, .2, 2.8, 1.9); reloj(.25, 2.18, 2.12)
    if ventana: ventana_in(1.05, 2.2, 1.62, 1.5, 1.4, "noche" if noche else "campo")
    L = []; [L.extend(cuadro_p(*q, i)) for i, q in enumerate(((-1.55, 2.2, 1.82, .5, .66), (-.92, 2.2, 1.66, .42, .5), (-1.02, 2.2, 1.18, .34, .30)))]; junta(L, "cuadros"); sofa(-1.35, 1.55); planta(.02, 1.95, 0, 2.6)
    if noche: luz *= .16
    interior(b=.8 * luz); luz_area((1.4, 1.2, 2.2), (0, -.4, .8), 46 * luz, 1.4, (.86, .92, 1) if not noche else (.4, .5, .9)); luz_area((-1.8, -3, 2.5), (0, .4, 1), 90 * luz, 2, (1, .92, .82))
def oficina():
    """oficina. Escritorio propio en (0,0): ponlo con escritorio(). Ventanas en y=3.15"""
    piso_y_muros(-4.2, 4.6, -5, 3.2, 3.1, (.60, .62, .58), tinte=(1.05, .9, .76)); remate(-4.2, 4.6, 3.2, 3.1, cosas="reloj" if 0 else ""); [ventana_in(x, 3.2, 1.75, 1.8, 1.65, "ciudad", cort=False) for x in (-2.6, -.4, 1.8)]; librero(3.75, 3.0, 1.3, 2.1); planta(-3.75, 2.7, 0, 3.4); planta(2.95, 2.95, 0, 2.6)
    L = [caja((x, y, 3.06), (.30, 1.5, .05), mat("panel_luz", (1, .97, .9), .4, emi=2.2), bisel=.01) for x in (-1.6, 1.6) for y in (-1, 1.6)] + [caja((-4.17, .6, 1.6), (.04, 1.8, 1.1), NEG), caja((-4.145, .6, 1.6), (.012, 1.7, 1.0), BLA, bisel=0)] + [caja((-4.13, .0 + i * .36, 1.75 - .2 * (i % 2)), (.006, .26, .26), mat("nota%d" % (i % 3), ((.80, .62, .15), (.35, .62, .60), (.75, .35, .30))[i % 3], .8), bisel=0) for i in range(4)]; junta(L, "of_det"); bote(-1.25, .55, (.10, .10, .11)).scale = (.5, .5, .42)
    for x, y in ((-2.4, 1.7), (2.3, 1.6)): escritorio(x, y, 1.5, .75); silla(x, y + .6); monitor(x, y + .1, .74, 0, (.35, .30, .16)); taza(x + .5, y - .15, .74); caja((x - .5, y - .1, .77), (.22, .30, .05), PAP, rot=.1); lampara(x + .55, y + .22, .74)
def cocina(noche=False):
    """cocina: mostrador en y=1.55 (alto .92), mesa libre en el centro"""
    piso_y_muros(-3, 3, -4, 2.1, 2.7, (.64, .58, .46), "concreto", (.9, .85, .78)); mu = mat("mueble", (.13, .22, .22), .5); en = mtex("madera", "madera", (1.5, 1.2, 1.0)); L = []; a = L.append; az = mat("azulejo", (.72, .72, .66), .25)
    a(caja((-.2, 1.80, .45), (4.4, .6, .86), mu)); a(caja((-.2, 1.78, .91), (4.5, .66, .05), en)); [a(caja((-2.4 + i * .55 + .27, 1.485, .47), (.51, .02, .74), mu, bisel=.012)) for i in range(8)]; [a(caja((-2.4 + i * .55 + .27, 1.465, .78), (.16, .02, .016), MET, bisel=.004)) for i in range(8)]
    for i in range(29):
        for j in range(4): a(caja((-2.33 + i * .152, 2.09, 1.01 + j * .152), (.146, .02, .146), az, bisel=.004))
    for x in (-1.9, -1.2): a(caja((x, 1.92, 2.05), (.68, .34, .75), mu)); a(caja((x, 1.74, 2.05), (.64, .02, .71), mu, bisel=.012)); a(caja((x + .22, 1.72, 1.80), (.016, .02, .14), MET, bisel=.004))
    a(caja((1.45, 1.78, .945), (.62, .52, .03), NEG, bisel=.01)); [a(cil((1.45 + dx, 1.78 + dy, .965), .09, .015, MET)) for dx in (-.16, .16) for dy in (-.13, .13)]; a(caja((1.45, 1.93, 2.0), (.62, .34, .16), MET, bisel=.02)); a(caja((2.5, 1.72, .95), (.74, .74, 1.9), mat("nevera", (.66, .68, .68), .3, .4), bisel=.05)); a(caja((2.21, 1.335, 1.25), (.03, .04, .5), MET)); a(caja((2.5, 1.345, .95), (.72, .012, .012), NEG, bisel=0)); junta(L, "cocina"); ventana_in(.15, 2.1, 1.98, 1.2, .8, "noche" if noche else "campo", cort=False)
    planta(-2.1, 1.85, .94, 1.); taza(-.9, 1.7, .94); cil((-1.35, 1.8, 1.02), .07, .17, mat("frasco", (.60, .30, .10), .2)); [cil((-1.15 + i * .1, 1.86, 1.0), .035, .12, PAR[i]) for i in range(3)]; 
    if noche: interior(b=.10); luz_area((-1.6, -3, 2.5), (0, .4, 1), 10, 2, (.45, .58, 1)); luz_area((.15, 1.95, 1.98), (.2, -1, .8), 14, .9, (.42, .56, 1))
    else: interior(b=.8); luz_area((.2, 1.2, 2.3), (0, -.3, .9), 60, 1.2, (.9, .95, 1)); luz_area((-1.6, -3, 2.5), (0, .4, 1), 95, 2, (1, .92, .82))
def centro(ciel="dia_nubes", hacia=(-.80, -.60), sol=4.8, noche=False, xmin=-34, xmax=40, libre=((-5, 5),), brillo=1.25):
    """calle de gran ciudad: comercios, toldos, edificios altos, semáforos. Acera norte y -1.15..2.6; fachadas en y=3; calle y -9..-1.35"""
    asf, ace = mtex("asfalto", "asfalto", (.8, .8, .85)), mtex("acera", "acera", (1.0, 1.0, 1.0)); r = np.random.default_rng(11); L = []; suelo(xmin - 60, xmax + 60, -9.2, -1.35, -.3, -.14, asf, "calle"); suelo(xmin - 60, xmax + 60, -60, 60, -.5, -.20, ace, "base")
    for i in range(int(xmin / 1.5), int(xmax / 1.5)): [L.append(caja((i * 1.5, y, -.06), (1.485, d, .12), ace, bisel=.012)) for y, d in ((-.2, 1.86), (1.7, 1.86), (-10.6, 1.86), (-12.4, 1.7))]
    for i in range(int(xmin / 3), int(xmax / 3)): [L.append(caja((i * 3, y, -.07), (2.985, .2, .14), BOR, bisel=.02)) for y in (-1.25, -9.4)]
    for i in range(int(xmin / 4), int(xmax / 4)): L.append(caja((i * 4, -5.3, -.138), (2, .11, .008), mat("linea", (.75, .62, .25), .8), bisel=0))
    for i in range(9): L.append(caja((11.4, -8.7 + i * .85, -.137), (2.4, .45, .008), BLA, bisel=0))
    junta(L, "calle_c"); lad = [mat("lad%d" % i, c, .9, bump=.6, esc=26) for i, c in enumerate(((.34, .13, .08), (.46, .36, .26), (.22, .24, .27), (.40, .22, .14), (.52, .47, .40)))]; tol = [mat("toldo%d" % i, c, .8) for i, c in enumerate(((.45, .07, .06), (.06, .20, .16), (.08, .14, .28), (.55, .33, .06)))]; NOM = ("CAFÉ", "LIBROS", "FOTOS", "PAN", "FLORES", "BARBERÍA", "DISCOS", "TÉ"); k = 0; x = xmin - 4
    def frente(x, w, y, s, h, k, det):
        m = lad[k % 5]; Q = []; a = Q.append; yf = y - s * 0; prof = 12; Fm = ventanas("cfach%d" % (k % 5), m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3], (.05, .09, .13) if not noche else (.65, .42, .14), 1.7, 3.1, .6, .0, .40)
        caja((x + w / 2, y + s * prof / 2, 4.0 + (h - 4.0) / 2), (w - .04, prof, h - 4.0), Fm, "torre", bisel=0); a(caja((x + w / 2, y + s * prof / 2, 2.0), (w - .04, prof - .4, 4.0), m, bisel=0)); a(caja((x + w / 2, y - s * .10, 4.0), (w, .5, .28), BOR)); a(caja((x + w / 2, y - s * .08, h), (w + .1, .6, .5), BOR, bisel=.05))
        if not det: return junta(Q, "frente")
        n = max(1, int(w / 3.6)); dx = w / n
        for i in range(n):
            c = x + dx * (i + .5); pu = i == 0; a(caja((c, y + s * .14, 1.62), (dx - .5, .10, 2.5), NEG)); a(caja((c, y + s * .08, 1.66), (dx - .7, .06, 2.3), mat("vitrina", (.16, .15, .13) if not noche else (1, .66, .30), .10, emi=.10 if not noche else .75), bisel=0)); [a(caja((c + q * (dx - .7) / 3, y + s * .05, 1.66), (.05, .08, 2.3), NEG, bisel=0)) for q in (-1.5, -.5, .5, 1.5)]; a(caja((c, y + s * .06, .28), (dx - .5, .16, .42), tol[(k + 1) % 4]))
            for j in range(5): a(caja((c - (dx - 1.2) / 2 + j * (dx - 1.2) / 4, y + s * .03, .78 + .1 * (j % 2)), (.22, .04, .5 + .2 * (j % 3)), PAR[(j + k) % 6], bisel=.01))
        t = obj("toldo", [(x + .2, y, 3.25), (x + w - .2, y, 3.25), (x + w - .2, y - s * 1.15, 2.72), (x + .2, y - s * 1.15, 2.72), (x + .2, y - s * 1.17, 2.50), (x + w - .2, y - s * 1.17, 2.50)], [(0, 1, 2, 3), (3, 2, 5, 4)], tol[k % 4]); q = t.modifiers.new("s", "SOLIDIFY"); q.thickness = .02; a(t); nf = int((w - .4) / .4)
        for i in range(0, nf, 2): z = .4 * i; o = obj("fr", [(x + .2 + z, y - s * .004, 3.262), (x + .6 + z, y - s * .004, 3.262), (x + .6 + z, y - s * 1.156, 2.732), (x + .2 + z, y - s * 1.156, 2.732), (x + .2 + z, y - s * 1.184, 2.50), (x + .6 + z, y - s * 1.184, 2.50)], [(0, 1, 2, 3), (3, 2, 5, 4)], PAP); a(o)
        a(caja((x + w / 2, y - s * .08, 3.62), (w * .62, .10, .46), AZU)); a(texto(NOM[k % 8], .34, (x + w / 2, y - s * .14, 3.62), PAP, 0 if s > 0 else 180, None)); bpy.context.view_layer.update(); return junta(Q, "frente")
    while x < xmax + 4: w = float(r.uniform(6.5, 9.5)); frente(x, w, 3.0, 1, float(r.uniform(13, 26)), k, True); k += 1; x += w
    x = xmin - 4
    while x < xmax + 4: w = float(r.uniform(6.5, 9.5)); frente(x, w, -13.4, -1, float(r.uniform(8, 12)), k, True); k += 1; x += w
    for i in range(150):      # torres detrás: cierran el horizonte
        y = float(r.uniform(30, 150) if i % 3 else -r.uniform(62, 150)); xx = float(r.uniform(xmin - 130, xmax + 130)); h = float(r.uniform(28, 95)); w = float(r.uniform(12, 20)); c = mezc((.30, .28, .28), (.52, .60, .68), min(.8, abs(y) / 170)); caja((xx, y - (4 if y > 0 else -4), h / 2), (w, w, h), ventanas("ctorre%d" % (i % 5) + ("n" if noche else ""), _v(c * (.8 + .1 * (i % 5))), (.06, .10, .14) if not noche else (.6, .42, .18), 2.2, 3.2, .6, 0, .45), "torre", bisel=0)
    for sx, xx in ((-1, xmin - 34), (1, xmax + 34)):
        for j in range(9): h = float(r.uniform(24, 70)); caja((xx + sx * float(r.uniform(0, 26)), -40 + j * 10, h / 2), (13, 9.4, h), ventanas("ctorre%d" % (j % 5) + ("n" if noche else ""), (.35, .36, .38), (.06, .10, .14), 2.2, 3.2, .6, 0, .45), "torre", bisel=0)
    ok = lambda x: not any(a - .6 < x < b + .6 for a, b in libre)
    for x in range(int(xmin) + 4, int(xmax), 13):
        if ok(x): farola(x, -.85, -1)
        farola(x + 6, -9.9, 1); 
        if ok(x + 3): bote(x + 3, 2.35, (.08, .10, .10)); 
        if ok(x + 7): cil((x + 7, -.55, .22), .34, .46, BOR); tronco("tronquito", [((x + 7, -.55, .3), .06), ((x + 7, -.55, 2.4), .045)], vox=.03); copa("copita", [((x + 7 + a, -.55 + b, 3.0 + c), .55) for a, b, c in ((0, 0, 0), (.35, .2, .3), (-.35, -.1, .35), (0, 0, .8), (.1, -.3, .3))], 420, .13, (.11, .23, .05))
    if ok(1.9): hidrante(1.9, -.75)
    if ok(-8): banco(-8, 2.2)
    for x, y, c, g, k in ((-20, -8.4, (.60, .58, .54), 0, 1), (-9, -8.4, (.34, .06, .05), 0, 0), (4, -8.4, (.10, .12, .14), 0, 0), (22, -8.4, (.62, .60, .56), 0, 1), (-26, -2.35, (.10, .20, .32), math.pi, 0), (17.5, -2.35, (.30, .34, .30), math.pi, 0)):
        if xmin <= x <= xmax and (y < -5 or ok(x)): auto(x, y, c, g, bool(k))
    for x, y, g in ((10, -.95, 1), (12.9, -9.8, -1)): junta([cil((x, y, 1.9), .06, 3.8, NEG), caja((x, y - g * .9, 3.72), (.07, 1.8, .07), NEG), caja((x, y - g * 1.7, 3.3), (.24, .24, .74), NEG, bisel=.03)] + [cil((x - .13, y - g * 1.7, 3.3 + dz), .075, .03, mat("sem" + n_, co, .4, emi=e), "X") for dz, n_, co, e in ((.23, "r", (.9, .05, .03), .2), (0, "a", (.9, .5, .05), .2), (-.23, "v", (.05, .8, .25), 2.2))], "semaforo")
    hojas_piso(xmin, xmax, -1.1, 2.4, 160); [cil((x, -5.9, -.137), .33, .012, mat("tapa", (.10, .10, .105), .6, .6), n=30) for x in (-12, 6)]
    if noche:
        for x in range(int(xmin) + 4, int(xmax), 13): [luz_punto((x + dx, y, 4.7), 420, .12, (1, .72, .42)) for dx, y in ((0, -2.0), (6, -8.7)) if abs(x) < 24]
        luz_area((0, -6, 14), (0, 0, 0), 900, 12, (.35, .5, 1))
    return cielo(ciel, hacia, brillo, sol, 24 if "atardecer" in ciel else (44 if not noche else None), camara=not noche, color_fondo=(.02, .035, .08)) if noche else cielo(ciel, hacia, brillo, sol, 27 if "atardecer" in ciel else 42)
# ───────── cosas
def tarjeta(t1, t2="", w=.60, h=.36, c=None):
    """tarjeta lisa con un nombre legible: grupo que mira a -Y"""
    q = [caja((0, 0, 0), (w, .012, h), c or PAP, bisel=.006), caja((0, -.0065, -h * .40), (w * .9, .002, h * .05), ROJ, bisel=0), texto(t1, .1, (0, -.008, h * .10 if t2 else 0), TIN, 0, w * .84)]
    if t2: q.append(texto(t2, .05, (0, -.008, -h * .18), TIN, 0, w * .56))
    return _g(q, n="tarjeta")
def telefono(c=(.12, .34, .42)): return _g([caja((0, 0, 0), (.076, .010, .155), NEG, bisel=.010, seg=4), caja((0, -.0055, 0), (.068, .001, .143), mat("tel%d" % int(c[1] * 99), c, .2, emi=.9), bisel=0)] + [caja((0, -.0062, .04 - i * .025), (.05 - .01 * (i % 2), .0006, .010), BLA, bisel=0) for i in range(4)], n="telefono")
def portatil(c=(.10, .32, .42)): 
    q = [caja((0, 0, .009), (.36, .25, .018), MET, bisel=.006), caja((0, .02, .019), (.31, .12, .002), NEG, bisel=0)]; t = caja((0, .16, .135), (.36, .012, .24), MET, bisel=.006); p = caja((0, .152, .135), (.335, .002, .215), mat("tel%d" % int(c[1] * 99), c, .2, emi=.9), bisel=0)
    for o in (t, p): o.rotation_euler.x = R(-14)
    return _g(q + [t, p], n="portatil")
def libreta(): return _g([caja((0, 0, .008), (.20, .27, .016), ROJ, bisel=.004), caja((0, 0, .017), (.188, .256, .004), PAP, bisel=0)] + [caja((0, .09 - i * .024, .0195), (.15 - .03 * (i % 3), .004, .0006), TIN, bisel=0) for i in range(8)], n="libreta")
def billete(): v = mat("billete", (.20, .38, .22), .8); return _g([caja((0, 0, 0), (.156, .003, .066), v, bisel=0), caja((0, -.002, 0), (.142, .0006, .052), mat("billete2", (.50, .62, .44), .8), bisel=0), cil((0, -.0026, 0), .018, .0008, v, "Y", bisel=False), texto("$", .026, (0, -.0034, 0), PAP, 0, None, extr=.0002)], n="billete")
def moneda(r=.03): o_ = mat("oro", (.80, .52, .12), .28, .95); return _g([cil((0, 0, 0), r, r * .18, o_, "Y"), cil((0, 0, 0), r * .82, r * .21, mat("oro2", (.62, .38, .08), .35, .95), "Y"), texto("$", r * 1.2, (0, -r * .115, 0), o_, 0, None, extr=r * .02)], n="moneda")
def alcancia(c=(.72, .34, .34)):
    m = mat("alcancia", c, .25); bm = bmesh.new(); esfera(bm, (0, 0, .13), (.13, .10, .10), 4); esfera(bm, (-.13, 0, .13), (.035, .045, .04)); [tubo(bm, (a, b, .06), (a, b, .012), .024) for a in (-.07, .07) for b in (-.05, .05)]; [esfera(bm, (-.07, s * .05, .225), (.02, .014, .03)) for s in (-1, 1)]
    return _g([fundir("alcancia", bm, m, .006, 4), caja((.01, 0, .231), (.05, .010, .006), NEG, bisel=0)], n="alcancia")
def caja_carton(w=.42, d=.32, h=.28): ca = mat("carton", (.46, .30, .16), .9, bump=.2, esc=60); return _g([caja((0, 0, h / 2), (w, d, h), ca, bisel=.005), caja((0, 0, h + .001), (.05, d, .003), mat("cinta", (.62, .50, .32), .5), bisel=0)], n="carton")
def puerta(x, y, g=0., k=0):
    """puerta con marco; devuelve la hoja (gira en Z desde la bisagra)"""
    M = [caja((s * .50, 0, 1.06), (.10, .16, 2.12), BLA) for s in (-1, 1)] + [caja((0, 0, 2.15), (1.10, .16, .10), BLA)]; G = _g(M, (x, y, 0), 0, "marco"); G.rotation_euler.z = g; h = _g([caja((.45, 0, 1.04), (.90, .045, 2.06), PUE[k % 3], bisel=.008), caja((.45, -.025, 1.55), (.62, .01, .70), PUE[k % 3], bisel=.006), caja((.45, -.025, .62), (.62, .01, .80), PUE[k % 3], bisel=.006), cil((.82, -.05, 1.0), .03, .06, mat("laton", (.60, .42, .14), .3, .9), "Y")], (-.45, 0, 0), 0, "hoja"); h.parent = G; return h
