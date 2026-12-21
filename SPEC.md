# Especificación — Mapa Tech España (OSIX Action)

- **Estado:** Borrador v0.1 (2026-12-21)
- **Promotor:** OSIX Action (rama comunitaria de OSIX Tech, `osix.tech` / `action.osix.tech`)
- **Formato:** Aplicación web interactiva (no imagen estática)

---

## 1. Objetivos y condiciones obligatorias

El proyecto debe cumplir simultáneamente tres condiciones:

1. **Estéticamente chulo:** identidad visual propia, memorable y coherente con el lenguaje gráfico monocromo en blanco y negro de OSIX.
2. **Autocompletable / autoactualizable:** no depender de mantenimiento manual artesanal; el catálogo se alimenta, deduplica y refresca de forma periódica con verificación.
3. **El más completo de España:** cobertura exhaustiva y estructurada de todo el territorio (península, Baleares, Canarias, Ceuta y Melilla), evitando el sesgo habitual de listar solo hubs grandes.

---

## 2. Alcance funcional: dos mapas / vistas principales

Dos dominios diferenciados que comparten motor cartográfico, sistema de diseño y barra de filtros:

### 2.1 Eventos y Organizaciones Tech
- **Organizaciones:** comunidades locales (GDG, Python España, Rust, asociaciones universitarias, clubes tech), organizadores de hackathones y congresos, clústeres TIC y espacios con agenda técnica recurrente.
- **Eventos:** conferencias, hackathones, meetups, talleres y jornadas técnicas.
- **Relación:** un evento pertenece opcionalmente a una o varias organizaciones y a una sede física (o modalidad online/híbrida con ámbito territorial).
- **Dimensión temporal:** próximos eventos, en curso, pasados/recurrentes (ediciones anuales) y convocatorias abiertas (CFP, inscripciones, patrocinios).

### 2.2 Empresas Tech
- **Cobertura:** empresas de producto, startups, consultoras de software/IA/datos, integradoras tecnológicas, centros de I+D y spin-offs con sede u oficina en España.
- **Sedes múltiples:** una empresa puede tener varias oficinas en distintas ciudades sin duplicar la entidad principal.
- **Metadatos clave:** sector/vertical, tamaño aproximado, modelo (producto, consultoría/servicios, I+D), modalidad de trabajo (presencial, híbrido, remoto España), stack o especialidad, web, fuente y fecha de última verificación.

---

## 3. Dirección artística y sistema visual

### Concepto: Tinta / Xilografía (Toner) × Mapa de GTA V × Identidad OSIX

1. **Tinta y grabado de alto contraste (Stamen Toner / xilografía):**
   - Dicotomía radical negro tinta (`#000000`) y papel blanco (`#ffffff`) con grises mínimos para jerarquía secundaria.
   - Masas de agua con alto contraste (negro sólido o trama grabada/achurada en zoom nacional) para recortar la silueta de la península y las islas al instante.
   - Textura sutil opcional de grano/grabado en agua o relieve, sin penalizar legibilidad ni rendimiento a 60 fps.
2. **Mapa de GTA V (claridad táctica en blanco y negro):**
   - Niveles de zoom limpios: de lejos, silueta y grandes arterias/hubs; al acercar, entramado viario nítido en contraste blanco/negro/gris plano y manzanas simplificadas sin ruido de POIs comerciales irrelevantes.
   - Marcadores tipo *blip* vectorial geométrico: formas simples diferenciables por categoría (círculo, cuadrado, rombo, triángulo, cruz) con relleno sólido y contorno grueso invertido (`stroke` blanco sobre negro o negro sobre blanco) para leerse sobre cualquier calle.
   - Sensación de mapa interactivo táctico: zoom fluido, foco rápido al seleccionar ficha, leyenda lateral plegable y coordenadas visibles en HUD.
3. **Tokens de diseño oficiales de OSIX (`OSIX-Tech/landing`):**
   - Paleta base: `--ink: #000000`, `--ink-2: #1a1a1a`, `--paper: #ffffff`, `--surface: #f5f5f4`, `--muted: #5c5c5c`, `--muted-on-ink: #a3a3a3`, `--line: rgba(0, 0, 0, 0.1)`, `--line-strong: rgba(0, 0, 0, 0.22)`, `--line-on-ink: rgba(255, 255, 255, 0.14)`.
   - Tipografía: **Plus Jakarta Sans** para UI y títulos + **monoespaciada** para coordenadas, contadores, fechas y etiquetas técnicas.
   - Movimiento (reglas OSIX): micro-interacciones `150–250 ms` (`--t-fast: 180ms`), transiciones `300–400 ms` (`--t: 320ms`), curva `--ease-out: cubic-bezier(0.16, 1, 0.3, 1)`, sin *spring* ni *bounce*, animar solo `transform` y `opacity`, respetando `prefers-reduced-motion`.
   - Soporte opcional de **modo invertido (tinta sobre papel / papel sobre tinta)** manteniendo el monocromo estricto.

