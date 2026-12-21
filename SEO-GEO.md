# Encargo de Pablo para desarrollo

Incorporar estas mejoras al prototipo y al plan de lanzamiento respetando AGENTS.md y las decisiones pendientes de SPEC.md. Pablo autoriza usar subagentes si ayudan.

- Enlazar la agenda HTML desde la portada y ofrecer un enlace al JSON público. Generar listados y fichas desde el mismo catálogo al actualizarlo. Dar a cada edición una URL canónica estable, accesible mediante enlaces HTML desde la agenda, el mapa y las páginas de ciudad. Verificar el recorrido portada → agenda → ficha sin JavaScript.
- Crear páginas de ciudad con títulos descriptivos y próximos eventos ordenados donde haya datos reales. Mostrar en cada ficha nombre, fecha, ciudad, sede, organizador, fuente y fecha de comprobación según disponibilidad. Diferenciar fecha del evento, plazo y estado de inscripción. Indicar los datos pendientes y conservar la precisión temporal original.
- Priorizar fuentes específicas y distinguir fuente oficial y listado de terceros. Revisar el registro de Valencia cuyo detailSource enlaza un listado de Alicante. Contrastar la sede antes de corregir nada.
- Generar Event en JSON-LD desde los mismos campos visibles, sincronizando aplazamientos y cancelaciones. Para el dominio final, generar sitemap.xml con URL canónicas, validar fichas representativas con Rich Results Test e inspeccionar una ficha y una ciudad en Search Console.
- Permitir OAI-SearchBot en robots.txt y verificar en el alojamiento el acceso desde sus rangos oficiales. Gestionar GPTBot para entrenamiento por separado.
- Medir por separado la proporción de fichas públicas legibles sin JavaScript, las URL indexadas y las consultas que generan impresiones y clics. Repetir una muestra estable de preguntas por ciudad, por ejemplo «¿qué hackatones tienen inscripción abierta en Galicia?». Registrar fecha, asistente, URL citada y exactitud de fecha y estado frente a la fuente. Diferenciar mediciones locales y resultados pendientes de dominio público.

Referencias oficiales: https://developers.google.com/search/docs/fundamentals/ai-optimization-guide · https://developers.google.com/search/docs/appearance/structured-data/event · https://developers.openai.com/api/docs/bots
