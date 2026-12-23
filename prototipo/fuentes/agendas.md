# Agendas universitarias · 23 de diciembre de 2026

Prueba de lectura sin sesión ni modelo sobre una copia de la base de la segunda ronda. [Semillas activas](semillas/agendas.json) y [pruebas](test_agendas.py).

## Resultado incremental

En siete llamadas seguidas a `agregadores.refresh`, con solo las 28 raíces nuevas y la cola de agregadores vacía, el catálogo activo de la copia pasó de **13 a 14**. La olimpiada de Sevilla entró en la sexta llamada. La datathon de UCLM quedó en revisión por sus tres sedes. Se leyeron 28 índices y 41 fichas, sin fallos. Las 187 pistas restantes se quedaron en cola. Solo se midió el coste añadido, sin repetir el rastreo de canales.

> Al integrar se subió el cupo a diez índices y 18 fichas por ciclo y se excluyó la enseñanza primaria. El encuentro de robótica de la UCLM ya no entra, así que quedan 13 de las 14 altas descritas.

La medición admitía por ciclo cuatro índices y seis fichas, como máximo dos fichas por dominio. Los índices más antiguos tienen prioridad. Los lotes de red tienen 23 s de espera cada uno. Una descarga tardía puede acabar en segundo plano, sin escribir en SQLite. El tiempo no incluye un límite estricto para el análisis local o el cierre del intérprete.

| Ciclo | Lecturas lógicas | Solicitudes HTTP incluidas redirecciones y robots | Segundos |
|---|---:|---:|---:|
| 1 | 9 | 14 | 3,6 |
| 2 | 10 | 16 | 4,0 |
| 3 | 10 | 14 | 2,9 |
| 4 | 10 | 14 | 3,0 |
| 5 | 10 | 16 | 4,2 |
| 6 | 10 | 15 | 3,0 |
| 7 | 10 | 14 | 4,7 |

## Fechas reales y prueba de anuncio

Los 26 mapas XML reunían 19 516 entradas. Se examinaron las primeras 500 por dominio (10 825 en total), sin deducir fechas de la posición, el identificador ni el año del título. Se añadieron los dos índices Tribe con señal positiva, solicitando expresamente el histórico. De 230 enlaces candidatos se contrastaron **106** con la ficha final, priorizando competiciones, emprendimiento, títulos técnicos y números de evento recientes. Quedan 124 sin medir. La repetición sobre esos mismos documentos con el reloj en el 1 de octubre dio **14 altas**, 7 revisiones y 85 descartes. Con el reloj del 23 de diciembre dio **1 alta**, 1 revisión y 104 descartes. Las 14 altas se revisaron una a una. Ninguna era de GDG.

