# Agendas universitarias · P1 · 24 de diciembre de 2026

Rama `p1/agendas-campus` sobre `3a5a3b1`. Revisión de las 89 universidades del censo. La partida de RONDA4 era de 25 públicas y 3 privadas **con fuente configurada**. La comprobación de lectura da **43/50 públicas y 27/39 privadas**. Quedan 19 sin lectura acreditada. No se dan de alta organizaciones por esta vía.

Considero leída una agenda si hay enlaces a fichas con fecha en el listado o, en índices sin fechas de celebración, una ficha de control con fecha. Puede tratarse de un archivo o una escuela. Esto no garantiza actividad futura, elegibilidad, ni cobertura de todas las facultades. De las 48 nuevas fuentes, 47 superaron la lectura y Ávila quedó en aviso. También comprobé las 26 fuentes Symposium previas y el calendario Tribe de La Laguna. Hay universidades con varias fuentes.

## Qué entra

Prueba de descubrimiento sobre una copia de la base, sin eventos activos ni cola de agregadores previa. Repetí las mismas respuestas públicas con tres fechas de corte. Cada grupo tuvo su propio cupo. Los resultados no son el total del sistema ni una comparación con la ronda anterior, que usaba otros ciclos y otras fuentes.

| Fecha simulada | Nuevas fuentes, 6 ciclos | Symposium anterior, 3 ciclos | Suma de fichas futuras distintas |
|---|---:|---:|---:|
| 01/10/2026 | 5 | 5 | 10 |
| 01/11/2026 | 3 | 4 | 7 |
| 24/12/2026 | 1 | 1 | 2 |

**La fecha simulada solo filtra por celebración.** No tenemos instantáneas de octubre y noviembre. De las cinco nuevas fichas, solo La Rioja acredita publicación antes del 1 de octubre. Ninguna de las tres que siguen siendo futuras el 1 de noviembre acredita publicación para esa fecha. Las cinco se revisaron a mano, con 0 falsos positivos detectados. Dos se celebraron en octubre, dos en noviembre y una sigue abierta en el horizonte de búsqueda de diciembre.

