# WordPress y Meetup en España

El [Codex](https://codex.wordpress.org/WordPress.org_API#Events) documenta la consulta por país a la API de eventos. Las [reglas de api.wordpress.org](https://api.wordpress.org/robots.txt) excluyen el rastreo de ese dominio. El conector consulta con `estilos.fetch` el [mapa público de WordPress](https://events.wordpress.org/) y lee los datos que la página publica en `all-upcoming-map`. El recurso de eventos cercanos depende de la ubicación del visitante y no proporciona un inventario nacional.

`wordpress_es.run()` produce una tupla por fuente con identificador, tipo, URL, registros e incidencia. `wordpress_es.stats` contiene los recuentos de la consulta. La presencia de un evento en el mapa acredita su relación con WordPress. Se exigen país ES, municipio reconocido y una ficha enlazada en Meetup, WordCamp o WordPress Events. Se conserva el enlace del mapa en `listingUrl` y la ficha en `detailSource`.

La fecha local se calcula sumando el desfase horario del marcador al instante UTC. La ficha estructurada aporta fecha final y horas cuando existen. GatherPress publica la dirección en HTML. Campus Connect puede publicar solo el día, en cuyo caso se conserva la precisión diaria. El punto del marcador del mapa no se reutiliza como coordenada de una sede.

Los calendarios iCal de los grupos de Meetup están en `conectores.json`. Si falta `LOCATION`, se consulta únicamente la ficha pública del evento del mismo grupo. La URL y la fecha deben coincidir con la sesión del calendario. La ficha debe acreditar el municipio español y la modalidad debe permitir asistencia presencial. Se omiten las sesiones virtuales o canceladas. Los fallos de lectura se indican como incidencias y una lectura parcial no acredita bajas.

Para verificar el código sin red, ejecutar `python -m unittest test_wordpress_es test_conectores` desde este directorio con las dependencias del repositorio. La prueba real del 21 de diciembre de 2026 recuperó diez registros de WordPress y veintitrés de los nueve calendarios de Meetup añadidos. Son registros de origen antes de la deduplicación. Los calendarios de Meetup pueden cubrir solo las primeras sesiones futuras del grupo.
