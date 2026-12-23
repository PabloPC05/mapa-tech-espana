# Convocatorias en prensa universitaria · 24 de diciembre de 2026

Paquete O, rama `o/extraccion-noticias`. Base `632598d`, muestra cerrada en `778d853`, código evaluado en `72dfaeb`. Sin LLM, series manuales ni altas de fuentes.

## Cortes en vivo

Copias de c6, UA genérico, cola vacía y fichas anteriores apartadas. Se ejecutó `ciego_not.py` con 240 s por corte. El último ciclo puede acabar fuera del límite. Las lecturas son lógicas, incluidos índices, portadas y seguimientos, sin robots, reintentos ni redirecciones. En los dos cortes finales se añadieron consultas de solo lectura al final del script para revisar la evidencia. La red y la rotación hacen variar los turnos.

| Día | Versión | Ciclos | Lecturas | Artículos intentados | Fichas |
|---|---|---:|---:|---:|---:|
| 15 oct | Base | 13 | 834 | 379 | 0 |
| 15 oct | O | 15 | 860 | 358 | 2 |
| 24 dic | Base | 13 | 836 | 378 | 0 |
| 24 dic | O | 14 | 808 | 321 | 5 |

No se añade ninguna descarga por detalle. Se mantienen los máximos de 72 lecturas por ciclo, 32 de artículos y tres por dominio. Si el archivo enlazado muestra un periodo posterior al corte, se encola también el intervalo transcurrido del mes consultado dentro del cupo de índices. Las páginas son las disponibles en diciembre. La fecha editorial demuestra que había anuncio, sin garantizar que en octubre el texto fuese idéntico ni que se hubiera rastreado a tiempo.

## Anuncios acreditados el 15 de octubre

