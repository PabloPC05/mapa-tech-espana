# Asociaciones universitarias del centro, sur y Canarias

Medición del 26 de diciembre de 2026. Dos copias de c12 y las mismas respuestas públicas, con un máximo de cuatro peticiones simultáneas. Se han vuelto a procesar los 14 índices afectados y se han añadido seis. El resto del catálogo se conserva. Las asociaciones acreditadas por su universidad pueden carecer de web o de fecha de última actividad.

| Medida | Activas en España | Diferencia con c12 |
|---|---:|---:|
| c12 original | 361 | 0 |
| Lector de 0cb2e28 con las páginas actuales | 373 | +12 |
| Nuevo lector y seis índices | 964 | +603 |
| Segunda pasada idéntica | 964 | +603 |

El efecto atribuible al cambio es **+591**. El lector anterior ya recuperaba 12 de las 21 altas de Cartagena. Se conservan todos los ID activos del control. SQLite supera las comprobaciones de integridad y claves foráneas. No hay nombres idénticos repetidos en una misma universidad al comparar en minúsculas.

## Índices modificados

«Filas» cuenta entradas visibles de la sección indicada, incluidas las que se descartan. «Leídas» cuenta organizaciones activas con evidencia de elegibilidad de esa URL en el control y en el ensayo. Una organización puede figurar en más de un índice. El control de los índices nuevos es cero.

