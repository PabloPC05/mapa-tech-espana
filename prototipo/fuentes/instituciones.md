# Comprobación de las agendas institucionales

El 21 de diciembre de 2026 se consultaron los 21 calendarios de [instituciones.json](instituciones.json) mediante HTTPS con las reglas de robots de `estilos.fetch`. Se ejecutó `conectores.run()` con ese archivo como configuración. Los 15 calendarios de The Events Calendar y los 6 iCalendar de Indico se pudieron leer sin errores. Ocho estaban vacíos.

El lector examinó 184 registros y aceptó una convocatoria. La [ficha oficial de CIEMAT](https://agenda.ciemat.es/event/5747/) confirma la celebración de TWoFCS2027 en Madrid del 12 al 14 de mayo, un taller de herramientas de simulación para desarrolladores y usuarios.

Los motivos de exclusión fueron país de celebración sin confirmar en iCalendar (104), sede ausente (27), temática (23), municipio sin identificar (20) y modalidad virtual o publicación restringida (9). Estas agendas pueden publicar actividades fuera del municipio de la entidad. Por eso se conserva la ubicación de cada cita y se omite una ciudad fija por fuente. El recuento corresponde a la lectura de ese día, antes de integrar las convocatorias en la base de datos.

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
| [CIEMAT](https://agenda.ciemat.es/category/0/events.ics) | iCalendar | 21 | 1 |
| [RedIRIS](https://eventos.rediris.es/category/0/events.ics) | iCalendar | 1 | 0 |
