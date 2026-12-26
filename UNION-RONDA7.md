# Unión de directorios y redes · 26 de diciembre de 2026

Base integrada en `3045f78`. Se comprobó que la entrada de C1 y c12 eran idénticas por SHA-256. Se partió de la copia que ya tenía aplicados los seis ciclos de C1, pues sus HTML originales se habían eliminado. Después se reprodujeron las capturas de U1, U2 y U3 en ese orden, incluidas las pestañas de Alcalá y la escuela de la Universidad Europea. Se cuentan identificadores activos nuevos respecto al paso anterior. Una segunda ejecución de los lectores universitarios mantuvo todos los identificadores y ciudades.

| Procedencia | Organizaciones | Municipio acreditado | Ciudad de la universidad | Sin ciudad |
|---|---:|---:|---:|---:|
| c12 | 361 | 258 | 72 | 31 |
| C1 | 67 | 67 | 0 | 0 |
| U1 | 292 | 108 | 184 | 0 |
| U2 | 595 | 423 | 172 | 0 |
| U3 | 31 | 21 | 10 | 0 |
| **Unión** | **1.346** | **877** | **438** | **31** |

La unión cubre 62 universidades. C1 incorpora 27 GDG, 22 WordPress, 9 AWS y 9 Cloud Native. U3 añade 16 comités de Medicina, 10 equipos de Formula Student, 4 de Eurobot y una junior empresa. Hay 76 eventos activos en SQLite, 34 publicables (24 anteriores y 10 nuevos de C1) y 3 proyectos. Los 30 órganos estatales del CEUNE y RITSI carecen de universidad y sede local acreditada. Las cuatro secciones de EUROAVIA sin universidad tienen ciudad propia.

## Municipio y procedencia