| Universidad y página | Filas | Leídas antes → después | Qué limitaba la lectura |
|---|---:|---:|---|
| [IE, clubes de estudiantes](https://ieconnects.ie.edu/club_signup?view=all&group_type=200000086&category_tags=) | 162 | 0 → 122 | La portada muestra ejemplos. La lista parcial solo trae 21. Se cotejan contador, categoría, nombre y eventos organizados. Quedan fuera graduaciones, servicios, deportes, grupos sin esa señal y la variante del GDG. Robótica ya figuraba en IE. |
| [UCM, activas por centro](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | 115 | 10 → 108 | El filtro solo admitía Informática y temas concretos. Hay títulos partidos, contactos sin enlace, siglas repetidas y varias secciones de un mismo colectivo. |
| [UPM, relación por escuela](https://www.upm.es/Estudiantes/Asociaciones/RelacionAsociaciones) | 147 | 2 → 97 | Respondió al primer intento. Antes se exigía web y una sola escuela. Se cotejan panel, actividad y centro. Se omiten deportes, fichas vacías, Industriales y solapamientos con Navales y redes. |
| [UC3M, cuatro campus](https://www.uc3m.es/ss/Satellite/AsociacionesEst/es/TextoDosColumnas/1371383720362/Nuestras_asociaciones) | 73 | 7 → 71 | Solo entraba Leganés con web. Se acredita la pestaña de cada campus. BEST ya consta por su red y se omite rugby. |
| [UAM, registro central](https://www.uam.es/uam/asociaciones) | 61 | 0 → 51 | El enlace de participación lleva al registro. Se comprueba la cuenta funcional por fila sin publicarla. Se separan la EPS, robótica, deporte y buzones sin acreditar. |
| [Málaga, listado estudiantil](https://www.uma.es/asociaciones-de-estudiantes/cms/menu/listado-asociaciones/) | 37 | 0 → 36 | Una parte usa títulos y otra negritas. Se aparta IAESTE de Industriales ya recogida. |
| [Granada, registro estudiantil](https://ve.ugr.es/secretariados-y-unidades/asociacionismo/asociaciones-registradasmodificacion) | 26 | 0 → 23 | Se exige código de registro. AEBI y AMAT ya llegan por Ciencias. Se excluye la coral. |
| [Granada, delegaciones](https://dge.ugr.es/representantes/delegaciones-centro) | 28 | 5 → 20 | Se amplían las titulaciones con canal propio. Se evita Teleco y se descartan contactos personales. Incluye la Facultad de Ciencias Sociales y Jurídicas de Melilla. |
| [Las Palmas, delegaciones](https://cest.ulpgc.es/delegaciones-de-estudiantes-2/) | 17 | 5 → 12 | Se exigía temática técnica. Solo se toma el perfil del panel de redes del centro. |
| [Cartagena, asociaciones y equipos](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | 58 | 16 → 25 | Índice mixto. Se comprueban logo, categoría y dirección estudiantil. Se excluyen servicios, coral, actividades institucionales y equipos deportivos mixtos. |
| [Francisco de Vitoria, sociedades](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | 28 | 9 → 26 | Enlaces internos a sociedades. Faltaban arte, formación y solidaridad. Dos títulos de enlace no se corroboran. |
| [León, asociaciones](https://servicios.unileon.es/actividad-estudiantil/asociaciones/) | 21 | 4 → 17 | Solo cuatro temas pasaban el filtro. Se comprueba título y descripción del colectivo. |
| [Extremadura, alumnos](https://vrestudiantes.unex.es/funciones/estudiantes/asociaciones/) | 15 | 1 → 15 | Antes solo se reconocía una web. La lista incluye nombres en texto plano y contactos que se eliminan. |
| [Pablo de Olavide, registro](https://www.upo.es/estudiantes/es/durante-el-grado/vida-universitaria/y-que-puedo-hacer-yo/Asociaciones-estudiantiles/) | 12 | 4 → 12 | Se mantiene la delimitación de activas y se retira la restricción por disciplina. |
| [Burgos, estudiantes](https://www.ubu.es/vicerrectorado-de-estudiantes/asociaciones-de-estudiantes) | 12 | 6 → 12 | Títulos de la columna principal sin exigir web. |
| [URJC, EIF](https://www.urjc.es/estudiantes-eif) | 7 | 4 → 7 | Había entradas sin web o sin salto de línea. |
| [URJC, ETSII](https://www.urjc.es/estudiantes-etsii/asociaciones-etsii) | 6 | 2 → 6 | Se limita la búsqueda al cuerpo del artículo. El campus puede variar. |
| [Salamanca, Consejo de Asociaciones](https://usal.es/asociaciones) | 4 | 0 → 4 | Sigla y nombre en un párrafo. Ciencias devolvió 403 en c12. Los PDF culturales y representativos quedan sin extraer. |
| [La Laguna, Medicina](https://www.ull.es/centros/facultad-medicina/informacion-general/organizacion-estudiantil/) | 2 | 0 → 2 | La descripción distingue delegación y asociación. |
| [Valladolid, Industriales](https://www.eii.uva.es/alumnos/estudiantes/index.php?tema=delega) | 7 | 4 → 5 | La columna de AEIIVA carece de enlace. Dos entidades están marcadas como externas. |

## Censo universitario

Activas totales de cada universidad en c12 y tras el ensayo, incluidas delegaciones, redes y equipos. Se agrupan los alias del censo. Los grupos sin universidad quedan fuera de esta tabla. Una portada sin enlace identificado no permite determinar el tamaño del directorio. No se asigna un cero a ese tamaño.

| Universidad | Antes | Después | Directorios y límites de la comprobación |
|---|---:|---:|---|
| Almería | 0 | 0 | [Central](https://www.ual.es/universidad/organosgobierno/vestudiantes/representacion-y-asociaciones/asociaciones-de-la-ual). Falló la consulta de robots. |
| Cádiz | 8 | 8 | Consejo, 8 entradas. Escuela de Ingeniería, 7 paneles. Hay solapamientos y capítulos de redes. |
| Córdoba | 0 | 0 | Robots impide leer la portada. El reglamento no acredita altas. |
| Granada | 11 | 49 | Registro, delegaciones y 6 fichas de Ciencias. Incluye Ceuta y Melilla. |
| Huelva | 1 | 1 | [Participación estudiantil](https://www.uhu.es/participacion-estudiantil/asociaciones-estudiantiles-y-colectivos/asociaciones). Falló robots. |
| Internacional de Andalucía | 0 | 0 | Vida universitaria remite a servicios y representación. |
| Jaén | 1 | 1 | [11 logos](https://www.ujaen.es/gobierno/vicest/vida-estudiantil/asociaciones-de-estudiantes), uno de ellos enlaza a un PDF. Se descarta por las condiciones de uso. |
| Málaga | 8 | 44 | Central, Industriales y Teleco. |
| Pablo de Olavide | 5 | 13 | Registro de activas y GDG. |
| Sevilla | 15 | 15 | ETSII y ETSI. La segunda tiene 10 tarjetas con detalles, incluido un grupo deportivo. |
| Extremadura | 3 | 17 | Registro central y dos consejos. |
| Murcia | 0 | 0 | No se pudo confirmar robots de la portada. Sin directorio alternativo acreditado. |
| Politécnica de Cartagena | 5 | 26 | Índice conjunto y representación. |
| La Laguna | 3 | 5 | Medicina y tres delegaciones de Ingeniería. |
| Las Palmas de Gran Canaria | 7 | 14 | Consejo, BEST y representación de Teleco. |
| Loyola Andalucía | 0 | 0 | Bolsa, Debate y Emprendimiento aparecen en el servicio de cultura. Sin prueba de gestión estudiantil. |
| Católica San Antonio de Murcia | 1 | 1 | El club deportivo institucional no acredita dirección estudiantil. |
| Atlántico Medio | 0 | 0 | Sin índice identificado en portada. |
| Fernando Pessoa Canarias | 0 | 0 | Fallo de acceso a la portada. |
| Alcalá | 9 | 9 | Consejo con 21 delegaciones distintas. Continúa la selección por escuela y ficha verificada. |
| Autónoma de Madrid | 7 | 58 | Registro, 6 cuentas en EPS y 11 enlaces a PDF en Ciencias, con duplicados entre fuentes. |
| Carlos III de Madrid | 9 | 73 | Directorio por campus y redes. |
| Complutense de Madrid | 11 | 109 | Central, Físicas y representación. |
| Politécnica de Madrid | 25 | 120 | Central, Industriales, Navales y redes. |
| Rey Juan Carlos | 7 | 14 | Dos escuelas. La guía central no ofrece enlace activo y Transparencia publica PDF. |
| UNED | 1 | 1 | [Representación](https://www.uned.es/universidad/inicio/en/institucional/organos-representacion/representantes-estudiantes.html) remite a representantes individuales. |
| Internacional Menéndez Pelayo | 0 | 0 | Sin índice identificado en portada. |
| Castilla-La Mancha | 2 | 2 | Robots del registro central devolvió 403. La escuela de Ciudad Real agotó el tiempo de espera. |
| Pontificia Comillas | 0 | 0 | [Comillas Comunidad](https://www.comillas.edu/comillas-comunidad/) ofrece contacto y creación de clubs, sin lista pública allí. |
| CUNEF | 0 | 0 | 19 títulos antes de Deportes. Se descarta por la cláusula de extracción. |
| ESIC | 0 | 0 | Sin índice identificado en portada. |
| IE University | 2 | 123 | Índice general, Robótica y GDG. |
| Nebrija | 0 | 0 | [Listado](https://www.nebrija.com/vida-universitaria/clubes/) sin filas en HTML, abierto también a alumni y profesionales. |
| Camilo José Cela | 0 | 0 | Fallo de acceso a la portada. |
| A Distancia de Madrid | 0 | 0 | Sin índice identificado en portada. |
| UDIT | 0 | 0 | Vida universitaria menciona clubes sin listado acreditado. |
| Francisco de Vitoria | 9 | 26 | Cuatro áreas de sociedades. |
| Alfonso X el Sabio | 6 | 6 | 24 títulos sociales y profesionales antes de Deportes. Se mantiene la cobertura previa sin ampliar por las condiciones. |
| Europea | 6 | 6 | 11 pestañas STEAM, algunas docentes o de servicios. |
| CEU San Pablo | 1 | 1 | [Campus Life](https://www.uspceu.com/alumnos/vida-campus/campus-life) mezcla talleres y clubes. Remite a intranet para el detalle de cada uno. |
| UNIE | 0 | 0 | Sin índice identificado en portada. |
| U-tad | 0 | 0 | Sin índice identificado en portada. |
| Villanueva | 0 | 0 | HTTP 403. |
| Burgos | 6 | 12 | Directorio central. |
| León | 4 | 17 | Área de Estudiantes. |
| Salamanca | 0 | 4 | Consejo y PDF separados. |
| Valladolid | 5 | 6 | Industriales, PDF central, Ciencias con entidades profesionales y nacionales, Informática bloqueada por robots. |
| Internacional de La Rioja | 0 | 0 | HTTP 403. |
| Católica de Ávila | 0 | 0 | Vida universitaria sin enlace directo a un directorio identificado. |
| Europea Miguel de Cervantes | 0 | 0 | Clubs y Aulas mezcla 9 actividades sin constancia de gestión estudiantil por fila. |
| Pontificia de Salamanca | 1 | 1 | Sin otro índice identificado en portada. |
| Isabel I | 0 | 0 | Sin índice identificado en portada. |
| Oberta de Catalunya | 1 | 1 | Red con 5 tarjetas, una GDG. Se descarta ampliar por las condiciones de obtención. |
| Internacional de Valencia | 0 | 0 | Sin índice identificado en portada. |

## Comprobaciones y coste

- Se ordenaron por ID las 603 altas respecto a c12 y se extrajeron 40 con `random.Random(712).sample`. Revisión manual contra los HTML descargados, comprobando la asociación y la sección correspondiente. 40 coincidencias y 0 errores observados. Esta muestra comprueba pertenencia al directorio, sin inferir actividad reciente. En IE se exige además un contador positivo de eventos propios.
- La pasada con los mismos documentos no generó más altas. Se conservaron los límites por dominio, los turnos, la revisión de fallos y la protección ante un índice incompleto. La comparación cubre este paquete aislado. Falta contrastar los capítulos de redes al integrar otros paquetes.
- Los índices en rotación pasan de 73 a 79. El cupo sigue en 3 por ciclo más reintentos. Se midieron 22 URL adicionales por vuelta de seis días, 6 índices y 16 verificaciones de web. Con robots y redirecciones sumaron 53 peticiones y 39,33 s acumulados de transporte, unas 1,47 peticiones y 1,09 s por ciclo en 36 turnos. La carga se concentra en la lectura de UCM y Granada. La extracción local de los seis índices nuevos tardó 2,54 s en la primera pasada.
- Frente al control hay 107 enlaces adicionales a Instagram, sin descargas de perfiles, y 15 canales web. El cupo general de canales pasa de 107 a 115. La muestra de 15 URL requirió 28 peticiones incluyendo robots y saltos, con 24,06 s de transporte acumulado. A 16 h de intervalo equivalen a 7 peticiones y 6,02 s por ciclo. Es una estimación con las mismas respuestas, sin sumar dos veces las descargas durante el ensayo. Los tiempos suman lectores y no equivalen a tiempo de pared de un ciclo completo.
- En la copia se reprodujeron los 15 canales con cuatro lectores. 14 lecturas correctas, una redirección de calendario sin resolver, 0 eventos nuevos y 66 pistas de detalle o feed para la cola. Las pistas quedan fuera del coste medido. No se ejecutó el resto del rastreo de producción.
- No se interpretan los PDF, secciones de intranet ni listados que exijan ejecutar JavaScript. No se añadieron cuentas, dependencias, grupos manuales ni búsquedas en ejecución. La exploración desde portadas se usó para localizar índices estables. El scraper redescubre las filas de cada índice, sin navegar en cada vuelta por los menús de toda la universidad.

## Condiciones observadas

Se limitan las fichas a datos de identificación y procedencia, sin replicar textos de presentación, listados de miembros ni datos de contacto personales. El [aviso de Granada](https://ve.ugr.es/condiciones-legales) indica «siempre que se cite expresamente su origen público». Cada ficha conserva el enlace a la fuente. La [UPM](https://www.upm.es/AvisoLegal) indica que el acceso «no supone en forma alguna licencia para su reproducción». La [UCM](https://www.ucm.es/la-casa-del-estudiante/aviso-legal) restringe la reproducción «con fines comerciales». La [UPO](https://www.upo.es/estudiantes/es/legal/aviso-legal/) exige «consentimiento expreso y escrito» para la reutilización de sus contenidos. No se publican copias de esos directorios.

Se descartó ampliar las siguientes fuentes.

- [CUNEF](https://www.cunef.edu/aviso-legal/) excluye «extraer o reutilizar todo o parte sustancial de los contenidos integrantes de esta Web».
- [Jaén](https://www.ujaen.es/aviso-legal) indica que el contenido «no debe ser utilizado para difusión pública o con fines comerciales».
- [UOC](https://www.uoc.edu/es/aviso-legal) restringe la obtención «por procedimientos distintos a los estipulados en estas condiciones de uso».
- [UAX](https://www.uax.com/aviso-legal) incluye «ni registrado por ningún sistema de recuperación de información».