- [UAB THE HACK!](https://www.uab.cat/ca/enginyeria/noticies/20261015/uab-the-hack-2026), 7 y 8 de noviembre. La noticia catalana del 15 de octubre invita a estudiantes de cualquier universidad y ofrece lista de espera. Acredita presencialidad en el campus de Bellaterra. Se conserva la fecha editorial para resolver el año.
- [IndesIAHack](https://www.udit.es/el-talento-tecnologico-de-udit-vuelve-a-ponerse-a-prueba-en-indesiahack-2026/), 25–27 de noviembre. UDIT anunció el 5 de octubre que participarían estudiantes de dos grados y señaló como sede la ETSIT de la UPM.

Ninguna de las dos altas históricas carece de fecha editorial. Ninguna usa el nombre de la universidad como municipio. La primera pasada de octubre, antes de incluir el mes en curso del archivo, obtuvo solo IndesIAHack en 14 turnos y 336 artículos. Las siete altas de ambos cortes se comprobaron de nuevo con las copias completas de desarrollo y el código final, tras endurecer las comprobaciones de fechas contradictorias.

## Revisión manual de las altas de diciembre

| Convocatoria | Fecha de 2027 | Prueba y municipio |
|---|---|---|
| [Olimpíada Informàtica de les Illes Balears](https://eps.uib.es/seraseps/activitats/olimpiada-informatica/) | 22 ene | ESO, Bachillerato y ciclo medio. El aforo de las aulas acredita presencialidad. El pie de la UIB no prueba que se celebre en Palma. Sin municipio ni fecha editorial. |
| [Hackathon Economía Plateada](https://www.gijonimpulsa.es/gijon-impulsa-la-innovacion-en-economia-plateada-con-un-hackathon-intergeneracional-que-busca-soluciones-a-los-retos-de-la-longevidad/) | 28 ene | Publicado el 22 dic. Busca reunir expresamente a universitarios con otros colectivos. Edificio Impulsa, Gijón. |
| [Olimpiada de Cádiz](https://esingenieria.uca.es/noticia/iv-edicion-de-la-olimpiada-informatica-de-cadiz-2027/) | 19 feb | Publicada el 19 nov. Bachillerato y ciclos medios. Campus Universitario de Puerto Real. La final nacional de abril es otra prueba. |
| [Olimpiada de Granada](https://etsiit.ugr.es/la-escuela/noticias/iv-olimpiada-informatica-granada) | 19 feb | Publicada el 20 oct. Bachillerato y ciclos medios. Fase de Granada identificada por su nombre y listado de sedes. |
| [Concurso de Robótica Móvil](https://www.upv.es/entidades/epsa/2026/12/08/abiertas-las-inscripciones-para-el-concurso-de-robotica-movil-del-campus-de-alcoy-de-la-upv-del-5-de-marzo-de-2027/) | 5 mar | Publicado el 8 dic. Secundaria, Bachillerato y FP. Pabellón del campus de Alcoi. |

No se observaron falsos positivos en estas cinco fichas. Se conserva el titular literal, aunque sea largo. Las dos olimpiadas del 19 de febrero tienen convocatorias y sedes locales distintas.

## Extracción sobre páginas completas

Se etiquetaron 50 convocatorias, incluidas 15 sin prueba suficiente para una ficha, y 40 controles negativos. Se separaron 54 páginas para desarrollo y 36 para reserva antes de ajustar las reglas. Las traducciones, las fichas y las crónicas del mismo acto se agruparon. Es una muestra de conveniencia con escuelas, webs propias y prensa, sin representatividad estadística.

| Muestra | Publicables | Publicadas correctas | Precisión | Alcance |
|---|---:|---:|---:|---:|
| Desarrollo | 20 | 18 | 18/18 | 90 % |
| Reserva, una sola ejecución final | 15 | 4 | 4/4 | 26,7 % |

En reserva pasaron CDTM Valencia Hacks, AdaByron Madrid y Valencia y la Olimpiada de Santa Cruz de Tenerife. Las cuatro con fecha, título y municipio correctos. Las dos de AdaByron ya tenían lector especializado. No se publicó ninguno de los 16 controles negativos ni de las cinco convocatorias insuficientes. Cuatro resultados dan una precisión observada del 100 % con mucha incertidumbre. Se perdieron once de las quince publicables, entre ellas la Game Jam de Gandia, el CTF de Vigo, la Datathon FME y la semifinal de robótica de UDIT. No se ajustó el extractor tras conocer la reserva.

En `prototipo/fuentes/muestras/noticias/` quedan URL, hash del HTML original, etiquetas y recortes literales normalizados. Los HTML completos y la base de c6 no se versionan. Para repetir con las mismas capturas, guardar cada HTML bajo su SHA-256 sin extensión y ejecutar `python prototipo/fuentes/muestras/noticias/medir.py desarrollo CARPETA BASE_SQLITE`. Cambiar el primer argumento a `reservado` para el otro grupo. El ensayo aísla cada página, usa la fecha editorial o un reloj fijo anterior si falta y evalúa el guardado y la salida de `release.rows`. Las webs propias pasan primero por los adaptadores de agregadores. Se comprueban título exacto, inicio y fin, publicabilidad y ausencia de municipio incorrecto. Se revisó el público a mano. Se permite municipio nulo. Esta prueba evalúa extracción, no descubrimiento ni antelación.

## Límites

- BitsxLaMarató acredita a Hackers@UPC por nombre, enlace y rol. El encuentro andaluz acredita el público y la sede, sin deducir municipio de la Universidad de Málaga. Ambos anuncios son posteriores al 15 de octubre.
- En la Game Jam de Granada falta acreditar que el club sea estudiantil. El taller de Raspberry Pi permite fijar el viernes 20 de noviembre por el anuncio del 17, pero no declara público estudiantil. La noticia de Santa Tecla dice que el hackathon empieza ese mismo día. No se cuenta como anuncio futuro. Hack The Box navideño es una crónica. Talent4Cyber solo muestra una categoría y un horario.
- Se rechazan fechas dudosas. El año omitido requiere fecha editorial del propio detalle, expresión de celebración y un único intervalo en los 120 días siguientes, con día de la semana coherente si figura. La prueba editorial se guarda junto a la cita de celebración.
- El cruce de fuentes usa intervalo, municipio compatible, enlaces y términos distintivos. Dos titulares totalmente distintos sin marca ni enlace común pueden seguir sin asociarse. Las sedes incompatibles se mantienen separadas.
- Fuera de prensa y agregadores solo cambian la aceptación de fichas presenciales con prueba de España en `student.py` y la fuente del titular sin municipio ni organizador en `release.py`. Una prueba genera la ficha estática en un directorio temporal y verifica que no se inventen coordenadas ni enlaces de ciudad.


## Validación local

413 pruebas correctas con Cairo 1.18.4 antepuesto al 1.18.6 para la conversión opcional de imágenes. Auditoría del catálogo previo con 9 de 9 fichas legibles y cero errores. Simulación anual con 730 ciclos, 92 eventos sintéticos y cuatro avisos. No se modificaron los artefactos publicados.
