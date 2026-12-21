# Comprobación de las agendas institucionales

El 21 de diciembre de 2026 se consultaron los 21 calendarios de [instituciones.json](instituciones.json) mediante HTTPS con las reglas de robots de `estilos.fetch`. Se ejecutó `conectores.run()` con ese archivo como configuración. Los 15 calendarios de The Events Calendar y los 6 iCalendar de Indico se pudieron leer sin errores. Ocho estaban vacíos.

El lector examinó 184 registros y aceptó las [Jornadas Técnicas de RedIRIS](https://rediris.es/jt/jt2027/), del 24 al 27 de mayo de 2027 en la Universidad de Almería. El [taller de CIEMAT sobre simulación del ciclo del combustible](https://agenda.ciemat.es/event/5747/) quedó excluido. La mención de software en la descripción no acredita una convocatoria dedicada a la informática.

El desglose de los 183 registros excluidos fue de 87 sin temática informática explícita en el título de Indico, 22 fuera de tema en otros calendarios, 27 sin sede, 20 sin municipio en Tribe, 16 sin ubicación verificable en la zona, 9 virtuales o no públicos y 2 por fecha. Es una lectura previa a la integración en la base de datos.

## Criterios para Indico

- `country` con valor `ES` permite resolver municipios de una agenda nacional aunque falte el país en `LOCATION`. Se sigue descartando una dirección que contradiga la provincia o especifique otro país.
- `city` delimita feeds locales a una provincia. Las seis fuentes Indico son itinerantes y prescinden de ese filtro.
- `default_city` solo se aplica a una coincidencia completa con un nombre de sede acreditado en `internal_venues`. La comparación ignora tildes, espacios, signos y mayúsculas. Una sede vacía o desconocida no hereda ciudad. Una dirección explícita en otro municipio tiene prioridad.
- `computing_only` exige una señal informática específica en el título del evento, tanto al leer el calendario como al procesar una ficha del mismo dominio. Este criterio conservador puede excluir títulos genéricos.

Los nombres de las salas proceden de los calendarios enlazados en la tabla. Para contrastar la ubicación se consultaron las referencias del [IFCA](https://ifca.unican.es/es-es/acerca-del-ifca/como-llegar), [ALBA](https://www.albasynchrotron.es/en/science-at-alba/alba-ii-upgrade/alba-ii-whitepaper.pdf#page=2), [IFIC](https://webific.ific.uv.es/web/llegar), [Universidad de Oviedo](https://ciencias.uniovi.es/contacto), [CIEMAT](https://www.ciemat.es/doc/ficheros_oe/2367E5F30_Resultado_def._3_ejercicio_IDIOMA_signed_signedv9kk0JH.pdf#page=1) y [RedIRIS](https://rediris.es/jt/jt2027/). En RedIRIS la correspondencia se limita a la Universidad de Almería, sede anunciada para 2027.

## Resultados

| Fuente y calendario | Formato | Registros leídos | Aceptados |
| --- | --- | ---: | ---: |
| [Enterprise Europe Network Canarias](https://www.een-canarias.org/wp-json/tribe/events/v1/events) | Tribe | 30 | 0 |
| [Sevilla TechPark](https://sevillatechpark.es/wp-json/tribe/events/v1/events) | Tribe | 1 | 0 |
| [Parque Tecnológico de la Salud de Granada](https://ptsgranada.com/wp-json/tribe/events/v1/events) | Tribe | 0 | 0 |
| [Parque Científico y Tecnológico de Cantabria](https://www.pctcan.es/wp-json/tribe/events/v1/events) | Tribe | 0 | 0 |
| [Cybergune](https://cybergune.eus/wp-json/tribe/events/v1/events) | Tribe | 0 | 0 |
| [Basque Artificial Intelligence Center](https://baic.eus/wp-json/tribe/events/v1/events) | Tribe | 0 | 0 |
| [Fundació i2CAT](https://i2cat.net/wp-json/tribe/events/v1/events) | Tribe | 1 | 0 |
| [Aragón EDIH](https://aragonedih.eu/wp-json/tribe/events/v1/events) | Tribe | 0 | 0 |
| [Colegio Profesional de Ingenieros en Informática de Castilla y León](https://www.cpiicyl.org/wp-json/tribe/events/v1/events) | Tribe | 0 | 0 |
| [Asociación de la Industria Navarra](https://ain.es/wp-json/tribe/events/v1/events) | Tribe | 1 | 0 |
| [Fundació Bit](https://www.fundaciobit.org/wp-json/tribe/events/v1/events) | Tribe | 0 | 0 |
| [FUNDECYT Parque Científico y Tecnológico de Extremadura](https://www.fundecyt-pctex.es/wp-json/tribe/events/v1/events) | Tribe | 2 | 0 |
| [Citilab](https://www.citilab.eu/wp-json/tribe/events/v1/events) | Tribe | 11 | 0 |
| [Adigital](https://www.adigital.org/wp-json/tribe/events/v1/events) | Tribe | 0 | 0 |
| [Digital Catalonia Alliance](https://dca.cat/wp-json/tribe/events/v1/events) | Tribe | 1 | 0 |
| [Instituto de Física de Cantabria](https://indico.ifca.es/category/0/events.ics) | iCalendar | 5 | 0 |
| [Sincrotrón ALBA](https://indico.cells.es/category/0/events.ics) | iCalendar | 19 | 0 |
| [Instituto de Física Corpuscular](https://indico.ific.uv.es/category/0/events.ics) | iCalendar | 90 | 0 |
| [Universidad de Oviedo](https://indico.uniovi.es/category/0/events.ics) | iCalendar | 1 | 0 |
| [CIEMAT](https://agenda.ciemat.es/category/0/events.ics) | iCalendar | 21 | 0 |
| [RedIRIS](https://eventos.rediris.es/category/0/events.ics) | iCalendar | 1 | 1 |