| Celebración | Ficha nueva y prueba de público y lugar | Rastro temporal de la fuente |
|---|---|---|
| 22–29/10/2026 | [Hackathon UR Startup Camp](https://www.unirioja.es/actividades/hackathon-ur-start-up-camp-2026/). Dirigido a estudiantes de la Universidad de La Rioja, aula 105 del Politécnico. Sin municipio inferido. | WebPage.datePublished del 29/09. |
| 22/10/2026 | [Juernes de UCAEmprende, microcréditos](https://emprende.uca.es/actividades/juernes-de-ucaemprende-microcreditos-experiencia-emprendedora/). Abierto a estudiantes y otros perfiles. Ciudad indicada, Cádiz. | WordPress post_date del 16/10, indicio editorial. |
| 20/11/2026 | [Networking de Mujeres Emprendedoras](https://canal.ugr.es/actividad/networking-de-mujeres-emprendedoras-de-la-universidad-de-granada/). Incluye expresamente al estudiantado en el Centro de Emprendimiento de la UGR. | WebPage.datePublished del 19/11. |
| 24/11/2026 | [¡Prepárate y juégatela!](https://agenda.ual.es/eventos/preparate-y-juegatela-lo-que-aprendi-emprendiendo-antes-de-los-30/). Conferencia de emprendimiento para estudiantes de la UAL. El auditorio consta en HTML, el público y la fecha en JSON-LD. | Sin fecha de anuncio acreditada. |
| 24/02/2027 | [Hackathon Humanización](https://eventos.comillas.edu/163222/detail/hackathon-humanizacion-2027.html). Invitación explícita a estudiantes, aula 206 del campus Arrupe, Madrid. | Inscripción desde el 23/11/2026 según offers.validFrom. |

En una comprobación separada de la [tercera página de UCA Emprende](https://emprende.uca.es/actividades/page/3/) entró el [Ideatón Ríos urbanos y cambio climático](https://emprende.uca.es/actividades/ideaton-rios-urbanos-cambio-climatico/) del 27/10, dirigido al estudiantado en la biblioteca del campus de Puerto Real. WordPress indica 05/10. Está fuera de la paginación ordinaria y de las cifras.

Las cinco fichas del grupo previo fueron el encuentro de informática de Valladolid del 21/10, los tres actos de emprendimiento de Huelva del 25/11, 10/12 y 21/12 y la olimpiada de Sevilla del 19/02/2027. Se pueden contrastar en el [inventario anterior](agendas.md). La Laguna se comprobó aparte y no entra en estas sumas.

## Cambio de criterio al integrar

La medición anterior exigía que la ficha nombrara a los estudiantes. Desde la integración, un acto presencial de tecnología o emprendimiento en la agenda de una universidad del censo cuenta como ambiente universitario, salvo que se reserve a otro público (profesorado, personal, investigadores, empresas, escolares), sea promoción de titulaciones o solo mencione la IA sin práctica ni otra materia técnica. Si no se reconoce el municipio, se publica sin ciudad. Las fechas a más de 450 días se descartan.

Con el mismo recorrido de seis ciclos, reloj a 01/10/2026 y todos los agregadores y agendas, se pasa de 20 a 49 fichas. Hay una charla con dos fichas entre ellas, ya corregida. Las páginas son las de diciembre, así que no prueba cuántas estaban anunciadas en octubre.

## Lectura y coste

- Un lector por formato, sin decisiones por nombre de universidad. Reutiliza Symposium, interpreta Event de JSON-LD, tarjetas de Drupal Views, Liferay y HTML, tipos de WordPress, Tribe, RSS, Atom, iCal y mapas XML. La ficha debe acreditar título, fechas, público y lugar. No se heredan datos de las tarjetas ni se fechan actos con la fecha de publicación.
- Si falta el índice o se queda sin fechas se prueban rutas locales anunciadas en portada, calendarios y mapas XML, incluidos los de robots. El lector vuelve a partir de la URL configurada en cada ciclo. Solo redescubre fuentes configuradas. No resuelve páginas que necesitan JavaScript, sesión o un dominio ajeno.
- Hasta cuatro lecturas por índice con recuperación y sondeo incluidos. Una página adicional en el recorrido ordinario. Las 26 fuentes Symposium añaden una lectura de control cada una cuando se procesan. Se conservan los cupos de 10 índices y 18 fichas por ciclo, con dos fichas por host.
- Primer ciclo real de las nuevas fuentes, en frío, 14,81 s, 10 índices y 12 fichas. Conté 31 llamadas a fetch y 43 a request incluyendo robots y redirecciones, sin contar reintentos internos de curl. En seis ciclos de reproducción del 24/12 hubo 31, 32, 33, 34, 28 y 10 llamadas a fetch. Las 168 llamadas corresponden a 48 índices, 84 fichas y 36 lecturas auxiliares.
- Cambios compartidos mínimos en `universidades.json` para reconocer nebrija.es y en `cobertura.py` para contar índices configurados leídos y mostrar `avisosAgenda` por URL fallida. Una ficha antigua no mantiene el índice vivo. El aviso permanece aunque haya otra agenda válida. Las fuentes previas de agregadores fuera de la cola de agendas conservan su lector.
- Para reproducir la medición se puede usar `agregadores.refresh` con solo las entradas de `semillas/agendas-campus.json` y luego, con otra copia limpia, las 26 entradas de tipo universidad de `semillas/agendas.json`. Se fijan `descubrir.today` y `seguimiento.today` en la fecha de corte. La web actual puede variar.

## Censo comprobado

### Públicas

| Universidad | Estado y páginas comprobadas | Observación |
|---|---|---|
| Universidad de Almería | Leída · [índice 1](https://agenda.ual.es/wp-sitemap-posts-ajde_events-1.xml) | XML de EventON con fechas en las fichas. |
| Universidad de Cádiz | Leída · [índice 1](https://emprende.uca.es/actividades/) · [índice 2](https://www.uca.es/evento/) | Agenda general y UCA Emprende. |
| Universidad de Córdoba | Leída · [índice 1](https://eventos.uco.es/sitemap.xml) | Symposium. |
| Universidad de Granada | Leída · [índice 1](https://canal.ugr.es/agenda-canal-ugr/proximas-actividades/) · [índice 2](https://canal.ugr.es/wp-json/wp/v2/actividad?_fields=link,title,date&per_page=100) | Canal UGR y WordPress, tipo actividad. |
| Universidad de Huelva | Leída · [índice 1](https://eventos.uhu.es/sitemap.xml) | Symposium. |
| Universidad Internacional de Andalucía | Leída · [índice 1](https://www.unia.es/agenda) | Fichas fechadas. |
| Universidad de Jaén | Leída · [índice 1](https://eventos.ujaen.es/sitemap.xml) | Symposium. |
| Universidad de Málaga | Leída · [índice 1](https://eventos.uma.es/sitemap.xml) | Symposium. |
| Universidad Pablo de Olavide | Leída · [índice 1](https://eventos.upo.es/sitemap.xml) | Symposium. |
| Universidad de Sevilla | Leída · [índice 1](https://eventos.us.es/sitemap.xml) | Symposium. |
| Universidad de Extremadura | Leída · [índice 1](https://eventos.unex.es/sitemap.xml) | Symposium. |
| Universidad de Murcia | Leída · [índice 1](https://eventos.um.es/sitemap.xml) | Symposium. |
| Universidad Politécnica de Cartagena | Leída · [índice 1](https://eventos.upct.es/sitemap.xml) | Symposium. |
| Universidad de La Laguna | Leída · [índice 1](https://www.ull.es/portal/agenda/wp-json/tribe/events/v1/events?per_page=50) | Tribe previo, 50 registros en la primera página. |
| Universidad de Las Palmas de Gran Canaria | Leída · [índice 1](https://www.eii.ulpgc.es/es/escuela/noticias-lista) | Escuela de Informática, noticias y eventos. Portada central con 403. |
| Universidad de Alcalá | Leída · [índice 1](https://eventos.uah.es/sitemap.xml) | Symposium. |
| Universidad Autónoma de Madrid | Leída · [índice 1](https://eventos.uam.es/sitemap.xml) | Symposium. |
| Universidad Carlos III de Madrid | Leída · [índice 1](https://eventos.uc3m.es/sitemap.xml) | Symposium. |
| Universidad Complutense de Madrid | Leída · [índice 1](https://eventos.ucm.es/sitemap.xml) | Symposium. |
| Universidad Politécnica de Madrid | Leída · [índice 1](https://www.industriales.upm.es/wp-json/tribe/events/v1/events?per_page=50) · [índice 2](https://eventos.upm.es/sitemap.xml) | Symposium e Industriales. |
| Universidad Rey Juan Carlos | Leída · [índice 1](https://eventos.urjc.es/sitemap.xml) | Symposium. |
| Universidad Nacional de Educación a Distancia | Leída · [índice 1](https://canal.uned.es/events/?type=future) | Directos de Canal UNED. Biblioteca ofrece grabaciones e inscripciones externas. |
| Universidad Internacional Menéndez Pelayo | [Sin lectura](https://www.uimp.es/agenda-link.html) | Formulario sin filas, incluso al pedir octubre y noviembre. Cultura ofrece un PDF. |
| Universidad de Castilla-La Mancha | Leída · [índice 1](https://eventos.uclm.es/sitemap.xml) | Symposium. |
| Universidade da Coruña | Leída · [índice 1](https://www.fic.udc.es/gl/eventos-gl) | Facultad de Informática, archivo de eventos. La ruta central del inventario da 404. |
| Universidade de Santiago de Compostela | Leída · [índice 1](https://www.usc.gal/gl/xornal/eventos) | Fichas fechadas. |
| Universidade de Vigo | Leída · [índice 1](https://www.uvigo.gal/universidade/comunicacion/axenda) | Fichas fechadas. |
| Universidad de Oviedo | [Sin lectura](https://www.uniovi.es/estudia/extension) | La agenda de transparencia corresponde a cargos. Extensión lista cursos sin fechas de celebración en las tarjetas. |
| Universidad de Cantabria | Leída · [índice 1](https://web.unican.es/noticias/Paginas/agenda.aspx) | JSON-LD. Solo se sigue la descripción con un único enlace propio. |
| Universidad del País Vasco | Leída · [índice 1](https://www.ehu.eus/es/web/campusa/eventos) | Fichas fechadas. |
| Universidad Pública de Navarra | [Sin lectura](https://www.unavarra.es/portada) | La portada muestra tres actos. Tanto el índice como sus tres enlaces dieron 404. Biblioteca describe cursos sin calendario. |
| Universidad de La Rioja | Leída · [índice 1](https://www.unirioja.es/actividades/) · [índice 2](https://www.unirioja.es/event-sitemap2.xml) | Actividades y XML de eventos. |
| Universidad de Burgos | Leída · [índice 1](https://www.ubu.es/agenda) | Fichas fechadas. |
| Universidad de León | Leída · [índice 1](https://agenda.unileon.es/) | Fichas fechadas. |
| Universidad de Salamanca | Leída · [índice 1](https://eventum.usal.es/sitemap.xml) | Symposium. |
| Universidad de Valladolid | Leída · [índice 1](https://eventos.uva.es/sitemap.xml) | Symposium. |
| Universidad de Zaragoza | Leída · [índice 1](https://eventos.unizar.es/sitemap.xml) | Symposium. |
| Universitat de Barcelona | Leída · [índice 1](https://web.ub.edu/es/web/actualitat/agenda-actividades) | Fichas fechadas. |
| Universitat Autònoma de Barcelona | Leída · [índice 1](https://www.uab.cat/web/agenda-1345828727305.html) | Fichas fechadas. |
| Universitat Politècnica de Catalunya | Leída · [índice 1](https://esdeveniments.upc.edu/sitemap.xml) | Symposium. |
| Universitat Pompeu Fabra | [Sin lectura](https://www.upf.edu/web/enginyeria/agenda) | DNS intermitente. La agenda de Ingeniería contiene un calendario externo incrustado, sin fichas propias. |
| Universitat de Girona | Leída · [índice 1](https://esdeveniments.udg.edu/sitemap.xml) | Symposium. |
| Universitat de Lleida | [Sin lectura](https://www.eps.udl.cat/ca/agenda/) | La espera indicada por robots supera el límite del cliente también en la Politécnica. |
| Universitat Rovira i Virgili | Leída · [índice 1](https://agenda.urv.cat/ca/agenda/) | Fichas fechadas. |
| Universitat de les Illes Balears | Leída · [índice 1](https://agenda.uib.es/sitemap.xml) | Symposium. |
| Universidad de Alicante | Leída · [índice 1](https://cvnet.cpd.ua.es/AgendaUA/) | Fichas fechadas. |
| Universitat Jaume I | Leída · [índice 1](https://www.uji.es/com/sumari/agenda/) | Fichas fechadas. |
| Universidad Miguel Hernández | [Sin lectura](https://www.umh.es/agenda/eventos_es.html) | El listado solo trae plantillas de JavaScript con variables sin resolver. |
| Universitat de València | [Sin lectura](https://www.uv.es/uvempren/) | La agenda central y tres fichas de UVemprén redirigieron a mantenimiento. |
| Universitat Politècnica de València | Leída · [índice 1](https://www.upv.es/entidades/ideas/agenda/) | IDEAS. Robots deniega el calendario central. El iCal de ETSINF contiene ejemplos antiguos. |

### Privadas

| Universidad | Estado y páginas comprobadas | Observación |
|---|---|---|
| Universidad Loyola Andalucía | Leída · [índice 1](https://eventos.uloyola.es/sitemap.xml) | Symposium. |
| Universidad Católica San Antonio de Murcia | Leída · [índice 1](https://eventos.ucam.edu/sitemap.xml) | Symposium. |
| Universidad del Atlántico Medio | [Sin lectura](https://www.universidadatlanticomedio.es/eventos) | Filtros de mes y año, sin actos enlazados en la respuesta. |
| Universidad Fernando Pessoa Canarias | [Sin lectura](https://www.ufpcanarias.es/agenda/) | Fallo de transporte también en la portada sin www. |
| Universidad Pontificia Comillas | Leída · [índice 1](https://eventos.comillas.edu/sitemap.xml) | Symposium enlazado desde la agenda corporativa. |
| CUNEF Universidad | Leída · [índice 1](https://www.cunef.edu/sitemap-eventdetail.xml) | Fichas fechadas. |
| ESIC University | Leída · [índice 1](https://www.esic.edu/eventos) | Fichas fechadas. |
| IE University | [Sin lectura](https://events.ie.edu) | Sin fichas en el HTML. IE Connects redirige al inicio de sesión. |
| Universidad Nebrija | Leída · [índice 1](https://actos.nebrija.es/sitemap.xml) | Symposium anunciado desde actos de Nebrija en el dominio .es. |
| Universidad Camilo José Cela | [Sin lectura](https://www.ucjc.edu/blog/agenda/) | Transporte fallido en la portada y en la agenda del blog. |
| Universidad a Distancia de Madrid | [Sin lectura](https://www.udima.es/sitemap.xml) | La antigua ruta da 404. El mapa XML lista titulaciones sin un índice de actos identificado. |
| UDIT Universidad de Diseño, Innovación y Tecnología | Leída · [índice 1](https://www.udit.es/sitemap-eventdetail.xml) | Fichas fechadas. |
| Universidad Francisco de Vitoria | Leída · [índice 1](https://www.ufv.es/eventos/) | Fichas fechadas. |
| Universidad Alfonso X el Sabio | Leída · [índice 1](https://www.uax.com/eventos) | Fichas fechadas. |
| Universidad Europea | Leída · [índice 1](https://universidadeuropea.com/eventos/) | Fichas fechadas. |
| Universidad CEU San Pablo | [Sin lectura](https://www.uspceu.com/prensa/agenda) | Tarjetas con fecha y sala, sin enlace a una ficha. |
| UNIE Universidad | Leída · [índice 1](https://www.universidadunie.com/eventos) | Fichas fechadas. |
| U-tad | Leída · [índice 1](https://u-tad.com/eventos/) | Fichas fechadas. |
| Universidad Villanueva | [Sin lectura](https://www.villanueva.edu/agenda/) | HTTP 403 en portada y agenda. |
| Universidad de Deusto | [Sin lectura](https://www.deusto.es/es/inicio/vive/actualidad/agenda) | HTTP 403 en portada y agenda. |
| Mondragon Unibertsitatea | Leída · [índice 1](https://www.mondragon.edu/es/agenda) | Fichas fechadas. |
| Universidad de Navarra | Leída · [índice 1](https://tecnun.unav.edu/) | Actos fechados en portada de Tecnun. El calendario general depende de JavaScript. |
| EUNEIZ | Leída · [índice 1](https://www.euneiz.com/wp-json/tribe/events/v1/events?per_page=50) | Fichas fechadas. |
| Universidad Internacional de La Rioja | [Sin lectura](https://www.unir.net/agenda/) | HTTP 403 en portada y agenda. |
| Universidad Intercontinental de la Empresa | Leída · [índice 1](https://uie.edu/category/agenda/) | Categoría Agenda, mezclada con noticias. |
| Universidad Europea del Atlántico | [Sin lectura](https://www.uneatlantico.es/sitemap.xml) | La ruta de noticias da 404. Sin agenda de actos en portada ni en el mapa XML. |
| Universidad Católica de Ávila | [Sin lectura](https://www.ucavila.es/wp-json/tribe/events/v1/events?per_page=50) | Tribe vacío en diciembre. Una entrada con inicio de búsqueda en octubre. Se reintenta con aviso. |
| Universidad Europea Miguel de Cervantes | Leída · [índice 1](https://www.uemc.es/eventos) | Fichas fechadas. |
| Universidad Pontificia de Salamanca | Leída · [índice 1](https://eventos.upsa.es/sitemap.xml) | Symposium. |
| Universidad Isabel I | [Sin lectura](https://eventos.ui1.es/eventos-ui1.html) | La página redirige a la aplicación de eventos. Los bloques quedan en «Cargando…». |
| Universidad San Jorge | Leída · [índice 1](https://www.usj.es/noticias-agenda) | Fichas fechadas. |
| Universitat Oberta de Catalunya | Leída · [índice 1](https://symposium.uoc.edu/sitemap.xml) | Symposium. |
| Universitat Ramon Llull | Leída · [índice 1](https://www.url.edu/ca/sala-de-premsa/agenda) | Fichas fechadas. |
| Universitat Internacional de Catalunya | Leída · [índice 1](https://www.uic.es/es/universidad/otros/agenda-de-actividades) | Fichas fechadas. |
| Universitat Abat Oliba CEU | Leída · [índice 1](https://www.uaoceu.es/proximos-eventos-y-actividades) | Fichas fechadas. |
| Universitat de Vic | Leída · [índice 1](https://www.uvic.cat/agenda) | Fichas fechadas. |
| Universidad CEU Cardenal Herrera | Leída · [índice 1](https://www.uchceu.es/sitemap-es-ES.xml) | Fichas fechadas. |
| Universidad Católica de Valencia | Leída · [índice 1](https://www.ucv.es/actualidad/agenda) | Fichas fechadas. |
| Universidad Internacional de Valencia | Leída · [índice 1](https://www.universidadviu.com/es/actualidad/eventos) | Fichas fechadas. |

## Auditoría manual de descartes

Muestra intencional de 40 fichas descartadas con el reloj a 01/10, de 18 universidades, hasta tres por host. La revisión inicial permitió recuperar la conferencia de Almería, que pasó a las altas y se excluye de esta muestra final. Compruebo 36 descartes justificados, **dos omisiones claras de 40 (5 %)** y dos dudosas de Cádiz. Si ambas fueran elegibles, serían 4 de 40 (10 %). La selección por universidad no permite extrapolar esa tasa al conjunto. En los dos fallos claros queda por resolver cómo representar varias sesiones sin inventar un intervalo continuo.

| Ficha revisada | Motivo o discrepancia |
|---|---|
| [Nebrija · Concurso de emprendedores 27](https://actos.nebrija.es/134738/detail/concurso-jovenes-emprendedores-n-27o-edicion.html) | Celebrado en mayo de 2025. |
| [Nebrija · Ágora Telefónica](https://actos.nebrija.es/148623/detail/jornada-agora-telefonica-n-nebrija-ia-gobernanza-y-futuro-del-turismo-el-reto-de-decidir-en-la-era-.html) | Celebrada en marzo de 2026. |
| [Nebrija · Concurso de emprendedores 28](https://actos.nebrija.es/152295/detail/xxviii-concurso-de-jovenes-emprendedores.html) | Celebrado en abril de 2026. |
| [UAL · Club de Robótica](https://agenda.ual.es/eventos/desafio-del-club-de-robotica-curso-2025-2026/) | Celebrado en junio de 2026. |
| [UAL · IA aplicada a la fotografía](https://agenda.ual.es/eventos/ia-aplicada-a-la-fotografia/) | Sin público estudiantil explícito. |
| [UGR · IA y docencia](https://canal.ugr.es/actividad/conferencia-academic-challenges-using-ai-for-teaching-and-publishing/) | Sin destinatarios estudiantiles explícitos. |
| [UGR · Máster en Ciencia de Datos](https://canal.ugr.es/actividad/conferencia-inaugural-del-master-en-ciencia-de-datos-aplicada-a-las-ciencias-sociales-ciencia-de-datos-sin-cajas-negras/) | Inaugura un máster, sin declarar el público de la conferencia. |
| [UGR · Elecciones e IA](https://canal.ugr.es/actividad/conferencia-procesos-electorales-y-sufragio-libre-en-tiempos-de-ia/) | Sin público estudiantil explícito. |
| [UA · Especialización en IA](https://cvnet.cpd.ua.es/AgendaUA/V/219165?agenda=&terminoBusqueda=&rangoFechas=&enLaUa=True&credits=False&materia=0) | Periodo por meses, la fecha precisa corresponde a matrícula. |
| [UA · IA para la docencia](https://cvnet.cpd.ua.es/AgendaUA/V/219454?agenda=&terminoBusqueda=&rangoFechas=&enLaUa=True&credits=False&materia=0) | Docentia-UA para docentes. |
| [UA · Formación en línea](https://cvnet.cpd.ua.es/AgendaUA/V/219534?agenda=&terminoBusqueda=&rangoFechas=&enLaUa=True&credits=False&materia=0) | Formación docente de Docentia-UA. |
| [UCA · Webinarios de IA](https://emprende.uca.es/actividades/ciclo-de-webinarios-sobre-ia/) | Dudosa. Cinco inscripciones independientes en línea, sin ámbito español explícito. |
| [UCA · Ismael Marín y videojuegos](https://emprende.uca.es/actividades/encuentro-ismael-marin-trayectoria-retos-localizacion-internacional-videojuegos/) | Dudosa. Dirigida a estudiantes, pero Cádiz figura en la biografía y no acredita sede. |
| [UCA · Gloria Vendimia](https://emprende.uca.es/actividades/experiencia-emprendedora-gloria-vendimia/) | Sin destinatarios estudiantiles explícitos. |
| [Comillas · Emprendimiento en Fisioterapia](https://eventos.comillas.edu/150150/detail/jornada-de-emprendimiento-en-fisioterapia.html) | Celebrada en marzo de 2026. |
| [Comillas · Emprendimiento en Enfermería](https://eventos.comillas.edu/150152/detail/7o-jornada-de-emprendimiento-en-enfermeria.html) | Celebrada en abril de 2026. |
| [Comillas · Encuentro LED](https://eventos.comillas.edu/159088/detail/encuentro-led-lo-que-la-ia-nos-obliga-a-repensar-que-evaluamos-y-que-no-queremos-perder-en-la-unive.html) | Celebrado el 30/09/2026. |
| [UIE · IA y pensamiento](https://uie.edu/delegamos-peligrosamente-en-la-ia-nuestras-ganas-de-pensar-la-reflexion-que-el-rector-de-la-uie-miguel-angel-escotet-dedico-a-los-recien-titulados-en-el-programa-de-formacion-ejecutiva/) | Crónica de una graduación. |
| [UIE · ISMS Forum](https://uie.edu/la-universidad-intercontinental-de-la-empresa-uie-e-isms-forum-se-alian-para-impulsar-la-formacion-de-excelencia-y-la-certificacion-profesional-en-ciberseguridad/) | Anuncio de colaboración sin convocatoria. |
| [UIE · Ciberseguridad](https://uie.edu/uie-comienza-a-impartir-el-grado-en-enfermeria-y-los-masteres-en-psicologia-general-sanitaria-y-ciberseguridad-tras-su-aprobacion-por-el-consello-galego-de-universidades/) | Anuncio de titulaciones. |
| [CUNEF · Business Analytics](https://www.cunef.edu/eventos/business-analytics-e-ia-nuevas-formas-de-tomar-decisiones/) | Actividad en línea sin público estudiantil declarado. |
| [CUNEF · Ciberinteligencia](https://www.cunef.edu/eventos/emprender-en-el-mundo-de-la-ciberinteligencia/) | Celebrada en octubre de 2025. |
| [CUNEF · Emprender en España](https://www.cunef.edu/eventos/emprender-en-espana-oportunidades-para-marcar-la-diferencia/) | Celebrada en noviembre de 2025. |
| [ULPGC · Día de la Informática](https://www.eii.ulpgc.es/es/noticia/9-de-diciembre-dia-de-la-informatica) | Conmemoración sin convocatoria. |
| [ULPGC · Desarrollo con agentes de IA](https://www.eii.ulpgc.es/es/noticia/Desarrollo-de-Software-Guiado-por-Agentes-de-IA) | **Omisión**. Taller dirigido a tercero y cuarto, sesiones el 18 y el 20/11. |
| [ULPGC · Olimpiada de Informática](https://www.eii.ulpgc.es/es/noticia/I-Olimpiada-Informatica-de-Canarias) | Crónica de 2022. |
| [UPM Industriales · IA y robótica](https://www.industriales.upm.es/info-evento/ia-robotica-y-el-futuro-de-la-humanidad-mesa-redonda-con-javier-llorca-y-elena-postigo-modera-jorge-garcia-samartin/) | Mesa redonda de marzo de 2027 sin público estudiantil declarado. |
| [Mondragón · Robótica 1](https://www.mondragon.edu/es/-/informazio-saioa-robotika-eta-kontrol-sistem-1) | Promoción del máster sin año de celebración. |
| [Mondragón · Robótica 2](https://www.mondragon.edu/es/-/informazio-saioa-robotika-eta-kontrol-sistem-2) | Sesión de admisión sin año de celebración. |
| [CEU Herrera · Resonancia e IA](https://www.uchceu.es/eventos/conferencia-jose-maria-benlloch-resonancia-magnetica-e-ia) | Celebrada en febrero de 2026. |
| [CEU Herrera · Descubre tu yo emprendedor](https://www.uchceu.es/eventos/descubre-tu-yo-emprendedor) | **Omisión**. Alumnado de grado, dos sesiones en Elx el 02 y 03/12. |
| [CEU Herrera · Ética e IA](https://www.uchceu.es/eventos/dies-academicus-pastoral-etica-y-privacidad-familiar-en-la-era-de-la-inteligencia-artificial) | Celebrada en febrero de 2026. |
| [UDIT · Creavalo](https://www.udit.es/masterclass-creavalo-emprendimiento-y-diseno-circular-a-partir-de-residuos-textiles/) | Crónica de abril de 2026. |
| [UDIT · Emprender al salir de la universidad](https://www.udit.es/masterclass-de-jose-miguel-garcia-cervan-emprender-al-salir-de-la-universidad/) | Crónica de febrero de 2026. |
| [UR · Campus de verano](https://www.unirioja.es/actividades/campus-tecnologico-de-verano-inteligencia-artificial-y-robotica/) | Comenzó en junio de 2026. Las fechas posteriores proceden de otras actividades. |
| [UR · Divulgación e IA](https://www.unirioja.es/actividades/curso-de-divulgacion-cientifica-e-ia/) | Comenzó en junio de 2026. |
| [VIU · Bioinformática](https://www.universidadviu.com/es/actualidad/eventos/jornadas-empleabilidad-bioinformatica) | Celebrada en junio de 2026. |
| [UPV · Semicon Startup Lab](https://www.upv.es/entidades/ideas/2026/12/16/valencia-semicon-startup-lab-fase-aceleracion-inscripcion-abierta/) | Varias fases con plazos de inscripción, sin fecha única de celebración. |
| [URL · Simposio IQS](https://www.url.edu/ca/sala-de-premsa/agenda/fires-congressos-exposicions/2026/simposi-iqs-limpacte-ia-universitat) | Sin destinatarios estudiantiles explícitos. |
| [USJ · Talento emprendedor](https://www.usj.es/noticias-agenda/universidad-san-jorge-reune-alumnos-egresados-profesores-reconocer-su-talento-emprendedor) | Crónica de un reconocimiento. |
