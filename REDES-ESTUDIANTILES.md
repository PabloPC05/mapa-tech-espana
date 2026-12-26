# Redes estudiantiles · 26 de diciembre de 2026

Ensayo local en una copia de c12, con las páginas públicas descargadas una vez y reproducidas dos veces por `student.each`. Solo se ejecutaron los cinco índices de este paquete. Sin LLM ni lectura de redes sociales.

| Fuente | Verificadas | Ya estaban | Altas | Altas con municipio |
|---|---:|---:|---:|---:|
| [IFMSA-Spain](https://ifmsaspain.org/index.php/comites-locales/) | 23 | 1 | 22 | 17 |
| [Formula Student Spain](https://www.formulastudent.es/current_edition/event_teams_list) | 21 | 8 | 13 | 3 |
| [Eurobot Spain](https://www.eurobot.es/) | 6 | 1 | 5 | 5 |
| [180 Degrees Consulting](https://www.180dc.org/find-a-branch) | 4 | 2 | 2 | 2 |
| [Junior Enterprises Europe](https://juniorenterprises.eu/je-network-europe/) | 1 | 0 | 1 | 0 |
| **Total** | **55** | **12** | **43** | **27** |

De 361 a 404 activas. Se conservan todos los ID de colectivos y todos los municipios anteriores. De 25 a 58 municipios distintos. Primeras asociaciones de las universidades de Córdoba, Murcia, Salamanca, Pontificia Comillas y Vic. Se añaden 21 enlaces de Instagram solo como canal. Los 24 eventos y 3 proyectos publicados se mantienen. La segunda pasada conserva las mismas 2.741 evidencias y no duplica altas. Integridad y claves foráneas correctas.

## Precisión

Muestra original con `random.Random(712).sample(filas, 40)`, filas activas de c12 ordenadas por ID. Comparación manual con el texto capturado en `documents`, recuperado por el hash de la prueba de nombre y la URL de cada ficha. Se comprobó identidad, vinculación y sede cuando consta. No se comprobó actividad reciente, que no se exige para asociaciones.

* **39 correctas.** Las 30 de directorios universitarios figuran bajo asociaciones, clubes, equipos o representación de estudiantes. Las tres del CEET identifican delegación y escuela. Las tres del CEUNE son sectoriales activas. Las otras tres están acreditadas por IEEE España, la propia rama IEEE de Oviedo y la ficha de EUROAVIA Terrassa.
* **Una dudosa por la sede**, la número 13. El [manifiesto de HackAsturIAs](https://hackasturias.com/manifiesto) acredita coorganización estudiantil. El evento acredita Oviedo y el manifiesto cita la Universidad de Oviedo, pero no declara sede permanente del equipo. No se ha modificado la ficha previa.
* **Cero erróneas confirmadas.** En esta muestra entran colectivos culturales incluidos por la universidad. Se evaluó su carácter estudiantil, sin imponer que fueran técnicos.

Revisión manual de las **43 altas** contra las tarjetas, filas o fichas de sus fuentes. 43 identidades acreditadas, cero dudosas y cero errores detectados tras corregir una duplicación inicial de UJI Motorsport por el dominio propio del equipo. En Formula Student se contaron 26 filas españolas. Dos centros sin equivalencia inequívoca quedaron fuera y se enviaron a revisión Formula UEM, ÜMotorsport y UdG Racing Division por posible duplicado en su universidad. Eurobot exige categoría sénior, homologación y universidad del censo. No entran academias, institutos, profesorado ni equipos sin homologar. Valencia acredita una sección estudiantil de 180DC sin nombrar universidad. No se asigna una por su dirección.

## Universidades y sedes

`student.setup` agrupa por el nombre y los alias de `universidades.json`, conserva las equivalencias de centros ya admitidas y migra en una transacción. Si solo existe el alias, cambia su nombre y mantiene su ID. Si ya existe el nombre oficial, reutiliza esa fila y reasigna organizaciones y proyectos. La tabla pasó de 65 a 56 universidades antes de las altas y a 61 después. Cambió la referencia de universidad en tres fichas activas, UAB, Girona y Pompeu Fabra. Las dos ramas IEEE de la UPM siguen separadas.

De 209 fichas anteriores sin municipio se completaron **87** con las pruebas guardadas, las direcciones oficiales de las escuelas y los índices nuevos. Quedaron 138 vacías en total, 122 antiguas y 16 nuevas. Al aplicar por separado la regla de pestañas al [índice de la UAH](https://consejoestudiantes.uah.es/quienes-somos/delegaciones/), cuyo texto coincide con c12, se completaron otras siete, cinco en Alcalá y dos en Guadalajara. Son **94 de las 209** y 131 vacías en total tras esa lectura. Las pestañas necesitan el HTML de la siguiente visita al directorio. El texto anterior no conserva sus selectores.

Los municipios se resuelven contra SQLite. Se exige un centro concreto o una dirección acreditada y se conserva la cita. EEBE se cuenta por la dirección postal declarada en su directorio. No se extrapola el rectorado de una universidad multicampus, una provincia ambigua ni una isla. Las direcciones de centros de `redes_estudiantiles.py` son recortes de referencia y requieren revisión si se traslada la escuela.

## Rotación y descartes

Cinco índices en el turno compartido de directorios cada seis días. En la muestra hubo diez páginas, cinco robots y una redirección de robots. Las peticiones sumaron aproximadamente 12 segundos por vuelta, más 1,4 segundos de proceso local en la primera reproducción. Equivale a 0,44 peticiones y unos 0,37 segundos por ciclo de media en 36 turnos, sin contar fallos. El coste se concentra en los turnos de lectura. Eurobot sigue el último listado enlazado y 180DC leyó cuatro fichas españolas. Un error revierte la fuente en su propio punto de guardado. Solo el censo completo de IFMSA permite retirar por desaparición. La ausencia en una temporada de competición no acredita disolución.

* Ya se leen IEEE, CEET, CEUNE, EUROAVIA, GDG on Campus, RITSI y la rama madrileña de EESTEC. RITSI indica que lista universidades «participen en RITSI o no». CREIC lista escuelas, sin identificar a cada delegación. AERRAAITI no aportó fichas en el HTML público. Su [aviso](https://aerraaiti.es/aviso-legal-y-condiciones-generales/) restringe la reproducción «con fines comerciales».
* Se excluyen [ESN España](https://www.esn-spain.org/content/aviso-legal) por «carácter exclusivamente particular» y [ESN International](https://accounts.esn.org/terms-conditions) por «It is forbidden to send automated queries to ESN services». No se incorporaron sus datos. [ELSA](https://elsaspain.org/aviso-legal) e [IAESTE](https://iaeste.es/aviso-legal) prohíben la «reproducción total o parcial» o «transformación total o parcial» sin autorización. [FS Ecosystem](https://fsecosystem.es/legal/terminos) prohíbe «realizar scraping automatizado sin autorización». No se consultó la web central de BEST.
* ACM devolvió 403 y MotoStudent devolvió 403 en robots. Motor Madrid Student mezcla ediciones y separa los equipos del listado de escuelas. AEGEE entrega una aplicación sin listado en el HTML y AIESEC no identifica los comités en las páginas consultadas.
* Robots League no acredita el vínculo universitario de cada club. Para debate, inversión, IA y ciberseguridad se encontraron ligas, noticias o directorios de campus sin un censo nacional verificable. Para emprendimiento se incorporaron Junior Enterprises y 180DC. Los directorios universitarios corresponden a los otros paquetes.
