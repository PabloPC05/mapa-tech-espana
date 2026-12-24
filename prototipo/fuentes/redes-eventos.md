# Redes técnicas estudiantiles · 24 de diciembre de 2026

## IEEE vTools

La [API pública v8](https://events.vtools.ieee.org/api/doc/events) indica «Supplying spoid without a named feed also returns a 400 error». No se localizó un UID de España ni de Región 8. El [calendario español](https://ieeespain.org/events/?ical=1) devolvió cero bytes y su API Tribe cero resultados. La página de [condiciones generales](https://www.ieee.org/site_terms_conditions.html) respondió HTTP 202 sin cuerpo. Se usa únicamente la API documentada. [Robots](https://events.vtools.ieee.org/robots.txt) indica «Crawl-delay: 60» y permite la ruta de la API. Se adelanta la consulta de robots al comienzo del ciclo y se lee una página después de las agendas.

Una ventana de 182 días produjo 372 registros en tres páginas de 150, 150 y 72. La sección R80023 y el país ES coincidieron en cuatro. Las tres altas proceden de capítulos profesionales con público estudiantil. Ninguna se atribuye a una rama por coincidencia de ciudad. La cuarta, [IPAS](https://events.vtools.ieee.org/m/563249), reúne profesionales e investigadores y solo acredita la universidad como sede.

| Ficha | Sede | Fechas | Evidencia |
|---|---|---|---|
| [Winter School on AI for 6G](https://events.vtools.ieee.org/m/595133) | Las Palmas de Gran Canaria | 20–22 ene 2027 | «dedicated Student Workshop Session». La [UC3M](https://eventos.uc3m.es/156019/detail/3rd-winter-school-on-ai-for-6g-communications.html) coincide en los días pero difiere en las horas. Solo se publican días. |
| [IEEE Cybersec Spain y OWASP](https://events.vtools.ieee.org/m/596316) | Madrid | 22 ene 2027 | «para acercar a profesionales, estudiantes e investigadores». Nivel sin especificar. |
| [CiberFP](https://events.vtools.ieee.org/m/596317) | Madrid | 18 feb 2027 | Jornada FP con proyectos de fin de ciclo. El [organizador](https://ciberfp.es/) confirma alumnado y sede. |

En una copia de c11 con las demás colas aplazadas se reprodujeron las respuestas reales durante dos vueltas. De 23 a 26 activos y después 26, sin duplicados. Tres lecturas de API y hasta tres de robots por vuelta, distribuidas en tres ciclos de seis, con 64,31 s en frío para robots y la primera página en solitario. La paginación es móvil. La ausencia de una fila nunca inicia una retirada.

Se comprobó también la [rama UNED en abril de 2025](https://events.vtools.ieee.org/m/472332), virtual sin país y con código STBR. El [IEEE Day de Badajoz](https://events.vtools.ieee.org/m/574759) ya estaba creado en agosto de 2026, pero su ficha no demuestra público estudiantil. La [reunión de diciembre](https://events.vtools.ieee.org/m/601799) es administrativa pese a su categoría Technical. No se recorrió el histórico mundial para estimar octubre.

## Sin adaptador

- [BEST central](https://www.best.eu.org/terms.jsp) prohíbe expresamente «using any robots, spiders, data mining or scraping technology» sin permiso escrito. Revisar también el directorio preexistente. [Valladolid](https://bestvalladolid.org/eventos/) muestra ediciones pasadas. Su [aviso](https://bestvalladolid.org/aviso-legal/) aclara que «no constituyen una convocatoria abierta». [Madrid Carlos III](https://bestuc3m.es/events/) y [Barcelona](https://bestbarcelona.org/web/courses-ca/) tampoco aportaron citas futuras verificables.
- Los avisos de [Madrid](https://www.42madrid.com/aviso-legal/), [Málaga](https://www.42malaga.com/aviso-legal/), [Urduliz](https://www.42urduliz.com/aviso-legal/) y [Barcelona](https://www.42barcelona.com/avis-legal/) restringen las copias a uso personal con comunicación previa y prohíben enlaces «a secciones de este sitio web distintas de la página principal» sin autorización. Incompatible con las fichas enlazadas del catálogo.
- [EESTEC Madrid](https://api.eestec.net/api/branches/madrid/events) expone doce entradas en la primera página, ninguna futura. En los dos últimos cursos solo hay un Workshop presencial en Madrid, en abril de 2026. El resto son encuentros sociales, internos o en línea. No se encontró un aviso específico en la respuesta pública de la API.
- [ACM UPM](https://upm.acm.org/wp/calendario/) remite a Google Calendar, cuyo [robots](https://calendar.google.com/robots.txt) prohíbe la ruta. [SWERC](https://swerc.eu/2026/) ya terminó. No se localizó API o iCal estudiantil español con nuevas citas de ICPC, OSUM o Startup Weekend. [Valencia](https://startupweekendvalencia.com/) ofrece JSON-LD para una cita generalista y figura ya en HackathonHub.
