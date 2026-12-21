# Límites de comunidades y ciudades autónomas

**Obra derivada de BDLJE CC-BY 4.0 ign.es**. Base de Datos de Líneas Jurisdiccionales de España del [Instituto Geográfico Nacional](https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf), adaptada por [Opendatasoft, Autonomous communities – Spain](https://public.opendatasoft.com/explore/assets/georef-spain-comunidad-autonoma/). Distribución bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

El archivo `../autonomias.geojson` procede de la [exportación GeoJSON](https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/georef-spain-comunidad-autonoma/exports/geojson), con año de referencia 2022. El [catálogo](https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/georef-spain-comunidad-autonoma) identifica la licencia y la atribución originales.

Se excluyó la categoría 20 de territorios sin adscripción autonómica. Con Mapshaper 0.8.25 se separaron los componentes para conservar las islas pequeñas, se simplificaron las fronteras compartidas y se reagruparon los polígonos.

```sh
mapshaper all.geojson -filter 'acom_code!="20"' -explode -simplify 24% keep-shapes -dissolve acom_name -o format=geojson precision=0.00001 r.geojson
```

La propiedad `acom_name` pasó a `name`, con las denominaciones del selector de `zona.js`. Las 19 entidades conservan los 114 polígonos de partida, incluidos 14 de Canarias y 28 de Illes Balears. Los vértices se expresan en longitud y latitud en grados. Canarias conserva su posición geográfica. La representación simplificada sirve para navegación visual.
