# P5 · Capacidad y frescura del rastreo

Corte del 24 de diciembre de 2026 sobre la base de integración `3a5a3b1`. No incluye las semillas nuevas de los otros paquetes. Las instrucciones de operación y la reproducción de las pruebas están en [OPERACION-OSIX.md](OPERACION-OSIX.md).

## Coste observado

Dos ciclos completos en copias independientes de `c10` con su caché, UA genérico, sin modelo, avisos externos ni publicación fuera de la copia. Una pasada por versión, con variación de red y carga de máquina. El segundo ciclo coincidió con ensayos locales de carga. El tiempo total bajó un 58 % y las peticiones un 27 %. La rotación evita repetir directorios recién comprobados. No extrapolar este coste a un arranque en frío o a seis ciclos iguales cada día.

| Medida | Base | P5 |
|---|---:|---:|
| Tiempo de pared | 232,4 s | 97,7 s |
| Tiempo con al menos una espera de red, DNS o cortesía | 221,5 s | 80,3 s |
| Contenido, peticiones y tiempo acumulado en curl | 541 · 247,2 s | 397 · 248,1 s |
| Robots, peticiones y tiempo acumulado en curl | 259 · 111,2 s | 184 · 61,8 s |
| Esperas de cortesía y reintentos acumulados | 195,8 s | 122,6 s |
| DNS acumulado | 5,5 s | 7,7 s |
| Peticiones condicionales incluidas en el total | 212 | 103 |
| SQLite, llamadas a execute y commit | 10 322 · 7,2 s | 6 905 · 21,9 s |
| Publicación con auditoría | 1,8 s | 1,8 s |
| CPU del proceso Python | 19,7 s | 22,9 s |
| Páginas de agenda / noticias | 26 / 53 | 70 / 85 |
| Organizaciones / eventos / proyectos publicados | 232 / 16 / 3 | 232 / 16 / 3 |

Se instrumentaron el reloj monotónico, las llamadas a curl, DNS, las pausas, SQLite y la publicación. Los tiempos se solapan y SQLite incluye esperas del escritor. El análisis corre también durante las descargas. Para aislar la construcción del árbol HTML y la limpieza de texto se volvió a ejecutar `student.document` en memoria con las páginas de la tanda disponibles en la caché. Se midieron 1,30 s para 53 documentos de la base y 1,68 s para 124 de P5. Es una muestra parcial y excluye las reglas de extracción.

