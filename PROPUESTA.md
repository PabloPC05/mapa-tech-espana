# Mapa Tech España · OSIX Action
Propuesta de revisión 0.1 · 21 diciembre 2026 · Pendiente de aprobación

El punto de entrada propuesto es la zona que la persona quiere seguir. Allí consulta las próximas citas, descubre comunidades activas o recién incorporadas y abre sus canales oficiales. Puede volver a esa página, suscribirse a su resumen o abrir el mapa para situar una sede.

## Recorrido de prueba
Abrir prototipo/index.html. Buscar «valencia» y abrir Levante JS en el mapa. Cambiar a Empresas, seleccionar Startup y Datos y comprobar que queda Trama Labs. Invertir el contraste, ampliar y volver al encuadre nacional con ⌂. Los 15 ejemplos son ficticios. El dibujo carece de precisión geográfica y las líneas son ilustrativas.

## Decisiones para validar con Pablo
| Área | Propuesta | Motivo |
|---|---|---|
| Aplicación | Next.js, TypeScript y Supabase con PostGIS | Consultar radios y zonas, modelar sedes múltiples y gestionar revisiones. Evaluar pgvector si se necesita búsqueda semántica. |
| Mapa | MapLibre y OpenFreeMap con estilo propio | Probar densidad urbana y coste de carga antes de mantener teselas propias. Revisar atribución y condiciones antes de publicar. |
| Apariencia | Tierra blanca, agua negra tramada e inversión manual | Comprobar la lectura de marcadores y etiquetas sobre costa y ciudad. |
| Datos | Formulario comunitario con revisión de OSIX Action | Verificar fuentes y duplicados antes de publicar. Decidir licencia antes de abrir el conjunto. |
| Dirección | action.osix.tech/mapa | Reservar espacio para otras iniciativas. Pendiente de confirmar dominio. |

## Entregas posteriores a la aprobación
1. Validar cartografía real en Santiago, Madrid, Palma, Canarias, Ceuta y Melilla. Comprobar agrupación, zoom hasta calle, etiquetas, teclado y móvil. Aplicar Plus Jakarta Sans y los tokens de SPEC.md.
2. Modelar entidades, sedes y ediciones. Publicar solo registros con fuente, fecha de comprobación y ubicación justificada. Compartir filtros por URL. Verificar que dos oficinas no duplican la empresa.
3. Automatizar ingesta periódica, revisión de cambios y caducidad. Medir cobertura por provincia y ciudad autónoma, separando zonas sin revisar de zonas sin resultados.
4. Añadir lenguaje natural sobre los mismos filtros. Mostrar criterios interpretados y permitir corregirlos. Comprobar que una consulta sin coincidencias no genera entidades ni ubicaciones.

La maqueta no incluye estos servicios. La referencia funcional sigue siendo SPEC.md.
