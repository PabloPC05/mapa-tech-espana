# Fuentes del catálogo estudiantil

La configuración inicial está en [student.json](prototipo/fuentes/student.json). Las altas aprobadas por un revisor se conservan en SQLite en `approved_sources`. El ciclo vuelve a consultar ambas. Las semillas y conectores del catálogo generalista anterior se conservan para el historial y las pruebas.

## Procedencia y selección

- Los directorios de [IEEE España](https://ieeespain.org/grupos/ramas-estudiantes/), [Industriales UPM](https://www.industriales.upm.es/estudiantes/participacion-de-estudiantes/asociaciones-de-estudiantes/) y [GDG](https://gdg.community.dev/chapters/) y las páginas de colectivos como [RITSI](https://ritsi.org/socios/) permiten acreditar organizaciones. Los canales habilitados con verificación pueden aportar convocatorias. La coincidencia de municipio o universidad por sí sola no acredita al organizador.
- Las convocatorias se contrastan con sus fuentes. Una fecha prevista o sin año no autoriza a completar una fecha de calendario. Una organización anunciada por un tercero requiere verificación. Las fichas pueden conservar una previsión sin fechas confirmadas.
- Las startups configuradas requieren nombre, programa, cita del vínculo estudiantil y prueba de la etapa. Una noticia de premios o una mención en una incubadora solo sirve como pista.
- `watch` revisa enlaces de programas, noticias y canales. Filtra navegación, enlaces al propio índice, resultados y ediciones pasadas reconocibles. La cola agrupa por URL, tipo y asunto. Se revisan hasta diez enlaces candidatos por recorrido. Las fichas de evento enlazadas desde un canal acreditado pasan por el lector estructurado normal. Del resto se actualizan el título y la huella de la página para revisión. Una propuesta puede cerrarse cuando una fuente ordinaria verifica inequívocamente su ficha.
- Las altas del formulario y de `submit.py` y los borradores del modelo quedan separados del catálogo activo. La [CLI de revisión](OPERACION-OSIX.md) registra el responsable y la decisión.

## Evidencia y cobertura

`documents` guarda los textos privados por SHA-256. `evidence` enlaza campo, valor, URL, instante y cita literal o selector estructurado. Las revisiones de verificación enlazan sus pruebas mediante `revision_evidence`. El catálogo público enumera fuentes y campos. Las descargas de `estilos.fetch` comprueban destino y permisos de robots y pueden reutilizar validadores HTTP en `datos/http-cache/`.

El [índice municipal](prototipo/fuentes/geografia.md) documenta los datos del INE y la desambiguación. [Territorios](prototipo/fuentes/autonomias.md) describe los límites. El resumen por código postal usa medianas del [extracto de GeoNames](https://symerio.github.io/postal-codes-data/data/geonames/ES.txt), con atribución a [GeoNames](https://www.geonames.org/) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Una referencia municipal no identifica una sede exacta.

La ausencia de resultados indica falta de fichas verificadas. Para medir altas, errores y antigüedad por colección, consultar [Seguimiento](SEGUIMIENTO.md).
