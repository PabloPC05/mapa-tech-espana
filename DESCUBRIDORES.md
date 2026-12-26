# Descubrimiento de convocatorias · 24 de diciembre de 2026

## Acceso

- [Sarao](https://saraoia.com/), agenda de encuentros de IA en España. Sus [condiciones](https://saraoia.com/mcp) indican «Datos abiertos con licencia CC BY 4.0» y «citando a Sarao con un enlace a https://saraoia.com». Su [robots.txt](https://saraoia.com/robots.txt) permite `/` y excluye `/api/` y `/r/`. El [sitemap](https://saraoia.com/sitemap.xml) y la [lista de hackathones](https://saraoia.com/hackathons) solo dan pistas. No se publican datos, descripciones ni imágenes de Sarao.
- **HackathonHub descartado.** Su [robots.txt](https://hackathonhub.eu/robots.txt) dice «Allow: /» para el agente genérico y no excluye los eventos. Las [condiciones completas](https://hackathonhub.eu/terms), sección *Prohibited Use and Data Mining*, prohíben «perform automated access of any kind without the express written consent of the Operator». Está en el texto cargado por la página, también en [alemán](https://hackathonhub.eu/agb). No se recorrió el sitemap ni las fichas.
- **Global Game Jam descartada como índice.** Con el lector normal de `estilos.py` y el agente genérico de la ronda, tanto [robots](https://globalgamejam.org/robots.txt) como [España 2027](https://globalgamejam.org/jam-sites/2027?country=ES) devolvieron 403, «Just a moment…». No se pudieron consultar condiciones. El bloqueo compartido cubre también una pista de Gandia pendiente en la cola de noticias de c11. Las webs de los centros siguen siendo candidatas.
- [Luma](https://luma.com/terms) limita el acceso a «our publicly supported interfaces». Solo se usa la convocatoria web pública atribuida a una organización, con JSON-LD y enlace de calendario. Su [robots.txt](https://luma.com/robots.txt) no excluye estas URL. [Entradium](https://entradium.com/es/legal) regula la compra y su [robots.txt](https://entradium.com/robots.txt) fija «Crawl-delay: 10». Se busca un enlace web, sin publicar la entrada de taquilla. [ONKLUB](https://onklub.com/legal/terminos) prohíbe «extraer datos de forma masiva». Se dejó fuera por prudencia. No se abren formularios, Eventbrite, Devpost ni TAIKAI.
- Las portadas de [IACUS](https://etsiidia.asociacioniacus.es/robots.txt), [HackUC3M](https://www.hackuc3m.com/robots.txt) y [barcelonahackathon](https://www.barcelonahackathon.com/robots.txt) permiten «Allow: /» al agente genérico. Las dos últimas declaran «search=yes,ai-train=no,use=reference». No se localizaron otras condiciones de extracción en sus portadas. [HackUC3M](https://www.hackuc3m.com/privacidad) publica condiciones de privacidad de inscripción.

## Medición aislada sobre una copia de c11

Base `1e39c07`, 23 eventos activos. Se ejecutó solo la vía nueva sobre copias de la base y la caché, con el agente genérico en la copia del código. Se conservaron las respuestas locales para reproducir los ajustes finales sin volver a pedir las páginas. Se comprobó también la publicación en un árbol temporal. La auditoría leyó las **28 fichas sin errores**. No se ha medido el tiempo conjunto con el resto de paquetes.

El índice tenía 1.496 URL, 735 fichas en español. Quedaron **38 pistas** por fecha y título en la URL. La lista JSON-LD resolvió 36 en lote y se leyeron dos detalles. Una localidad no se pudo resolver. Otras 20 pistas solo ofrecían Global Game Jam (11), Eventbrite (3), formularios (5) u ONKLUB (1). Cuatro ya estaban publicadas y se evitó el salto a HackUDC, HackAsturIAs, Beyond Code y Economía Plateada de Gijón.

De las 13 restantes se alcanzaron 6 páginas propias, 6 convocatorias alojadas en Luma y una taquilla en Entradium. Dos de las de Luma llevaron además a las webs de las organizaciones. En total, **8 páginas propias y 7 de inscripción**. En la revisión manual, 6 de las 13 pistas acreditaban vínculo estudiantil. **5 de 6 (83,3 %) llegaron a ficha nueva**. Con las cuatro anteriores, 9 de 10 elegibles comprobadas tenían ficha (90 %). La elegibilidad de las pistas inaccesibles es desconocida. Sobre todas las pistas, 5/38 (13,2 %) fueron altas.

| Alta y convocatoria primaria | Fecha de 2027 | Municipio | Nivel y comprobación manual |
|---|---|---|---|
| [AI Socratic Madrid x IE University](https://luma.com/5ac4ppqw) | 14 ene | Madrid | Universitario. La organización invita expresamente a estudiantes junto con otros perfiles |
| [ETSIIdIA](https://etsiidia.asociacioniacus.es/) | 25 ene | Sevilla | Universitario. El Event enlaza a IACUS como organizadora y la FAQ confirma el rol estudiantil |
| [barcelonahackathon](https://www.barcelonahackathon.com/es/) | 12–14 feb | Barcelona | Sin nivel declarado. Invitación expresa a estudiantes, recinto pendiente |
| [HackUC3M](https://www.hackuc3m.com/) | 19–20 feb | Leganés | Universitario. Participantes estudiantes, fecha y sede en la FAQ. Sarao situaba el acto en Madrid |
| [Tech Venture Challenge](https://luma.com/nwc04o1q) | 5–7 mar | Barcelona | Universitario. FIBVisiona se identifica como comunidad estudiantil y la convocatoria incluye a estudiantes planteando retos |

Ningún error en las cinco altas revisadas. [HackOn](https://hackon.es/) acredita organización por alumnos y 19–20 de febrero de 2027, pero no identifica el municipio. [Teruel](https://aydinteractivo.unizar.es/GGJ27.php) está organizado por una facultad y abierto a desarrolladores, sin prueba de público o colectivo estudiantil. En las otras seis pistas faltó esa prueba o una convocatoria propia completa. El nombre del centro en la sede, un perfil en un formulario y la descripción general de una comunidad no bastan.

## Coste y mantenimiento

Cuatro turnos consecutivos sin adelantar el reloj consumieron 7, 5, 5 y 2 lecturas de contenido (12, 8, 7 y 3 peticiones con robots). Duraron 3,5, 10,7, 1,7 y 0,9 segundos. El segundo incluye la espera de Entradium. Un quinto turno no hizo peticiones. Son cifras de la captura en vivo. La reproducción final con esas respuestas reconoció además el duplicado de Gijón y el rol de IACUS.

Se consultan los dos índices a diario y se reservan hasta cinco lecturas adicionales por ciclo, una como máximo para un detalle de Sarao. Límite local de 12 segundos de espera de la cola. Las fichas en español con fecha futura suelen omitir `lastmod`. Se usa entonces la huella de la inscripción y del organizador en la lista. Las pistas independientes sin confirmar se reintentan a las 12, 24, 48, 96 y luego cada 168 horas. Caducan a los 30 días. Las fichas verificadas se revisan en la web primaria aunque desaparezca la pista. La prueba de cambio de año usa recortes reales de Datathon FME 2026 y HackUC3M 2027.

El campo `nivel` se guarda en el payload con evidencia y se exporta si consta. Por defecto, salvo con `OSIX_ESCOLAR=1`, se excluyen las fichas escolares de la publicación, incluidas las cancelaciones, sin borrar datos.
