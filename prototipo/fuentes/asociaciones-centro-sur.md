# Asociaciones del centro y sur · 24 de diciembre de 2026

Prueba local P3 sobre una copia de la base rastreada c6. Se leyeron los 19 nuevos orígenes y el índice existente de la UPCT con el cliente del proyecto y agente genérico. Se mantuvieron robots, límites, caché y reglas de elegibilidad. Se comparó SQLite antes y después de ejecutar únicamente esos directorios.

- Las universidades con una lectura válida de asociaciones en los últimos 14 días pasan de 8 a 21 de 43 según `cobertura.report`. Son 17 de 24 públicas y 4 de 19 privadas. Las fuentes previas que no se han vuelto a ejecutar conservan la fecha de c6.
- Las organizaciones con estado activo pasan de 233 a 329. Son **96 altas**, con vínculo estudiantil comprobado. Su actividad queda en `unknown` al ingresar. El directorio no aporta fechas de actividad ni modifica las reglas de caducidad.
- Las organizaciones con canal pasan de 147 a 198. De las 51 nuevas con canal, **15 tienen web verificada** y 36 solo perfil. Las otras 45 carecen de canal admitido. Se verificaron 16 enlaces web de 15 titulares, entre ellos la agenda de ESTIEM, 47 perfiles de Instagram y uno de GitHub. Verificar un perfil significa comprobar el enlace de origen. No se extrae su contenido.
- Sin duplicados de nombre y universidad ni canales idénticos compartidos con las altas. Una segunda ejecución sobre recortes de las páginas completas mantuvo las 329 fichas activas. SQLite devolvió integridad correcta y ninguna infracción de claves externas.
- **Coste** de la prueba de directorios en vivo, 35,6 s y 60 lecturas lógicas. Se reutilizan 5 de la UPCT. El incremento es de 55 por ciclo completo, repartidas en 19 índices o páginas oficiales, 16 fichas de Alcalá y Sevilla y 20 destinos. Se contaron 102 invocaciones de curl incluyendo 45 consultas de robots y las redirecciones. De esas 102, 8 correspondían al trabajo previo de la UPCT. La caché y los reintentos afectan al coste efectivo.
- **Eventos nuevos, 0**. Con los 16 canales web nuevos como únicas raíces y sin series se ejecutaron dos ciclos a ciegas para el 24 de diciembre y otros dos para el 1 de octubre de 2026. En cada pareja hubo 272 intentos, 16 raíces y hasta 120 lecturas secundarias por ciclo. Es una prueba aislada con el cupo completo. En operación esas raíces compiten por el cupo compartido. No se evaluaron agendas ni noticias.

## Cobertura por universidad

Las cifras son incrementos únicos. Cada enlace numerado conduce a la página contrastada o al resultado oficial localizado cuando el acceso falló. «Sin alta» indica una limitación de esta búsqueda. La existencia de un capítulo acreditado por una red nacional no implica que se lea el índice del campus.