Cinco se celebraron en octubre. **Cero altas demostrables ya el día 1** a partir de las fichas de estudiantes. La [inscripción de empresas de Valladolid](https://eventos.uva.es/159061/detail/encuentro-con-empresas-de-informatica-2026-inscripcion-empresas.html) tiene oferta desde el 24 de septiembre, la de estudiantes abre el 9 de octubre. La fecha interna de creación de una ficha no garantiza visibilidad pública. Hay seis convocatorias con prueba de publicación u oferta en octubre, señaladas abajo. Los valores de oferta provienen de `offers.validFrom` y los de publicación de `WebPage.datePublished`. Las fechas de celebración se obtienen de `Event.startDate/endDate` o de la descripción fechada de la ficha breve.

| Fecha | Ficha y municipio | Evidencia de ámbito | Anuncio u oferta |
|---|---|---|---|
| 2026-10-16/18 | [Ocean Hackathon](https://www.een-canarias.org/agenda/upwelling-ocean-hackathon/) · Santa Cruz de Tenerife | participantes con perfiles diversos, desde estudiantes | publicación 07/10 |
| 2026-10-21 | [Encuentro con empresas de informática](https://eventos.uva.es/159081/detail/encuentro-con-empresas-de-informatica-2026-inscripcion-estudiantes-uva-charlas-talleres-y-catering.html) · Valladolid | orientado hacia estudiantes de máster | oferta 09/10 |
| 2026-10-23 | [Campus Remix, creación 3D con IA](https://eventos.urjc.es/159936/detail/campus-remix-taller-de-creacion-3d-con-ia-rac-0-15-ects-.html) · Móstoles | abierto a todos los estudiantes de la URJC | sin fecha pública acreditada |
| 2026-10-29 | [Hackathon Granada Salud](https://ptsgranada.com/evento/hackathon-andalucia-emprende-granada-salud-2026/) · Granada | 100 alumnos competirán en 20 equipos | publicación 07/10 |
| 2026-10-29 | [Foro y feria de empleo y emprendimiento](https://eventos.uhu.es/160525/detail/xxv-foroandamp-feria-de-empleo-y-emprendimiento-25-anos-conectando-talento-y-futuro.html) · Huelva | reuniremos a empresas, entidades, estudiantes | sin fecha pública acreditada |
| 2026-11-04 | [Jornada de emprendimiento universitario](https://eventos.urjc.es/160778/detail/jornada-de-emprendimiento-universitario-inspiracion-formacion-y-conexion-con-el-ecosistema-.html) · Madrid | dirigida a estudiantes interesados en crear su propia empresa | oferta 15/10 |
| 2026-11-10 | [Inside Google](https://eventos.uc3m.es/agenda/show_event/162334/inside-google-ciberseguridad-y-datos-desde-dentro.html) · Leganés | Organiza: AI Student Collective · enlace al dominio de AISC acreditado en el directorio | sin fecha pública acreditada |
| 2026-11-16 | [El reto del error, IA vs razonamiento](https://eventos.urjc.es/157163/detail/el-reto-del-error-ia-vs-razonamiento.html) · Madrid | público general y universitario | oferta 19/10 |
| 2026-11-17 | [Detectives de la información](https://eventos.urjc.es/157020/detail/detectives-de-la-informacion-como-descubrir-si-te-estan-enganando-con-datos-e-ia.html) · Madrid | público: bachillerato, universitario y general | oferta 19/10 |
| 2026-11-25 | [Café con emprendedores en Empresariales](https://eventos.uhu.es/162391/detail/cafe-con-emprendedores-en-empresariales.html) · Huelva | dirigido al alumnado de la Facultad | sin fecha pública acreditada |
| 2026-12-10 | [Jornadas de emprendimiento científico](https://eventos.uhu.es/163891/detail/jornadas-de-emprendimiento-cientifico-uhu-cade-.html) · Huelva | dirigidas al personal investigador, estudiantado | oferta 30/11 |
| 2026-12-16 | [VIII Encuentro de Robótica Educativa](https://eventos.uclm.es/163239/detail/viii-encuentro-de-robotica-educativa.html) · Toledo | hemos invitado a estudiantes de educación primaria | sin fecha pública acreditada |
| 2026-12-21 | [Café con emprendedores en Derecho](https://eventos.uhu.es/164692/detail/cafe-con-emprendedores-en-derecho.html) · Huelva | para el alumnado del Máster | oferta 18/12 |
| 2027-02-19 | [XI Olimpiada Informática de Sevilla](https://eventos.us.es/161571/detail/xi-olimpiada-informatica-de-sevilla-fase-local.html) · Sevilla | destinada a estudiantes de Bachillerato y Ciclos Formativos | oferta 16/11 |

**Pendientes.** La [datathon UCLM–Celonis](https://eventos.uclm.es/157002/detail/i-datathon-de-inteligencia-de-procesos-uclmncelonis.html) del 17 al 25 de febrero de 2027 declara equipos de estudiantes y oferta desde el 3 de septiembre, con actividad simultánea en Talavera, Ciudad Real y Albacete. No se asigna un municipio arbitrario. El [CTF de Córdoba](https://eventos.uco.es/162800/detail/competicion-ctf-organizada-por-alumnos-y-egresados-de-la-epsc-y-del-aula-de-ciberseguridad-y-redes.html) del 20 de noviembre menciona a alumnos organizadores sin identificar un colectivo acreditado. En Huelva faltaba el municipio en 161772 y 162178. En URJC discrepaban campus y municipio en 156694, 156965 y 157054.

## Revisión manual de descartes

Muestra dirigida de 40 fichas, elegida antes del último ajuste. Los números son identificadores de Symposium localizables en los XML de la tabla. Dos se recuperaron. Se retiró como duplicada la ficha para empresas 159061. Se excluyeron los créditos estudiantiles como prueba de público y se evitó tomar Madrid por el municipio de cualquier campus de la provincia.

| Motivo comprobado | Identificadores |
|---|---|
| Recuperadas por invitación expresa o por organizador, enlace acreditado y fecha completa | 163239, 162334 |
| Ficha breve sin fecha completa o sin ámbito acreditado | 163032, 158698, 158705, 158715, 160880, 162921 |
| Fuera del periodo o incoherencia entre fechas y texto | 155045, 156363, 155704 |
| Cursos con coste | 160648, 156756, 164494 |
| Docentes, ponente estudiante, referencia curricular o a antiguos alumnos | 163505, 159842, 158836, 162131, 163172, 164133 |
| Sin público estudiantil verificable en la ficha | 161047, 161764, 161767, 161883, 158661, 160194, 160881, 161013, 163378, 164025, 159776, 162210, 160843, 162005, 159317, 160335, 164150 |
| Modalidad contradictoria, campus contradictorio o fecha a concertar | 161986, 156930, 164856 |

## Inventario universitario

88 entradas por dominio universitario, tomando como referencia el [directorio de CRUE](https://www.crue.org/universidades/) y ampliándolo con privadas. No equivale al censo oficial. 71 páginas o índices leídos. Se indica la URL probada incluso cuando falló. «Sí» significa que la política aplicada por `estilos.fetch` permitió la lectura con el agente genérico. Un error HTTP indica que se pudo intentar la petición de la página. Los fallos de transporte no permiten asegurar la política. Se detectó el gestor por su marcado y enlaces. JSON-LD indica presencia, sin presuponer que contenga eventos.

Se incorporan los índices XML de Symposium. Del resto se inspeccionaron los enlaces de portada. Predominaron las páginas de titulaciones, cursos, información institucional y listados culturales. La Laguna ya se rastrea por Tribe y XML. También se probaron los endpoints Tribe de UCAV y EUNEIZ con una y trece entradas respectivamente, sin títulos candidatos. No se ha implementado paginación histórica para HTML, Drupal o Liferay.

| Universidad y URL probada | Formato observado | Robots y resultado |
|---|---|---|
| [uspceu.com](https://www.uspceu.com/eventos) | HTML + JSON-LD | sí |
| [comillas.edu](https://www.comillas.edu/eventos/) | HTML + JSON-LD | sí |
| [cunef.edu](https://www.cunef.edu/eventos/) | HTML + JSON-LD | sí |
| [deusto.es](https://www.deusto.es/es/inicio/vive/actualidad/agenda) | — | permitido · HTTP 403 |
| [ehu.eus](https://www.ehu.eus/es/web/campusa/eventos) | Liferay | sí |
| [esic.edu](https://www.esic.edu/eventos) | HTML | sí |
| [euneiz.com](https://www.euneiz.com/eventos-euneiz/) | Tribe + JSON-LD | sí |
| [ie.edu](https://events.ie.edu) | HTML | sí |
| [mondragon.edu](https://www.mondragon.edu/es/agenda) | Liferay | sí |
| [nebrija.com](https://www.nebrija.com/medios/actos/) | WordPress + JSON-LD | sí |
| [ua.es](https://cvnet.cpd.ua.es/AgendaUA/) | HTML | sí |
| [uab.cat](https://www.uab.cat/web/agenda-1345828727305.html) | HTML + JSON-LD | sí |
| [uah.es](https://eventos.uah.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [ual.es](https://www.ual.es/actualidad/agenda) | — | sin confirmar · transporte |
| [uam.es](https://eventos.uam.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [uaoceu.es](https://www.uaoceu.es/próximos-eventos-y-actividades) | Drupal | sí |
| [uax.com](https://www.uax.com/eventos) | HTML + JSON-LD | sí |
| [ub.edu](https://web.ub.edu/es/web/actualitat/agenda) | Liferay | sí |
| [ubu.es](https://www.ubu.es/agenda) | Drupal | sí |
| [uc3m.es](https://eventos.uc3m.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [uca.es](https://www.uca.es/evento/) | WordPress | sí |
| [ucam.edu](https://eventos.ucam.edu/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [ucavila.es](https://www.ucavila.es/agenda/) | Tribe + JSON-LD | sí |
| [uchceu.es](https://www.uchceu.es/eventos) | HTML | sí |
| [ucjc.edu](https://www.ucjc.edu/eventos/) | — | sin confirmar · transporte |
| [uclm.es](https://eventos.uclm.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [ucm.es](https://eventos.ucm.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [uco.es](https://eventos.uco.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [ucv.es](https://www.ucv.es/actualidad/agenda) | HTML | sí |
| [udc.es](https://www.udc.gal/gl/actualidade/axenda/) | — | permitido · HTTP 404 |
| [udg.edu](https://esdeveniments.udg.edu/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [udima.es](https://www.udima.es/eventos) | — | permitido · HTTP 404 |
| [udit.es](https://www.udit.es/eventos/) | HTML + JSON-LD | sí |
| [udl.cat](https://www.udl.cat/ca/agenda/) | — | espera >10 s |
| [uemc.es](https://www.uemc.es/eventos) | WordPress + JSON-LD | sí |
| [ufv.es](https://www.ufv.es/eventos/) | HTML + JSON-LD | sí |
| [ugr.es](https://canal.ugr.es/agenda/) | WordPress + JSON-LD | sí |
| [uhu.es](https://eventos.uhu.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [ui1.es](https://www.ui1.es/eventos) | HTML | sí |
| [uib.es](https://agenda.uib.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [uic.es](https://www.uic.es/es/universidad/otros/agenda-de-actividades) | Drupal | sí |
| [uimp.es](https://www.uimp.es/agenda-link.html) | HTML + JSON-LD · cursos | sí |
| [ujaen.es](https://eventos.ujaen.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [uji.es](https://www.uji.es/com/sumari/agenda/) | HTML | sí |
| [ull.es](https://www.ull.es/portal/agenda) | Tribe + JSON-LD · ya en agregadores | sí |
| [ulpgc.es](https://www.ulpgc.es/agenda) | — | permitido · HTTP 403 |
| [um.es](https://eventos.um.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [uma.es](https://eventos.uma.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [umh.es](https://www.umh.es/agenda/eventos_es.html) | HTML | sí |
| [unav.edu](https://www.unav.edu/eventos) | Liferay | sí |
| [unavarra.es](https://agenda.unavarra.es/cal/main/showMain.rdo) | — | permitido · HTTP 404 |
| [uneatlantico.es](https://www.uneatlantico.es/noticias/) | — | permitido · HTTP 404 |
| [uned.es](https://www.uned.es/universidad/inicio/actualidad/agenda.html) | — | permitido · HTTP 404 |
| [unex.es](https://eventos.unex.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [unia.es](https://www.unia.es/agenda) | HTML + JSON-LD | sí |
| [unican.es](https://web.unican.es/noticias/Paginas/agenda.aspx) | HTML + JSON-LD | sí |
| [universidadunie.com](https://www.universidadunie.com/eventos/) | Drupal + JSON-LD | sí |
| [unileon.es](https://agenda.unileon.es/) | HTML | sí |
| [uniovi.es](https://transparencia.uniovi.es/es/agenda) | Liferay · transparencia | sí |
| [unir.net](https://www.unir.net/agenda/) | — | permitido · HTTP 403 |
| [unirioja.es](https://www.unirioja.es/agenda/) | WordPress + JSON-LD | sí |
| [universidadatlanticomedio.es](https://www.universidadatlanticomedio.es/eventos) | HTML + JSON-LD | sí |
| [universidadeuropea.com](https://universidadeuropea.com/eventos/) | HTML + JSON-LD | sí |
| [ufpcanarias.es](https://www.ufpcanarias.es/agenda/) | — | sin confirmar · transporte |
| [uie.edu](https://www.uie.edu/agenda/) | — | permitido · HTTP 404 |
| [uloyola.es](https://eventos.uloyola.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [universidadviu.com](https://www.universidadviu.com/es/actualidad/eventos) | Drupal + JSON-LD | sí |
| [unizar.es](https://eventos.unizar.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [uoc.edu](https://symposium.uoc.edu/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [upc.edu](https://esdeveniments.upc.edu/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [upct.es](https://eventos.upct.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [upf.edu](https://www.upf.edu/agenda) | — | sin confirmar · DNS |
| [upm.es](https://eventos.upm.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [upo.es](https://eventos.upo.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [upsa.es](https://eventos.upsa.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [upv.es](https://www.upv.es/pls/oalu/sic_age.AgendaUPV?p_idioma=c) | — | denegado |
| [urjc.es](https://eventos.urjc.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [url.edu](https://www.url.edu/sala-de-premsa/agenda) | Drupal | sí |
| [urv.cat](https://agenda.urv.cat/en/diary/) | HTML | sí |
| [us.es](https://eventos.us.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [usal.es](https://eventum.usal.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [usc.gal](https://www.usc.gal/gl/xornal/eventos) | Drupal | sí |
| [usj.es](https://www.usj.es/noticias-agenda) | Drupal | sí |
| [uv.es](https://www.uv.es/uvweb/universitat/ca/agenda-uv-1285851282125/Esdeveniment.html?p2=0&p3=dia) | HTML | permitido · sin contenido |
| [uva.es](https://eventos.uva.es/sitemap.xml) | Symposium · XML → JSON-LD/XHTML | sí |
| [uvic.cat](https://www.uvic.cat/agenda) | Drupal | sí |
| [uvigo.gal](https://www.uvigo.gal/universidade/comunicacion/axenda) | Drupal | sí |
| [villanueva.edu](https://www.villanueva.edu/agenda/) | — | permitido · HTTP 403 |

## Escuelas, emprendimiento y cátedras

Se comprobó si las páginas de estas unidades o sus feeds enlazaban convocatorias. Las de ETSINF, IDEAS, FIB y UCA Emprende ya están en la configuración de agregadores. El RSS de IDEAS conserva DeepBridge. No se contó de nuevo. Los demás accesos no dieron altas adicionales verificadas.

| Unidad | Formato observado | Robots y resultado |
|---|---|---|
| [FIB UPC](https://www.fib.upc.edu/es/noticias) | Drupal | sí |
| [ETSINF UPV](https://www.upv.es/entidades/etsinf/feed/) | RSS | sí |
| [ETSIIT UGR](https://etsiit.ugr.es/) | Drupal | sí |
| [FIC UDC](https://www.fic.udc.es/) | Drupal | sí |
| [Informática UPM](https://www.fi.upm.es/) | HTML | sí |
| [Informática UVa](https://www.inf.uva.es/) | — | denegado |
| [Informática US](https://www.etsii.us.es/) | HTML | sí |
| [Teleco UPM](https://www.etsit.upm.es/) | HTML | sí |
| [Teleco UMA](https://www.etsit.uma.es/) | HTML | sí |
| [Teleco UPV](https://www.upv.es/entidades/etsit/feed/) | RSS | sí |
| [Industriales UPM](https://www.industriales.upm.es/) | Tribe + JSON-LD | sí |
| [Industriales UPM RSS](https://www.industriales.upm.es/feed/) | RSS | sí |
| [IDEAS UPV](https://www.upv.es/entidades/ideas/category/eventos/feed/) | RSS | sí |
| [UCA Emprende](https://emprende.uca.es/tribe_events-sitemap.xml) | XML | sí |
| [Compluemprende](https://www.ucm.es/compluemprende/) | HTML | sí |
| [Creación de empresas UPM](https://www.upm.es/Investigacion/innovacion/CreacionEmpresas) | HTML | sí |
| [UGR Emprendedora](https://ugremprendedora.ugr.es/agenda/) | — | sin confirmar · transporte |
| [Cátedra Hedy Lamarr](https://www.catedralamarr.uma.es/) | WordPress + JSON-LD | sí |
| [Cátedra NTT Data](https://www.fundacion.udc.es/catedra-nttdata/) | HTML + JSON-LD | sí |
| [Cátedra Aldaba](https://wib.aldaba.es/) | HTML + JSON-LD | sí |
| [Cátedra CICAS](https://catedra-cicas.udc.gal/) | — | sin confirmar · DNS |

## Repetición del inventario institucional

Se usaron los 21 enlaces de [la medición inicial](instituciones.md), incluidos los cinco Indico que faltan en el JSON actual. En Tribe se pidieron las fechas 2026-10-01 a 2027-06-30 con 50 filas por página y una segunda página en EEN. En iCalendar se filtró el DTSTART disponible en el feed. De 250 filas en 16 calendarios legibles, 238 empezaban en la ventana y 41 desde el 23 de diciembre. Hubo cinco títulos candidatos, ninguno futuro con ámbito acreditado. Se verificaron las cinco páginas de detalle. DCA, FUNDECYT y Sevilla TechPark no declaraban público estudiantil. Se incorporan los dos índices que aportaron los hackathones de octubre. Los errores no se computan como calendarios vacíos.

| Agenda | Formato | Robots y resultado | En ventana | Altas |
|---|---|---|---:|---:|
| [www.adigital.org](https://www.adigital.org/wp-json/tribe/events/v1/events) | Tribe | denegado | — | — |
| [ain.es](https://ain.es/wp-json/tribe/events/v1/events) | Tribe | sí | 7 | 0 |
| [aragonedih.eu](https://aragonedih.eu/wp-json/tribe/events/v1/events) | Tribe | sí | 4 | 0 |
| [baic.eus](https://baic.eus/wp-json/tribe/events/v1/events) | Tribe | sí | 12 | 0 |
| [www.citilab.eu](https://www.citilab.eu/wp-json/tribe/events/v1/events) | Tribe | sin confirmar · transporte | — | — |
| [www.cpiicyl.org](https://www.cpiicyl.org/wp-json/tribe/events/v1/events) | Tribe | sí | 0 | 0 |
| [cybergune.eus](https://cybergune.eus/wp-json/tribe/events/v1/events) | Tribe | sí | 42 | 0 |
| [dca.cat](https://dca.cat/wp-json/tribe/events/v1/events) | Tribe | sí | 14 | 0 |
| [www.een-canarias.org](https://www.een-canarias.org/wp-json/tribe/events/v1/events) | Tribe | sí | 80 | 1 |
| [www.fundaciobit.org](https://www.fundaciobit.org/wp-json/tribe/events/v1/events) | Tribe | sí | 0 | 0 |
| [www.fundecyt-pctex.es](https://www.fundecyt-pctex.es/wp-json/tribe/events/v1/events) | Tribe | sí | 26 | 0 |
| [i2cat.net](https://i2cat.net/wp-json/tribe/events/v1/events) | Tribe | sí | 5 | 0 |
| [agenda.ciemat.es](https://agenda.ciemat.es/category/0/events.ics) | iCalendar | sí | 9 | 0 |
| [indico.cells.es](https://indico.cells.es/category/0/events.ics) | iCalendar | sin confirmar · transporte | — | — |
| [indico.ifca.es](https://indico.ifca.es/category/0/events.ics) | iCalendar | sin confirmar · transporte | — | — |
| [indico.ific.uv.es](https://indico.ific.uv.es/category/0/events.ics) | iCalendar | sin confirmar · transporte | — | — |
| [indico.uniovi.es](https://indico.uniovi.es/category/0/events.ics) | iCalendar | sí | 1 | 0 |
| [www.pctcan.es](https://www.pctcan.es/wp-json/tribe/events/v1/events) | Tribe | sí | 0 | 0 |
| [ptsgranada.com](https://ptsgranada.com/wp-json/tribe/events/v1/events) | Tribe | sí | 5 | 1 |
| [eventos.rediris.es](https://eventos.rediris.es/category/0/events.ics) | iCalendar | sí | 1 | 0 |
| [sevillatechpark.es](https://sevillatechpark.es/wp-json/tribe/events/v1/events) | Tribe | sí | 32 | 0 |
