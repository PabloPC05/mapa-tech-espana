# Comunidades locales · 26 de diciembre de 2026

Prueba de C2 sobre una copia de c12 después de C1. **428 → 503 organizaciones activas y publicadas**, de ellas 142 comunidades. Las 67 de C1 conservan su identidad. Hay 75 altas netas en 18 municipios. Se mantienen los 76 eventos activos en SQLite y los 34 publicables. No se encontró ninguna convocatoria nueva con fecha futura, acceso abierto, organizador y sede verificables.

## Fuentes y permanencia

[Community Builders (CC BY 4.0)](https://directory.communitybuilders.dev/data/communities.json) aporta 686 registros, 428 activos. El [directorio](https://github.com/ComBuildersES/communities-directory#datos-abiertos) declara «Todos los datos del directorio son abiertos (CC BY 4.0) y se pueden descargar directamente». Se seleccionan campos del registro y se normalizan el municipio y la fecha. Se omiten contactos, miembros y coordenadas. El enlace de grupo se puede publicar aunque sea de Meetup. No se consulta Meetup.

De los 259 registros activos de los cuatro tipos admitidos, presenciales o mixtos y con una ubicación, 102 tenían revisión reciente. Se descartaron seis ubicaciones sin municipio único, un wikiproyecto y [una cumbre](https://www.almeriaciudad.es/cultura/evento/almeria-summit-2026). GPUL y LleidaHack ya tenían ficha estudiantil. Se conservaron las 21 coincidencias de C1, incluida Cloud Native Galicia, cuya URL secundaria identifica al capítulo de Vigo. Quedan **71 altas por registro**.

De las otras 157, cuatro acreditaron actividad propia reciente en sus webs. No se publicaron como eventos pasados.

| Grupo | Municipio | Prueba de actividad |
|---|---|---|
| GALPon | Vigo | [Taller de grabación y difusión del 27 de junio](https://www.galpon.org/index.php/content/obradoiro-practico-sobre-gravacion-e-difusion-de-eventos) |
| Python Vigo | Vigo | [Reunión del 17 de diciembre anunciada el 15](https://www.python-vigo.es/posts/reunion-diciembre-2026/) |
| XauenDevs | Jaén | [Sesión de IA del 20 de noviembre](https://www.xauendevs.io/eventos) |
| Yes We Tech | Málaga | [Taller de CTF del 18 de diciembre](https://www.yeswetech.org/eventos/) |

También se acreditaron encuentros de AI Tinkerers Valencia, Cascarilla Tech, CoruñaJUG y La Jaquería, ya admitidas por registro. Se reutilizan JSON-LD, iCal, Tribe, RSS y Atom, Luma y los lectores de noticias y fechas. El [feed de Cascarilla Tech](https://cascarillatech.org/feed.json) declara CC BY 4.0. Las pistas de organizadores y coorganizadores procedentes de Luma, Sarao y otras páginas requieren verificación en la web del colectivo. Hackerspaces.org muestra un desafío antibots. Las 30 portadas reales de empresas, administraciones, centros de formación y coworkings dieron cero altas por web.

La ficha y el JSON muestran la atribución, el enlace y la revisión del registro por separado de la actividad. Se comprobaron 119 fichas con atribución, incluidas 44 de C1. La revisión vale doce meses para el alta y dieciocho para mantenerla sin actividad propia. Dos observaciones de una baja en días distintos, contrastadas con la [exportación CSV](https://directory.communitybuilders.dev/data/communities.csv), permiten retirar registros inactivos, fusionados o ausentes. Un error, una descarga vacía, una caída de volumen superior al 10 % o una discrepancia entre exportaciones impiden contar bajas. El guardado de una convocatoria vigente y la prueba independiente de la red tienen prioridad. El control de pérdidas injustificadas de la publicación sigue al 30 %.

## Cobertura

| Altas por municipio | Municipios |
|---:|---|
| 20 | Madrid |
| 12 | Barcelona |
| 7 | A Coruña |
| 6 | Málaga, Sevilla |
| 4 | València |
| 3 | Granada |
| 2 | Almería, Girona, Logroño, Murcia, Vigo, Zaragoza |
| 1 | Cáceres, Cádiz, Fuengirola, Jaén, San Cristóbal de La Laguna |

Por red declarada en `parentId`, MuleSoft aporta 5, Java User Groups y Python España 4 cada una, OWASP 3, PyData y Claude Community Ambassadors 2 cada una. Codebar, GDG Spain, Python Barcelona, WordPress, The Things Network y Free Software Foundation Europe aportan una cada una. Hay 49 sin red declarada, entre ellas AWS User Group Galicia. El saldo en las cuatro redes de C1 es un GDG, un WordPress, un AWS y ningún CNCF nuevo.

Almería, Cáceres y Fuengirola pasan de cero a tener organizaciones con municipio. Siguen a cero en el conjunto, entre otras ciudades universitarias consultadas, Ávila, Badajoz, Castelló de la Plana, Cuenca, Elx, Guadalajara, Huesca, Mérida, Palencia, Pamplona, Pontevedra, Salamanca, Segovia, Soria, Teruel y Vic. El censo universitario no enumera todos los campus. Hay 209 organizaciones sin municipio.

## Revisión manual

Se ordenaron las 75 altas netas por nombre en SQLite y se extrajeron 40 con `random.Random(7).sample(altas,40)`. Se contrastaron grupo, municipio y carácter comunitario con webs propias, capítulos oficiales o convocatorias de terceros, sin leer Meetup. Resultado de la muestra final **36 aciertos, 4 dudas y 0 errores confirmados**. Las dudas permanecen en el censo según el criterio del registro.

- [Arcasiles Community Madrid](https://arcasiles.com/es/about) organiza reuniones mensuales. El enlace también representa a la empresa de servicios.
- [AWS User Group Galicia](https://awscommunity.es/user-groups/galicia/) ha celebrado encuentros en A Coruña, municipio de registro, y en Santiago de Compostela. No se pudo confirmar una sede exclusiva.
- [CaceresTech](https://cacerestech.com/) figura en el registro y otras referencias, pero la web no respondió y no quedó confirmada la naturaleza del grupo.
- [Makers iA](https://makersia.com/) carecía de texto legible en la captura y no se corroboró la sede madrileña de forma independiente.

Identificadores de la muestra, en orden de extracción, para reproducir la revisión sobre esta edición del registro.

```
358 112 573 49 537 656 70 369 639 422 201 25 31 621 191 574 642 605 333 654
20 400 554 655 641 357 381 353 547 401 379 646 480 535 637 629 626 93 611 614
```

Algunos contrastes externos fueron [Coruña WTF](https://corunawtf.github.io/page/), [SVQ Tech](https://svqtech.netlify.app/comunidades/), [BAMM](https://nubialabs.com/en/bamm-barcelona-ai-music-meetup-2/), [Rust Girona](https://luma.com/mdymp686), [MadridJUG](https://guild.host/madridjug), [Quantum Madrid](https://madqci.es/2025/11/10/1340/), [PyData Granada](https://canal.ugr.es/actividad/reunion-de-pydata-granada-ia-sostenible-y-green-computing/), [PyLadies Barcelona](https://pybcn.org/pyladies_bcn/meetups/), [Fuengirola](https://saraoia.com/evento/2027-01-16-fuengirola-tech-meetup-english-speaking), [Python Zaragoza](https://github.com/python-zaragoza/web/) y [WordPress Madrid](https://linktr.ee/madridwordpress).

## Coste y comprobaciones

18 tandas sobre capturas públicas, sin adelantar vencimientos. 71 webs y 103 lecturas lógicas en total, entre 4 y 9 por tanda, sin contar robots, saltos ni reintentos. La decimonovena hizo cero. El procesamiento de cada tanda tardó 0,13–0,85 s. La estimación de red, sumando índice y mayor tiempo acumulado por dominio con cuatro lectores, fue 0,95–6,60 s en 17 tandas. En una ascendió a 16,56 s por una respuesta de AI Tinkerers Valencia. En vivo el turno cede a los 12 s y puede diferir esa lectura. Cada posible baja requiere además el CSV. No se midió en vivo el recorrido conjunto de todos los paquetes.

La segunda importación de control mantuvo las 503 fichas, sin cambios de web ni URL duplicadas entre comunidades. SQLite pasó integridad y claves foráneas. La publicación local superó la auditoría estática con 34 de 34 eventos legibles y cero errores.