---

## 4. Arquitectura cartográfica (web interactiva)

- **Motor recomendado:** **MapLibre GL JS** sobre *vector tiles* abiertos (OpenFreeMap / Protomaps PMTiles en CDN) con un `style.json` a medida que materializa la estética Toner/Xilografía + GTA V desde vista nacional hasta nivel de calle a 60 fps.
- **Asimetría de densidad (Madrid / Barcelona vs. resto):** *zoom semántico* y *clustering* determinista con insignias monocromas de conteo a vista nacional; al acercar se despliegan calles/barrios y al clicar un clúster denso se abre un panel lateral filtrable.
- **Encuadre de Canarias (y Ceuta/Melilla):** cajetín cartográfico enmarcado en esquina inferior izquierda en vista nacional con la misma estética grabada y totalmente sincronizado con filtros y selección; al navegar hacia las islas, exploración continua normal.

---

## 5. Sistema de filtrado dual: determinista + LLM

Ambos sistemas operan sobre el mismo dataset y son **componibles** (estado sincronizado en *query params* para compartir vistas exactas).

### 5.1 Filtros deterministas
- **Comunes:** búsqueda textual exacta/fuzzy, Comunidad Autónoma, provincia, ciudad, radio / vista actual (`bbox`), estado de verificación.
- **Eventos y organizaciones:** tipo (hackathon, conferencia, meetup, comunidad, asociación), rango de fechas (próximos, recurrentes), precio (gratis / pago), modalidad (presencial / híbrido / online), temática (IA, sistemas, web, seguridad, hardware, datos...), CFP abierto.
- **Empresas:** sector/vertical, tipo (producto, consultora, startup, centro I+D), rango de plantilla, modalidad (remoto / híbrido / presencial), tecnologías/especialidades, relación con eventos (organiza o patrocina).

### 5.2 Filtro por LLM (lenguaje natural sin alucinaciones)
- **Regla estricta:** el LLM nunca inventa entidades ni coordenadas; opera únicamente sobre registros existentes del catálogo.
- **Flujo:**
  1. **Text-to-Filter:** traduce la consulta en lenguaje natural a un JSON tipado de filtros deterministas + términos semánticos.
  2. **Re-ranking híbrido opcional:** combina búsqueda BM25/vectorial sobre fichas verificadas cuando el criterio no cabe en una columna rígida, devolviendo una justificación breve por resultado.
- **Transparencia:** la UI renderiza los chips de filtros estructurados deducidos por el LLM para que el usuario pueda modificar o desactivar cualquiera en un clic.

---

## 6. Estrategia de autocompletado y cobertura total

### 6.1 Ingesta automatizada (pipelines periódicos)
- **Eventos y organizaciones:** conectores programados contra Meetup, Luma, Eventbrite, Bevy/GDG, orgs de GitHub locales, facultades/escuelas técnicas, clústeres TIC autonómicos y agendas públicas.
- **Empresas:** clústeres TIC regionales (p. ej. Clúster TIC Galicia), asociaciones tecnológicas, directorios de startups, fuentes abiertas mercantiles filtradas por CNAE tech y webs corporativas.
- **Normalización y trazabilidad:** deduplicación por dominio/CIF/nombre normalizado, geocodificación controlada (Nominatim/IGN/CartoCiudad) y registro obligatorio de `fuente` + `ultima_verificacion`.

### 6.2 Autocompletado asistido y comunidad
- **Alta rápida por URL:** pegar la URL de una empresa, organización o evento para generar automáticamente un borrador estructurado listo para validar.
- **Correcciones comunitarias:** formulario ligero o GitHub PR/Issue validado por esquema para reclamar o actualizar fichas.
- **Higiene automática:** chequeo periódico de enlaces rotos, archivado de eventos pasados (manteniendo histórico) y marcado de organizaciones inactivas.

---

## 7. Decisiones abiertas para cerrar en local

1. **Stack y backend:** Next.js/Astro + React + TS con PostgreSQL + PostGIS + pgvector (Supabase o servidor propio) vs. dataset estático/DuckDB-WASM en cliente + endpoint ligero para el filtro LLM.
2. **Vector tiles:** OpenFreeMap / Protomaps (PMTiles propios en R2/CDN) vs. proveedor gestionado (MapTiler).
3. **Polaridad por defecto:** modo claro tipo Stamen Toner (tierra blanca, agua negra/grabada) vs. modo oscuro tipo minimapa nocturno de GTA V, o conmutador directo entre ambos.
4. **Gobernanza de datos:** dataset público abierto a PRs bajo OSIX Action vs. curación interna con formulario.
5. **Dominio objetivo:** despliegue en `action.osix.tech` (o subdominio propio) y encaje con otras iniciativas de OSIX Action.
