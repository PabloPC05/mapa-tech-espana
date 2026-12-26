# Seguimiento del catálogo estudiantil

El servidor de desarrollo se inicia con `prototipo/Abrir-en-Safari.command` en macOS o con `.venv/bin/python prototipo/fuentes/servidor.py`. Solo escucha en la interfaz local. Ejecuta `actualizar.py --tick` al arrancar y espera cinco minutos después de cada ejecución. Al cerrar el servidor termina ese bucle. Las [plantillas de systemd](ops/) funcionan por separado.

## Ciclo

Desde la raíz, `.venv/bin/python prototipo/fuentes/actualizar.py --full` fuerza un recorrido. Con `--tick` se respeta la planificación. En v2, `--seed` omite el recorrido y aún procesa altas, mantenimiento y publicación. El bloqueo en `datos/agenda.lock` serializa el actualizador y la CLI de revisión.

Cada ejecución comprueba si corresponde la copia diaria, procesa hasta cinco altas pendientes de descarga, mantiene el catálogo y comprueba la integridad de SQLite. Un recorrido consulta directorios, convocatorias, proyectos, índices y canales. Cada fuente tiene una transacción parcial. Los fallos no anulan las demás fuentes. Una lectura fallida tampoco acredita una baja.

`jobs.student_full` (fila con nombre `student_full`) conserva el último recorrido completo correcto. La tabla `operation` guarda el último intento y el próximo plazo en UTC. Tras un recorrido correcto se esperan 12 horas. Tras intentos incompletos se esperan 30, 60, 120, 240 y hasta 360 minutos. Se ejecuta en el primer tick disponible al vencer el plazo. Los canales tienen además su propia planificación.

## Qué mirar en el informe privado

`prototipo/fuentes/informe.json` se sustituye en cada ejecución. Entre recorridos se conservan las métricas del último rastreo en SQLite.

| Campo | Interpretación |
|---|---|
| `rastreo.completo`, `intento`, `proximo`, `gruposFallidos` | Resultado, tiempos y excepciones de grupo del último recorrido. |
| `rastreo.rendimiento` | Intentos, fallos y fichas distintas verificadas por URL y adaptador. Dos adaptadores pueden verificar la misma ficha. |
| `monitorizacion` | Recuentos por adaptador de fuentes, fuentes con fallos y fuentes comprobadas. El detalle por URL queda en SQLite, en `monitored`. |
| `origen` | Activas por colección. Son manuales los identificadores explícitos de configuración, las startups configuradas por nombre y universidad y las aprobaciones humanas nuevas. Las demás verificadas son descubrimientos. La clasificación inicial se conserva. |
| `rastreo.descubrimientos` | Primeras verificaciones de identificadores descubiertos durante ese recorrido. El inventario previo se clasifica antes de medir altas. |
| `sinVerificar`, `diasSinVerificar` | Identificadores activos cuya verificación tiene al menos 30 días. Se marcan con `status_reason=stale_verification` si no había otro motivo y se exportan con `verification: "stale"`. La verificación normal quita la marca. |
| `colas` | Propuestas internas, altas en cuarentena, revisiones pendientes y altas por descargar. |
| `cobertura` | Universidades públicas y privadas con asociaciones, agenda y noticias leídas en los últimos 14 días. `python prototipo/fuentes/cobertura.py` muestra el detalle por universidad. |
| `reintentosWeb` | Webs caídas de organizaciones incluidas en `colas`. Se reintentan solas y no cuentan para la alerta de cola acumulada. |
| `llamadasLLM` | Consultas nuevas de esta ejecución, incluidas las fallidas. Leer la caché cuesta cero llamadas. |
| `publicacion`, `estudiantil`, `alertas` | Resultado de publicación, tamaños publicados si ha habido éxito e incidencias. |

Tres fallos consecutivos por adaptador con intento en los últimos siete días o tres recorridos incompletos activan avisos. En sondeos opcionales solo cuentan fuentes con algún éxito previo. El aviso por acumulación se abre con 50 propuestas y se cierra al bajar a 25 o menos. Se avisa una vez al cumplir 30 días desde el último evento descubierto o desde el inicio de la medición. Un adaptador que antes verificaba fichas avisa antes, tras tres recorridos correctos sin verificaciones en ninguna de sus fuentes, siempre que se vuelva a leer alguna que rendía. Los fallos de lectura y la rotación de fuentes no suman. Las fichas antiguas se agrupan por colección. El hook opcional recibe las incidencias cuando cambia el conjunto. Los avisos de sequía y adaptador vacío se envían una sola vez por racha aunque cambien otras incidencias.

## Actividad y agenda · corte del 26 de diciembre de 2026

