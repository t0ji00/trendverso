"""Catálogo curado de temas aleatorios por nicho y plataforma para Trendverso Studio.

Permite proponer o lanzar un tema alineado al nicho fijo de cada red sin gastar
tokens de LLM y evitando repetir títulos ya producidos o en cola.
"""

from __future__ import annotations

import json
import random
import re
import unicodedata
from pathlib import Path
from typing import Any

NICHE_LABELS: dict[str, str] = {
    "facebook": "Finanzas · Pro + Cotidianas · 65-90s",
    "youtube": "Recomendación de Película o Serie · 110-170s",
    "instagram": "Marvel / GTA 6 · Acción · 50-65s",
    "tiktok": "Resumen / Tendencia · 60-90s",
}

TEMPLATE_FILES: dict[str, str] = {
    "facebook": "3-facebook.txt",
    "youtube": "1-youtube.txt",
    "instagram": "2-instagram.txt",
}

TOPIC_BANK: dict[str, list[dict[str, str]]] = {
    "facebook": [
        {
            "style": "pro",
            "title": "Interés compuesto vs. inflación: el costo real de dejar $10,000 en cuenta corriente",
            "prompt": "Compara en dólares el poder adquisitivo tras 5 y 10 años entre efectivo inmóvil, inflación anual promedio y un instrumento indexado. Verifica datos históricos reales (Fed / S&P 500).",
            "cierre": "¿Dónde mantienes tu liquidez hoy para que no pierda valor?",
        },
        {
            "style": "pro",
            "title": "La regla del 72: cómo calcular en 5 segundos cuándo se duplica tu capital o tu deuda",
            "prompt": "Explica la fórmula matemática 72 / tasa anual con dos ejemplos en dólares: una inversión al 8% anual vs. una tarjeta de crédito al 36% anual.",
            "cierre": "¿Ya aplicaste la regla del 72 a tus inversiones o deudas?",
        },
        {
            "style": "pro",
            "title": "Deuda buena vs. deuda mala: cuándo el apalancamiento multiplica patrimonio y cuándo lo destruye",
            "prompt": "Diferencia crédito productivo con flujo positivo (activo que paga la cuota y deja margen) frente a deuda de consumo con interés compuesto en contra. Tono de asesor financiero, cifras en dólares.",
            "cierre": "¿Qué criterio usas antes de tomar un financiamiento?",
        },
        {
            "style": "pro",
            "title": "CAT y APR real en tarjetas de crédito: el costo oculto que no ves en la tasa nominal",
            "prompt": "Desglosa con cifras en dólares la diferencia entre tasa nominal anunciada y Costo Anual Total / APR incluyendo comisiones, seguros y capitalización mensual.",
            "cierre": "¿Revisas el CAT o APR efectivo antes de financiar con tarjeta?",
        },
        {
            "style": "pro",
            "title": "ETFs indexados al S&P 500 vs. fondos activos bancarios: el impacto de un 2% en comisiones",
            "prompt": "Simula en dólares una inversión a 20 años comparando un ETF de bajo costo (0.05% anual) frente a un fondo tradicional con comisión de 2% anual usando fuentes verificadas de SPIVA/Vanguard.",
            "cierre": "¿Revisas la comisión anual de los fondos donde inviertes?",
        },
        {
            "style": "pro",
            "title": "La regla del 4% para el retiro: cuánto capital necesitas realmente para vivir de tus inversiones",
            "prompt": "Explica el origen del Trinity Study (con fuente) y calcula en dólares cuánto patrimonio requiere una renta mensual de $2,000 USD sin agotar el capital.",
            "cierre": "¿Qué ingreso mensual objetivo te daría tranquilidad financiera?",
        },
        {
            "style": "pro",
            "title": "Fondo de liquidez de 6 meses: por qué no debe estar ni bajo el colchón ni en acciones volátiles",
            "prompt": "Explica cómo estructurar un fondo de emergencia/liquidez en instrumentos de renta fija de alta liquidez (letras del Tesoro, cuentas remuneradas) frente a activos volátiles.",
            "cierre": "¿Cuántos meses de gastos fijos cubre hoy tu reserva líquida?",
        },
        {
            "style": "pro",
            "title": "Flujo de caja vs. utilidad neta: por qué personas con ingresos altos quiebran igual",
            "prompt": "Analiza el descalce de fechas de cobro/pago y gastos fijos elevados con un caso numérico en dólares de un profesional o empresa rentable en papel pero ilíquida.",
            "cierre": "¿Controlas tu flujo de caja mensual o solo miras cuánto ingresas?",
        },
        {
            "style": "pro",
            "title": "Activos vs. pasivos reales: por qué tu automóvil y tu vivienda propia no siempre son activos",
            "prompt": "Define activo y pasivo desde flujo de efectivo contable vs. flujo de caja real: depreciación, mantenimiento, impuestos y costo de oportunidad en dólares.",
            "cierre": "¿Tus bienes principales te generan flujo o te cuestan dinero cada mes?",
        },
        {
            "style": "pro",
            "title": "Cómo las decisiones de tasas de la Reserva Federal mueven tu hipoteca, tus bonos y tus acciones",
            "prompt": "Explica la transmisión de tasas de interés de bancos centrales al costo del crédito, rendimiento de renta fija y valoración de empresas.",
            "cierre": "¿Ajustas tu estrategia cuando suben o bajan las tasas de referencia?",
        },
        {
            "style": "pro",
            "title": "Diversificación real vs. falsa diversificación: tener 5 fondos que compran las mismas empresas",
            "prompt": "Muestra cómo muchos portafolios creen estar diversificados pero repiten las mismas tecnológicas de gran capitalización, y cómo diversificar por clases de activos y geografías.",
            "cierre": "¿Sabes realmente en qué activos está invertido tu portafolio?",
        },
        {
            "style": "pro",
            "title": "Planificación fiscal legal: el error de enfocarse en el rendimiento bruto y olvidar los impuestos",
            "prompt": "Compara rendimiento bruto vs. rendimiento neto después de impuestos sobre ganancias de capital y dividendos, destacando cuentas diferidas y deducciones legales.",
            "cierre": "¿Calculas tus rendimientos antes o después de impuestos?",
        },
        {
            "style": "pro",
            "title": "El costo exponencial de posponer la inversión 10 años: números reales de los 25 a los 35 años",
            "prompt": "Compara con cifras en dólares cuánto acumula a los 60 años quien invierte $300/mes desde los 25 vs. quien invierte $600/mes desde los 35 a igual tasa anual.",
            "cierre": "¿Qué le dirías a alguien que espera ganar más para empezar a invertir?",
        },
        {
            "style": "pro",
            "title": "Sistema francés vs. capitalización en préstamos largos: por qué pagas intereses primero",
            "prompt": "Explica cómo funciona la tabla de amortización francesa en hipotecas y préstamos largos y el impacto en dólares de hacer abonos anticipados al capital en los primeros años.",
            "cierre": "¿Has simulado cuánto ahorras adelantando capital en un préstamo?",
        },
        {
            "style": "pro",
            "title": "El negocio real de los bancos con tu saldo a la vista y cómo funciona la reserva fraccionaria",
            "prompt": "Explica de manera rigurosa qué hace un banco con los depósitos, el margen de intermediación (spread entre lo que te pagan y lo que cobran) y cómo aprovecharlo.",
            "cierre": "¿Tu dinero está trabajando para el banco o para ti?",
        },
        {
            "style": "pro",
            "title": "Cobertura cambiaria y activos dolarizados: cómo proteger patrimonio ante la devaluación",
            "prompt": "Analiza el riesgo de concentración en una sola moneda local y cómo los activos productivos internacionales y bonos soberanos equilibran el riesgo cambiario.",
            "cierre": "¿Qué porcentaje de tu patrimonio está protegido en moneda fuerte?",
        },
        {
            "style": "pro",
            "title": "El triángulo de las inversiones: liquidez, riesgo y rentabilidad (por qué nadie te da las 3)",
            "prompt": "Explica por qué toda promesa de alta rentabilidad, cero riesgo y liquidez inmediata es una señal de alerta financiera o fraude.",
            "cierre": "¿Qué señal de alerta revisas primero antes de invertir?",
        },
        {
            "style": "pro",
            "title": "Presupuesto base cero aplicado a altos ingresos: cómo frenar la inflación de estilo de vida",
            "prompt": "Explica cómo asignar cada dólar de ingreso antes de que llegue al banco (ahorro/inversión automatizada primero, estructura fija, margen discrecional) para evitar el lifestyle creep.",
            "cierre": "¿Tu porcentaje de ahorro sube cuando suben tus ingresos?",
        },
        {
            "style": "pro",
            "title": "Seguros como herramienta patrimonial: qué riesgos debes transferir y cuáles asumir tú",
            "prompt": "Analiza la gestión de riesgo profesional: cobertura catastrófica (salud mayor, responsabilidad civil, vida temporal si hay dependientes) vs. sobreasegurar riesgos menores.",
            "cierre": "¿Tienes claro qué riesgo financiero podría descapitalizarte mañana?",
        },
        {
            "style": "pro",
            "title": "Método avalancha vs. bola de nieve en deudas: cuánto dinero exacto cuesta la psicología",
            "prompt": "Compara matemáticamente con cifras en dólares pagar primero la tasa más alta (avalancha) vs. el saldo menor (bola de nieve) sobre 3 créditos reales.",
            "cierre": "¿Prefieres ahorrar más intereses o liberar flujo psicológico rápido?",
        },
        {
            "style": "pro",
            "title": "El error más caro al invertir: vender en pánico durante caídas y perder los mejores días del mercado",
            "prompt": "Cita estudios verificados (J.P. Morgan / Morningstar) sobre cómo perderse apenas los 10 mejores días de bolsa en 20 años reduce a la mitad el retorno histórico.",
            "cierre": "¿Qué haces con tu portafolio cuando el mercado cae un 15%?",
        },
        {
            "style": "pro",
            "title": "Ahorro, inversión y especulación: tres herramientas distintas que la mayoría confunde",
            "prompt": "Define horizonte, riesgo, flujo esperado y papel patrimonial de cada uno con ejemplos concretos en dólares.",
            "cierre": "¿Tu dinero actual está ahorrado, invertido o especulando?",
        },
        {
            "style": "cotidiano",
            "title": "Pagar solo el mínimo de la tarjeta: cuánto tiempo y dinero extra terminas pagando por $1,000 de deuda",
            "prompt": "Tema cotidiano claro con ejemplo numérico en dólares (tasa promedio real de tarjetas): muestra cuántos años tardas y cuánto pagas de intereses si solo cubres el mínimo vs. un pago fijo mayor.",
            "cierre": "¿Alguna vez caíste en la trampa de pagar solo el mínimo?",
        },
        {
            "style": "cotidiano",
            "title": "Gastos hormiga y suscripciones fantasma: cómo fugas de $5 diarios se vuelven más de $1,800 al año",
            "prompt": "Historia práctica con cifras concretas de pequeños gastos diarios y apps que se cobran solas cada mes, más un método en 10 minutos para auditarlas y cortarlas.",
            "cierre": "¿Cuánto crees que pagas al mes en suscripciones que ni usas?",
        },
        {
            "style": "cotidiano",
            "title": "Por qué ganas más dinero que hace 3 años pero sigues llegando justo a fin de mes",
            "prompt": "Explica de forma cercana la trampa de subir tus gastos cada vez que sube tu ingreso y cómo automatizar la diferencia antes de gastarla.",
            "cierre": "¿Te ha pasado que ganas más y aun así te queda lo mismo?",
        },
        {
            "style": "cotidiano",
            "title": "Compras a «meses sin intereses»: el truco psicológico que te hace gastar más de lo que puedes pagar",
            "prompt": "Muestra con un ejemplo en dólares cómo acumular varias cuotas pequeñas «sin intereses» termina bloqueando más del 40% del sueldo mensual y empujando a atrasos con mora.",
            "cierre": "¿Usas cuotas sin intereses con límite fijo o se te acumulan?",
        },
        {
            "style": "cotidiano",
            "title": "Prestar dinero a amigos o familiares: las 3 reglas prácticas para no perder tu dinero ni la relación",
            "prompt": "Situación cotidiana reconocible en español neutro: cuánto prestar sin dañar tu estabilidad, por qué dejar fechas claras por escrito y cómo decir no sin culpa.",
            "cierre": "¿Has perdido una amistad o familiar por prestar dinero?",
        },
        {
            "style": "cotidiano",
            "title": "Auto nuevo vs. auto usado de 3 años: cuánto dinero pierdes solo al sacarlo de la agencia",
            "prompt": "Compara con datos reales de depreciación automotriz (aprox. 20% primer año, 40-50% a 3-5 años) y cifras en dólares el costo total incluyendo seguro y financiamiento.",
            "cierre": "¿Comprarías auto nuevo de agencia o seminuevo con 3 años?",
        },
        {
            "style": "cotidiano",
            "title": "Regla 50/30/20 en la vida real: cómo adaptarla cuando tus gastos fijos ya superan el 50%",
            "prompt": "Explica de forma sencilla el presupuesto 50/30/20 y cómo ajustarlo de forma realista (ej. 65/20/15 o 70/20/10) en ciudades donde vivienda y comida cuestan más.",
            "cierre": "¿Qué porcentaje de tus ingresos se va hoy en gastos fijos?",
        },
        {
            "style": "cotidiano",
            "title": "Finanzas en pareja sin discusiones: cuentas separadas, cuenta conjunta o sistema proporcional",
            "prompt": "Compara con números sencillos en dólares los 3 modelos de dinero en pareja (todo junto, mitad y mitad, o aporte proporcional al ingreso) y cuál evita conflictos cuando ganan distinto.",
            "cierre": "¿Cuál de los 3 métodos funciona mejor en pareja según tú?",
        },
        {
            "style": "cotidiano",
            "title": "Las 4 estafas financieras digitales más comunes hoy y cómo detectarlas en 10 segundos",
            "prompt": "Repasa fraudes reales frecuentes (falsos enlaces bancarios, inversiones con retorno diario garantizado, soporte técnico falso, préstamos que piden pago previo) con fuentes oficiales.",
            "cierre": "¿Cuál de estas estafas han intentado hacerte recientemente?",
        },
        {
            "style": "cotidiano",
            "title": "Cómo armar tus primeros $1,000 de fondo de emergencia desde cero en 90 días",
            "prompt": "Plan cotidiano paso a paso con ejemplos numéricos claros: meta semanal, venta de cosas sin uso, recorte temporal y cuenta separada para no tocarlo.",
            "cierre": "¿Cuánto tiempo te tomaría juntar tus primeros $1,000 de respaldo?",
        },
        {
            "style": "cotidiano",
            "title": "Compras por impulso en ofertas y descuentos: la regla de las 48 horas que salva tu presupuesto",
            "prompt": "Explica cómo el marketing de urgencia («solo hoy», cuenta regresiva) dispara compras innecesarias y cómo aplicar la pausa de 48 horas con resultados medibles.",
            "cierre": "¿Qué fue lo último que compraste en oferta y casi no usaste?",
        },
        {
            "style": "cotidiano",
            "title": "Alquilar vs. comprar vivienda hoy: cuándo rentar no es «tirar el dinero»",
            "prompt": "Compara con cifras sencillas en dólares cuota hipotecaria, enganche/inicial, mantenimiento e impuestos frente a alquilar e invertir la diferencia.",
            "cierre": "Con los precios de hoy, ¿prefieres alquilar o comprar?",
        },
        {
            "style": "cotidiano",
            "title": "Cómo negociar una tasa más baja o eliminar comisiones en tu banco con una sola llamada",
            "prompt": "Guion práctico y respetuoso paso a paso para pedir exoneración de anualidad de tarjeta o reducción de tasa si tienes buen historial.",
            "cierre": "¿Sabías que puedes pedir que te quiten la anualidad de la tarjeta?",
        },
        {
            "style": "cotidiano",
            "title": "Viajar y tomar vacaciones sin quedar pagando cuotas todo el año siguiente",
            "prompt": "Método simple de «fondo de vacaciones» con aportes automáticos mensuales y reservas anticipadas para disfrutar sin resaca financiera.",
            "cierre": "¿Ahorras antes de viajar o pagas el viaje meses después?",
        },
        {
            "style": "cotidiano",
            "title": "Apps de préstamos rápidos en minutos: los intereses reales que casi nadie lee antes de aceptar",
            "prompt": "Explica de forma directa los costos ocultos (comisión por apertura + tasa diaria/semanal anualizada) y los riesgos con fuentes de protección al consumidor.",
            "cierre": "¿Has revisado el costo anual real de esas apps de préstamo rápido?",
        },
        {
            "style": "cotidiano",
            "title": "5 errores silenciosos al usar tarjeta de débito vs. tarjeta de crédito en compras diarias",
            "prompt": "Explica seguridad ante fraudes, cargos retenidos en hoteles/autos, historial crediticio y uso correcto de tarjeta de crédito como medio de pago total a fin de mes.",
            "cierre": "Para compras diarias y en línea, ¿usas débito o crédito?",
        },
    ],
    "youtube": [
        {
            "title": "Thriller psicológico reciente en tendencia que atrapa desde el minuto uno",
            "prompt": "Busca UNA sola película o serie de thriller psicológico estrenada recientemente o en tendencia actual en streaming. Confirma en qué plataforma se ve en Latinoamérica, da la premisa SIN SPOILERS y usa el gancho «Esta película/serie te recomiendo verla: <NOMBRE>…».",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Serie de ciencia ficción actual mejor valorada para ver este fin de semana",
            "prompt": "Elige UNA sola serie de ciencia ficción reciente y muy comentada (con fuentes confirmadas en Rotten Tomatoes/IMDb y plataforma en Latinoamérica). Empieza con «Esta serie te recomiendo verla: <NOMBRE>…», cero spoilers.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Miniserie corta basada en hechos reales que se devora en una noche",
            "prompt": "Selecciona UNA miniserie reciente o tendencia actual basada en hechos reales, confirma plataforma en Latinoamérica y episodios/duración, sin revelar el desenlace.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Película de acción y suspenso que lidera el top de streaming esta semana",
            "prompt": "Elige UNA sola película de acción/suspenso actualmente en el top de Netflix, Prime Video, Max o Disney+ en Latinoamérica. Explica premisa y reparto confirmado sin spoilers.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Drama criminal o policial aclamado por la crítica que pocos han visto",
            "prompt": "Encuentra UNA serie o película criminal reciente con excelentes reseñas verificadas y confirma dónde verla en Latinoamérica. Sin spoilers del final.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Película de terror o misterio inteligente que está dando de qué hablar",
            "prompt": "Elige UNA película de terror o misterio reciente (sin clichés baratos ni spoilers) confirmando cartelera o plataforma en Latinoamérica.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Joya oculta reciente en Netflix, Prime Video o Max que merece más vistas",
            "prompt": "Selecciona UNA película o serie reciente muy bien calificada pero subestimada, con plataforma verificada en Latinoamérica y 3 razones concretas para verla.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Estreno reciente de cine o streaming con uno de los mejores giros iniciales del año",
            "prompt": "Elige UN estreno reciente en cines o streaming, cuenta únicamente el planteamiento inicial SIN SPOILERS y confirma dónde verla en Latinoamérica.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Serie de misterio y conspiración que vuelve a ser tendencia en redes",
            "prompt": "Selecciona UNA serie de misterio muy comentada en las últimas semanas, verifica plataforma oficial en Latinoamérica y presenta personajes sin spoilers.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Docuserie impactante que todos comentan esta semana en streaming",
            "prompt": "Elige UNA docuserie real reciente en tendencia en streaming Latinoamérica, verifica datos oficiales y plataforma, y explica 3 motivos para verla sin arruinar sorpresas.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
    ],
    "instagram": [
        {
            "title": "Doctor Doom: qué tan poderoso es realmente y por qué asusta hasta a los Vengadores",
            "prompt": "Perfil de personaje poderoso de Marvel (historia breve, magia + armadura tecnológica, hazañas confirmadas en cómics/MCU y punto débil). Diseño genérico propio, sin copiar trajes ni logos.",
            "cierre": "¿Podrán detener a Doom en Doomsday? Comenta tu teoría",
        },
        {
            "title": "Sentry en el MCU: el poder de un millón de soles explosivos y su mayor debilidad",
            "prompt": "Perfil de Sentry y The Void con datos verificados de cómics y anuncios oficiales del MCU, ritmo rápido de acción y visuales propios.",
            "cierre": "¿Quién del MCU podría sobrevivir frente a Sentry?",
        },
        {
            "title": "GTA 6: todo lo confirmado del nuevo mapa de Vice City y Leonida frente a GTA 5",
            "prompt": "Compara escala, ubicaciones y detalles oficiales confirmados por Rockstar Games vs. rumores aclarados como rumores. Estética soleada genérica sin logos oficiales.",
            "cierre": "¿Qué es lo primero que harás al entrar a Vice City?",
        },
        {
            "title": "¿Qué pasaría si Galactus llegara a la Tierra en el MCU actual?",
            "prompt": "Escenario hipotético con mucho ritmo visual, escala cósmica, qué héroes actuales tendrían oportunidad según sus poderes verificados.",
            "cierre": "¿Qué equipo armarías para frenar a Galactus?",
        },
        {
            "title": "Silver Surfer: el verdadero alcance del Poder Cósmico y por qué casi nadie le gana",
            "prompt": "Perfil de poder de Silver Surfer con datos verificados de cómics y novedades confirmadas, destacando su debilidad y comparativa.",
            "cierre": "¿En qué lugar del top de poder lo pones?",
        },
        {
            "title": "Scarlet Witch vs. Doctor Strange: quién gana realmente según sus límites confirmados",
            "prompt": "Versus de alta acción comparando magia del caos, Darkhold y hechicería suprema con hechos de películas y cómics.",
            "cierre": "¿Equipo Wanda o equipo Strange? Déjalo abajo",
        },
        {
            "title": "GTA 6: 5 mecánicas nuevas que cambiarían por completo las persecuciones policiales",
            "prompt": "Distingue claramente lo visto en el tráiler oficial de Rockstar y análisis confirmados vs. especulación/rumores.",
            "cierre": "¿Crees que las persecuciones serán más difíciles que en GTA 5?",
        },
        {
            "title": "Thor en su máximo nivel de los cómics: el poder que el cine todavía no mostró",
            "prompt": "Perfil de versión más poderosa de Thor (Rune King / Odinforce) con hazañas verificadas y punto débil.",
            "cierre": "¿Te gustaría ver ese nivel de poder en cines?",
        },
        {
            "title": "Avengers Secret Wars: qué es Battleworld y por qué cambiaría todo el MCU",
            "prompt": "Explica el concepto oficial de Battleworld en cómics y cómo conecta con lo confirmado oficialmente por Marvel Studios, aclarando qué es teoría.",
            "cierre": "¿Qué universo o equipo esperas ver en Secret Wars?",
        },
        {
            "title": "Molecule Man: el personaje de Marvel que pocos conocen y supera a Thanos",
            "prompt": "Perfil de personaje poderoso menos conocido para el público casual, explicando sus poderes atómicos verificados y debilidad.",
            "cierre": "¿Ya conocías a Molecule Man?",
        },
        {
            "title": "GTA 6: por qué Rockstar dice que será el mundo abierto más vivo jamás creado",
            "prompt": "Recopila hechos confirmados de comunicados de Take-Two/Rockstar y detalles reales del tráiler sin inventar cifras.",
            "cierre": "¿Para qué consola o plataforma lo vas a jugar?",
        },
        {
            "title": "Hulk World Breaker vs. Thanos sin guantelete: análisis de fuerza bruta",
            "prompt": "Versus dinámico con datos reales de cómics/cine y ritmo rápido para Reels.",
            "cierre": "¿Quién cae primero sin gemas de por medio?",
        },
    ],
    "tiktok": [
        {
            "title": "Must-watch recent thriller movie or series you can stream this weekend (no spoilers)",
            "prompt": "Recommendation in ENGLISH of ONE trending thriller movie/series, confirming streaming availability, hook in first 2 seconds with the title, zero spoilers.",
            "cierre": "Would you watch this tonight? Drop it in the comments",
        },
        {
            "title": "Underrated sci-fi series everyone is suddenly talking about (no spoilers)",
            "prompt": "Recommendation in ENGLISH of ONE trending sci-fi series with verified facts and streaming platform, continuous narration.",
            "cierre": "Have you seen this one yet?",
        },
        {
            "title": "Compound interest vs. inflation: what $10,000 loses sitting in cash for 10 years",
            "prompt": "Short professional finance breakdown in English with verified historical inflation and index numbers.",
            "cierre": "Where are you parking your cash right now?",
        },
        {
            "title": "The Rule of 72 explained in 60 seconds with real numbers",
            "prompt": "Fast visual finance explainer in English comparing 8% investing vs. 30% credit card APR.",
            "cierre": "Did you already use the Rule of 72?",
        },
        {
            "title": "Crime miniseries based on a true story you can finish in one weekend",
            "prompt": "Recommendation in ENGLISH of ONE trending true-crime miniseries, verified platform and episode count, zero spoilers.",
            "cierre": "Adding this to your watchlist?",
        },
        {
            "title": "Action movie dominating streaming charts right now (worth the hype?)",
            "prompt": "Recommendation in ENGLISH of ONE trending action movie with verified cast/rating and zero spoilers.",
            "cierre": "Hit or skip? Tell us below",
        },
        {
            "title": "Index ETFs vs. high-fee bank funds: the silent 2% fee trap",
            "prompt": "Professional wealth breakdown in English showing long-term dollar impact of management fees.",
            "cierre": "Do you check expense ratios before buying?",
        },
        {
            "title": "Mind-bending mystery movie with a plot that hooks you immediately",
            "prompt": "Recommendation in ENGLISH of ONE trending mystery film, setup only, zero ending spoilers.",
            "cierre": "Guess the genre twist without spoiling!",
        },
    ],
}


def _normalize_text(text: str) -> str:
    s = unicodedata.normalize("NFKD", text or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^a-z0-9\s]+", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def _existing_titles(root: Path, legacy_output: Path | None = None) -> set[str]:
    """Recopila títulos ya producidos o en cola para evitar repetir temas."""
    seen: set[str] = set()

    def _scan_output(base: Path | None) -> None:
        if not base or not base.exists():
            return
        for run in base.iterdir():
            if not run.is_dir():
                continue
            for fname in ("story.json", "debate.json"):
                fp = run / fname
                if not fp.exists():
                    continue
                try:
                    data = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
                except Exception:
                    continue
                if isinstance(data, dict):
                    t = data.get("title") or data.get("topic") or ""
                    if t:
                        seen.add(_normalize_text(str(t)))
                    winner = data.get("juez", {}).get("winner") if isinstance(data.get("juez"), dict) else None
                    if winner and isinstance(data.get(winner), dict) and data[winner].get("title"):
                        seen.add(_normalize_text(str(data[winner]["title"])))

    _scan_output(root / "output")
    _scan_output(legacy_output)

    temas_dir = root / "logs" / "temas"
    if temas_dir.exists():
        for p in temas_dir.glob("*.txt"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            m = re.search(r"TEMA FIJO:\s*(.+)", txt, re.I)
            if m:
                seen.add(_normalize_text(m.group(1)))

    seen.discard("")
    return seen


def pick_random_topic(
    platform: str,
    root: Path,
    exclude: str = "",
    legacy_output: Path | None = None,
) -> dict[str, Any]:
    """Selecciona un tema aleatorio alineado al nicho de `platform`, evitando repetidos."""
    plat = (platform or "facebook").strip().lower()
    if plat not in TOPIC_BANK:
        plat = "facebook"

    bank = TOPIC_BANK[plat]
    existing = _existing_titles(root, legacy_output=legacy_output)
    excl_norm = _normalize_text(exclude)

    def _matches_any(title: str) -> bool:
        tn = _normalize_text(title)
        if not tn:
            return False
        if excl_norm and tn == excl_norm:
            return True
        for s in existing:
            if tn == s or (len(tn) > 16 and (tn in s or s in tn)):
                return True
        return False

    candidates = [item for item in bank if not _matches_any(item["title"])]
    if not candidates:
        candidates = [item for item in bank if _normalize_text(item["title"]) != excl_norm] or list(bank)

    picked = random.choice(candidates)
    style = picked.get("style", "")
    niche_label = NICHE_LABELS[plat]
    if plat == "facebook" and style in ("pro", "cotidiano"):
        niche_label = "Finanzas · Profesional · 65-90s" if style == "pro" else "Finanzas · Cotidiano · 65-90s"
    return {
        "ok": True,
        "platform": plat,
        "niche": niche_label,
        "style": style,
        "title": picked["title"],
        "prompt": picked.get("prompt", ""),
        "cierre": picked.get("cierre", ""),
        "voice_mode": "normal" if plat == "youtube" else "default",
        "pool_size": len(bank),
        "available_count": len(candidates),
    }


def load_niche_template_text(root: Path, platform: str) -> str:
    """Lee la plantilla del nicho desde marca/plantillas_temas/ o logs/temas_plantillas/."""
    tpl_name = TEMPLATE_FILES.get((platform or "").strip().lower())
    if not tpl_name:
        return ""
    for base in (root / "marca" / "plantillas_temas", root / "logs" / "temas_plantillas"):
        p = base / tpl_name
        if p.exists():
            return p.read_text(encoding="utf-8", errors="ignore").strip()
    return ""
