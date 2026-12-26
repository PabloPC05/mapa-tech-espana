# Competiciones estudiantiles · 24 de diciembre de 2026

> **Decisión del 24 de diciembre de 2026.** El catálogo no incluye actos preuniversitarios. FIRST LEGO League, WRO, Olimpiadas Teleco y CanSat se han quitado de la semilla. Siguen ProgramaMe (FP) y Eurobot, del que solo se publica Senior. Las cifras siguientes son del ensayo previo.

Una pasada real de las seis portadas sobre una copia de c11 pasó de **23 a 58 eventos activos**. Las 35 altas y el duplicado se comprobaron contra las convocatorias oficiales. Ninguna alta tenía un municipio, fecha, socio o nivel sin respaldo en la revisión final. Hubo un solapamiento en el primer ensayo, corregido antes de repetir la medida.

| Fuente | Escolar | Universitario | FP | Ya en c11 |
|---|---:|---:|---:|---:|
| FIRST LEGO League Spain | 28 | 0 | 0 | 0 |
| Eurobot Spain | 5 | 1 | 0 | 1 |
| CanSat | 1 | 0 | 0 | 0 |
| WRO Spain | 0 | 0 | 0 | 0 |
| ProgramaMe | 0 | 0 | 0 | 0 |
| Olimpiadas Teleco | 0 | 0 | 0 | 0 |
| Total de altas | 34 | 1 | 0 | 1 |

La medida aísla F1 mediante `agregadores.refresh` con su semilla. Duró 8,2 s y sumó 17 peticiones en frío (6 robots, 6 portadas, 1 redirección y 4 páginas de detalle). El siguiente turno sin vencimientos no repite lecturas. El coste varía si aparecen regionales de ProgramaMe (hasta 6 páginas enlazadas más sus localizaciones) o torneos de WRO (una página más sobre público y organización). La cola general reparte los índices y aplica sus reintentos, caché y límite temporal.

