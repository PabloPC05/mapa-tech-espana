## Índice geográfico de España

Los ficheros `municipios.json` y `postales.json` son copias de `dist/data/cities.json` y `dist/data/postalCodes.json` de [spanish-cities-info 2.4.2](https://registry.npmjs.org/spanish-cities-info/-/spanish-cities-info-2.4.2.tgz). Se pueden sustituir por los mismos archivos de una edición posterior y comprobar con `python3 -m unittest test_geografia` desde este directorio.

- El [INE](https://www.ine.es/daco/daco42/codmun/codmun.htm) proporciona la relación de 8.132 municipios a 1 de enero de 2026. Las filas por provincia contienen nombre, código INE, latitud y longitud.
- Los centroides municipales proceden de [Opendatasoft e IGN](https://public.opendatasoft.com/explore/dataset/georef-spain-municipio/) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Para las ciudades ya incluidas en ciudades.json se mantiene su punto de referencia.
- La correspondencia entre código INE y códigos postales procede del callejero del Censo Electoral de julio de 2026, [INE](https://www.ine.es/) vía [regi-es](https://github.com/regi-es/ds-codigos-postales-ine-es). Un código compartido requiere información adicional para identificar el municipio.

### Licencia del paquete

ISC License

Copyright (c) 2026 Manuel Cebreiro

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
