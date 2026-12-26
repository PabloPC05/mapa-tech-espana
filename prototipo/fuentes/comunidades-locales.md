# Comunidades locales · 26 de diciembre de 2026

Ensayo de C2 sobre una copia de c12, con capturas públicas y sin ejecutar los demás paquetes. Las organizaciones activas pasan de 361 a 366. Se mantienen los 66 eventos activos en SQLite y los 24 visibles en la agenda. Los cinco canales tienen lectura verificada.

## Altas revisadas

| Municipio | Grupo | Actividad propia comprobada |
|---|---|---|
| A Coruña | [Cascarilla Tech](https://cascarillatech.org/about/) | [17/12/2026, sesión de diseño de software e IA](https://cascarillatech.org/feed.json) con Coruña JUG |
| Almería | [La Jaquería](https://lajaqueria.org/about/) | [30/11/2026, Reading Party](https://lajaqueria.org/actividades/2026/11/30/reading-party.html). Actividad abierta del hackspace. Es una sesión de lectura y no se añade como cita tecnológica |
| Jaén | [XauenDevs](https://www.xauendevs.io/) | [20/11/2026, charla de IA](https://www.xauendevs.io/eventos). La agenda mezcla organizadores, se comprueba el atributo de cada sesión |
| Málaga | [Yes We Tech](https://www.yeswetech.org/nosotras/) | [18/12/2026, taller de CTF](https://www.yeswetech.org/eventos/) |
| Vigo | [GALPon](https://www.galpon.org/index.php/content/informacion-de-galpon) | [27/06/2026, taller sobre grabación y difusión](https://www.galpon.org/index.php/content/obradoiro-practico-sobre-gravacion-e-difusion-de-eventos). La fecha corresponde al taller, no a la publicación |

Se verificaron los cinco grupos. Ninguno aportaba una convocatoria futura publicable. Las 30 portadas completas de control dieron cero altas. Se conservan sus dominios y títulos en la prueba de regresión, junto con casos de atribución incorrecta, cancelación y fechas ambiguas.

## Cobertura y coste

[Community Builders ES](https://directory.communitybuilders.dev/data/communities.json) aporta 686 filas, 428 marcadas activas, 41 webs candidatas, 33 legibles y las cinco altas. El [directorio](https://github.com/ComBuildersES/communities-directory#datos-abiertos) declara «Todos los datos del directorio son abiertos (CC BY 4.0)». Se seleccionan grupos con municipio único y web propia y se omiten contactos y coordenadas. El [feed de Cascarilla Tech](https://cascarillatech.org/feed.json) declara también CC BY 4.0.

El recorrido de organizadores añadió tres pistas legibles, sin altas. Proceden de la ficha pública de Luma de AI Socratic, de Barcelona Hackathon en Sarao y del coorganizador Coruña JUG en OpenTechEvents. Se revisaron las capturas disponibles de agendas y webs oficiales de c12, dos páginas de Luma y la lista de hackathones de Sarao. Solo se sigue la web de la organización. Si falta o la pista solo identifica personas, se descarta.

| Municipios | Webs por municipio | Altas por municipio |
|---|---:|---:|
| A Coruña | 5 | 1 |
| Almería, Málaga | 2 | 1 |
| Jaén, Vigo | 1 | 1 |
| Madrid | 13 | 0 |
| Granada | 6 | 0 |
| Barcelona | 4 | 0 |
| Sevilla | 3 | 0 |
| Alicante, Cáceres, Girona, Lleida, Murcia, San Cristóbal de La Laguna, Valencia | 1 | 0 |

Almería, Jaén y Vigo pasan de cero a una organización con municipio. Siguen a cero en el conjunto, entre otras ciudades universitarias, Alcalá de Henares, Alicante, Ávila, Cáceres, Córdoba, León, Murcia, Salamanca, Santiago de Compostela y Vic. El censo de universidades no enumera todos los campus y quedan 209 organizaciones sin ciudad.

Se probaron también [Viator](https://arcadejam.github.io/), [Anceu](https://ruralhackers.com/) y [Melide](https://www.melisa.gal/). La primera ficha acredita una jam, la segunda describe una organización internacional y en la tercera las fechas de portada son de artículos. Sin alta en estas localidades. Hackerspaces.org muestra un desafío antibots. Python España se deja al paquete de redes. Se descartaron tres webs por robots, tres por fallos de conexión, una por 404 y otra por cambio de dominio.

Once tandas consecutivas sobre las capturas, sin adelantar los vencimientos. Fueron 58 lecturas lógicas, entre 4 y 8 por tanda, sin contar robots, saltos ni reintentos. La duodécima hizo cero. El tiempo de red estimado es de 0,94 a 4,95 s por tanda, sumando la lectura del índice y el mayor tiempo acumulado por dominio con cuatro lectores. El procesamiento de las capturas tardó entre 0,28 y 1,30 s por tanda con la suite en paralelo. No es una medición en vivo del rastreo completo. El módulo reserva como máximo cuatro sitios por ciclo con tres documentos por sitio, más el índice cuando vence, y cede el turno a los 12 s. La cola de canales programa las siguientes revisiones. La baja a doce meses y la visibilidad conjunta dependen del paquete C1.