Por defecto se excluyen de la publicación (`OSIX_ESCOLAR=1` las muestra) las fichas marcadas con `nivel=escolar` sin borrar su seguimiento. La publicación y auditoría en un árbol temporal dieron 58, 24 y 58 fichas legibles al desactivar y volver a activar ese nivel. Las 23 previas carecen de nivel. La noticia de la [UPV en Alcoi](https://www.upv.es/entidades/epsa/2026/12/08/abiertas-las-inscripciones-para-el-concurso-de-robotica-movil-del-campus-de-alcoy-de-la-upv-del-5-de-marzo-de-2027/) ya cubre Eurobot Junior el 5 de marzo junto a otras pruebas. Se conserva esa ficha previa sin reclasificarla.

## Criterios y límites de la comprobación

- [FLL](https://firstlegoleague.soy/) enlaza la temporada actual y el archivo en el mismo menú. La temporada del menú, el enlace, el texto del calendario y el año de la fecha deben concordar. Se probaron [2025/26](https://firstlegoleague.soy/eventos-locales-2025-26-unearthed/) y [2026/27](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/). A fecha de la medición la primera da cero altas. Challenge, Explore y K8 comparten ficha en cada apartado. Barcelona I y II tienen apartados y contactos distintos y el segundo especifica «Tarde». Se mantienen separados. Vic y Granada también tienen dos citas, en días distintos. La sede en línea lleva modalidad online y carece de municipio. Se excluyen Andorra y las finales internacionales, incluida la de Málaga.
- FLL Jaén y Mataró quedan en revisión por socio pendiente. Madrid y la Gran Final Nacional siguen sin fecha. La final solo puede entrar si constan también ciudad y organizador. En Murcia se usa el CP de Cartagena, en Galicia el de Ferrol y en Alicante el de San Vicente del Raspeig.
- Para direcciones abreviadas se exige la coincidencia del centro con el campus indicado. Se contrastaron el [Aulario César Manrique](https://www.ull.es/servicios/aulario-general-cesar-manrique/informacion/), los [dos campus de Deusto](https://www.deusto.es/es/inicio/vive/deusto-campus), [Arrasate/Mondragón](https://www.mondragon.edu/es/informacion-legal) y las [cinco sedes de Innobasque](https://www.innobasque.eus/nota-prensa/firstlego-league-euskadi-18-edicion/). El índice local proporciona los centroides.
- [Eurobot](https://www.eurobot.es/) separa Senior de Junior. La [regional madrileña](https://www.eurobot.es/inscripcion-de-equipo/) y la final Senior son competiciones distintas en las mismas fechas y [sede](https://www.eurobot.es/eurobot-spain/sede/). La regional vasca aún carece de fecha. El nivel universitario de Senior indica que incluye a ese público. [Eurobot también admite participantes independientes](https://www.eurobot.es/eurobot-spain/que-es-eurobot/), con edades de 8 a 30 en Senior y de 8 a 18 en Junior.
- [CanSat](https://esero.es/desafios/cansat/) confirma Granada el 12 y 13 de mayo. Se acredita la Agencia Espacial Europea como promotora de la iniciativa. Solo consta una ventana de marzo a abril para las autonómicas. Las [Olimpiadas Teleco](https://olimpiadasteleco.com/) ofrecen un plazo por distrito y fechas de las dos finales. Las [bases](https://olimpiadasteleco.com/wp-content/uploads/2026/10/Bases_-V-TELECO-GAMES.pdf) dejan la sede para más adelante. Las finales pasan a revisión. No se ha podido validar una alta regional futura de estas dos fuentes con una ficha real.
- [WRO](https://www.wroboto.es/torneos/) sigue en 2026. La única tabla de calendario visible es la internacional, en Puerto Rico. Hay 24 apartados de resultados, incluido Andorra. Se comprobó el HTML real con el reloj en diciembre y en enero de 2027, sin altas. Las fechas abreviadas dependen del encabezado. La rama de altas nacionales futuras queda pendiente de un calendario abierto.
- [ProgramaMe](https://programame.com/) redirige al calentamiento del 21 de diciembre de 2026. Los [regionales](https://programame.com/2026/reg/) y la [final nacional](https://programame.com/2026/nac/) de 2026 no pasan al futuro. El índice de regionales de 2027 devolvió 403. El lector sigue la redirección de portada y los enlaces directos a sedes del mismo curso, sin sondear ese índice. Solo acepta localizaciones con la misma convocatoria, organizador y fecha.

La identidad usa fuente, temporada y sede o categoría. El tema, el día, la posición y la URL pueden cambiar. Las bajas explícitas se aplican solo al apartado afectado. Una ausencia necesita dos lecturas completas comparables de la misma temporada. Los fallos de lectura, listados vacíos, contradicciones de fecha y pérdidas masivas no dan de baja las fichas.

## Condiciones revisadas

Se consultaron los robots de los seis dominios. Respondieron 200 salvo ProgramaMe (404). Se usó un agente genérico sin identidad del proyecto solo en la copia de medida. No se usaron cuentas, formularios ni servicios de terceros.

- [FIRST LEGO League, apartado 14](https://firstlegoleague.soy/aviso-legal/) restringe «Reproducir, copiar, distribuir» contenidos. Se enlaza la sede y se extraen datos factuales, sin publicar descripciones.
- [WRO](https://www.wroboto.es/aviso-legal/) menciona la obligación de «indemnizar frente a cualesquiera daños y perjuicios» derivados de robots y la «carga irrazonable». Se lee el HTML público, sin parámetros de consulta ni barrido de enlaces.
- [ESERO](https://esero.es/aviso-legal/) admite el uso sin ánimo de lucro «siempre que se haga constar la fuente y se incluya un hipervínculo a esta web».
- Los avisos enlazados de [Teleco](https://olimpiadasteleco.com/politica-de-privacidad/) y [Eurobot](https://www.eurobot.es/politica-de-privacidad/) tratan de datos personales («datos de inscripción» y «responsable del tratamiento», respectivamente). No se localizó una cláusula de lectura automática ni un enlace de condiciones en [ProgramaMe](https://programame.com/). La ausencia de una cláusula no acredita una licencia de reutilización.

## Altas comprobadas

| Fecha de 2027 | Municipio | Convocatoria oficial | Nivel |
|---|---|---|---|
| 30/01 | Barcelona | [FLL Barcelona I](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-1276) | escolar |
| 30/01 | Barcelona | [FLL Barcelona II](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-1277) | escolar |
| 06/02 | Tudela | [FLL Navarra](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12726) | escolar |
| 13/02 | Manresa | [FLL UPC Manresa](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12724) | escolar |
| 20/02 | Granada | [FLL Granada EX y FUTURE EDITION](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12718) | escolar |
| 20/02 | Vic | [FLL Vic Challenge](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12730) | escolar |
| 21/02 | Granada | [FLL Granada CH](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12717) | escolar |
| 27/02 | Villanueva de Gállego | [FLL Aragón](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-1274) | escolar |
| 27/02 | Bilbao | [FLL Euskadi – Bilbao Deusto](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12710) | escolar |
| 27/02 | Bilbao | [FLL Euskadi – Bilbao Mondragón Uni](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12713) | escolar |
| 27/02 | San Sebastián | [FLL Euskadi – Donostia](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12711) | escolar |
| 27/02 | Arrasate | [FLL Euskadi – Mondragón](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12712) | escolar |
| 27/02 | Vitoria | [FLL Euskadi – Vitoria Gasteiz](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12714) | escolar |
| 27/02 | Ferrol | [FLL Galicia](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12715) | escolar |
| 27/02 | Girona | [FLL Girona](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12716) | escolar |
| 27/02 | Lleida | [FLL Lleida](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12721) | escolar |
| 27/02 | Cartagena | [FLL Murcia](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12725) | escolar |
| 27/02 | Salamanca | [FLL Salamanca](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12728) | escolar |
| 27/02 | Reus | [FLL Tarragona - Reus](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12727) | escolar |
| 06/03 | San Vicente del Raspeig | [FLL Alicante](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-1271) | escolar |
| 06/03 | Almería | [FLL Almería](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-1272) | escolar |
| 06/03 | Gijón | [FLL Asturias](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-1275) | escolar |
| 06/03 | San Cristóbal de La Laguna | [FLL Canarias](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-1279) | escolar |
| 06/03 | Igualada | [FLL Igualada](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12719) | escolar |
| 06/03 | Sevilla | [FLL Sevilla](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12729) | escolar |
| 06/03 | Vic | [FLL Vic EX y FUTURE EDITION](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12731) | escolar |
| 13/03 | Burgos | [FLL Burgos](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-1278) | escolar |
| 13/03 | Online | [FLL ISOY Online](https://firstlegoleague.soy/eventos-locales-2026-27-bioglow/#elementor-tab-title-12732) | escolar |
| 20–21/03 | Eivissa | [Eurobot Islas Baleares](https://www.eurobot.es/inscripcion-de-equipo/#:~:text=Eurobot%20Islas%20Baleares) | escolar |
| 15–16/04 | Medio Cudeyo | [Eurobot Cantabria](https://www.eurobot.es/inscripcion-de-equipo/#:~:text=Eurobot%20Cantabria) | escolar |
| 15–17/04 | Alcalá de Henares | [Eurobot Comunidad de Madrid](https://www.eurobot.es/inscripcion-de-equipo/#:~:text=Eurobot%20Comunidad%20de%20Madrid) | escolar |
| 15–17/04 | Alcalá de Henares | [Eurobot Spain Senior](https://www.eurobot.es/#:~:text=Eurobot%20Spain%20Senior) | universitario |
| 22–23/04 | Vigo | [Eurobot Galicia](https://www.eurobot.es/inscripcion-de-equipo/#:~:text=Eurobot%20Galicia) | escolar |
| 12–13/05 | Granada | [Final Nacional CanSat 2027](https://esero.es/desafios/cansat/) | escolar |
| 13–15/05 | Alcalá de Henares | [Eurobot Spain Junior](https://www.eurobot.es/#:~:text=Eurobot%20Spain%20Junior) | escolar |