| Universidad | Directorio | Altas | Con canal | Con web | Fuentes y resultado |
|---|---|---:|---:|---:|---|
| Universidad de Almería | Sin alta | 0 | 0 | 0 | [1](https://www.ual.es/universidad/organosgobierno/vestudiantes/representacion-y-asociaciones/asociaciones-de-la-ual) [2](https://www.ual.es/universidad/otrosorganos/consejo-de-estudiantes) Falló la conexión con el registro y con el Consejo de Estudiantes. |
| Universidad de Cádiz | Cubierta | 3 | 3 | 0 | [1](https://esingenieria.uca.es/estudiantes/asociaciones/) Ingeniería. Se descartan LEEM, que el texto identifica como anterior, y las altas ya acreditadas en CEUCA y EUROAVIA. |
| Universidad de Córdoba | Sin alta | 0 | 0 | 0 | [1](https://www.uco.es/eps/es/) [2](https://www.uco.es/aulasoftwarelibre/aula-software-libre/) [3](https://www.uco.es/aulaRedesSeguridad/) [4](https://www.uco.es/derechoyccee/es/organizacion-institucional-consejoestudiantes.html) Robots deniega Politécnica, Software Libre, Ciberseguridad y el consejo de Derecho y Empresa. |
| Universidad de Granada | Cubierta | 5 | 5 | 2 | [1](https://dge.ugr.es/representantes/delegaciones-centro) [2](https://etsiit.ugr.es/estudiantes/asociaciones) Delegaciones. Se omite la ETSIIT ya cubierta por CEET. Makers no resuelve y AESIT es de antiguos estudiantes. |
| Universidad de Huelva | Sin alta | 0 | 0 | 0 | [1](https://www.uhu.es/participacion-estudiantil/asociaciones-estudiantiles-y-colectivos/colectivos) [2](https://uhu.es/etsi/estudiantes/delegacion-de-centro-y-de-titulaciones) Falló la conexión con Participación y la delegación de Ingeniería. |
| Universidad Internacional de Andalucía | Sin alta | 0 | 0 | 0 | [1](https://www.unia.es/vida-universitaria/representacion-estudiantil) Reglamento y representación. Sin directorio de colectivos encontrado. |
| Universidad de Jaén | Sin alta | 0 | 0 | 0 | [1](https://eps.ujaen.es/la-escuela/asociaciones-de-estudiantes) [2](https://eps.ujaen.es/la-escuela/motostudent) [3](https://www.ujaen.es/gobierno/vicest/vida-estudiantil/asociaciones-de-estudiantes/del-al) La EPS y el vicerrectorado discrepan en la presidencia de DEL-AL. MotoStudent describe ediciones de 2012 y 2016. El GDG enlazado es de ciudad. Linares ya figura por CEET. |
| Universidad de Málaga | Cubierta | 6 | 5 | 1 | [1](https://www.uma.es/escuela-de-ingenierias-industriales/info/155818/asociaciones-de-estudiantes/) [2](https://www.uma.es/etsi-de-telecomunicacion/info/42140/otras-asociaciones/) [3](https://www.uma.es/asociaciones-de-estudiantes/cms/menu/listado-asociaciones/) Industriales y Teleco. El registro general tiene fichas intermedias sin prueba uniforme de vigencia. Se descarta la tuna. |
| Universidad Pablo de Olavide | Cubierta | 4 | 1 | 0 | [1](https://www.upo.es/estudiantes/es/durante-el-grado/vida-universitaria/y-que-puedo-hacer-yo/Asociaciones-estudiantiles/) Registro expresamente activo. Se omiten enlaces reescritos por el filtro de seguridad. |
| Universidad de Sevilla | Cubierta | 8 | 6 | 6 | [1](https://etsi.us.es/estudiantes/asociaciones) Ingeniería. Se contrasta el título de la ficha y se separa la web local de la internacional. Informática ya estaba. |
| Universidad de Extremadura | Cubierta | 1 | 1 | 1 | [1](https://vrestudiantes.unex.es/funciones/estudiantes/asociaciones/) El registro enlaza a Acho UEx y la portada anuncia el curso 26/27. |
| Universidad de Murcia | Sin alta | 0 | 0 | 0 | [1](https://www.um.es/web/estudiantes/) [2](https://dafi.inf.um.es/estudiantes/) [3](https://gauss.inf.um.es/00rteam.html) Robots sin confirmar en el portal. Falló la conexión a DAFI y al equipo de seguridad 00rteam. |
| Universidad Politécnica de Cartagena | Cubierta | 12 | 9 | 2 | [1](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) Se reutiliza la lectura del índice de logos. Se amplían equipos, motor y asociaciones técnicas con título y logotipo concordantes. |
| Universidad de La Laguna | Cubierta | 3 | 0 | 0 | [1](https://www.ull.es/centros/escuela-superior-de-ingenieria-y-tecnologia/informacion-general/organizacion-estudiantil/) [2](https://wp.ull.es/dynamics/) [3](https://www.ull.es/portal/noticias/2026/consejeria-transicion-ecologica-energia-gobierno-canarias-apoya-canarias-racing-team/) Delegaciones de la ESIT. No se asigna la antigua web de Dynamics al actual Canarias Racing Team. |
| Universidad de Las Palmas de Gran Canaria | Cubierta | 5 | 5 | 0 | [1](https://cest.ulpgc.es/delegaciones-de-estudiantes-2/) [2](https://eii.ulpgc.es/es/estudiantes/delegacionestudiantes) [3](https://eiic.ulpgc.es/estudies-lo-que-estudies-en-la-ulpgc-hay-un-sitio-para-ti-en-nuestro-nuevo-equipo-de-formula-student/) Perfiles de las delegaciones en la pestaña de redes. No se asigna al equipo de Formula Student la cuenta de la escuela. |
| Universidad Loyola Andalucía | Sin alta | 0 | 0 | 0 | [1](https://www.uloyola.es/servicios/carreras-profesionales/emprendimiento/club-de-emprendimiento) Club abierto a estudiantes, egresados y personal. Sin prueba de dirección estudiantil. |
| Universidad Católica San Antonio de Murcia | Sin alta | 0 | 0 | 0 | [1](https://www.hitech.ucam.edu/alumnos) HiTech ofrece servicios y programas de emprendimiento. No se localizó un índice estudiantil con clubes propios. |
| Universidad del Atlántico Medio | Sin alta | 0 | 0 | 0 | [1](https://www.universidadatlanticomedio.es/blogs/blog/grado-videojuegos-proyectos-estudiantiles) Proyectos de asignaturas y videojuegos sin una asociación estudiantil identificable en la fuente. |
| Universidad Fernando Pessoa Canarias | Sin alta | 0 | 0 | 0 | [1](https://ufpcanarias.es/wp-content/uploads/2025/03/GUIA-BIENVENIDA-2024-25.pdf) La búsqueda localizó la guía de bienvenida 2024/25 en PDF y normativa. Sin índice actual identificable. |
| Universidad de Alcalá | Cubierta | 7 | 7 | 0 | [1](https://consejoestudiantes.uah.es/quienes-somos/delegaciones/) [2](https://www.uah.es/es/vivir-la-uah/participacion/asociaciones/) [3](https://escuelapolitecnica.uah.es/es/estudiantes/delegacion-de-estudiantes/) El Consejo de Estudiantes sí permite leer las fichas. El portal y la EPS exigen una espera superior al límite del cliente. |
| Universidad Autónoma de Madrid | Cubierta | 5 | 0 | 0 | [1](https://www.uam.es/eps/estudiantes/representacion/asociaciones-estudiantes) [2](https://www.uam.es/ciencias/estudiantes/representacion/asociaciones-de-estudiantes) EPS. Correos funcionales de asociaciones, sin convertirlos en canales. GDG ya estaba. Ciencias enlaza PDF individuales. |
| Universidad Carlos III de Madrid | Cubierta | 0 | 0 | 0 | [1](https://www.uc3m.es/ss/Satellite/AsociacionesEst/es/TextoDosColumnas/1371383720362/Nuestras_asociaciones) Pestaña de Leganés ya leída. En Getafe el texto de la web de START no coincide con su destino. |
| Universidad Complutense de Madrid | Cubierta | 10 | 6 | 1 | [1](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) [2](https://fisicas.ucm.es/asociaciones-de-estudiantes) [3](https://informatica.ucm.es/delegacion-y-asociaciones) Registro de asociaciones activas y Física. Programación Competitiva comparte por error la URL de LibreLab. Se descarta también el Instagram de debate que se repite en finanzas. |
| Universidad Politécnica de Madrid | Cubierta | 3 | 1 | 1 | [1](https://futurosalumnos.etsin.upm.es/asociacionesAlumnos.html) [2](https://etsiinf.da.upm.es/asociaciones/) [3](https://www.etsist.upm.es/estudiantes/asociaciones.html) [4](https://www.etsisi.upm.es/vida-universitaria/) Navales. El club de informática confirma la escuela. En Sistemas falló Core Dumped. Registro general con HTTP 500 al repetir la consulta. |
| Universidad Rey Juan Carlos | Cubierta | 0 | 0 | 0 | [1](https://www.urjc.es/estudiantes-eif) [2](https://www.urjc.es/estudiantes-etsii/asociaciones-etsii) [3](https://u-motorsport.urjc.es/) EIF y ETSII ya leídas. No se añade Ü Motorsport como equipo distinto de Fórmula URJC sin resolver su cambio de identidad. |
| Universidad Nacional de Educación a Distancia | Cubierta | 0 | 0 | 0 | [1](https://www.ieectqai.uned.es/WebIEEE/IEEE_uned/) [2](https://www.uned.es/universidad/inicio/institucional/organos-representacion/representantes-estudiantes/repr-centro-asociado.html) Rama IEEE ya leída. El directorio de representación enumera personas. |
| Universidad Internacional Menéndez Pelayo | Sin alta | 0 | 0 | 0 | [1](https://www.uimp.es/institucional/organos-de-gobierno.html) Órganos de gobierno y claustro. Sin índice estudiantil identificado. |
| Universidad de Castilla-La Mancha | Cubierta | 1 | 0 | 0 | [1](https://esi.uclm.es/index.php/vida-en-la-esi/deportes-y-ocio/clubes-de-estudiantes/) [2](https://esi.uclm.es/index.php/delegacion-de-estudiantes-dai/) [3](https://www.uclm.es/ciudad-real/ETSII/etsii-cr/Formula-student) La ESI nombra y enlaza la delegación. La página de DAI está en construcción y la de Formula Student devolvió 403. |
| Universidad Pontificia Comillas | Sin alta | 0 | 0 | 0 | [1](https://www.comillas.edu/comillas-comunidad/) [2](https://www.comillas.edu/noticias/icai-speed-club-inicia-su-4-temporada-con-nueva-imagen/) [3](https://iscracingteam.com/) Comunidad menciona más de veinte clubes pero no los enumera. ISC Racing Team devuelve solo el título. |
| CUNEF Universidad | Sin alta | 0 | 0 | 0 | [1](https://ces.cunef.edu/clubs-y-deportes/clubs/) Clubes de debate y voluntariado. El de debate lo coordina profesorado. No se encontró una ficha técnica acreditable. |
| ESIC University | Sin alta | 0 | 0 | 0 | [1](https://www.esic.edu/meet) MEET reúne empresas y emprendedores. Sin listado de colectivos de estudiantes localizado. |
| IE University | Cubierta | 1 | 1 | 1 | [1](https://www.ie.edu/es/universidad/estudios/proyectos/ie-robotics-and-ai-club-website-for-growth/) [2](https://www.ieroboticsclub.com/) [3](https://ieconnects.ie.edu/club_signup) La página del proyecto enlaza exactamente al club de robótica e IA. La lista general requiere JavaScript. |
| Universidad Nebrija | Sin alta | 0 | 0 | 0 | [1](https://www.nebrija.com/vida-universitaria/clubes/) [2](https://www.nebrija.com/vida-universitaria/clubes/club-de-emprendedores/) El listado no incluye tarjetas en el HTML leído. Emprendimiento ofrece un programa abierto sin acreditar dirección estudiantil. |
| Universidad Camilo José Cela | Sin alta | 0 | 0 | 0 | [1](https://www.ucjc.edu/clubes-bienestar-y-deporte/) Fallo de conexión con la página de grupos estudiantiles. |
| Universidad a Distancia de Madrid | Sin alta | 0 | 0 | 0 | [1](https://www.udima.es/proyecto-arus-iii-jornadas-ingernieria-udima) ARUS es un equipo invitado de Sevilla. Sin listado propio identificado. |
| UDIT Universidad de Diseño, Innovación y Tecnología | Sin alta | 0 | 0 | 0 | [1](https://www.udit.es/vida-universitaria/actividades-y-clubs-de-alumnos/) Se mencionan áreas y un formulario. Sin fichas o nombres inequívocos de colectivos técnicos. |
| Universidad Francisco de Vitoria | Cubierta | 10 | 0 | 0 | [1](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) Sección de innovación, empresa y tecnología. Se conserva el nombre visible de cada enlace a sociedad. |
| Universidad Alfonso X el Sabio | Cubierta | 6 | 0 | 0 | [1](https://www.uax.com/clubes-asociaciones) Clubes de estudiantes con ficha de contacto. No se publican buzones. |
| Universidad Europea | Cubierta | 6 | 1 | 0 | [1](https://universidadeuropea.com/conocenos/escuela-arquitectura-ingenieria-ciencia-computacion-steam-madrid/nuestros-estudiantes/) Pestañas de clubes de STEAM. Se excluyen proyectos docentes y redes de la universidad. |
| Universidad CEU San Pablo | Sin alta | 0 | 0 | 0 | [1](https://www.uspceu.com/alumnos/vida-campus/campus-life) Fallo de conexión con Campus Life. El detalle se remitía a la intranet en la ronda anterior. |
| UNIE Universidad | Sin alta | 0 | 0 | 0 | [1](https://www.universidadunie.com/noticias/estudiantes-de-unie-universidad-participan-en-el-evento-de-leonardos-club) Leonardos Club aparece en una noticia de participación. No acredita que sea un colectivo de UNIE. |
| U-tad | Sin alta | 0 | 0 | 0 | [1](https://u-tad.com/u-tad-life/) [2](https://us.u-tad.com/) Normativa de clubes en el campus virtual. La última entrada observada de Revista US es de agosto de 2024. |
| Universidad Villanueva | Sin alta | 0 | 0 | 0 | [1](https://www.villanueva.edu/talento/) La página de Talento y Liderazgo devuelve 403. |

## Altas y revisión manual

Se cotejaron las 15 altas con web y 25 adicionales repartidas por escuela y formato. Se comprobó nombre, colectivo estudiantil, universidad y correspondencia del enlace cuando existía. **0 errores en las 40 altas finales revisadas**. La selección es intencionada y no estima el error del conjunto. Durante el ajuste se descartaron perfiles institucionales del pie de página y enlaces repetidos en fichas distintas. Seis destinos quedaron sin verificar por fallo de acceso o de correspondencia. Los perfiles no se cuentan como webs.

| Colectivo y evidencia oficial | Canales | Revisado |
|---|---|---|
| [IE Robotics & AI Club](https://www.ie.edu/es/universidad/estudios/proyectos/ie-robotics-and-ai-club-website-for-growth/) | [github.com / IERoboticsClub](https://github.com/IERoboticsClub) · [instagram.com / ieroboticsclub](https://www.instagram.com/ieroboticsclub/) · [ieroboticsclub.com](https://www.ieroboticsclub.com/) | Sí |
| [Aeroespacial / AEAE](https://www.uax.com/clubes-asociaciones) | — |  |
| [Ciberseguridad](https://www.uax.com/clubes-asociaciones) | — | Sí |
| [Emprendimiento](https://www.uax.com/clubes-asociaciones) | — |  |
| [Formula Student](https://www.uax.com/clubes-asociaciones) | — |  |
| [Investment / Finanzas](https://www.uax.com/clubes-asociaciones) | — |  |
| [Videojuegos](https://www.uax.com/clubes-asociaciones) | — |  |
| [Club robótica-mecatrónica](https://www.uam.es/eps/estudiantes/representacion/asociaciones-estudiantes) | — | Sí |
| [Desarrollo de videojuegos](https://www.uam.es/eps/estudiantes/representacion/asociaciones-estudiantes) | — | Sí |
| [Laboratorio de Informática y Matemáticas (LIMA)](https://www.uam.es/eps/estudiantes/representacion/asociaciones-estudiantes) | — | Sí |
| [Seguridad informática (SEIF)](https://www.uam.es/eps/estudiantes/representacion/asociaciones-estudiantes) | — | Sí |
| [UAM Competitive Programming Association (CPrA)](https://www.uam.es/eps/estudiantes/representacion/asociaciones-estudiantes) | — | Sí |
| [ASAAF (Asociación de Astrónomos Aficionados)](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | [instagram.com / asaaf_ucm](https://www.instagram.com/asaaf_ucm/) · [asaaf.org](https://asaaf.org/) | Sí |
| [ASCII (Asociación Cultural de Ingenierías en Informática)](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | [instagram.com / asciifdi](https://www.instagram.com/asciifdi/) | Sí |
| [Asociación de Programación Competitiva de la UCM](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | — | Sí |
| [Club DISKOBOLO](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | — |  |
| [Complutense Finance Society](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | — |  |
| [Import Coffee](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | [instagram.com / import.coffee](https://www.instagram.com/import.coffee/) | Sí |
| [LAG (Ludic Association of Gamers)](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | — |  |
| [LibreLab UCM](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | [instagram.com / librelabucm](https://www.instagram.com/librelabucm/) | Sí |
| [Proyecto Cometas Divulgativas](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | [instagram.com / proyectocometas](https://www.instagram.com/proyectocometas) |  |
| [Robodinámica](https://www.ucm.es/la-casa-del-estudiante/asociaciones-de-estudiantes-ucm) | [instagram.com / robodinamica](https://www.instagram.com/robodinamica/) | Sí |
| [C_INT](https://universidadeuropea.com/conocenos/escuela-arquitectura-ingenieria-ciencia-computacion-steam-madrid/nuestros-estudiantes/) | [instagram.com / c_int.uem](https://www.instagram.com/c_int.uem/) |  |
| [Club BIM](https://universidadeuropea.com/conocenos/escuela-arquitectura-ingenieria-ciencia-computacion-steam-madrid/nuestros-estudiantes/) | — |  |
| [Club Robotics UE](https://universidadeuropea.com/conocenos/escuela-arquitectura-ingenieria-ciencia-computacion-steam-madrid/nuestros-estudiantes/) | — |  |
| [Club de física](https://universidadeuropea.com/conocenos/escuela-arquitectura-ingenieria-ciencia-computacion-steam-madrid/nuestros-estudiantes/) | — |  |
| [Fórmula UE](https://universidadeuropea.com/conocenos/escuela-arquitectura-ingenieria-ciencia-computacion-steam-madrid/nuestros-estudiantes/) | — |  |
| [Taller de ciencias](https://universidadeuropea.com/conocenos/escuela-arquitectura-ingenieria-ciencia-computacion-steam-madrid/nuestros-estudiantes/) | — |  |
| [Ada Byron](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [Club de Física](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [Emerge Lab](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [Generación Empresarial](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [Investing UFV](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [LUX + Aula Fotográfica](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [Makers UFV](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [Renderizo](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [UFV Consulting](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [UFV Racing Team](https://www.ufv.es/vida-universitaria-sociedades-de-alumnos/) | — |  |
| [Asociación Club de Bolsa y Emprendimiento](https://www.upo.es/estudiantes/es/durante-el-grado/vida-universitaria/y-que-puedo-hacer-yo/Asociaciones-estudiantiles/) | — | Sí |
| [Asociación Juvenil Inteligencia Artificial - IAUPO](https://www.upo.es/estudiantes/es/durante-el-grado/vida-universitaria/y-que-puedo-hacer-yo/Asociaciones-estudiantiles/) | — | Sí |
| [Asociación UPO Emprendedora](https://www.upo.es/estudiantes/es/durante-el-grado/vida-universitaria/y-que-puedo-hacer-yo/Asociaciones-estudiantiles/) | — |  |
| [Asociación de Software Libre de la UPO](https://www.upo.es/estudiantes/es/durante-el-grado/vida-universitaria/y-que-puedo-hacer-yo/Asociaciones-estudiantiles/) | [instagram.com / esoliupo](https://instagram.com/esoliupo) |  |
| [AstroUPCT](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | [instagram.com / astro_upct](https://www.instagram.com/astro_upct/) |  |
| [BioMed’s](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | [instagram.com / biomeds_upct](https://www.instagram.com/biomeds_upct/) |  |
| [Cohetes UPCT](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | — |  |
| [ESTIEM LG Cartagena (European Students of Industrial Engineering and Management Local Group Cartagena)](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | [instagram.com / estiemlg.cartagena](https://www.instagram.com/estiemlg.cartagena/) |  |
| [Equipo de puentes UPCT](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | [instagram.com / equipodepuentes_upct](https://www.instagram.com/equipodepuentes_upct/) |  |
| [JECT - Junior Empresa Cartagena](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | [instagram.com / ject_upct](https://www.instagram.com/ject_upct/) |  |
| [Moto UPCT](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | — |  |
| [NavySails UPCT Sailing Team](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | [instagram.com / navysailsupct](https://www.instagram.com/navysailsupct/) · [upct.es](https://www.upct.es/navysails/) | Sí |
| [Siembra Activa](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | [instagram.com / siembraactiva](https://www.instagram.com/siembraactiva/) |  |
| [UPCT Makers](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | [instagram.com / upctmakers](https://www.instagram.com/upctmakers/) |  |
| [UPCT Racing Team/Formula Student](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | [instagram.com / upctracing](https://www.instagram.com/upctracing/) · [upctracingteam.com](https://upctracingteam.com/) | Sí |
| [UPCT Solar Team](https://www.upct.es/contenido/perfiles/estudiantes/asociacionismo.php) | — |  |
| [3DSEED · ETSIN](https://futurosalumnos.etsin.upm.es/asociacionesAlumnos.html) | — |  |
| [CLUB DE INFORMÁTICA · ETSIN](https://futurosalumnos.etsin.upm.es/asociacionesAlumnos.html) | [clubinformatica.etsin.upm.es](https://clubinformatica.etsin.upm.es/) | Sí |
| [CLUB DE MODELISMO NAVAL · ETSIN](https://futurosalumnos.etsin.upm.es/asociacionesAlumnos.html) | — |  |
| [Delegación de Arquitectura](https://consejoestudiantes.uah.es/quienes-somos/delegaciones/) | [instagram.com / uaharquitectura](https://www.instagram.com/uaharquitectura) | Sí |
| [Delegación de Arquitectura Técnica y Edificación (ATE)](https://consejoestudiantes.uah.es/quienes-somos/delegaciones/) | [instagram.com / dele.ateuah](https://www.instagram.com/dele.ateuah) |  |
| [Delegación de Biología, Biología Sanitaria y Física e Instrumentación Espacial](https://consejoestudiantes.uah.es/quienes-somos/delegaciones/) | [instagram.com / biospacedeleuah](https://www.instagram.com/biospacedeleuah) | Sí |
| [Delegación de Económicas](https://consejoestudiantes.uah.es/quienes-somos/delegaciones/) | [instagram.com / deleg.ecouah](https://www.instagram.com/deleg.ecouah) |  |
| [Delegación de Empresariales](https://consejoestudiantes.uah.es/quienes-somos/delegaciones/) | [instagram.com / empresarialesdg](https://www.instagram.com/empresarialesdg) |  |
| [Delegación de Informática](https://consejoestudiantes.uah.es/quienes-somos/delegaciones/) | [instagram.com / deiuah](https://www.instagram.com/deiuah) | Sí |
| [Delegación de Química](https://consejoestudiantes.uah.es/quienes-somos/delegaciones/) | [instagram.com / dele_quimica_uah](https://www.instagram.com/dele_quimica_uah) |  |
| [Delegación de Alumnos de Informática](https://esi.uclm.es/index.php/vida-en-la-esi/deportes-y-ocio/clubes-de-estudiantes/) | — |  |
| [DIICA – Asociación de Diseño Industrial de Cádiz](https://esingenieria.uca.es/estudiantes/asociaciones/) | [instagram.com / diicadizz](https://www.instagram.com/diicadizz/) | Sí |
| [RobotUCA – Asociación de Robótica](https://esingenieria.uca.es/estudiantes/asociaciones/) | [instagram.com / robotuca](https://www.instagram.com/robotuca/) | Sí |
| [UCA&Air – Asociación de Aeromodelismo](https://esingenieria.uca.es/estudiantes/asociaciones/) | [instagram.com / ucan.air](https://www.instagram.com/ucan.air/) | Sí |
| [Asociación Acho UEx](https://vrestudiantes.unex.es/funciones/estudiantes/asociaciones/) | [achouex.es](https://achouex.es/) | Sí |
| [Delegación de Estudiantes · E.T.S. DE ARQUITECTURA](https://dge.ugr.es/representantes/delegaciones-centro) | [instagram.com / deag.etsag](https://instagram.com/deag.etsag) · [etsag.ugr.es](https://etsag.ugr.es/estudiantes/delegacion) | Sí |
| [Delegación de Estudiantes · E.T.S. DE INGENIERÍA DE CAMINOS, CANALES Y PUERTOS](https://dge.ugr.es/representantes/delegaciones-centro) | [instagram.com / deiccpUGR](https://www.instagram.com/deiccpUGR/) |  |
| [Delegación de Estudiantes · FACULTAD DE CIENCIAS](https://dge.ugr.es/representantes/delegaciones-centro) | [instagram.com / defcugr](https://www.instagram.com/defcugr/) · [defc.ugr.es](https://defc.ugr.es) | Sí |
| [Delegación de Estudiantes · FACULTAD DE CIENCIAS ECONÓMICAS Y EMPRESARIALES](https://dge.ugr.es/representantes/delegaciones-centro) | [instagram.com / decceeugr](https://www.instagram.com/decceeugr/) |  |
| [Delegación de Estudiantes · FACULTAD DE EDUCACIÓN, ECONOMÍA Y TECNOLOGÍA DE CEUTA](https://dge.ugr.es/representantes/delegaciones-centro) | [instagram.com / defeetce](https://www.instagram.com/defeetce/) |  |
| [Delegación de Estudiantes de Ingeniería Industrial](https://www.ull.es/centros/escuela-superior-de-ingenieria-y-tecnologia/informacion-general/organizacion-estudiantil/) | — | Sí |
| [Delegación de Estudiantes de Ingeniería Informática](https://www.ull.es/centros/escuela-superior-de-ingenieria-y-tecnologia/informacion-general/organizacion-estudiantil/) | — | Sí |
| [Delegación de Estudiantes de Ingeniería Química Industrial](https://www.ull.es/centros/escuela-superior-de-ingenieria-y-tecnologia/informacion-general/organizacion-estudiantil/) | — | Sí |
| [Delegación de Estudiantes · ESCUELA DE ARQUITECTURA (ARQ)](https://cest.ulpgc.es/delegaciones-de-estudiantes-2/) | [instagram.com / dea_lp](https://www.instagram.com/dea_lp/) | Sí |
| [Delegación de Estudiantes · ESCUELA DE INGENIERÍA INFORMÁTICA (EII)](https://cest.ulpgc.es/delegaciones-de-estudiantes-2/) | [instagram.com / delegacion.eii](https://www.instagram.com/delegacion.eii) | Sí |
| [Delegación de Estudiantes · ESCUELA DE INGENIERÍAS INDUSTRIALES Y CIVILES (EIIC)](https://cest.ulpgc.es/delegaciones-de-estudiantes-2/) | [instagram.com / delegacioneiiculpgc](https://www.instagram.com/delegacioneiiculpgc) | Sí |
| [Delegación de Estudiantes · FACULTAD DE CIENCIAS DEL MAR (MAR)](https://cest.ulpgc.es/delegaciones-de-estudiantes-2/) | [instagram.com / delegacion_fcm](https://www.instagram.com/delegacion_fcm) |  |
| [Delegación de Estudiantes · FACULTAD DE ECONOMÍA, EMPRESA Y TURISMO (FEET)](https://cest.ulpgc.es/delegaciones-de-estudiantes-2/) | [instagram.com / feet_delegacion](https://www.instagram.com/feet_delegacion) |  |
| [Antot](https://www.uma.es/escuela-de-ingenierias-industriales/info/155818/asociaciones-de-estudiantes/) | [instagram.com / antot_club](https://www.instagram.com/antot_club/) |  |
| [Asociación Juvenil para la Inserción Laboral de los Estudiantes de Telecomunicación (AJILET)](https://www.uma.es/etsi-de-telecomunicacion/info/42140/otras-asociaciones/) | — |  |
| [Asociación Nova's](https://www.uma.es/escuela-de-ingenierias-industriales/info/155818/asociaciones-de-estudiantes/) | [instagram.com / novas.uma](https://www.instagram.com/novas.uma/) |  |
| [Consejo de Estudiantes de la Escuela (CEII)](https://www.uma.es/escuela-de-ingenierias-industriales/info/155818/asociaciones-de-estudiantes/) | [instagram.com / ceii_uma](https://www.instagram.com/ceii_uma/) |  |
| [IAESTE Málaga](https://www.uma.es/escuela-de-ingenierias-industriales/info/155818/asociaciones-de-estudiantes/) | [instagram.com / iaestemalaga](https://www.instagram.com/iaestemalaga/) |  |
| [Radioclub](https://www.uma.es/etsi-de-telecomunicacion/info/42140/otras-asociaciones/) | [radioclub.teleco.uma.es](https://www.radioclub.teleco.uma.es) | Sí |
| [ARUS Andalucía Racing - Formula Student Seville](https://etsi.us.es/estudiantes/asociaciones) | [arusteam.com](https://www.arusteam.com/) | Sí |
| [BioIngeniUS](https://etsi.us.es/estudiantes/asociaciones) | [instagram.com / bioingenius](https://www.instagram.com/bioingenius/) · [bioingenius.github.io](https://bioingenius.github.io/bioingenius_web/) | Sí |
| [ESIBot](https://etsi.us.es/estudiantes/asociaciones) | [instagram.com / esibot_etsi](https://www.instagram.com/esibot_etsi) · [esibot.org](https://esibot.org/) | Sí |
| [ESTIEM](https://etsi.us.es/estudiantes/asociaciones) | [instagram.com / estiemlgseville](https://www.instagram.com/estiemlgseville/) · [estiemlgseville.org](https://estiemlgseville.org/) · [estiemlgseville.org](https://estiemlgseville.org/eventos) | Sí |
| [FYCUS](https://etsi.us.es/estudiantes/asociaciones) | [instagram.com / fycus_us](https://www.instagram.com/fycus_us/) · [fycus.space](https://fycus.space) | Sí |
| [GEENIUS](https://etsi.us.es/estudiantes/asociaciones) | [instagram.com / geenius.asociacion](https://www.instagram.com/geenius.asociacion) · [asociaciongeenius.es](https://asociaciongeenius.es) | Sí |
| [VANTUS](https://etsi.us.es/estudiantes/asociaciones) | — |  |
| [eUSRacing](https://etsi.us.es/estudiantes/asociaciones) | — |  |
