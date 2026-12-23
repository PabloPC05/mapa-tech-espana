# Seguimiento de ediciones · 23 de diciembre de 2026

Comparación manual de 14 páginas españolas ajenas a las ocho semillas. Una descarga por página con el lector del proyecto y agente genérico. Se reprodujo el mismo HTML con la base `a27cd30` y con el cambio. Para ediciones de 2026 se simuló el 1 de enero de 2026 y para las de 2027, el 23 de diciembre de 2026. La muestra sirve para detectar errores de extracción. No estima el descubrimiento ni la cobertura nacional.

Se proporcionó solo el nombre a `structured`, `schedule`, `location` y `eligibility`, sin municipio ni organizador. Se evaluó cada campo de forma independiente, aun si otro fallaba. En la tabla figura la referencia manual. Un guion indica falta de prueba suficiente en la página, también para público cuando el organizador estudiantil no queda acreditado. Las dos fechas de un intervalo tienen que ser correctas.

| Página | Celebración | Municipio | Público estudiantil | Error u omisión inicial |
|---|---|---|---|---|
| [Grok Build Hackathon](https://alicantetechvibes.com/february-20-grok-build-hackathon-alicante/) | 20 feb 2027 | Alicante | — | Municipio |
| [ETSIIdIA](https://etsiidia.asociacioniacus.es/programa/) | 25 ene 2027 | Sevilla | — | Ninguno |
| [EURIChallenge](https://eurielec.etsit.upm.es/eurichallenge) | 13–15 nov 2026 | Madrid | Sí | Solo el 15, público omitido |
| [HackUPC](https://hackupc.com/) | 24–26 abr 2026 | Barcelona | Sí | Fecha y municipio |
| [HackVigo](https://hackvigo.com/) | — | Vigo | Sí | Público |
| [Human AI](https://humanai.solstic.io/) | 25–26 feb 2027 | Madrid | Sí | Municipio y público |
| [IndesIAhack](https://indesiahack.org/) | 25–27 nov 2026 | Madrid | Sí | Solo 26–27, municipio omitido |
| [More Than a Hack](https://landing.mobileworldcapital.com/more-than-a-hack-2027) | — | — | — | Presentación final del 2 mar 2027 tomada por toda la competición |
| [Premios Prontuario SIKA Hackathon](https://sikahackathon.com/) | 16 oct 2026 | Madrid | Sí | Municipio |
| [Vixía](https://vixia.osix.tech/) | — | — | — | Ninguno, la fecha es tentativa |
| [barcelonahackathon](https://www.barcelonahackathon.com/es/) | 12–14 feb 2027 | Barcelona | Sí | Público |
| [HSIL Hackathon](https://www.theterminalhub.com/harvard) | 16–17 abr 2027 | Valencia | Sí | Fecha |
| [UAB THE HACK](https://www.uab.cat/web/agenda/detalle-actividad-de-agenda/hackato-2026-32-horas-con-retos-tecnologicos-de-las-empresas-1345830290079.html?detid=1346003229704) | 7–8 nov 2026 | — | Sí | Fecha |
| [CDTM Valencia Hacks](https://www.upv.es/entidades/ade/2026/10/25/cdtm-valencia-hacks-2026-una-oportunidad-para-poner-en-practica-tus-habilidades-de-negocio/) | 21 nov 2026 | Valencia | Sí | Municipio |

| Campo | Aciertos positivos antes → después | Omisiones | Valores erróneos | Abstenciones correctas |
|---|---|---|---|---|
| Fecha completa | 6 → 9 | 3 → 2 | 3 → 0 | 2 → 3 |
| Municipio | 5 → 11 | 6 → 0 | 0 → 0 | 3 → 3 |
| Público | 6 → 10 | 4 → 0 | 0 → 0 | 4 → 4 |

En HackUPC el año del título está separado del intervalo. En HSIL también hay una final en Boston. Ambas fechas quedan sin publicar. HackVigo solo indica el mes. La dirección del pie institucional de la UAB no demuestra sede. En HSIL y UPV la clasificación de público ya acertaba por casualidad con una pregunta sobre criterios y un enlace de navegación. Ahora se cita la respuesta sobre participantes y la convocatoria, respectivamente.

Al exigir los tres campos simultáneamente se pasa de 0 a 6 fichas completas, cuatro de ellas pasadas en la fecha real. La reproducción aparte de las ocho semillas sobre una copia de la base instalada reverificó los nueve IDs sin cambiar sus fechas. Ninguna de las catorce webs se añadió a la configuración.
