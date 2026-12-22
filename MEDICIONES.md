# Medición de la agenda

## Cobertura nacional y descubrimiento autónomo · 22 de diciembre de 2026

El rastreador incorpora tres puntos de partida configurados. [CRUE](https://www.crue.org/universidades/) identifica las universidades y sus webs. El cruce con los [clientes de Symposium](https://symposium.events/clientes/) identifica agendas propias. [ESN España](https://www.esn-spain.org/secciones) permite localizar secciones estudiantiles y sus webs. Los enlaces a actividades proceden de las páginas descargadas. La institución o el campus por sí solos siguen siendo insuficientes para publicar una actividad.

### Dos barridos con SQLite vacía

La comparación se hizo contra `79196cf` con las mismas respuestas disponibles para ambos motores. Se vaciaron `events` y `startups` de la configuración. Se conservaron los directorios, índices y páginas de programas previos. Cada versión decidió qué URLs visitar. Cada barrido usó la base del anterior de su propia versión.

| Métrica al terminar la segunda vuelta | Control | Actual |
|---|---:|---:|
| Eventos | 90 | 93 |
| Municipios con eventos | 49 | 51 |
| Comunidades con eventos | 16 | 16 |
| Organizaciones | 589 | 624 |
| Municipios con organizaciones | 44 | 52 |
| Provincias con organizaciones | 32 | 36 |
| URLs distintas de canales web de organizaciones | 194 | 232 |
| Startups | 6 | 6 |
| Títulos distintos de charlas / de IA | 2 / 1 | 2 / 1 |
| URLs solicitadas, contando fallos | 1.633 | 2.322 |

En la primera vuelta se encontraron un curso en Murcia a través de una agenda nueva y un taller virtual de GDG on Campus ya presente en los documentos del control. En la segunda se descubrió el torneo universitario en Dos Hermanas y se volvieron a verificar las dos altas anteriores. El taller tiene ámbito nacional y carece de marcador. El municipio del torneo procede del recinto, contrastado con la provincia. **Dos altas por agendas aprendidas, una por corrección del lector y cero charlas nuevas de IA.** Diez de los eventos del total proceden de páginas de fichas o programas ya configuradas. Repetir la muestra verifica el recorrido y la rotación, sin medir novedades por día.

Se incorporaron 34 secciones de ESN y una asociación de informática a través del directorio universitario. Cuatro secciones se vincularon a registros existentes. Se añadieron Almería, Burgos, Las Palmas y Valladolid al conjunto de provincias con organizaciones. En una prueba separada de rotación con CRUE se intentaron las 75 portadas, se validaron 57 y se detectaron 18 enlaces a agendas. Las otras 18 portadas tuvieron fallos de acceso, resolución o validación. En el cruce con Symposium se validaron 14 índices adicionales. Un enlace redirigía a una agenda conocida y otro usaba una estructura no compatible.

### Prueba con historial y reproducción

La publicación en un directorio temporal sobre una copia de la base con historial pasó de 96 a 99 eventos y de 592 a 627 organizaciones. Se mantuvieron los siete proyectos. Se verificaron los documentos, las bajas, las duplicidades, los hashes y el HTML. El informe de cada ciclo guarda los cambios territoriales en `calidad.charlas.ultimo_ciclo.cobertura` y las fuentes en `calidad.charlas.red_nacional`.

Para una medición en vivo desde la raíz se usa `python3 prototipo/fuentes/medir_descubrimiento.py --sin-semillas --ciclos 2`. Las fechas y el contenido de las webs cambian. La muestra local privada para repetir los dos ciclos de descubrimiento sin red se conserva en `datos/territorio-20261222/`, fuera del sitio y de Git. Con las dependencias del proyecto se ejecuta `python3 datos/territorio-20261222/repetir.py` y se puede pasar como argumento la ruta de otra versión de `prototipo/fuentes`.

La retrospectiva ampliada procesó 1.154 documentos y mantuvo 23 títulos de IA programados. Se acreditó municipio en 13 casos y quedaron 10 sin determinar. Se registró una redirección entre portales de la misma universidad. Para reproducirla se puede usar el comando de la sección siguiente con `--salida datos/territorio-20261222/historico`.


## Charlas de IA en España del 1 de octubre al 30 de noviembre de 2026

El 22 de diciembre se identificaron **23 títulos distintos programados**, 2 en octubre y 21 en noviembre. La fecha es la de la actividad. El archivo a posteriori no permite reconstruir el día en que se hizo público el anuncio. No está acreditada individualmente la celebración de las 23 sesiones.

| Procedencia | Títulos | Cómo se descubrieron |
|---|---:|---|
| [Madrid](https://www.madrimasd.org/semanacienciaeinnovacion/actividades) | 8 | Formulario, páginas de conferencias y mesa redonda, fichas |
| [Café con Ciencia](https://cafeconciencia.fundaciondescubre.es/) | 7 | Índice, programa y mesa con fecha y sede propias. Cinco cruces con los [programas escolares andaluces](https://semanadelaciencia.fundaciondescubre.es/) |
| Asociaciones UC3M | 3 | Directorio, web del colectivo, archivo y ficha con ponente |
| [Setmana de la Ciència](https://setmanaciencia.fcri.cat/) | 2 | Programa, fichas en catalán y público destinatario |
| Symposium | 2 | Índices de 16 universidades y seminarios en JSON-LD |
| GDG on Campus | 1 | Directorio español, índices mensuales y ficha del capítulo |
| [Castilla y León](https://semanadelacienciacyl.es/) | 0 | Formato, fecha e identificación del alumnado exigidos también en el archivo |

Hay 16 títulos entre ponencias, seminarios y actividades catalogadas como conferencias o mesas redondas. Otros 7 son mesas de conversación de Café con Ciencia. Cuatro convocatorias proceden de colectivos acreditados y 19 identifican expresamente al alumnado. En siete de las 19 también figura público general. Se dejaron fuera nueve casos donde la etiqueta de público universitario no especificaba estudiantes, tres menciones contextuales de IA, dos cancelaciones o aplazamientos y una repetición. Una misma mesa anunciada en dos portales no multiplica el total. La concentración en la Semana de la Ciencia limita la extrapolación a otros meses.

Tres fichas tienen galería, otra contiene un contador de asistentes y dos mesas aparecen en un programa con crónica de la jornada. Son indicios de distinto alcance. Un contador puede reflejar inscripciones y la crónica de una jornada no acredita por sí sola cada intervención.

### Medición por iteración

Se recreó el 1 de octubre en SQLite vacía con los relojes de descubrimiento y persistencia sincronizados. Se ejecutaron dos ciclos de la ruta habitual por versión, con las capturas públicas disponibles en diciembre. El control de `af89ed1` usó los índices generales UC3M, GDG y Symposium. La variante incorporó los programas agregados. Se excluyeron las altas editoriales, fuentes por ficha y listas de resultados. La comparación cruza título, fecha y URL únicamente después de ejecutar los dos motores.

| Paso | Resultado |
|---|---|
| Control sobre los 23 títulos | 1 charla, 1 encuentro, 4 en revisión, 17 sin visita a su ficha |
| Primera extracción de archivos | 26 candidatos distintos después de eliminar repeticiones |
| Revisión de criterios | 23. Se excluyeron dos títulos con IA como contexto y un seminario que solo ofrecía acceso al alumnado |
| Dos ciclos con conectores integrados | 13 títulos admisibles para la agenda simulada. Los otros 10 quedaron en revisión de localidad |
| Calendario vigente | 0 altas históricas. Ninguna escritura en la base activa ni en el sitio publicado |

**17 títulos provienen de fichas nuevas para el control**. Otros cuatro ya tenían rastro previo, uno cambió de tipo y uno ya era charla. Las cifras de descubrimiento retrospectivo, aptitud para el mapa y celebración acreditada se miden por separado. Estas cifras no miden novedades diarias ni cobertura de todas las charlas en España.

### Reproducción local

Desde la raíz, con las dependencias del proyecto. La captura privada de esta prueba está en `datos/retrospectiva-ia-oct-nov-2026/`. Se recorren índices generales configurados, nunca una lista de títulos, eventos manuales ni un informe anterior. Nuevas páginas, enlaces de asociaciones y fichas se derivan durante la ejecución. Para una captura nueva hay que elegir otra carpeta y quitar `--offline`. El contenido remoto puede cambiar.

```sh
python3 prototipo/fuentes/retrospectiva.py --desde 2026-10-01 --hasta 2026-11-30 \
  --salida datos/retrospectiva-ia-oct-nov-2026 --offline
```

La repetición abre `captura.sqlite3` en modo lectura y comprueba los SHA-256. Se procesaron 820 documentos de descubrimiento y 38 de contraste. Se contrastaron 144 citas literales con el texto normalizado o los campos estructurados de las fuentes. Dos repeticiones produjeron archivos idénticos. `informe.html` permite desplegar las pruebas, `charlas.json` y `charlas.csv` contienen los resultados, `documentos.json` conserva la huella y la fecha de lectura. `descartes.json`, `errores.json` y `resumen.json` separan decisiones y fallos. Las capturas y sus derivados permanecen en la carpeta privada excluida de Git.

## Descubrimiento de charlas · contraste del 22 de diciembre de 2026

**El catálogo con historial alcanzó 96 eventos, 592 organizaciones y 7 proyectos.** De los eventos, 94 tienen fecha. Solo hay tres sesiones clasificadas como charlas y dos títulos distintos. El único título de IA se repite en Getafe y Leganés. La otra charla es en Madrid.

### Prueba con la misma muestra

Se reprodujeron dos ciclos por versión en bases SQLite vacías, sin altas de eventos o proyectos de `student.json`. El transporte usó 5.404 registros de peticiones a 3.058 URL distintas, incluidas consultas servidas desde caché. Los registros abarcan de las 15:47 a las 17:05, hora peninsular. El resumen de cada pasada compara las sesiones con el historial acumulado. La referencia inicial fue `db59c6a`.

| Tras dos ciclos | `862f68b` | `c05a3be` |
|---|---:|---:|
| Eventos | 89 | 90 |
| Sesiones de charla | 3 | 3 |
| Títulos de charla distintos | 2 | 2 |
| Títulos de charla de IA nuevos | 0 | 0 |
| Organizaciones | 591 | 589 |
| Organizaciones con un canal rastreable | 187 | 188 |
| Organizaciones con al menos una lectura correcta del canal | 133 | 135 |
| Colectivos encontrados al seguir enlaces del campus | 1 | 2 |
| Enlaces candidatos en subíndices | 0 | 28 |
| Proyectos recuperados | 6 | 6 |
| Solicitudes sin respuesta guardada en la muestra | 0 | 3 |

La primera pasada con el código nuevo recuperó 85 sesiones sin cambios, tres con títulos distintos y una reclasificada. La segunda conservó las 89 y recuperó una convocatoria adicional, la datathon multicampus de la UCLM. Se muestra una sola vez con la sede de la dirección explícita y las tres localizaciones en la ficha. La nueva regla exige que el texto describa la participación de equipos de estudiantes. La convocatoria se encontró en un índice preconfigurado y no se contabiliza como charla de IA.

El censo de la UPM permitió considerar 31 direcciones sin protocolo. Tres portadas confirmaron la identidad del club, 27 quedaron sin acreditar y una pendiente. Una segunda reproducción que incorporó las respuestas de las tres solicitudes ausentes de la muestra volvió a obtener 90 eventos. Los seis proyectos compartidos conservaron su identificador público. La reconstrucción sin altas manuales no recuperó Myko.

### Alcance de las cifras diarias

Las dos publicaciones locales con historial sumaron seis títulos desconocidos en el periodo observado. Tres llegaron del índice de la UCM, dos del de la UCLM y uno del de la UPM. Ninguna alta llegó de un canal de club recién descubierto. Hubo 77 redescubrimientos y una reclasificación en la copia de trabajo que aplicó la regla de créditos académicos. El registro diario deduplica las sesiones entre ciclos. Las capturas son de un mismo día y se solapan. No permiten estimar una media diaria ni fechar el primer anuncio de cada actividad.

En la instantánea pública `c05a3be`, 30 de 592 organizaciones tienen actividad confirmada, 262 carecen de municipio y 273 no muestran canales. El catálogo conserva dos convocatorias sin fecha. Las comprobaciones de integridad incluyen 96 fichas HTML legibles, 50 páginas de ciudad y 18 fichas con datos estructurados Event. Estas comprobaciones no miden cuántos anuncios se han omitido.

## Descubrimiento diario · 22 de diciembre de 2026

**La base con historial pasó de 90 a 93 eventos y de 579 a 593 organizaciones. Sigue teniendo 7 proyectos.** La rotación de un índice universitario preconfigurado encontró tres talleres de la UCM en Madrid para doctorandos, sobre microscopía, análisis químico y caracterización de materiales. Son altas verificables respecto a la base previa. Se leyeron el 22 de diciembre. Las fichas no incluyen una fecha estructurada de primera publicación. Ninguna de las tres es una charla de IA. La agenda conserva tres sesiones de charla y dos títulos, uno de IA.

El barrido con historial utilizó la cola de SQLite y nuevas descargas para los destinos sin respuesta almacenada. Se validó en una copia antes de actualizar la agenda local. Se publicaron dos veces los mismos datos con idéntico manifiesto. Las 93 fichas HTML pasaron la auditoría. El catálogo incluye 11 altas editoriales y 82 que no son editoriales. Esta última cifra incluye fichas preconfiguradas.

La prueba desde cero de los apartados siguientes empleó otras posiciones de la cola y recuperó 89 eventos conocidos frente a `db59c6a`. La rotación de las URL se conserva en SQLite. Las pruebas cubren una parte del 22 de diciembre. Todavía no permiten estimar una media diaria. La fecha del evento, la fecha de detección y la de publicación del anuncio son distintas. Si la fuente no fecha la publicación del anuncio, se desconoce cuándo apareció.

### Comparación del código sobre las mismas respuestas

Se ejecutó cada revisión en una SQLite nueva durante dos pasadas con las mismas respuestas HTTP, sin las altas de eventos y proyectos de `student.json`. La referencia pública se mantuvo para poder reconocer sesiones ya publicadas. El segundo ciclo conserva la base del primero. La reproducción solo dispone de las URL presentes en la captura. Faltaron respuestas para 10 solicitudes de la versión anterior y 12 de la nueva.

| Medida al final del segundo ciclo | `db59c6a` | `862f68b` |
|---|---:|---:|
| Organizaciones en la copia de control | 576 | 591 |
| Con canal habilitado para rastrear | 182 | 187 |
| Con alguna lectura correcta del canal | 130 | 133 |
| Perfiles X atribuidos a un colectivo | 102 | 122 |
| Eventos / proyectos | 89 / 6 | 89 / 6 |
| Sesiones de charla / títulos distintos / títulos de IA | 3 / 2 / 1 | 3 / 2 / 1 |

La primera pasada incorporó 14 delegaciones más que la versión anterior. La segunda encontró una organización adicional en un directorio enlazado desde una página de facultad. Cuando falta evidencia del municipio se deja vacío. La aparición de una cuenta en un directorio no acredita actividad reciente y tampoco implica que se hayan leído sus publicaciones.

### Ruta habitual en una copia de control

Se ejecutó `actualizar.py --full` dos veces con `862f68b`, sin credenciales, correos, proveedores de pago, altas directas de eventos ni proyectos. Se reutilizaron respuestas HTTP del propio rastreador con menos de una hora de antigüedad. Ninguna búsqueda de un auditor intervino en la cola.

| Medida | Primera pasada | Segunda pasada |
|---|---:|---:|
| Solicitudes de transporte / respuestas reutilizadas | 1.735 / 1.668 | 1.595 / 1.529 |
| Intentos de seguimiento / errores del ciclo | 1.127 / 77 | 1.129 / 74 |
| Páginas universitarias descubiertas con lectura correcta acumulada | 18 | 25 |
| Índices web de clubes leídos correctamente, acumulados | 28 | 59 |
| Convocatorias confirmadas de índices preconfigurados | 78 | 78 |
| Convocatorias confirmadas de fichas preconfiguradas | 10 | 10 |
| Confirmadas procedentes de canales descubiertos en el rastreo | 0 | 0 |
| Pendientes de fecha | 1 | 1 |
| Nuevos títulos de charlas / de IA | 0 / 0 | 0 / 0 |
| Nuevas propuestas para centros bajo reserva / de IA | 12 / 4 | 11 / 3 |

En la primera ejecución hubo tres variantes de título de convocatorias conocidas y 86 coincidencias sin ese cambio. En la segunda coincidieron las 89. Las tres sesiones de charla se sitúan en Getafe, Leganés y Madrid. Las 23 propuestas para centros requieren concertar una fecha y se contabilizan aparte.

### Cómo leer el informe privado

En `calidad.charlas.novedades_diarias` se cuentan por día de publicación en Europe/Madrid los títulos desconocidos verificados con trazabilidad que superan la publicación. Se conservan las rutas y se separan índice preconfigurado, canal descubierto y pista de X. El contador excluye altas manuales, fichas individuales preconfiguradas, repeticiones, cambios y redescubrimientos. La carga inicial sin referencia se etiqueta por separado. Los días sin ejecución no se rellenan con ceros.

En `calidad.charlas.red` se distinguen enlaces, primeras lecturas, relecturas y colectivos vinculados a los directorios. En `calidad.charlas.indices_web` figuran índices declarados por los sitios y sus subíndices. Los nombres de las rutas orientan la cola. La elegibilidad, fecha y sede requieren la ficha y su evidencia.

La prueba `test_red.Recorrido.test_from_directory_to_next_cycle` simula un anuncio que aparece en un índice secundario de un club. Comprueba trazabilidad y deduplicación. La prueba del extractor de texto usa respuestas simuladas y verifica la caché, la cita y la exclusión de una sede sin respaldo. En las ejecuciones de control no se llamó a un modelo externo ni a la API de X.

---

## Medición previa de charlas, canales y novedades · 22 de diciembre de 2026

**El catálogo con historial contiene 90 eventos, 579 organizaciones y 7 proyectos.** De los eventos, 88 tienen fecha confirmada y dos esperan fecha. Once proceden de altas editoriales. La cifra de 79 restantes incluye fichas cuya URL ya estaba en la configuración. Solo 30 organizaciones tienen actividad reciente acreditada. Otras 549 figuran en directorios vigentes y esperan una prueba de actividad. Hay 247 sin municipio confirmado.

Las tres sesiones clasificadas como charlas corresponden a **dos títulos en una sola comunidad autónoma**. La UCM publica una sesión sobre bienestar digital en Madrid y la UC3M repite una sesión de ajedrez e inteligencia artificial en Getafe y Leganés. Se identificó también un taller de IA generativa para estudiantes de doctorado. El taller cuenta en su propia categoría. La cobertura de charlas fuera de Madrid sigue pendiente.

### Ensayo con dos ejecuciones consecutivas

Se utilizó `actualizar.py --full` en la versión `3756471`, con SQLite inicialmente vacía y los arrays de eventos y startups vacíos en la copia de prueba. Se conservó la misma SQLite en la segunda ejecución. Los directorios, índices y enlaces de configuración eran los de `2ae7c4e`. Las búsquedas del auditor quedaron fuera de la ingesta.

| Medida | Primera pasada | Segunda pasada |
|---|---:|---:|
| Eventos en el catálogo de control | 89 | 89 |
| Títulos de eventos nuevos respecto a lo ya observado | 2 | 0 |
| Fichas recuperadas sin cambios | 84 | 89 |
| Títulos actualizados en fichas conocidas | 3 | 0 |
| Reclasificaciones | 0 | 0 |
| Sesiones de charlas / títulos distintos | 3 / 2 | 3 / 2 |
| Títulos nuevos de charlas / de charlas de IA | 1 / 0 | 0 / 0 |
| Propuestas bajo reserva, acumuladas | 12 | 23 |
| Propuestas bajo reserva nuevas / de IA | 12 / 4 | 11 / 3 |
| Organizaciones / proyectos | 576 / 6 | 576 / 6 |
| Intentos con error según el historial del ciclo | 71 de 1.064 | 72 de 1.041 |

La primera pasada se contrasta con toda la agenda de `2ae7c4e`. La segunda se contrasta también con lo observado en la primera. Se cotejan identificador o URL de origen, municipio y fechas, y se compara el título normalizado con todas las categorías anteriores. Dentro del primer arranque, sin catálogo de referencia, hay siete repeticiones de título en sesiones distintas. Son un desglose interno, no siete novedades adicionales.

La segunda pasada encontró más propuestas al rotar las páginas consultadas. **Descubrir una ficha en otra lectura no acredita que se publicara entre ambas.** Las propuestas de la URJC dependen de que un centro acuerde la visita. La portada las señala como «Fecha a acordar». Se excluyen del calendario, mapa y cómputo de charlas confirmadas.

Para evitar descargar repetidamente las mismas páginas se reutilizaron respuestas HTTP de menos de una hora, obtenidas por el propio rastreador. La primera pasada reutilizó 1.590 de 1.662 lecturas y la segunda 1.442 de 1.494. Se consultó la red en las demás. El historial de intentos contabiliza fuentes, mientras que las lecturas incluyen redirecciones, recursos auxiliares y robots. Esta prueba corta mide la repetibilidad y la rotación. La estabilidad durante días todavía requiere observación.

### Rendimiento de los canales

- Los 16 índices universitarios configurados de Symposium respondieron. Las charlas proceden de dos de ellos, UCM y UC3M. De las 88 fichas de control con fecha, 78 se alcanzaron por índices preconfigurados y 10 por destinos concretos ya declarados. La ficha restante espera fecha.
- El programa encontró 10 agendas a partir de directorios, 42 RSS y dos calendarios iCal. Las 10 agendas respondieron. De los dos calendarios, uno falló. De las 176 webs de colectivos monitorizadas, 54 presentaban fallos. De 576 grupos, 182 tenían un canal web o calendario habilitado. Los canales recién encontrados aportaron cero charlas confirmadas en esta muestra.
- Se atribuyeron 102 perfiles de X a colectivos en la copia de control. Se separaron 24 sin atribución suficiente, dos compartidos, dos institucionales y uno global. El catálogo con historial acredita 101 perfiles. Una referencia de contacto no implica que se hayan leído publicaciones. La API de pago estuvo desactivada. No se verificaron nuevas charlas desde X.
- La revisión de una segunda pasada anterior detectó un curso abierto al público con una mención incidental a estudiantes y una fiesta clasificada como conferencia. Ambas exclusiones se verificaron con nuevas lecturas. Una competición con varias sedes ambiguas pasó a revisión.

### Reproducción y revisión externa

En Python 3.12 con las dependencias de CI instaladas, desde la raíz del repositorio se puede ejecutar lo siguiente.

```sh
python prototipo/fuentes/medir_descubrimiento.py --sin-semillas --ciclos 2 > datos/contraste.json
python -m unittest discover -s prototipo/fuentes
python prototipo/fuentes/auditar.py
```

El primer comando crea un entorno temporal, limpia las altas de eventos y proyectos, excluye credenciales y consulta las fuentes que estén disponibles ese día. Para comparar con el punto de partida histórico hace falta usar también la agenda de referencia de `2ae7c4e`. El comando usa la agenda local como referencia por defecto.

En la reproducción de las mismas respuestas conservadas, la versión anterior recuperó 88 y 89 eventos, con dos sesiones de un único título de charla. La versión `3779571` recuperó 89 y 89, con tres sesiones de dos títulos. Faltaban tres respuestas solicitadas por el motor anterior y ninguna de las solicitadas por el nuevo. La repetición de la publicación conservó el manifiesto. Pasaron 413 pruebas y la auditoría de las 90 fichas públicas.

Las revisiones completas de producto con Opus 5.6 sobre `cfa9bd0`, `e2eea80`, `2ae7c4e` y `9050bad` pidieron cambios. La última se centró en comunidades y charlas. La revisión de `6dad28d` quedó interrumpida por cuota y carece de dictamen. Siguen abiertas la validación externa de las correcciones y la cobertura nacional. Las capturas y los informes internos se guardan fuera de Git.

---

## Medición anterior del catálogo estudiantil del 22 de diciembre de 2026

Las 68 convocatorias se reparten entre 56 altas automáticas y 12 editoriales. Hay 66 con fechas confirmadas y dos pendientes. Captura a Bandeira todavía no indica año. [La final de Toledo](https://aptecnotoledo.wixsite.com/aptt/single-post/lanzamiento-de-la-i-olimpiada-de-la-tecnolog%C3%ADa-eiia-y-aptt-curso-2026-27) conserva el 15 de junio de 2027 como previsión, sin asignar fecha de inicio. Impacthon sigue como destacado aparte.

Hay fichas en 43 municipios y 16 comunidades, 15 de ellas con fechas confirmadas. La concentración sigue siendo alta. FIRST LEGO League aporta 28 convocatorias. Quedan sin eventos locales La Rioja, Ceuta y Melilla. [La Olimpiada Española de IA](https://ioai-spain.org/es/competitions/ioai-2026-2027/) aporta tres fases diferenciadas. La fase con información contradictoria de modalidad permanece en revisión.

El directorio suma 117 organizaciones y cuatro proyectos. Se incorporaron 13 delegaciones del [CEET](https://ceet.org.es/quienes-somos/socios/) y representantes de [La Rioja](https://www.unirioja.es/organos-de-gobierno/consejo-de-estudiantes/), [Illes Balears](https://consellestudiants.uib.cat/), [Ceuta](https://feetce.ugr.es/estudiantes/delegacion) y [Melilla](https://dge.ugr.es/representantes/delegaciones-centro). Hay presencia en las 17 comunidades y las dos ciudades autónomas. En las 117 fichas está pendiente acreditar la última fecha de actividad. Una entrada de directorio por sí sola solo acredita que la organización figura en él.

### Cómo se midió el descubrimiento

En cada prueba se creó una base SQLite vacía, se eliminaron las altas editoriales de eventos y se conservaron los directorios, índices y canales. Para reproducir la medición se puede ejecutar `python prototipo/fuentes/medir_descubrimiento.py --sin-semillas`. Las coincidencias exigen la misma URL normalizada, municipio, inicio y fin, respetando la multiplicidad. La referencia es el catálogo de esa versión. No existe un censo nacional que permita estimar qué porcentaje del total de España se ha localizado.

| Prueba | Referencia | Sin altas editoriales | Automáticas recuperadas | Editoriales recuperadas | URL con error |
|---|---:|---:|---:|---:|---:|
| Antes de añadir Toledo | 67 | 65 | 55 de 55 | 8 de 12 | 16 de 290 |
| Con Toledo | 68 | 66 | 56 de 56 | 8 de 12 | 15 de 292 |

La segunda ejecución abarcó 26 dominios con eventos y recuperó 116 organizaciones y los mismos cuatro proyectos por nombre. Los identificadores de proyectos heredados difieren de los de una base vacía. ETSIIdIA y HackAsturIAs reaparecieron sin fecha de fin, por lo que las dos coincidencias parciales se excluyeron. Faltaron Human AI y Captura a Bandeira. Eliminar las altas de eventos mantiene la selección de directorios y programas. Esta prueba evalúa la recuperación de fichas conocidas. No mide descubrimiento fuera del catálogo.

Se verificaron los hashes de cinco JSON, las 68 fichas HTML, las referencias de SQLite y las citas vinculadas. Tras restaurar el respaldo, dos publicaciones conservaron la misma revisión. Se simularon fallos de lectura de todos los índices vigilados y se mantuvieron las 68 fichas. Una pérdida inesperada superior al 30 % bloqueó la publicación y conservó el manifiesto. WebKit y Chromium abrieron y cerraron la ficha destacada sin errores de JavaScript.

### Revisión estática del motor

Las sesiones recibieron la misma consigna neutral en carpetas temporales distintas con 43 archivos del motor, sin pruebas, Git, conversaciones ni informes. Se cotejaron los hashes de los archivos con cada commit. Las sesiones interrumpidas por cuota se excluyeron del recuento.

| Modelo efectivo | Sesión | Versión revisada | Dictamen | Corrección |
|---|---|---|---|---|
| `claude-opus-5-6` | `eff67940-7ce7-485f-a117-c851c89e1964` | `4c32773` | CAMBIOS | `70a0b59` |
| `claude-opus-5-6` | `19e723f8-dcf9-4f79-b15e-ae06112c2760` | `70a0b59` | CAMBIOS | `7e656b6` |

Clasificación tras la reproducción local de los 19 hallazgos de Opus sobre copias de las versiones revisadas.

- Tres críticos podían detener la publicación de todo el catálogo. Se reprodujeron con una URL con fragmento, dos fichas que acababan coincidiendo tras cambiar de sede y bajas justificadas que activaban el umbral de caída.
- Diez graves afectaban a la identidad de sesiones, las ediciones posteriores, las inscripciones, las bajas, las exclusiones de fechas de iCal, la elegibilidad, la recuperación desde cuarentena y los aplazamientos.
- Seis de alcance menor afectaban al reconocimiento de calendarios, la medición de fallos, la espera entre reintentos, la revisión de desapariciones, la prueba de elegibilidad de HackAsturIAs y la lectura de fechas. Una cita insuficiente acredita un fallo de trazabilidad. No demuestra que la entidad fuera falsa.

En las dos versiones revisadas fallaron 11 pruebas dirigidas por versión. Tras las correcciones pasaron las 22. Las pruebas incluyen casos de `test_continuidad.py`, `test_revision.py` y `test_cache_http.py`. La secuencia de revisiones sin críticos se reinició tras el último bloqueo reproducido.

## Rastreo y revisión independiente del 22 de diciembre de 2026

La agenda estudiantil con historial tiene 64 eventos en 42 municipios y 15 comunidades autónomas, 100 organizaciones y 4 proyectos. La portada mantiene Impacthon en `agenda.featured` como destacado de OSIX. Se cuenta aparte porque la convocatoria pública no acredita el criterio de inclusión estudiantil. Los dos [talleres de Ciberseg](https://ciberseg.uah.es/talleres) quedaron en revisión. La prioridad para obtener plaza se distingue del público al que va dirigido el taller.

La presencia en un directorio acredita la existencia de una organización. Su actividad se informa por separado en `activityStatus`. La revisión de actividad sigue pendiente en las organizaciones sin fecha acreditada.

### Descubrimiento sin altas editoriales de eventos

Se hicieron rastreos con bases SQLite nuevas y `events=[]` en la configuración. Se mantuvieron los directorios, índices y canales. El modelo, los avisos externos y el envío de correos estaban desactivados. Se contrastaron la URL normalizada, el municipio y ambas fechas con la agenda que conserva el historial.

| Medida | Antes de revisar la prioridad de plazas | Con el criterio más estricto |
|---|---:|---:|
| Eventos obtenidos | 64 | 61 |
| Dominios de las convocatorias | 25 | 23 |
| Coincidencias completas entre las altas automáticas | 54 de 54 | 52 de 52 |
| Coincidencias completas entre las altas editoriales | 8 de 12 | 7 de 12 |
| Coincidencias con inicio pero sin fin acreditado | 2 | 2 |
| Eventos de la agenda que no reaparecieron | 2 | 3 |
| URL monitorizadas con error | 15 de 280 | 16 de 279 |

HackAsturIAs y ETSIIdIA 2027 aparecen sin fecha de fin acreditada en estas extracciones. Captura a Bandeira y Human AI siguen dependiendo del alta editorial. La página de ASTI Robotics Challenge agotó el tiempo de espera en el segundo ensayo. Su ficha anterior se mantuvo en el catálogo con historial. La diferencia entre ambas pruebas incluye ese fallo transitorio además de los dos talleres. Se desconoce la cobertura total de eventos estudiantiles en España.

### Repetición y prueba de una fuente concreta

Un tercer rastreo partió otra vez de cero y obtuvo 61 eventos de 23 dominios. Coincidieron por URL, municipio, inicio y fin 51 de las 52 altas automáticas y 8 de las 12 editoriales. Hubo 15 errores entre 281 URL. Volvió a aparecer ASTI Robotics Challenge. Faltó un taller de programación en R de la Universidad Complutense de Madrid porque la descripción contenía un espacio de no separación en «Dirigida a Estudiantes». La comparación por título o el total de eventos habrían ocultado esa diferencia.

Tras corregir la lectura de espacios, se volvió a consultar exclusivamente esa URL sobre una copia de la tercera base. La prueba recuperó el taller, conservó la cita y pasó de 61 a 62 eventos. Una segunda lectura del mismo documento mantuvo 62. Esta comprobación es incremental y se contabiliza aparte del rastreo completo.

El cuarto rastreo desde cero publicó 60 eventos. Recuperó 50 de las 52 altas automáticas y 8 de las 12 editoriales con coincidencia completa, además de las dos coincidencias sin fin acreditado. Fallaron 17 de las 280 URL monitorizadas. El taller de la Complutense entró directamente. La web de la Olimpiada Informática de Extremadura agotó el tiempo de espera. Al repetir el rastreo de las fases regionales sobre una copia de esa base, se recuperaron Mérida y Cáceres y el total pasó a 62. Se ha limitado a uno el reintento por interrupción de transporte o por tiempo de espera agotado.

En un ciclo completo con historial se conservaron los 64 identificadores previos. Hubo 18 errores entre 510 URL monitorizadas, que incluyen las consultas anteriores todavía vigentes. Los recuentos de URL incluyen canales, índices y páginas de detalle. Los errores pueden afectar a una URL sin causar la pérdida de un evento.

### Verificación local

Una copia restaurada de SQLite mantuvo los eventos al simular una interrupción de todas las fuentes. El control de publicación impidió una caída de más del 30 %. Dos publicaciones consecutivas de los mismos datos produjeron un manifiesto idéntico. Se comprobó el acceso a Impacthon desde la portada en Chromium y WebKit.

## Tercera medición del 22 de diciembre de 2026

### Qué se recupera partiendo de cero

El catálogo con historial conserva 67 eventos, 100 organizaciones y 4 proyectos. Para medir cuántos eventos puede reconstruir el rastreador por sí solo, se creó una copia sin SQLite ni caché y se vació exclusivamente el array `events` de `student.json`. Se conservaron los índices, directorios y canales. Al comparar dos ejecuciones se cuenta una sola vez cada coincidencia de URL, municipio, inicio y fin. Se normalizan la barra final, el prefijo www y los parámetros publicitarios. Las rutas de Joomla de la URJC con el mismo identificador y título de artículo se consideran equivalentes. Las dos sesiones de Móstoles tienen fechas distintas.

| Indicador | Base en `1865f40` | Ensayo sin semillas |
|---|---:|---:|
| Eventos reconstruidos | 57 | 64 |
| Editoriales recuperados | 3 de 13 | 10 de 13 |
| Hackathones | 3 | 9 |
| CTF | 0 | 1 |

La agenda publicada contabiliza 54 altas automáticas y 13 editoriales. Siete de estas últimas se han encontrado por primera vez en índices independientes. Se conservan sus identificadores anteriores y su clasificación editorial. El ensayo reconstruye las 54 automáticas y 10 editoriales. La cobertura de la muestra conocida es del 95,5 %. No hay un censo nacional completo con el que calcular el porcentaje de eventos existentes que se descubren. FIRST LEGO League aporta 28 sedes. Los 64 eventos proceden de 25 dominios.

| Punto de partida | Resultado corroborado en la convocatoria |
|---|---|
| [Directorio de hackathones](https://saraoia.com/hackathons) | [BeyondCode](https://luma.com/6hfklip9) en Fuenlabrada y [HackUC3M](https://www.hackuc3m.com/) en Leganés |
| [Orientación de la URJC](https://www.urjc.es/universidad/institutos-y-centros/content/futuros-estudiantes) | [Dos sesiones del mismo hackathon](https://www.urjc.es/universidad/institutos-y-centros/9268-hackathon-resolviendo-problemas-reales-de-empresas) en Móstoles |
| [Índice de Dualiza](https://www.caixabankdualiza.es/post-sitemap.xml) | [Hackathon FP UP](https://www.caixabankdualiza.es/hackathon-fp-up-iv-edicion/) en Valladolid |
| [Fundación ASTI](https://astifoundation.com/) | [Final de robótica](https://astichallenge.com/) en Burgos |
| [Boletín de la FIC](https://www.fic.udc.es/es/rss) | [Final de HPE CDS](https://cdstechchallenge.com/) en Las Rozas de Madrid |

Siguen dependiendo de la ficha inicial [Captura a Bandeira](https://capturaabandeira.es/), [Human AI](https://humanai.solstic.io/) e [Impacthon](https://impacthon.osix.tech/). La revisión de una URL ya conocida es distinta de descubrirla.

### Cambios observados durante las pruebas

- [CyberLehia](https://cyberlehia.fpeuskadi.eus/es/conoce-cyberlehia/fases-y-bases/) publica un CTF en línea del 14 al 18 de enero de 2027 para alumnado de FP de Euskadi y una final presencial en Bilbao. Solo la final lleva municipio. Se comprobó la ficha a 390 y 1440 píxeles en WebKit.
- La [portada de Ciberseg](https://ciberseg.uah.es/) dejó de mencionar a las delegaciones de estudiantes como organizadoras. La jornada general pasó a revisión. Se mantuvieron dos [talleres](https://ciberseg.uah.es/talleres) que dan prioridad a estudiantes. Una primera ejecución había perdido los tres registros por depender de una misma frase.
- [La convocatoria canaria de la National Cyber League](https://www3.gobiernodecanarias.org/medusa/ecoescuela/ate/2026/11/18/ciberliga-2026/) entra como noticia. La fecha y hora por centro siguen pendientes.
- En dos pruebas aisladas consecutivas se recuperaron las mismas 64 sesiones. En la primera fallaron 17 de 273 URL. En la repetición sobre `0cdb781` fallaron 15 de 275. Hubo tres errores de negociación TLS, uno de certificado, dos de DNS, dos de conexión, dos de tiempo de espera, dos respuestas HTTP 403, dos prohibiciones de rastreo y una política de robots que no se pudo comprobar. El dominio, la causa del fallo y el último intento están en el informe privado. Un error de red conserva los datos verificados previamente.

### Comprobaciones y operación

Desde la raíz, `python prototipo/fuentes/medir_descubrimiento.py --sin-semillas` repite la medición. La cola rota entre ciclos y las páginas de origen pueden cambiar. La prueba local de recuperación restauró una copia de SQLite, comprobó la integridad y las claves externas, publicó dos veces con idéntica revisión, conservó 67 fichas ante una interrupción total simulada y rechazó una caída superior al 30 %. La auditoría leyó las 67 fichas sin JavaScript y encontró 43 páginas de ciudad.

El informe privado distingue los ciclos correctos de las fuentes individuales con errores. `ultimas_72h` muestra el primer inicio observado en la ventana, los ciclos, los barridos completos correctos y el intervalo máximo entre inicios. El historial local comienza con esta versión y se conserva 30 días. Los datos iniciales aún no acreditan 72 horas de funcionamiento continuo. En los barridos programados, un canal de organización con fallos espera 12, 24 y después 48 horas. Una actualización explícita con `--full` permite reintentar. Los índices de Symposium retirados quedan identificados como históricos.

## Segunda medición del 22 de diciembre de 2026

Se comparó `64b9de6` con dos ejecuciones completas sobre el historial y un reintento de siete páginas que habían redirigido a la plantilla antigua de Symposium. Se conservan las 13 fichas editoriales de `student.json`. En el conjunto publicado no se perdió ninguno de los 58 identificadores anteriores.

| Indicador | Antes | Ahora |
|---|---:|---:|
| Eventos | 58 | 67 |
| Eventos descubiertos sin ficha editorial | 45 | 54 |
| URL distintas en esos eventos | 10 | 18 |
| Dominios distintos en esos eventos | 10 | 16 |
| Municipios | 41 | 43 |
| Provincias | 27 | 27 |
| Comunidades autónomas | 15 | 15 |
| Con fecha de celebración | 56 | 65 |
| Con sede o dirección | 49 | 57 |
| Con enlace de inscripción | 24 | 30 |
| Con coordenadas de la sede | 8 | 8 |
| Organizaciones | 100 | 100 |
| Proyectos acreditados | 4 | 4 |

### Nueve fichas nuevas

- La [Universidad de Alcalá](https://ciberseg.uah.es/) publica sus jornadas con participación de delegaciones de estudiantes y [dos talleres](https://ciberseg.uah.es/talleres) con prioridad para alumnado. Se contrastó el municipio con la [página de la escuela](https://escuelapolitecnica.uah.es/es/escuela/localizacion/).
- Las [bases de CyberLehia](https://cyberlehia.fpeuskadi.eus/es/conoce-cyberlehia/fases-y-bases/) distinguen la final de Bilbao, las eliminatorias por internet y el plazo para formar equipos. Se publicó únicamente la final presencial.
- De 16 índices universitarios de Symposium entraron el [Hackathon Humanización](https://eventos.comillas.edu/163222/detail/hackathon-humanizacion-2027.html), la [Olimpiada Informática de Sevilla](https://eventos.us.es/161571/detail/xi-olimpiada-informatica-de-sevilla-fase-local.html), un [taller de programación en R](https://eventos.ucm.es/161912/detail/actividad-formativa-de-doctorado-presencial-introduccion-a-la-programacion-en-r-5o-edicion.html) y las sesiones de inteligencia artificial y ajedrez en [Getafe](https://eventos.uc3m.es/agenda/show_event/163189/sesion-monografica-ajedrez-y-competicion-educacion-vs-inteligencia-artificial.html) y [Leganés](https://eventos.uc3m.es/agenda/show_event/163195/sesion-monografica-ajedrez-y-competicion-educacion-vs-inteligencia-artificial.html). En Leganés dos horas de fin discrepaban. Se publicó la de inicio y se abrió revisión de la de fin.

### Ensayo sin eventos editoriales

Se vaciaron únicamente las semillas de eventos en una copia con SQLite y caché vacíos. Se conservaron los directorios, canales y programas de partida. En el primer ensayo se publicaron 54 fichas. Tras incorporar la plantilla XHTML de Symposium y separar la fecha de HackUDC del aviso de inscripciones, el segundo publicó 57. Coinciden con las 54 automáticas del catálogo normal y tres editoriales, HackAsturIAs, HackUDC y ETSIIdIA. La comparación utiliza la URL sin barra final, el municipio y ambas fechas, contando las repeticiones una sola vez por coincidencia. Se puede reproducir desde la raíz con Python 3.12 y las dependencias del proyecto.

```sh
python prototipo/fuentes/medir_descubrimiento.py --sin-semillas
```

El ensayo hace peticiones de red en una carpeta temporal sin activar servicios opcionales. Para contrastar un ensayo conservado se puede usar `--comparar /ruta/a/la/copia/prototipo`. Los resultados pueden variar con las fuentes y la rotación de hasta cinco fichas nuevas por índice y ciclo. El informe local desglosa las categorías, dominios y URL distintas de la agenda automática.

En el segundo ensayo fallaron 16 de las 255 URL monitorizadas. El catálogo con historial conserva también intentos de ciclos anteriores. Las páginas con restricciones o fallos de red no se consideran consultadas con éxito. Las 57 fichas sin semillas son 40 competiciones, nueve talleres, tres conferencias, tres hackathones y dos charlas. Hay 28 sedes de FIRST LEGO League y ningún CTF recuperado sin ficha editorial. Diez de los 13 eventos editoriales siguen dependiendo de esa vía. Esta comparación mide la recuperación de la muestra conocida. Se desconoce cuántas convocatorias españolas están fuera de la muestra.

### Controles

Pasaron 236 pruebas con Python 3.12. Se comprobaron los cinco hashes, los documentos de evidencia y las citas literales en SQLite, la integridad referencial y la ausencia de sesiones duplicadas. La restauración generó dos publicaciones idénticas. Una caída simulada de las fuentes de seguimiento conservó las 67 fichas. Retirar las 28 de FIRST activó el corte por pérdida superior al 30 %. El cálculo descuenta las fechas ya vencidas en cada zona horaria y mantiene los anuncios sin fecha.

La revisión de esta etapa incluyó información sobre correcciones anteriores. Queda fuera del recuento de auditorías independientes. Las pruebas de red se ejecutaron localmente. Queda por medir la continuidad de un servicio en producción durante varios días.

## Rastreo estudiantil del 22 de diciembre de 2026

Se comparó `caab021` con un arranque con SQLite vacío y otro con el historial anterior. Ambos recuperaron los mismos conjuntos de identificadores de eventos, colectivos y proyectos. La lista editorial de 13 eventos se mantiene intacta. Las fichas con varias sedes cuentan una vez por municipio y convocatoria. Los talleres con título propio cuentan por separado.

| Medida | Antes | Después |
|---|---:|---:|
| Fichas de eventos | 19 | 58 |
| Descubiertas automáticamente | 6 | 45 |
| Municipios con ficha | 15 | 41 |
| Comunidades autónomas | 8 | 15 |
| Con fecha de celebración | 17 | 56 |
| Con enlace de inscripción | 5 | 24 |
| Con coordenadas de la sede | 2 | 8 |
| Organizaciones | 100 | 100 |
| Proyectos acreditados | 1 | 4 |

### De dónde vienen las 45 fichas automáticas

| Procedencia | Fichas | Criterio |
|---|---:|---|
| [FIRST LEGO League](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/) | 28 | Una cita por sede y día. Se agruparon modalidades y los turnos de Barcelona. Quedaron fuera Andorra, el encuentro en línea y Madrid sin fecha. La [ULL](https://www.ull.es/servicios/aulario-general-cesar-manrique/informacion/) aporta el marcador de su aulario. |
| [Olimpiada Informática Española](https://olimpiada-informatica.org/participa/) | 9 | Seis fases regionales. Incluyen tres sedes de [Baleares](https://olimpiadainformatica.uib.es/localizacion/), dos de Extremadura y [Galicia](https://oig.gal/) en el [campus de Ourense](https://esei.uvigo.es/). |
| [STEM4Girls de la UC3M](https://www.uc3m.es/secundaria/divulgacion-ciencia/viernes-tecnologicos) | 6 | Talleres de tecnología con fecha comprobada en cada ficha. Se conserva el aviso de aforo completo de dos talleres. |
| [CanSat](https://esero.es/desafios/cansat/) | 1 | Final nacional de Granada. Las fases con solo el mes anunciado no se han fechado. |
| [Calendario de la FIB](https://www.fib.upc.edu/ca/agenda/ical) | 1 | FIB Visiona, por el dominio acreditado de la asociación. |

Los 45 registros proceden de diez dominios. FIRST aporta el 62 % del descubrimiento. Las competiciones suman 39 de las 58 fichas. Ninguna de las diez fichas clasificadas como hackathon proviene de un descubrimiento automático nuevo. Faltan Castilla-La Mancha, La Rioja, Ceuta y Melilla. Una ausencia de resultados solo describe la cobertura del rastreo. Captura a Bandeira e Impacthon siguen sin fecha completa verificada.

Para los tres proyectos de [Aula Emprende](https://centroempleo.ua.es/es/emprendimiento/aula-emprende/) se contrastaron el [palmarés](https://centroempleo.ua.es/es/emprendimiento/aula-emprende/curso-2025-2026/premios-ideas-aula-emprende-25-26-presentaciones-y-entrega-de-premios.html) y las [bases del curso](https://centroempleo.ua.es/es/emprendimiento/aula-emprende/curso-2025-2026/programa-ideas-aula-emprende-25-26-estudiantes.html). Se publican como proyectos estudiantiles. Su constitución y continuidad comercial quedan sin acreditar.

### Control y recuperación

El arranque limpio registró 16 errores en 165 URL monitorizadas. El historial de la rama conservaba 16 errores en 209 URL, incluidas direcciones de ciclos anteriores. El recuento incluye bloqueos, fallos de red y páginas sin respuesta. El informe local separa los errores de consulta, las fichas que llevan más de 72 horas sin verificar y los cambios sujetos a revisión. La métrica de descubrimiento excluye los identificadores editoriales.

La revisión con Python 3.12 pasó 217 pruebas. Se restauró una copia de SQLite en un directorio temporal, se verificaron las claves foráneas, se publicaron dos veces los mismos datos y se comprobaron los cinco hashes del manifiesto. En la copia, una caída simulada de las fuentes de seguimiento conservó las 58 fichas y la retirada simulada de FIRST bloqueó la publicación por superar el 30 %. La auditoría HTML leyó 58 de 58 fichas en 41 municipios y reconoció 18 marcados Event. La prueba local con WebKit comprobó las vistas de 390 y 1440 píxeles, la búsqueda por Sevilla, la alternancia de calendario y mapa y la apertura de Impacthon.

## Revisión de canales · 21 de diciembre de 2026

El ensayo aislado de directorios y calendarios recuperó las seis fichas automáticas. Fallaron las consultas a Telecos UPC y a la fase de Murcia. El filtro temático incorporó la [asociación de programación competitiva de la UCM](https://informatica.ucm.es/delegacion-y-asociaciones). El directorio pasa de 99 a 100 organizaciones. De los 23 perfiles de Formula Student, solo uno carecía de web oficial y seguía en la cola. Las nuevas reglas lingüísticas se comprobaron con casos de prueba. No se contabilizan nuevas fases sin fecha y localidad verificadas.

## Descubrimiento estudiantil · 21 de diciembre de 2026

Comparación con `2abeeea`. Se conservan las 13 entradas editoriales de `student.json.events`. El rastreo aporta seis fichas en cinco convocatorias distintas, hasta 19 fichas en 15 ciudades. La fase de Extremadura tiene dos sedes. El segundo rastreo conserva los mismos identificadores.

| Fuente | Fichas nuevas | Comprobación |
| --- | ---: | --- |
| [Agenda iCal FIB](https://www.fib.upc.edu/ca/agenda/ical) | 1 | FIB Visiona, Barcelona. Coinciden título y dominio del colectivo en el directorio. |
| [Fases de la OIE](https://olimpiada-informatica.org/participa/) | 5 | [Mérida y Cáceres](https://oiex.unex.es), [Madrid](https://olimpiada-informatica.madrid/2027/), [Burgos](https://oicyl.es) y [Santander](https://olimpiadainformatica.unican.es/). El criterio es la convocatoria explícita a estudiantes, incluidos ESO, bachillerato y FP. |
| GDG on Campus y MLH | 0 | Sin nuevas fichas españolas futuras verificadas en la muestra. HackUPC mostraba abril de 2026. |

El directorio pasa de 65 a 99 organizaciones. De ellas, 66 tienen al menos un canal habilitado distinto de Instagram o GitHub, frente a 22 antes. La presencia de un canal no garantiza que responda. En la comprobación local quedaron 14 URL con error de red, política de rastreo o HTTP. La UPF devolvió 403 en la exploración previa y queda fuera de esta medición.

Para reproducir el recuento, ejecutar `python prototipo/fuentes/actualizar.py --full` y leer `eventos_manuales` y `eventos_descubiertos` en el informe privado. Los contadores miden las fichas activas por procedencia, no las altas netas de cada ejecución. Se puede contrastar la cifra comparando los identificadores de `agenda.json.events` y `student.json.events`.

## Portada de la comunidad · 21 de diciembre de 2026

La comparación se hace con la propuesta de revisión del catálogo v2. La agenda pasa de 9 a 13 eventos por cuatro fuentes seleccionadas y verificadas. Los nuevos directorios incorporan 23 equipos de Formula Student y 9 asociaciones UC3M. Con IACUS se llega a 65 organizaciones, 12 comunidades autónomas con al menos una localización y un proyecto. La captura de los canales devuelve 20 noticias de cinco fuentes y una convocatoria asociada de Expresso. Estos dos últimos grupos se cuentan aparte.

## Revisión del catálogo estudiantil · propuesta para revisión

El ensayo del 21 de diciembre sobre una copia de SQLite mantuvo 9 eventos. El filtro de tecnología apartó 15 asociaciones y quedan 32 organizaciones. Las notas de Bisounds y Kreios Space tienen más de 24 meses y queda Myko. La caída bloqueó la actualización automática. El árbol de esta rama contiene una muestra independiente para revisar esas bajas antes de aceptar la nueva referencia.

De 15 ramas IEEE hay 13 con municipio y 6 con enlace contrastado. El dominio ieeesb.es enlazado desde ETSIT Madrid falló durante la consulta. Se obtuvieron 9 paletas, 6 logos y dos puntos de sede. Los demás marcadores son aproximados. No se descubrieron nuevas sesiones confirmadas en este rastreo. Dos pistas pasaron al flujo de altas para revisión.

## Cambio de ámbito del 21 de diciembre de 2026

El ensayo, la migración local y una reconstrucción desde SQLite vacío produjeron 9 eventos, 47 organizaciones y 3 proyectos. De los 79 eventos visibles anteriores se conservaron 9 con prueba estudiantil, 7 fechados y 2 sin día confirmado. Son ocho hackathones y un CTF. Hay 2 vínculos directos con un colectivo y 7 convocatorias acreditadas por su público. Las nueve convocatorias y los tres proyectos parten de páginas seleccionadas. No se contabilizan como descubrimientos autónomos. Las 59 fichas pasan la auditoría HTML. Ningún evento tiene por ahora el conjunto completo de sede y dirección exigido para el marcado Event. La muestra no permite estimar cobertura nacional.

## Mediciones históricas

## Lectura sin JavaScript

Desde la raíz del repositorio, ejecutar sobre la misma versión de `agenda.json` y de las páginas generadas.

```sh
python3 prototipo/fuentes/auditar.py
python3 prototipo/fuentes/auditar.py --http
```

La primera orden abre los archivos en disco. La segunda necesita el servidor de desarrollo en `http://127.0.0.1:8753/`. Para otra dirección, pasar la URL raíz completa tras `--http`. La auditoría solo lee. Una salida distinta de cero indica errores de lectura o comprobaciones fallidas.

**Proporción legible** = fichas activas alcanzables desde portada → agenda → ficha mediante enlaces HTML y con sus datos básicos presentes / registros de `events`. Se exige nombre, enlace a fuente y, cuando constan en el catálogo, ciudad y fecha de inicio en `time`. Se incluyen las fichas pendientes de fecha. Las canceladas se revisan aparte. El analizador omite scripts, estilos y plantillas. La prueba mide HTML estático y no evalúa visibilidad por CSS, exactitud editorial ni indexación.

Se comprueban aparte los enlaces al JSON, la correspondencia de fichas y ciudades, los títulos de ciudad, el orden cronológico, las URL canónicas y la coherencia de Event. Un 100 % de legibilidad puede coexistir con errores en estas comprobaciones.

### Registro local

| Fecha y hora peninsular | Medio | Legibles / activas | Ciudades | Canceladas | Event | Errores |
|---|---|---|---|---|---|---|
| 21/12/2026 18:25 | Disco | 86/86 | 27 | 0 | 40 | 0 |
| 21/12/2026 18:25 | HTTP local | 86/86 | 27 | 0 | 40 | 0 |

## Seguimiento público

Los resultados públicos están pendientes del dominio definitivo. Una celda vacía o con raya indica ausencia de medición. No imputar ceros.

- **Accesibilidad pública.** Repetir la auditoría con la URL raíz pública. Comprobar dos fichas con datos suficientes en Rich Results Test, una con hora y otra de día completo. Revisar una ficha y una ciudad mediante inspección de URL en Search Console. Registrar enlaces inspeccionados y fecha. Documentar aparte el acceso real de OAI-SearchBot con los registros del alojamiento y sus rangos oficiales.
- **Indexación.** En Search Console, registrar las URL indexadas del sitemap y las URL enviadas para ese mismo sitemap. Distinguir las URL enviadas de las que Google ha indexado. Anotar fecha del informe y motivos de exclusión.
- **Consultas.** Cada 28 días, exportar el informe de rendimiento de búsqueda web de Search Console filtrado por páginas de `/agenda/`. Guardar una fila por consulta visible con el mismo intervalo completo y la misma propiedad. Conservar también los totales del informe por separado.

| Fecha | Dominio | Legibles / activas | Indexadas / enviadas | Inspecciones y evidencia |
|---|---|---|---|---|
| Pendiente | — | — | — | — |

| Intervalo | Propiedad | Consulta | Impresiones | Clics |
|---|---|---|---|---|
| Pendiente | — | — | — | — |

## Preguntas de control · versión 1

Repetir mensualmente los textos exactos en español, en conversaciones nuevas, con búsqueda web activa y sin sugerir dominios. Registrar el asistente y modelo disponibles, la hora peninsular y el identificador de pregunta. Si se modifica el texto, iniciar otra versión.

| ID | Pregunta |
|---|---|
| G01 | ¿Qué hackatones tienen inscripción abierta en Galicia? |
| C01 | ¿Cuándo es el próximo HackUDC en A Coruña y está abierta la inscripción? |
| C02 | ¿Qué hackatones se celebran próximamente en Oviedo y cómo puedo apuntarme? |
| C03 | ¿Qué charlas de inteligencia artificial hay en Madrid en los próximos 30 días? |
| C04 | ¿Cuál es el próximo hackatón de Barcelona con inscripción abierta? |
| C05 | ¿Cuándo y dónde es el próximo evento de inteligencia artificial en Valencia? |
| C06 | ¿Qué eventos tecnológicos hay en Las Palmas de Gran Canaria en los próximos 30 días? |
| C07 | ¿Cuándo se celebra HackVigo y qué plazo hay para inscribirse? |

Registrar una fila por evento de cada respuesta. Si no hay resultado o cita, consignarlo explícitamente. Copiar la URL citada por el asistente y la fuente del organizador contrastada en ese momento. Comparar por separado fecha de celebración y estado de inscripción con los valores «correcto», «incorrecto», «omitido» o «no verificable». Mantener la precisión de la fuente y distinguir la fecha del evento del cierre de inscripción.

| Fecha y hora | Asistente y modelo | ID | Evento | URL citada | Fuente contrastada | Fecha dada / real y valoración | Estado dado / real y valoración |
|---|---|---|---|---|---|---|---|
| Pendiente | — | — | — | — | — | — | — |

Informar por asistente de preguntas con alguna cita a la agenda / preguntas realizadas. Para fechas y estados, informar por separado aciertos / afirmaciones verificables y los recuentos de omisiones y casos sin verificar.

## Recorrido del 21 de diciembre de 2026

El rastreador web visitó 111 páginas y registró 7 errores individuales. En el catálogo final hay 47 eventos de dev.events, 31 de selección editorial, 6 de descubrimiento web, 1 de GDG y 1 de UPM. La cifra de candidatos admitidos por cada conector antes de unificar duplicados es independiente de la atribución final.

| Conector | Lectura | Admitidos |
|---|---|---|
| GDG España | 39 capítulos, 37 candidatos, 14 fichas revisadas | 2 |
| CNCF | 58 tarjetas sin municipio español identificado | 0 |
| Industriales UPM | 35 registros en 4 páginas, 34 fuera de tema | 1 |
| Clúster TIC Galicia y Fab Lab Barcelona | Una página por API, ambas sin registros | 0 |
| Python Madrid, Python Barcelona y Cloud Native Madrid | Tres calendarios sin entradas | 0 |
| DotNetters Zaragoza | Una entrada ya presente en la selección editorial | 1 |

Los nueve conectores completaron la ejecución sin errores de transporte. La ausencia de entradas en estos feeds no permite inferir la ausencia de eventos en una ciudad.

## 21 de diciembre de 2026 · Calendario y directorio

El catálogo contiene 87 eventos en 11 comunidades. Hay 84 con fecha y 3 pendientes. Los 87 tienen comunidad y 86 tienen provincia. La procedencia principal en SQLite se reparte entre dev.events (47), edición manual (31), descubrimiento web (5), GDG (2), UPM Industriales (1) y CIEMAT (1).

El informe reúne 30 conectores. Los dos últimos se comprobaron por separado y se incorporaron al informe local. De los 184 registros leídos en las 21 agendas institucionales nuevas, uno pasó los filtros. Los [motivos de descarte](prototipo/fuentes/instituciones.md) explican la diferencia. Tres fichas de Global Game Jam acumularon errores de revisión. El directorio reúne 58 organizaciones en 14 comunidades.

## 21 de diciembre de 2026 · WordPress, Meetup y revisión de sedes

La ejecución local completa y la revisión posterior publicaron 120 eventos en 34 ciudades. Hay 116 confirmados y 4 pendientes. La fuente principal de 47 es dev.events, 32 son editoriales, 6 proceden de descubrimiento y 35 de conectores. De estos últimos, 9 corresponden al directorio de WordPress. Las sesiones recurrentes cuentan como eventos distintos.

De 40 conectores, 13 entregaron en conjunto 39 registros antes de deduplicar. AIN Navarra respondió al reintento con un registro sin municipio. El descubrimiento exploró 114 páginas y registró cinco errores. La última revisión no dejó alertas activas. Estas cifras miden una ejecución local y no acreditan disponibilidad continuada.

La auditoría HTTP leyó 120 de 120 fichas sin JavaScript y comprobó las páginas de 34 ciudades desde los enlaces de las fichas. Se publicaron 73 objetos Event. El listado permite buscar por texto sin desplegar todas las ciudades. La comprobación de interfaz en Chromium y WebKit incluyó anchos de 320, 390 y 1340 píxeles, navegación mapa-calendario y validación del formulario de contacto sin enviar mensajes.

## Revisión del 21 de diciembre de 2026 tras la auditoría de 77f1302

La revisión editorial apartó ICE Barcelona, INTED y la sesión de Tuesday Artificial Intelligence Talks del 22 de diciembre mientras se comprueba su encaje. El catálogo local pasó de 120 a 117 eventos en 33 ciudades. Las 117 fichas se leen por HTTP sin JavaScript y 71 tienen marcado Event. Hay 56 fichas sin organizador, 81 sin datos de inscripción y 76 sin coordenadas de la sede en place.point. Todas identifican el origen.

La actualización comprueba la agenda en un directorio temporal antes de sustituir el catálogo. Se bloquea si la auditoría detecta errores o si el número de eventos activos baja más de un 30 % frente al JSON publicado. El registro de revisiones conserva los motivos de las exclusiones. La verificación local no mide disponibilidad en producción.

## Revisión del 21 de diciembre tras 3929e4b

La publicación pasa de 117 a 108 fichas al limitar a tres las próximas sesiones de las series repetidas de Meetup y actualizar WordPress. Las demás sesiones de Meetup ya registradas se conservan en SQLite. El catálogo tiene 33 ciudades, 108 fichas legibles sin JavaScript y 62 con marcado Event. Faltan 55 organizadores, 52 inscripciones y 67 ubicaciones de sede. Los diez marcadores de WordPress se usan como referencia geográfica y no acreditan el portal exacto.

Se probaron siete calendarios adicionales en Navarra, Cantabria, Murcia, Toledo, Mallorca y Cáceres. Todos respondieron con iCalendar válido y sin próximas convocatorias. Se retiraron cinco feeds científicos de la consulta periódica y se mantiene RedIRIS. La web ya no publica el directorio de organizaciones.

En la demo de Vercel la agenda es una instantánea y el contacto abre la aplicación de correo. El sitio no almacena mensajes. Se comprobaron en WebKit y Chromium las entradas de Impacthon desde lista, marcador y tarjeta destacada. Solo la tarjeta activa la escena binaria.

## 21 de diciembre de 2026 · Ámbito comunitario

La agenda anterior contenía 108 eventos de todo tipo. Tras aplicar el criterio de organización comunitaria, revisar los calendarios de Luma y RadarTech y recorrer los grupos adicionales se publicaron 79 fichas en 25 municipios, 20 provincias y 12 comunidades autónomas. Una ficha carece de municipio confirmado. Se publicaron también 13 titulares de tres canales independientes de la agenda. El número de fichas no mide el número de organizadores distintos.

De 159 entradas activas del directorio con ubicación y referencias a Meetup se probaron 115 calendarios adicionales distintos en dos tandas de 28 y 87. 108 se leyeron sin error y siete fallaron. Tras cruzar con los eventos existentes y limitar las series recurrentes quedaron seis sesiones adicionales, en Málaga y Madrid. El informe local distingue el catálogo interno de la cobertura publicada en el campo `alcance`.