En P5 se midieron 40,1 s en canales, 27,9 s en noticias, 13,1 s en agregadores, 10,0 s en vigilancia de programas, 2,7 s en startups y 1,2 s en directorios. Ningún grupo quedó aplazado. La vuelta de referencia y P5 incorporaron la misma [XI Olimpiada Informática de Sevilla](https://eventos.us.es/161571/detail/xi-olimpiada-informatica-de-sevilla-fase-local.html), el 19 de febrero de 2027, dirigida explícitamente a estudiantes de Bachillerato y ciclos formativos. P5 no aportó organizaciones ni eventos adicionales.

Se contrastaron fecha y criterio de admisión con las pruebas guardadas para esa alta y dos fichas ya existentes. El [taller de arquitectura de computadores](https://gdg.community.dev/events/details/google-gdg-on-campus-ucam-murcia-spain-presents-taller-arquitectura-de-los-computadores-1/) del 28 de diciembre identifica a GDG on Campus UCAM. Las [XII JFET](https://ceet.org.es/actividad/eventos-propios/) del 16 al 20 de marzo de 2027 identifican a la Delegación de Alumnos de la ETSIIT. Cero discrepancias en tres fichas. La muestra no permite estimar el error del catálogo.

## Carga de 90 días

El ensayo ejecuta el rastreo en SQLite temporal, sin publicación y con transporte y reloj simulados. Incluye 89 universidades, 300 directorios, 600 canales, un tercio de ellos en el mismo campus, 89 agendas, 89 índices de prensa, 89 portadas y 13 convocatorias publicadas. Introduce fallos por host y por URL, entre ellos DNS, timeout, 429 y 503. La prueba anual separada recorre también la publicación, cancelaciones, cortes de DNS y recuperación.

| Vía | Objetivo | Máximo entre éxitos en 540 ciclos |
|---|---:|---:|
| Agenda | 24 h | 24 h |
| Noticias | 24 h | 24 h |
| Convocatorias publicadas | 24 h | 24 h |
| Canales | 24 h | 20 h |
| Directorios | 168 h | 156 h |
| Portadas | 720 h | 704 h |

Se registraron 6 635 fallos simulados. El canal con menos turnos tuvo 183 intentos. Los 2 160 artículos con un ciclo posterior disponible tuvieron su primer intento en ese ciclo. En 82 casos falló el acceso y hubo que reintentar. No se conoce el instante de publicación de una noticia que todavía no ha aparecido en una lectura del índice.

SQLite ocupó 3,826, 4,096 y 4,157 MB los días 30, 60 y 90. La cola de noticias pasó de 947 a 1 298 y 1 295 filas al entrar en régimen de poda. No hubo enlaces de canal pendientes al final. Las revisiones y las pruebas activas pueden seguir creciendo con las altas reales. La simulación anual conservó 92 eventos distintos en 730 ciclos y todos los canales del caso de rotación se leyeron antes de 48 horas.

## Estado real por universidad al terminar P5

Las horas representan la mayor antigüedad de lectura correcta observada por vía. «Parcial» indica que faltan fuentes por leer y «vacía» que no hay resultados acreditados. «Sin índice» significa que se conoce una portada sin un índice de prensa identificado. «Falta» indica que no se ha asociado una fuente. La columna de convocatorias solo mide fichas activas atribuibles al centro. La foto corresponde a la primera pasada, con colas pendientes. No se considera que la web de una universidad tenga cobertura completa por haber descargado su portada.

| Universidad | Asociaciones | Agenda | Noticias | Portadas | Canales | Convocatorias |
|---|---|---|---|---|---|---|
| Universidad de Almería | falta | falta | falta | falta | falta | falta |
| Universidad de Cádiz | viva · 0.33 h | viva · 1.8 h | sin leer | parcial · 0.01 h | viva · 0.3 h | falta |
| Universidad de Córdoba | falta | viva · 1.11 h | falta | falta | falta | falta |
| Universidad de Granada | viva · 0.33 h | falta | parcial · 0.28 h | parcial · 0.28 h | viva · 0.3 h | falta |
| Universidad de Huelva | falta | viva · 0.28 h | falta | falta | viva · 0.3 h | falta |
| Universidad Internacional de Andalucía | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| Universidad de Jaén | falta | viva · 0.28 h | viva · 0.28 h | sin leer | falta | falta |
| Universidad de Málaga | falta | viva · 0.28 h | viva · 0.0 h | sin leer | falta | falta |
| Universidad Pablo de Olavide | falta | viva · 0.28 h | sin índice | sin leer | viva · 0.3 h | falta |
| Universidad de Sevilla | viva · 0.33 h | viva · 1.8 h | parcial · 0.0 h | sin leer | viva · 0.3 h | viva · 0.01 h |
| Universidad de Extremadura | falta | viva · 0.28 h | viva · 0.28 h | parcial · 0.28 h | falta | falta |
| Universidad de Murcia | falta | viva · 0.28 h | falta | falta | falta | falta |
| Universidad Politécnica de Cartagena | viva · 0.32 h | viva · 0.28 h | sin índice | sin leer | viva · 0.3 h | falta |
| Universidad de La Laguna | falta | viva · 1.8 h | falta | falta | falta | viva · 1.8 h |
| Universidad de Las Palmas de Gran Canaria | falta | falta | sin leer | sin leer | falta | falta |
| Universidad Loyola Andalucía | falta | viva · 0.28 h | viva · 0.0 h | sin leer | falta | falta |
| Universidad Católica San Antonio de Murcia | falta | viva · 1.11 h | viva · 0.0 h | sin leer | viva · 0.3 h | viva · 0.3 h |
| Universidad del Atlántico Medio | falta | falta | falta | falta | falta | falta |
| Universidad Fernando Pessoa Canarias | falta | falta | falta | falta | falta | falta |
| Universidad de Alcalá | falta | viva · 1.11 h | falta | falta | falta | falta |
| Universidad Autónoma de Madrid | falta | viva · 1.11 h | parcial · 0.0 h | sin leer | viva · 0.3 h | falta |
| Universidad Carlos III de Madrid | viva · 0.33 h | viva · 1.11 h | sin leer | sin leer | viva · 0.3 h | falta |
| Universidad Complutense de Madrid | falta | viva · 1.11 h | parcial · 0.28 h | sin leer | falta | falta |
| Universidad Politécnica de Madrid | viva · 1.16 h | viva · 0.28 h | parcial · 0.0 h | sin leer | viva · 1.12 h | viva · 0.3 h |
| Universidad Rey Juan Carlos | viva · 0.33 h | viva · 0.01 h | parcial · 0.0 h | sin leer | viva · 0.3 h | viva · 1.13 h |
| Universidad Nacional de Educación a Distancia | viva · 0.33 h | falta | viva · 0.0 h | sin leer | viva · 0.3 h | falta |
| Universidad Internacional Menéndez Pelayo | falta | falta | sin índice | sin leer | falta | falta |
| Universidad de Castilla-La Mancha | falta | viva · 1.11 h | parcial · 0.28 h | sin leer | falta | falta |
| Universidad Pontificia Comillas | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| CUNEF Universidad | falta | falta | falta | falta | falta | falta |
| ESIC University | falta | falta | falta | falta | falta | falta |
| IE University | falta | falta | vacía · 0.0 h | sin leer | viva · 0.3 h | falta |
| Universidad Nebrija | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| Universidad Camilo José Cela | falta | falta | falta | falta | falta | falta |
| Universidad a Distancia de Madrid | falta | falta | viva · 0.0 h | sin leer | falta | falta |
| UDIT Universidad de Diseño, Innovación y Tecnología | falta | falta | parcial · 0.0 h | sin leer | falta | falta |
| Universidad Francisco de Vitoria | falta | falta | parcial · 0.0 h | sin leer | falta | falta |
| Universidad Alfonso X el Sabio | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| Universidad Europea | falta | falta | falta | falta | falta | falta |
| Universidad CEU San Pablo | falta | falta | falta | falta | falta | falta |
| UNIE Universidad | falta | falta | viva · 0.0 h | sin leer | falta | falta |
| U-tad | falta | falta | falta | falta | falta | falta |
| Universidad Villanueva | falta | falta | falta | falta | falta | falta |
| Universidade da Coruña | viva · 0.32 h | falta | parcial · 0.28 h | parcial · 0.28 h | viva · 0.3 h | viva · 1.13 h |
| Universidade de Santiago de Compostela | falta | falta | sin índice | sin leer | falta | falta |
| Universidade de Vigo | viva · 0.34 h | falta | parcial · 0.28 h | parcial · 0.01 h | viva · 0.3 h | falta |
| Universidad de Oviedo | viva · 0.33 h | falta | viva · 0.0 h | sin leer | viva · 0.3 h | viva · 1.13 h |
| Universidad de Cantabria | falta | falta | sin leer | sin leer | falta | viva · 1.11 h |
| Universidad del País Vasco | falta | falta | sin leer | sin leer | falta | falta |
| Universidad Pública de Navarra | falta | falta | sin índice | sin leer | falta | falta |
| Universidad de La Rioja | falta | falta | sin leer | sin leer | falta | falta |
| Universidad de Burgos | viva · 0.33 h | falta | sin leer | sin leer | viva · 0.3 h | falta |
| Universidad de León | falta | falta | parcial · 0.28 h | sin leer | falta | falta |
| Universidad de Salamanca | falta | viva · 0.01 h | parcial · 0.28 h | parcial · 0.01 h | falta | falta |
| Universidad de Valladolid | viva · 0.33 h | viva · 0.01 h | parcial · 0.28 h | sin leer | viva · 0.3 h | falta |
| Universidad de Zaragoza | viva · 0.31 h | viva · 0.28 h | parcial · 0.28 h | parcial · 0.28 h | viva · 0.3 h | falta |
| Universidad de Deusto | sin leer | falta | falta | falta | falta | falta |
| Mondragon Unibertsitatea | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| Universidad de Navarra | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| EUNEIZ | falta | falta | falta | falta | falta | falta |
| Universidad Internacional de La Rioja | falta | falta | falta | falta | falta | falta |
| Universidad Intercontinental de la Empresa | falta | falta | falta | falta | falta | falta |
| Universidad Europea del Atlántico | falta | falta | falta | falta | falta | falta |
| Universidad Católica de Ávila | falta | falta | parcial · 0.0 h | sin leer | falta | falta |
| Universidad Europea Miguel de Cervantes | falta | falta | parcial · 0.0 h | sin leer | falta | falta |
| Universidad Pontificia de Salamanca | falta | vacía · 0.01 h | viva · 0.0 h | sin leer | falta | falta |
| Universidad Isabel I | falta | falta | falta | falta | falta | falta |
| Universidad San Jorge | falta | falta | sin leer | sin leer | falta | falta |
| Universitat de Barcelona | viva · 0.32 h | falta | sin leer | sin leer | viva · 0.3 h | falta |
| Universitat Autònoma de Barcelona | falta | falta | sin leer | sin leer | viva · 0.3 h | falta |
| Universitat Politècnica de Catalunya | viva · 0.33 h | viva · 1.8 h | sin leer | sin leer | parcial · 0.3 h | falta |
| Universitat Pompeu Fabra | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| Universitat de Girona | falta | viva · 1.11 h | sin leer | sin leer | viva · 0.31 h | falta |
| Universitat de Lleida | viva · 0.32 h | falta | falta | falta | viva · 0.3 h | falta |
| Universitat Rovira i Virgili | falta | falta | viva · 0.28 h | sin leer | falta | falta |
| Universitat de les Illes Balears | falta | viva · 1.11 h | parcial · 0.28 h | parcial · 0.28 h | falta | falta |
| Universidad de Alicante | falta | falta | parcial · 0.28 h | parcial · 0.28 h | falta | falta |
| Universitat Jaume I | falta | falta | parcial · 0.28 h | sin leer | falta | falta |
| Universidad Miguel Hernández | falta | falta | parcial · 0.28 h | sin leer | falta | falta |
| Universitat de València | falta | falta | sin leer | sin leer | falta | falta |
| Universitat Politècnica de València | viva · 0.33 h | viva · 1.8 h | sin leer | sin leer | viva · 0.3 h | falta |
| Universitat Oberta de Catalunya | falta | viva · 0.01 h | sin índice | sin leer | viva · 0.3 h | falta |
| Universitat Ramon Llull | viva · 0.32 h | falta | sin índice | sin leer | viva · 0.3 h | falta |
| Universitat Internacional de Catalunya | falta | falta | falta | falta | falta | falta |
| Universitat Abat Oliba CEU | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| Universitat de Vic | falta | falta | sin leer | sin leer | falta | falta |
| Universidad CEU Cardenal Herrera | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| Universidad Católica de Valencia | falta | falta | vacía · 0.0 h | sin leer | falta | falta |
| Universidad Internacional de Valencia | falta | falta | viva · 0.0 h | sin leer | falta | falta |