Fuente de las 89 entradas del censo y las equivalencias de centros en `centros-siiu.json` [SIIU, unidades por municipio 2025-26](https://www.ciencia.gob.es/Ministerio/Estadisticas/SIIU/Clasificaciones.html). La clave `siiu` identifica la universidad o, en U-tad, la unidad adscrita. Se normalizan los topónimos contra el catálogo municipal. Se elige como `mainCity` el municipio que acumula más titulaciones en centros propios. En empate se conserva el primero del fichero. La [UNED](https://www.uned.es/universidad/inicio/conocenos.html) repite las mismas unidades por toda España y declara su sede central en Madrid. En las no presenciales se usa la sede solo como aproximación. Revisar la distribución y los códigos de centro al cambiar de curso.

- `cityBasis: "evidence"` identifica un municipio en SQLite. Se admite el centro o campus documentado, la dirección del propio grupo, un municipio inequívoco en su nombre o una universidad presencial de municipio único, contando también los centros adscritos. Se conserva solo el fragmento necesario. En la UCM, 27 grupos de Somosaguas pasan a Pozuelo de Alarcón. Una doble adscripción a dos municipios queda sin sede confirmada.
- `cityBasis: "university"` se calcula al publicar si falta municipio. No se guarda en SQLite ni interviene en la identidad. La ficha lo indica como «Ciudad de la universidad». Por ejemplo, Segovia representa a IE cuando falta campus, sin afirmar dónde se reúne un club mixto. Las 438 aproximaciones carecen de prueba de ciudad en la base.
- Sin ambas referencias se publican ciudad, provincia, región y procedencia nulas.

## Identidad

La primera unión dio 1.355 fichas. Se evitaron nueve dobles altas y se resolvieron dos propuestas retenidas. De las 57 secciones de U3, 26 corroboran fichas de directorio. Se comparan identidad explícita, siglas, dominio de equipo y sede dentro de la universidad. Una sección de 180 Degrees sin universidad necesita nombre completo y municipio iguales y un candidato único.

| Red | Pares con distinto nombre o grafía | Mismo nombre en ambas fuentes |
|---|---|---|
| IFMSA | AEMCA ↔ Asociación de Estudiantes Médico-Sanitaria de Cádiz, AIEME UAM ↔ AIEME, AEMMA ↔ Asociación AEMMA, AVEM ↔ Associació Valenciana d’Estudiants de Medicina, IFMSA Complutense ↔ IFMSA, ME.I.GA ↔ Medicina Intercambios Galicia | AEMTE |
| Formula Student | ARUS ↔ ARUS Andalucía Racing, MART ↔ Asociación MART, UdG Racing Division ↔ Associació UdG Racing Team, UVigo Motorsport ↔ Asociación Estudiantil UVigo Motorsport, Fórmula Gades ↔ Fórmula Gades (FG), Formula UEM ↔ Fórmula UE, MAD Formula Team ↔ MAD FORMULA TEAM, UJI Motorsport ↔ UJI Fòrmula Student, UPCT Racing Team ↔ UPCT Racing Team/Formula Student, VallRacingTeam ↔ Vall Racing Team | FSUPV Team, UPC ecoRacing, UTRON AutoSport |
| Eurobot | Garrins Metàl·lics ↔ Equipo de robótica Garrins metàl·lics, ROBODINAMICA ↔ Robodinámica | — |
| 180 Degrees Consulting | Barcelona ↔ Esade, IE University Madrid ↔ Madrid, Universitat Pompeu Fabra ↔ 180DC de la UPF | Valencia |

También se cotejaron las siglas de BEST en Barcelona, Madrid y Valladolid, GPUL, RITSI, Hackers@UPC y MotoStudent Unizar. Las delegaciones de distintos centros, las dos ramas IEEE de la UPM, GDG de ciudad y de campus, AEGEE y EUROAVIA de municipios distintos se mantienen separadas. Un enlace copiado de Cohetería en la ficha de AEGEE León se descarta al existir una cuenta propia inequívoca.

**En revisión en la copia** quedan ÜMotorsport ↔ Fórmula URJC, AIESEC UB ↔ AIESEC UPF, IE Real Estate Club ↔ IE Real Estate Student Club y cuatro pares de la UCM. Son Atlántida ↔ Atlántida Físicas, Contracorriente ↔ Contracorriente Filosofía y Frente de Estudiantes ↔ sus secciones de BBAA e Historia. Se conservan por separado las fichas ya publicadas. ÜMotorsport queda como propuesta.

## Control manual y publicación

Muestra con `random.Random(71226)`, 12 fichas por cada fila de procedencia. En cada estrato se agrupan los ID ordenados por host de la fuente principal. Se barajan los hosts ordenados en cada vuelta y se elige con `choice` una ficha sin reposición por host hasta completar 12. Se cotejaron las capturas, los recortes de prueba y la actividad de las comunidades. El muestreo sobrerrepresenta fuentes pequeñas.

Existencia, condición y adscripción correctas en las 60. La ficha de AgroMar acreditaba Lugo frente a la aproximación inicial de Santiago. Tras leer las direcciones de la USC y acotar las de Girona y La Salle al bloque o campus, quedan **50 aciertos completos, 10 ciudades aproximadas y ningún error confirmado pendiente**. Las diez dudas son URbots, AECS de la URV, AQG, Aske Izateko, Esade Music, Jóvenes por el Cambio, CEA de Salamanca, ISC FS Racing Team, IFMSA UCLM y Canarias Racing Team. IFMSA UCLM cita Albacete y Ciudad Real en la misma ficha.

C1 registró 55 lecturas en seis ciclos, 11,48 s con capturas. U1, U2 y U3 emplearon 148, 77 y 10 lecturas en 6,38, 9,70 y 0,50 s respectivamente. Las tres vueltas complementarias de la USC usaron 13 lecturas de copia. Su lector rota hasta cuatro fichas por visita. Se recuperaron siete detalles públicos ausentes en serie (10,15 s), más la página y dos hojas del Ministerio para preparar el censo. La publicación no consulta la red.

`release.publish` tardó 11,56 s. El JSON de organizaciones ocupa 1.023.583 bytes y el índice HTML 260.284 bytes. Se comprobaron los 1.346 enlaces, fichas y rótulos, la integridad y las claves externas de SQLite y la auditoría sin errores. En otra copia, 404 bajas sin justificar de 1.346 activaron el límite del 30 % y el manifiesto quedó intacto. Pasaron 594 pruebas en 60 módulos y el descubrimiento completo.