Sobre la misma copia de dos rastreos se conservaron las 1.420 organizaciones. Había 70 con fecha de actividad propia. Se acreditaron otras 28 por participación en 2026 (23 equipos de Formula Student y 6 de Eurobot, uno con fecha previa). Los once registros de curso 2026-27 de la URV acreditan pertenencia. Los 14 canales GitHub verificados dieron ocho cambios públicos en repositorios propios, cuatro listas vacías y dos 404. Linux UPC ya tenía fecha. Tras reproducir las respuestas, 105 grupos tienen actividad confirmada, 1.304 figuran en censo sin actividad comprobada y 11 carecen de ambas pruebas. Cinco de los once organizadores con próximas citas tienen actividad confirmada. Hay 950 fichas con municipio acreditado, 439 aproximaciones universitarias y 31 fichas sin ciudad.

Se contrastaron las 34 convocatorias con su evidencia guardada. Salen de la agenda «Cervezas por Navidad» de Granada y «Verbena Revetlla WordPress Granollers». De los cinco títulos con U+200B, cuatro permanecen limpios. Se conservan 32 convocatorias, 30 fechadas y dos sin día (Captura a Bandeira e Impacthon USC). La auditoría encontró 32 fichas legibles y 19 ciudades, sin errores. El taller de UCAM es online. VOLUNFAIR y la semifinal de ASTI Robotics Challenge siguen sin municipio acreditado en la convocatoria. El 26 de febrero de ASTI se interpreta desde el anuncio del 24 de noviembre de 2026 con la regla de fechas relativas del lector de prensa.

- El [hackathon de Gijón](https://www.gijonimpulsa.es/gijon-impulsa-la-innovacion-en-economia-plateada-con-un-hackathon-intergeneracional-que-busca-soluciones-a-los-retos-de-la-longevidad/) convoca explícitamente a universitarios en equipos intergeneracionales el 28 de enero de 2027. Se usa el nombre literal del acto. El brindis es posterior al trabajo de los equipos.
- [FP UP](https://www.caixabankdualiza.es/hackathon-fp-up-iv-edicion/) acredita alumnado de FP, prototipos y defensa de ideas el 19 de enero en Valladolid. [CiberFP](https://events.vtools.ieee.org/m/596317) anuncia charlas y proyectos de fin de ciclo el 18 de febrero en Madrid. Las dos sesiones de Móstoles se dirigen a bachillerato y ciclos formativos.
- La consulta adicional de GitHub tardó entre 0,52 y 1,01 s en las respuestas válidas, incluida la primera consulta de robots. La publicación no consulta la red. Con Node y 1.420 fichas el índice pasó de 271.503 a 402.978 bytes y la preparación del filtro de 6,7 a 9,8 ms. El percentil 95 de 200 búsquedas pasó de 0,52 a 0,34 ms, sin medir el dibujo del navegador.

## Vigencia y publicación

Los eventos confirmados se archivan tras su último día en la zona IANA de la ficha. Sin fin o zona válidos no se da por terminada una edición. Sin fecha se retira la convocatoria tras el mes previsto o tras 180 días y se sigue buscando una fecha. Las organizaciones estudiantiles con más de 18 meses desde la última actividad conocida se archivan si carecen de eventos activos y de presencia reciente en directorio. Si la fecha de actividad es desconocida, caduca la verificación sin archivar la organización. Una startup puede archivarse si venció una invitación aceptada por SMTP sin respuesta y persisten tres fallos de su web. No se envían invitaciones sin autorización y configuración.

Las comunidades tecnológicas acreditan su municipio con `city`. El encuentro propio se documenta con `activityDate` y caduca a los doce meses si no hay una convocatoria vigente. `lastActivityAt` solo refleja actividad pasada. También acredita vigencia un registro activo de [Community Builders](https://directory.communitybuilders.dev/data/communities.json) con revisión de los últimos doce meses al entrar. La fecha `communityBuilders.lastReviewed` se publica con atribución CC BY 4.0 y se mantiene separada de la actividad. Sin otra prueba, caduca al superar dieciocho meses. La baja por inactividad declarada, fusión o desaparición requiere dos lecturas completas del índice, contrastadas con el CSV. Las cancelaciones retiran la convocatoria. Una fuente caída conserva la última evidencia hasta su vencimiento. `OSIX_COMUNIDADES=0` excluye de la publicación las comunidades, sus eventos y avisos de cancelación, sin borrar el historial ni cambiar el umbral de pérdidas sin justificar.

`release.py` compara los identificadores con la publicación v2 anterior de cada colección. Descuenta de la base las salidas comprobables por fecha local, cancelación acreditada, inactividad, reconfirmación vencida con web caída o motivo de archivo con evidencia específica. Si falta más del 30 % de la base restante bloquea la publicación, incluso si hay identificadores nuevos. Una colección puede quedar vacía al terminar todas sus fichas. Se vuelve a calcular en cada tick. No se acepta una pérdida por el mero paso de varios intentos.

Los JSON, las páginas y el sitemap se generan en un directorio temporal y se auditan. Se escriben primero los JSON versionados y después las copias planas, el HTML y el sitemap. El manifiesto se sustituye al final y conserva la referencia a la revisión anterior. El siguiente tick verifica las huellas de los archivos planos y completa cualquier volcado interrumpido. Las cancelaciones acreditadas conservan aviso hasta 30 días. Las altas y revisiones se gestionan como indica la [guía de operación](OPERACION-OSIX.md).
