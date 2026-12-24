# P4 · Noticias y escuelas universitarias

24 de diciembre de 2026. Rama `t3/expand-university-news-tracking`, base `3a5a3b1`, reserva cerrada en `f0a3054`, código evaluado en `7bf8427d803aad3a71cca2cca73f65bca64cb67f`. Sin LLM ni cambios en la selección, rotación o cupos.

**Hay una vía de noticias comprobada en 78 de 89 universidades**. En 63 se leyó un listado general y en 15 solo se acreditó cobertura parcial. En 11 no pude verificar un canal útil. La reserva nueva da **4 aciertos exactos de 5 publicaciones (80 %)**. No alcanza el 95 % exigido. Tampoco se ha demostrado seguimiento de todas las ramas de cada universidad.

## Descubrimiento

- Hay raíces para los 89 miembros del censo. De las siete públicas pendientes se leyó prensa en [Almería](https://news.ual.es/) y [La Laguna](https://www.ull.es/portal/noticias/). No se superaron las restricciones en Alcalá, Córdoba, Huelva, Lleida y Murcia. Huelva sí tiene fichas legibles en el servicio de eventos, que no se cuentan como prensa. En Cantabria se recuperó la navegación de la sala de prensa sin titulares de noticias enlazados.
- Cada 30 días se vuelve a recorrer la portada, la sección de organización, el directorio, la ficha y la web del centro, con hasta cuatro saltos desde la raíz. Se usan el texto, el título, la imagen o el nombre del enlace en directorios. Se admiten equivalencias de dominio del censo, como UVigo en .gal y .es. Se reconocen también tablones, emprendimiento, ciencias y empresa. Se conserva la procedencia en `news_pages.parent`. Las fichas de directorio no se usan como convocatorias.
- Las 49 semillas de escuela pasan a 20 de respaldo. Se mantienen tres entradas de directorio y una portada juvenil de respaldo en Almería, donde la raíz institucional falló por TLS. No se sembraron detalles de eventos. Los enlaces a centros fuera de los dominios equivalentes requieren otra fuente.
- Se procesaron 49 de 53 directorios candidatos. Para los dominios del censo se propusieron 311 páginas de centros y unidades en 63 universidades. Se leyeron 262 en 60 universidades (40 públicas y 20 privadas), 243 halladas automáticamente y 19 de respaldo. Hay 258 destinos distintos tras redirección. De las demás páginas, 33 no tenían captura y 16 dieron error. **Son páginas, no escuelas únicas**. Incluyen fichas intermedias, idiomas y unidades de apoyo. Solo 53 destinos aportaron directamente algún enlace de detalle seleccionado. No se ha comprobado por separado cada especialidad en cada campus.
- Revisión manual de 25 páginas automáticas leídas, elegidas con semilla 24 en orden de recorrido. Cuatro resultados ajenos al objetivo de escuela o unidad de emprendimiento (16 %) fueron [un centro tecnológico de la UPM](https://www.upm.es/UPM/Centros?id=CON26843&prefmt=centros&fmt=detail), [CINTTEC](https://www.urjc.es/i-d-i/cinttec), [el CTU de la UNED](https://www.uned.es/universidad/inicio/ctu.html) y [un directorio de departamentos](https://www.uniovi.es/conocenos/departamentos/ingenieria). Se aceptaron politécnicas, ciencias y empresa. No se han dado de alta organizaciones. Las escuelas y unidades como [Emprende UCA](https://emprende.uca.es/), [la EEI de Vigo](https://eei.uvigo.es/es/) o [la ETSINF](https://www.upv.es/entidades/ETSINF/index-es.html) son fuentes institucionales.

## Rutas y convocatorias

Se reprodujo el recorrido en frío con el mismo conjunto de capturas disponibles para ambos códigos, sin red ni reloj adelantado. Se expandieron portadas e índices con las reglas de cada versión, sin aplicar la programación de turnos. Una URL de detalle debía entrar en la cola y corresponder a una página contrastada. Ver un enlace en el XML por sí solo no puntúa. Los huecos en la copia interrumpen cada rama. Esto mide rutas posibles, no antelación real.

De los casos «Sin ruta observada» de [la primera muestra](NOTICIAS.md) se localizaron siete detalles adicionales, ninguno presente en el recorrido base. Tres permiten extraer la convocatoria al ensayar su HTML de forma aislada.

| Detalle | Ruta | Evidencia y resultado |
|---|---|---|
| [CDTM Valencia Hacks](https://www.upv.es/entidades/ade/2026/10/25/cdtm-valencia-hacks-2026-una-oportunidad-para-poner-en-practica-tus-habilidades-de-negocio/) | Directorio UPV → ADE → mapa de entradas WordPress | 21 nov 2026, Valencia. Busca estudiantes de FADE. Extracción correcta, anuncio del 25 oct. |
| [CTF Industria Conectada](https://eei.uvigo.es/es/escuela/comunicacion/agenda/?event_id1=46095) | UVigo → EEI → castellano → evento | 19 nov 2026. Competición para alumnado. Extracción correcta sin atribuir municipio. |
| [Agent Engineering](https://www.etsii.us.es/index.php/eventos-pasados/1155-agent-engineering-how-coding-agents-work-and-how-to-shape-them) | ETSII → agenda → archivo, página 8 | 6 oct 2026, Sevilla. Taller para estudiantes y personal. Extracción correcta. |
| [RobotFriday](https://eei.uvigo.es/es/alumnado/vi-competicion-de-robots-de-la-eei/) | EEI → alumnado | 17 abr 2026. Competición estudiantil. Sin extracción. |
| [CercanIA](https://fccee.ugr.es/facultad/noticias/cercania) | Organización UGR → centros → Económicas → archivo | Talleres de IA para estudiantes y personal, del 5 al 8 may 2026. Sin extracción. |
| [Bootcamp de Ceuta](https://feetce.ugr.es/facultad/noticias/el-bootcamp-educacion-emprendimiento-e-inteligencia-artificial) | UGR → centros → facultad → archivo | Crónica del 16 nov sobre el 12 nov 2026. Descartada. |
| [Desafío de robótica](https://www.ualjoven.ual.es/index.php/actividades/desafio-club-de-robotica-curso-2026-2027-ualjoven) | Portada UAL Joven → actividad | Alumnado de secundaria. El plazo del 14 may 2027 no fija la celebración. Descartada. |

El CTF y el taller de Sevilla no acreditan fecha editorial. De estas tres extracciones solo CDTM permite demostrar con su anuncio que estaba disponible en octubre, a partir del 25. Ninguna acredita publicación anticipada a 1 o 15 de octubre. La ficha de [ASTI Robotics Challenge en UDIT](https://www.udit.es/udit-volvera-a-ser-sede-del-asti-robotics-challenge-en-su-xi-edicion/) ya entraba en la cola base. La nueva extracción reconoce equipos de estudiantes, Madrid y el 26 de febrero de 2027 a partir del anuncio del 24 de noviembre.

Sigue abierta la ruta a [USJ Cyber Day](https://actividades.usj.es/2026-27/universidad-san-jorge-cyber-day-hack-box). [Noticias y agenda](https://www.usj.es/noticias-agenda) ofrece una primera página y un control de carga dinámica. No se obtuvo el directorio de actividades por tiempo de espera. Tampoco se acreditaron rutas para Impulsa tu Territorio, Copiloto Accesible, HackH₂O, HackOn, UJI Spooky o Global Game Jam U-tad.

### Muestra nueva de rutas

Quince eventos identificados mediante búsqueda pública, marcados con `muestra_rutas` en [p4.jsonl](prototipo/fuentes/muestras/noticias/p4.jsonl), antes de medir. Muestra de conveniencia con concentración en Cádiz y la UPV, compartida con los positivos de extracción. De **0/15 a 2/15**. Los dos detalles nuevos se comprobaron a mano, sin errores de identidad. Ninguno superó la extracción.

- [Concurso de Robótica Móvil y Eurobot Junior](https://www.upv.es/entidades/epsa/2026/01/19/xiii-concurso-de-robotica-movil-y-eurobot-junior-27-de-marzo-de-2026/), 27 mar 2026 en Alcoy para centros educativos. Mapa WordPress de EPSA.
- [Encuentro de Emprendimiento Universitario](https://emprende.uca.es/actividades/encuentro-de-emprendimiento-universitario/), 21 nov 2025 en Cádiz para alumnado, PDI y empresas. Mapa de eventos de Emprende UCA.

Otros cinco enlaces estaban en los mapas pero los descartó la selección por titular o URL (Campus Salud Gandia, dos talleres y una clase de UCA, Líderes Digitales). Para ocho no se vio el enlace en los índices leídos. No se suponen ausentes de la web de origen.

## Extracción

El lector contrasta fecha editorial, celebración, público y sede en el detalle. Distingue el plazo de inscripción, comprueba el día de la semana y admite la evidencia de sede española sin asignar un municipio cuando no consta. Las fichas estructuradas se validan con el lector de eventos. Las colecciones previas se usaron para desarrollo. En la antigua reserva se pasa de 4/15 a 14/15 aciertos y cero publicaciones incorrectas. HackH₂O mantiene fechas ambiguas. En desarrollo se obtuvieron 18/20 sin publicaciones incorrectas.

La nueva reserva incluye 25 convocatorias y 25 controles revisados manualmente, con URL y SHA-256 distintos de las anteriores. Se evaluó una sola vez sobre el HTML completo, con la base copiada de c10 y el mismo criterio estricto de [medir.py](prototipo/fuentes/muestras/noticias/medir.py). Se usó el día editorial o el 1 de enero de 2025 como reloj de ensayo cuando no consta. Se guardó la salida sin reajustar el lector ni las etiquetas.

- Aciertos exactos 4/25 (16 % de alcance), tres con municipio. Hubo 20 omisiones y una publicación con nombre incompleto. Error por publicación 1/5, precisión estricta 80 %. Cero altas entre 25 negativas.
- La [Olimpiada de Sevilla](https://olimpiadainformatica.us.es/) sí es elegible. El día 6 mar 2026 y Sevilla son correctos, pero el titular pierde «V Olimpiada Informática Andaluza». Se cuenta como error.
- Las cuatro extracciones correctas fueron [Hackathon UGR y Lactalis](https://canal.ugr.es/noticia/la-ugr-y-lactalis-puleva-celebran-la-cuarta-edicion-del-mayor-hackathon-de-innovacion-en-espana/) para grado y máster el 29 oct 2026, dos cafés de emprendimiento con alumnado de Huelva en [Derecho](https://eventos.uhu.es/164692/detail/cafe-con-emprendedores-en-derecho.html) el 21 dic y [Empresariales](https://eventos.uhu.es/162391/detail/cafe-con-emprendedores-en-empresariales.html) el 25 nov, y el [Foro de Empleo y Emprendimiento](https://eventos.uhu.es/160525/detail/xxv-foroandamp-feria-de-empleo-y-emprendimiento-25-anos-conectando-talento-y-futuro.html) del 29 oct en Huelva. Son resultados del lector con el detalle disponible. No se han publicado en el catálogo.
- Para reproducir con las mismas capturas se usa `python prototipo/fuentes/muestras/noticias/medir.py p4 <directorio-de-capturas-por-sha256> <copia-de-agenda.sqlite3>`. No se versionan HTML completos ni la base.

## Coste

El recorrido de todo el paquete, incluidos parques y cátedras, pasó de 300 a 525 portadas y de 477 a **826 índices candidatos**. Se procesaron 441 portadas y 385 índices. De los índices restantes 20 fallaron y 421 carecían de captura. Las propuestas de detalle pasaron de 419 a 710. No todas las lecturas devuelven un canal útil y algunas dependen del mismo contenido.

| Trabajo periódico | URL | Lecturas lógicas al día |
|---|---:|---:|
| Portadas y directorios a 30 días | 525 | 17,50 |
| HTML, agendas, RSS y WordPress a 3 días | 250 + 139 + 76 + 54 | 173,00 |
| Mapas a 14 días | 174 | 12,43 |
| Archivos y búsquedas WordPress a 60 días | 89 + 44 | 2,22 |

La demanda teórica es de **187,65 índices diarios** y **205,15 lecturas al día con portadas**, frente a 115,05 antes. Solo los 385 índices procesados requieren 96 lecturas diarias. Con dos ciclos, el cupo actual permite 48 índices diarios y 16 portadas. Hay retraso incluso si se considera solo el subconjunto de índices leídos. Aparte quedan los detalles nuevos, relecturas a 90 días, series, revisiones diarias, reintentos y redirecciones. No se estimó la producción diaria de noticias nuevas.

Una tanda real aislada de `noticias.refresh` con c10 en memoria, cola de noticias vacía y pistas previas de agregadores hizo **36 lecturas en 23,49 s**. Ocho portadas, 24 índices y cuatro detalles. Hubo 31 resultados de índice, un fallo, tres descartes y una pista, sin altas. Integridad y claves foráneas correctas. Se usó una copia con agente genérico y se respetó robots. Las 427 pruebas pasaron y la auditoría del catálogo previo leyó 9/9 fichas sin errores.

## Estado por universidad

Las 50 públicas suman 32 lecturas generales, 12 parciales y 6 sin canal. Las 39 privadas suman 31, 3 y 5 respectivamente. La columna de centros cuenta páginas leídas sobre propuestas dentro del censo. Un 0/0 indica que el método no propuso ninguna, no demuestra que la universidad carezca de escuelas. La tabla acredita al menos un origen legible en las filas generales o parciales, sin prometer actividad reciente.

| Universidad | Noticias o causa observada | Centros y unidades |
|---|---|---:|
| Universidad de Almería | Leída · [Portada](https://news.ual.es/) | 0/0 |
| Universidad de Cádiz | Leída · [HTML](https://www.uca.es/noticia/) | 7/7 |
| Universidad de Córdoba | Sin canal · [Robots en la portada y en el RSS de la EPS](https://www.uco.es/) | 0/0 |
| Universidad de Granada | Leída · [HTML](https://www.ugr.es/universidad/noticias) | 12/12 |
| Universidad de Huelva | Sin canal · [TLS en Comunicación y ETSI (curl 60)](https://www.uhu.es/comunicacion/) | 0/0 |
| Universidad Internacional de Andalucía | Leída · [HTML](https://www.unia.es/noticias) | 0/0 |
| Universidad de Jaén | Leída · [HTML](https://diariodigital.ujaen.es/) | 5/6 |
| Universidad de Málaga | Leída · [HTML](https://www.uma.es/sala-de-prensa/) | 5/5 |
| Universidad Pablo de Olavide | Leída · [HTML](https://www.upo.es/diario/) | 2/2 |
| Universidad de Sevilla | Parcial · [ETSII, portal vetado por robots](https://www.etsii.us.es/index.php/blog-de-noticias) | 1/1 |
| Universidad de Extremadura | Parcial · [Politécnica](https://epcc.unex.es/noticias/) | 11/11 |
| Universidad de Murcia | Sin canal · [Robots sin confirmar en portada y Sala de Prensa](https://www.um.es/web/sala-prensa/) | 0/0 |
| Universidad Politécnica de Cartagena | Leída · [HTML](https://www.upct.es/destacados/noticias.php) | 5/7 |
| Universidad de La Laguna | Leída · [HTML](https://www.ull.es/portal/noticias) | 3/6 |
| Universidad de Las Palmas de Gran Canaria | Parcial · [Informática, portal 403](https://www.eii.ulpgc.es/es/categoria/Noticias) | 1/1 |
| Universidad Loyola Andalucía | Parcial · [Destacados de portada](https://www.uloyola.es/) | 4/4 |
| Universidad Católica San Antonio de Murcia | Leída · [HTML](https://www.ucam.edu/noticias) | 4/5 |
| Universidad del Atlántico Medio | Leída · [Mapa XML](https://www.universidadatlanticomedio.es/sitemap.xml) | 0/0 |
| Universidad Fernando Pessoa Canarias | Sin canal · [Error HTTP/2 con y sin www (curl 92)](https://www.ufpcanarias.es/) | 0/0 |
| Universidad de Alcalá | Sin canal · [Espera excesiva también en la Politécnica](https://portalcomunicacion.uah.es/) | 0/0 |
| Universidad Autónoma de Madrid | Leída · [HTML](https://www.uam.es/uam/gabinete-comunicacion/noticias) | 2/2 |
| Universidad Carlos III de Madrid | Leída · [HTML](https://www.uc3m.es/inicio/noticias) | 1/3 |
| Universidad Complutense de Madrid | Parcial · [Internacional](https://www.ucm.es/noticias-int) | 4/4 |
| Universidad Politécnica de Madrid | Leída · [HTML](https://www.upm.es/UPM/SalaPrensa/Noticias) | 16/22 |
| Universidad Rey Juan Carlos | Parcial · [ETSII](https://www.urjc.es/actualidad-etsii) | 10/11 |
| Universidad Nacional de Educación a Distancia | Leída · [HTML](https://www.uned.es/universidad/inicio/noticias.html) | 5/6 |
| Universidad Internacional Menéndez Pelayo | Leída · [HTML](https://www.uimp.es/actualidad-uimp.html) | 0/0 |
| Universidad de Castilla-La Mancha | Parcial · [ESI, portal 403](https://esi.uclm.es/index.php/wp-json/wp/v2/posts?_fields=link,date,title&per_page=100) | 2/2 |
| Universidad Pontificia Comillas | Leída · [Mapa XML](https://www.comillas.edu/sitemap-newsdetail.xml) | 1/1 |
| CUNEF Universidad | Leída · [HTML](https://www.cunef.edu/actualidad/) | 3/3 |
| ESIC University | Leída · [HTML](https://www.esic.edu/noticias) | 1/1 |
| IE University | Leída · [Mapa XML](https://www.ie.edu/sitemap-newsdetail.xml) | 0/1 |
| Universidad Nebrija | Parcial · [Un destacado, listado vacío](https://www.nebrija.com/medios/actualidadnebrija/) | 0/0 |
| Universidad Camilo José Cela | Sin canal · [Error HTTP/2 también en portada (curl 92)](https://www.ucjc.edu/blog/actualidad/) | 0/0 |
| Universidad a Distancia de Madrid | Leída · [HTML](https://www.udima.es/noticias) | 0/1 |
| UDIT Universidad de Diseño, Innovación y Tecnología | Leída · [Mapa XML](https://www.udit.es/sitemap-newsdetail.xml) | 0/0 |
| Universidad Francisco de Vitoria | Leída · [HTML](https://www.ufv.es/actualidad/) | 0/0 |
| Universidad Alfonso X el Sabio | Leída · [HTML](https://www.uax.com/noticias) | 2/2 |
| Universidad Europea | Leída · [HTML](https://universidadeuropea.com/noticias/) | 6/6 |
| Universidad CEU San Pablo | Leída · [HTML](https://www.uspceu.com/prensa/noticias) | 1/2 |
| UNIE Universidad | Leída · [HTML](https://www.universidadunie.com/noticias) | 1/1 |
| U-tad | Leída · [HTML](https://u-tad.com/noticias/) | 0/0 |
| Universidad Villanueva | Sin canal · [HTTP 403 también en portada](https://www.villanueva.edu/prensa/) | 0/0 |
| Universidade da Coruña | Parcial · [FIC](https://www.fic.udc.es/gl/rss.xml) | 2/2 |
| Universidade de Santiago de Compostela | Leída · [HTML](https://www.usc.gal/gl/xornal) | 7/7 |
| Universidade de Vigo | Leída · [HTML](https://www.uvigo.gal/universidade/comunicacion/duvi) | 17/18 |
| Universidad de Oviedo | Leída · [HTML](https://www.uniovi.es/actualidad/noticias) | 10/13 |
| Universidad de Cantabria | Sin canal · [Solo navegación de prensa en el HTML leído](https://web.unican.es/) | 4/5 |
| Universidad del País Vasco | Leída · [HTML](https://www.ehu.eus/es/web/campusa) | 3/3 |
| Universidad Pública de Navarra | Leída · [HTML](https://www.unavarra.es/actualidad/noticias) | 3/3 |
| Universidad de La Rioja | Leída · [HTML](https://www.unirioja.es/noticias/) | 6/6 |
| Universidad de Burgos | Leída · [HTML](https://www.ubu.es/noticias) | 3/5 |
| Universidad de León | Parcial · [Ingenierías](https://ingenierias.unileon.es/wp-json/wp/v2/posts?_fields=link,date,title&per_page=100) | 3/3 |
| Universidad de Salamanca | Leída · [HTML](https://comunicacion.usal.es/) | 1/4 |
| Universidad de Valladolid | Parcial · [Industriales](https://www.eii.uva.es/noticias/index.php) | 1/3 |
| Universidad de Zaragoza | Leída · [HTML](https://www.unizar.es/noticias-unizar) | 15/15 |
| Universidad de Deusto | Sin canal · [HTTP 403 también en portada](https://www.deusto.es/es/inicio/vive/actualidad/noticias) | 0/0 |
| Mondragon Unibertsitatea | Leída · [RSS](https://www.mondragon.edu/es/inicio/-/asset_publisher/3AWHXqyAchsw/rss?p_p_cacheability=cacheLevelFull) | 4/4 |
| Universidad de Navarra | Leída · [HTML](https://www.unav.edu/noticias-y-eventos) | 4/5 |
| EUNEIZ | Leída · [HTML](https://www.euneiz.com/actualidad/) | 0/0 |
| Universidad Internacional de La Rioja | Sin canal · [HTTP 403 también en portada](https://www.unir.net/actualidad/sala-de-prensa/) | 0/0 |
| Universidad Intercontinental de la Empresa | Leída · [HTML](https://uie.edu/category/sala-de-prensa/) | 0/0 |
| Universidad Europea del Atlántico | Leída · [HTML](https://noticias.uneatlantico.es/) | 0/0 |
| Universidad Católica de Ávila | Leída · [WordPress](https://www.ucavila.es/wp-json/wp/v2/posts?_fields=link,date,title&per_page=100) | 0/0 |
| Universidad Europea Miguel de Cervantes | Leída · [WordPress](https://www.uemc.es/wp-json/wp/v2/posts?_fields=link,date,title&per_page=100) | 2/2 |
| Universidad Pontificia de Salamanca | Leída · [Mapa XML](https://www.upsa.es/sitemap.xml) | 0/0 |
| Universidad Isabel I | Leída · [HTML](https://www.ui1.es/noticias) | 2/2 |
| Universidad San Jorge | Parcial · [Noticias y agenda, solo primera página](https://www.usj.es/noticias-agenda) | 1/2 |
| Universitat de Barcelona | Leída · [HTML](https://web.ub.edu/web/actualitat/) | 1/1 |
| Universitat Autònoma de Barcelona | Leída · [HTML](https://www.uab.cat/web/actualitat-1345828728103.html) | 5/6 |
| Universitat Politècnica de Catalunya | Leída · [HTML](https://www.upc.edu/ca/sala-de-premsa) | 15/17 |
| Universitat Pompeu Fabra | Leída · [HTML](https://www.upf.edu/web/focus) | 0/3 |
| Universitat de Girona | Parcial · [Investigación](https://www.udg.edu/ca/investiga/actualitat-i-impacte/noticies) | 3/4 |
| Universitat de Lleida | Sin canal · [DNS y esperas en prensa y EPS](https://www.udl.cat/ca/) | 0/0 |
| Universitat Rovira i Virgili | Leída · [HTML](https://diaridigital.urv.cat/en/) | 4/7 |
| Universitat de les Illes Balears | Leída · [HTML](https://diari.uib.cat/Sala-de-premsa/) | 5/7 |
| Universidad de Alicante | Leída · [RSS](https://www.ua.es/es/universidad-de-alicante.rss) | 6/6 |
| Universitat Jaume I | Leída · [HTML](https://www.uji.es/com/sumari/noticies/) | 0/0 |
| Universidad Miguel Hernández | Leída · [HTML](https://comunicacion.umh.es/) | 1/2 |
| Universitat de València | Parcial · [ETSE Emprén](https://www.uv.es/uvweb/enginyeria/ca/etse-uv-empren/noticies-1286309898544.html) | 1/2 |
| Universitat Politècnica de València | Parcial · [ETSINF](https://www.upv.es/entidades/ETSINF/index-es.html) | 9/10 |
| Universitat Oberta de Catalunya | Leída · [HTML](https://www.uoc.edu/es/news) | 0/0 |
| Universitat Ramon Llull | Leída · [HTML](https://www.url.edu/ca/sala-de-premsa/noticies) | 1/1 |
| Universitat Internacional de Catalunya | Leída · [HTML](https://www.uic.es/ca/universitat/altres/noticies) | 2/2 |
| Universitat Abat Oliba CEU | Leída · [HTML](https://www.uaoceu.es/sala-de-prensa) | 3/3 |
| Universitat de Vic | Leída · [HTML](https://www.uvic.cat/noticies) | 0/0 |
| Universidad CEU Cardenal Herrera | Leída · [HTML](https://medios.uchceu.es/actualidad-ceu/) | 1/1 |
| Universidad Católica de Valencia | Leída · [HTML](https://www.ucv.es/actualidad/noticias) | 1/1 |
| Universidad Internacional de Valencia | Leída · [HTML](https://www.universidadviu.com/es/actualidad/noticias) | 1/1 |
