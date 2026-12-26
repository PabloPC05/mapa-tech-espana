# Ciudades y censos · E4 · 26 de diciembre de 2026

Comparación de la base final de la ronda 7 con las mismas capturas antes y después de E4, previa a integrar E1 y E3. Se conservaron las 1.420 organizaciones y se añadieron 72 en 48 universidades. El número de sedes aproximadas pasó de 439 a 394 al acreditar 84 antiguas y sumar 39 nuevas sin municipio acreditado. No se añadieron eventos.

## Cobertura

- [CREUP](https://www.creup.es/conocenos/miembros) aportó 36 altas de 40 consejos, entre ellos Oviedo y Almería. La Universidad de La Rioja ya tenía Consejo de Estudiantes en Logroño. UNIR devolvió 403 en robots y quedó fuera.
- [EHU](https://www.ehu.eus/es/web/graduak/asociaciones-de-estudiantes/asociaciones-de-estudiantes-inscritas-en-el-registro-de-asociaciones-de-la-upv-ehu) aportó 18 altas de 23 entradas. Se excluyó una de alumnos y exalumnos de Aulas de la Experiencia y se cruzaron cuatro fichas existentes. Se sigue el enlace del índice y se leen las columnas por coordenadas. Se añadió pypdf 7.4.2 a la instalación de CI porque el entorno del proyecto carecía de lector PDF con posiciones de texto. No se guardan contactos.
- [Alicante](https://web.ua.es/es/secretaria-gral/asociaciones/registro-asociaciones-universitarias.html) aportó cinco altas de 35 filas del registro mixto, con vigencia del año y carácter estudiantil explícito. En [Zaragoza](https://www.unizar.es/vicerrectorado-de-estudiantes-y-empleo/asociaciones-de-estudiantes) solo ocho de los doce nombres de la sección estudiantil de 2025 coinciden literalmente con las 20 filas del listado de febrero de 2026. La edición nueva mezcla categorías. Se descartó automatizar ese PDF. El alta de Zaragoza procede de CREUP.
- [ELSA](https://elsaspain.org/grupos-locales) aportó 12 altas de 18 capítulos asociados a una institución, incluido Deusto en Bilbao. [FSG](https://www.formulastudent.de/teams/fse) aportó eMUF en Arrasate, Mondragon Unibertsitatea. Su índice histórico no acredita actividad reciente.
- Se usan identificadores y datos de adscripción, sin republicar fichas, materiales ni mapas. Los avisos de [ELSA](https://elsaspain.org/aviso-legal) y [CREUP](https://www.creup.es/legal) restringen la «reproducción total o parcial» y [FSG](https://www.formulastudent.de/imprint) indica «These materials may not be reproduced». No se ha obtenido licencia para reproducir sus contenidos.

## Sedes y revisión

El [directorio de IE](https://ieconnects.ie.edu/club_signup?view=all&group_type=200000086&category_tags=) distingue SC (Segovia), MC (Madrid) y MIX (ambos). La interpretación se apoya en los ejemplos oficiales, sin glosario explícito. [IE](https://www.ie.edu/university/campus-life/student-clubs-at-ie/) ubica Culinary en Segovia y Debate en los dos campus. Culinary figura tanto con SC como sin sufijo. No se deduce Madrid por omisión. De 114 organizaciones hay 32 con ambos municipios, 15 en Segovia, cuatro en Madrid y 63 sin sede confirmada. La ficha de dos campus tiene un solo ID, ambos municipios en `cities` y los campos geográficos singulares nulos. Se filtra por cualquiera de los dos.

Muestra manual de 40 cambios, semilla 81226 sobre los 155 cambios previos a añadir eMUF. Se acreditaron las 40 identidades. En 25 se pudo comprobar el municipio o los dos campus y 15 quedaron solo con la referencia universitaria. Cero errores confirmados. Se revisó aparte la fila de eMUF. Las mejoras de Málaga y València incluyen la rotación completa de detalles en las capturas, hasta doce visitas del índice. En producción llegarán de forma gradual.

De 27 avisos `directory_mismatch`, siete traslados verificados y 20 pendientes. No se fusionaron las siete parejas de la ronda 7. Las dos AIESEC tienen distintas universidades, las dos de Real Estate de IE tienen fichas distintas y cuatro pares de la UCM distinguen denominación general y facultad (Atlántida, Contracorriente y Frente de Estudiantes en BBAA e Historia). ÜMotorsport continúa en revisión por su posible solapamiento con Fórmula URJC.

## Coste

Cinco índices y un PDF por vuelta de seis días. Se añaden hasta cuatro detalles por visita a cada uno de los dos índices de UV y UMA. Son hasta 14 lecturas lógicas en 36 turnos, unas 0,39 por ciclo, aparte de robots, redirecciones y reintentos. Las seis descargas sumaron 4,40 s. Los detalles promediaron 0,72 s en UV y 1,60 s en UMA. Con los ocho detalles y unos 1,2 s de proceso local, resulta una estimación de 15 s por vuelta, unos 0,42 s por ciclo. La publicación no consulta la red. No se cronometró aquí un ciclo completo integrado.

## Desglose

Las columnas cuentan las altas, las fichas anteriores con municipio resuelto y el total final de ubicaciones aproximadas. Solo se muestran filas con algún valor distinto de cero.

| Universidad | Altas | Resueltas | Aproximadas |
|---|---:|---:|---:|
| CUNEF Universidad | 1 | 0 | 0 |
| IE University | 0 | 42 | 63 |
| Mondragon Unibertsitatea | 1 | 0 | 0 |
| Universidad Alfonso X el Sabio | 1 | 0 | 6 |
| Universidad Autónoma de Madrid | 1 | 0 | 0 |
| Universidad CEU Cardenal Herrera | 0 | 0 | 3 |
| Universidad Católica de Valencia | 0 | 0 | 1 |
| Universidad Complutense de Madrid | 2 | 0 | 2 |
| Universidad Europea | 0 | 0 | 6 |
| Universidad Loyola Andalucía | 1 | 0 | 1 |
| Universidad Miguel Hernández | 0 | 0 | 3 |
| Universidad Nacional de Educación a Distancia | 1 | 0 | 2 |
| Universidad Nebrija | 1 | 0 | 0 |
| Universidad Politécnica de Cartagena | 1 | 0 | 1 |
| Universidad Politécnica de Madrid | 1 | 0 | 1 |
| Universidad Pontificia Comillas | 1 | 0 | 1 |
| Universidad Pontificia de Salamanca | 0 | 0 | 1 |
| Universidad Pública de Navarra | 0 | 0 | 10 |
| Universidad Rey Juan Carlos | 1 | 0 | 3 |
| Universidad de Alcalá | 1 | 0 | 3 |
| Universidad de Alicante | 5 | 0 | 18 |
| Universidad de Almería | 1 | 0 | 0 |
| Universidad de Burgos | 1 | 0 | 1 |
| Universidad de Cantabria | 0 | 0 | 1 |
| Universidad de Castilla-La Mancha | 1 | 0 | 3 |
| Universidad de Cádiz | 1 | 0 | 4 |
| Universidad de Córdoba | 1 | 0 | 1 |
| Universidad de Deusto | 1 | 0 | 0 |
| Universidad de Extremadura | 1 | 0 | 14 |
| Universidad de Granada | 1 | 0 | 17 |
| Universidad de Huelva | 1 | 0 | 0 |
| Universidad de Jaén | 1 | 0 | 1 |
| Universidad de La Laguna | 1 | 0 | 4 |
| Universidad de Las Palmas de Gran Canaria | 1 | 0 | 1 |
| Universidad de León | 1 | 2 | 15 |
| Universidad de Murcia | 1 | 0 | 1 |
| Universidad de Málaga | 1 | 13 | 9 |
| Universidad de Oviedo | 1 | 0 | 2 |
| Universidad de Salamanca | 1 | 0 | 6 |
| Universidad de Sevilla | 2 | 1 | 2 |
| Universidad de Zaragoza | 1 | 0 | 2 |
| Universidad del País Vasco | 19 | 2 | 2 |
| Universidade da Coruña | 1 | 2 | 11 |
| Universidade de Santiago de Compostela | 1 | 0 | 2 |
| Universidade de Vigo | 1 | 0 | 6 |
| Universitat Abat Oliba CEU | 1 | 0 | 0 |
| Universitat Autònoma de Barcelona | 0 | 0 | 3 |
| Universitat Jaume I | 1 | 0 | 0 |
| Universitat Oberta de Catalunya | 0 | 0 | 4 |
| Universitat Politècnica de Catalunya | 0 | 0 | 1 |
| Universitat Politècnica de València | 1 | 0 | 2 |
| Universitat Pompeu Fabra | 1 | 1 | 33 |
| Universitat Ramon Llull | 1 | 0 | 26 |
| Universitat Rovira i Virgili | 1 | 0 | 10 |
| Universitat de Barcelona | 1 | 5 | 42 |
| Universitat de Girona | 1 | 0 | 4 |
| Universitat de Lleida | 1 | 0 | 1 |
| Universitat de València | 1 | 16 | 26 |
| Universitat de Vic | 0 | 0 | 1 |
| Universitat de les Illes Balears | 1 | 0 | 11 |
| **Total** | **72** | **84** | **394** |

Quedan 20 universidades sin organizaciones acreditadas en los índices revisados. ESIC University, U-tad, UDIT Universidad de Diseño, Innovación y Tecnología, UNIE Universidad, Universidad Camilo José Cela, Universidad Católica de Ávila, Universidad Europea Miguel de Cervantes, Universidad Europea del Atlántico, Universidad Fernando Pessoa Canarias, Universidad Intercontinental de la Empresa, Universidad Internacional Menéndez Pelayo, Universidad Internacional de Andalucía, Universidad Internacional de La Rioja, Universidad Internacional de Valencia, Universidad Isabel I, Universidad San Jorge, Universidad Villanueva, Universidad a Distancia de Madrid, Universidad del Atlántico Medio, Universitat Internacional de Catalunya.
