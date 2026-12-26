# Biblioteca de animación (repos externos) — añadida el 3 dic 2026
Más estilos y técnicas para los videos de Trendverso, hechos 100 % en código (sin modelos de video).
Revisados por seguridad antes de añadirlos (ver abajo). No se ha instalado nada todavía: solo están los archivos.

| Carpeta | Qué trae | Licencia y uso comercial |
|---|---|---|
| `lemo-opuscar/` (lemomo-ai) | 99 estilos de película en 15 categorías: cada uno con su `STYLE.md` (prompt de estilo), guías de director (`DIRECTOR.md`, `TECHNIQUE.md`) y herramientas de render. Sin los videos de demo (se descargan aparte si hacen falta). | Código MIT. Guías CC BY-NC, **pero con permiso explícito para usarlas y adaptarlas en películas propias, también comerciales**; las películas que hagas son tuyas. No se pueden revender ni compartir las guías. |
| `mg-styles-15/` (Vincentwei1021) | 15 estilos de motion graphics, cada uno con su prompt (`prompts/`), código completo (`demos/`) y librerías (`lib/`). | MIT: libre, también comercial. |
| `ClaudeAnimationBase/` (John Heibel) | Kit de animación de personajes en p5.js / p5.brush: guía `ANIMATION_GUIDE.md`, 31 emociones, render a MP4. | MIT. **El personaje "Clawd" es de Anthropic: NO usarlo en nuestros videos**; usar la técnica con personajes propios. |
| `PDoomVideo/` (John Heibel) | Código del videoclip "I'm Upping My P(doom)" (letra sincronizada, render). | **Sin licencia: solo como referencia/inspiración; no copiar el código.** |
| `opus-video-prompts/` (joeseesun) | 18 prompts completos y 54 casos públicos. | Sin licencia declarada: inspiración, no copiar tal cual. |
| `awesome-opus5-5-videos/` (yihui-dev) | 703 prompts de videos virales hechos con Claude, con enlace a cada video original. | Lista MIT; cada prompt es de su creador: inspiración. |
| `awesome-claude-5-5-videos/` (athemeroy) | Guía de campo para hacer videos con Claude: flujos, herramientas, pruebas. | CC BY 4.0 (citar si se copia texto). |

## Revisión de seguridad (3 dic 2026)
- Ningún `package.json` tiene scripts de instalación automáticos (preinstall/postinstall).
- Dependencias conocidas: three, p5, p5.brush, d3, playwright-core, puppeteer-core, opentype.js.
- No se encontraron comandos peligrosos (curl|bash, base64 ejecutado, cambios en ~/.ssh, ~/.zshrc, launchctl, crontab, sudo).
  Los `eval`/`new Function` que aparecen leen datos propios de cada demo (subtítulos, tiempos), no cosas de internet.
- Los scripts de red solo clonan de GitHub (el repo oficial de cada proyecto).
- El plugin de lemo-opuscar es solo una skill (sin hooks que se ejecuten solos).
- No hay texto que intente dar órdenes ocultas a la IA.
- Reglas al usarlos: no ejecutar `setup.sh deps` ni `npm install` sin revisar qué instala; nada de Clawd, logos ni
  personajes con derechos; música y efectos solo con licencia comercial.

## Cómo se usan en Trendverso
- Para un video: elegir un estilo (p. ej. `lemo-opuscar/styles/watercolor/STYLE.md` o `mg-styles-15/prompts/03-isometric.md`),
  y pedir al director que lo siga con nuestro guion verificado, en vertical 1080x1920.
- Ideas de formato y ganchos: `awesome-opus5-5-videos/prompts/` y `opus-video-prompts/`.

## 8. claude-animation-skills (añadido 7 dic 2026)
Repo MIT de Artem Novitckii: 11 estilos (low-poly PS1, kurzgesagt, minecraft, stick-figure, zach-d-films 3D caricatura, minimalistic-graphics, map-route, breakdown, graph, dan-koe) + extra/animation-3d (look juguete 3D, sirve para isométrico). En el pipeline se piden como «cas:<estilo>»; el animador libre recibe SKILL.md y el código de referencia (three.js/GSAP) y recrea el look.

## 9. remotion-skills — Skills oficiales de Remotion (añadido 7 dic 2026)
De remotion-dev (v4.0.549). Instaladas en `animador-remotion/.claude/skills/` (14 skills: best-practices, captions, elements, maps, multimedia, render…).
El animador las lee SIEMPRE antes de escribir código: evitan patrones web que se rompen al renderizar y mejoran timing, transiciones, textos y audio.
Licencia: Remotion es gratis para individuos y empresas de hasta 3 personas; empresas más grandes necesitan licencia de empresa.

## 10. hyperframes — Skills de HyperFrames (HeyGen) (añadido 7 dic 2026)
Apache 2.0. Solo las skills (sin el monorepo). Se piden como «hf:<tema>» (hf:motion, hf:story, hf:look, hf:film, hf:overlays):
el animador recibe sus guías de historia, movimiento, look, sonido, subtítulos y revisión, y anima en Remotion.
No usamos: el CLI de HyperFrames (envía «usage notes» a HeyGen), «reverse-any-video» (es de pago y sirve para copiar videos ajenos) ni HeyGen avatars.
Revisión de seguridad: sin scripts de instalación automáticos ni comandos peligrosos; las menciones a .ssh/.env son listas de rutas que el propio código PROTEGE.
