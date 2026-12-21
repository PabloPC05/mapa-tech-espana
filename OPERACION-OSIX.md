# Operación opcional para el equipo de OSIX

Este documento describe cómo mantener el catálogo si OSIX decide alojarlo. No configura servidores ni envía avisos.

1. Preparar Python, curl y las dependencias de `requirements.txt` en un entorno virtual. Conservar `datos/` en disco persistente y respaldar SQLite antes de migrar.
2. Definir `OSIX_PUBLIC_URL` con el origen HTTPS definitivo. Ejecutar `.venv/bin/python prototipo/fuentes/actualizar.py --full` desde la raíz y revisar `prototipo/fuentes/informe.json`.
3. Si se usa systemd, crear un servicio de tipo `oneshot` con el directorio de trabajo del repositorio y las rutas absolutas del intérprete y de `actualizar.py --tick`. Un temporizador con `OnCalendar=*-*-* *:00,30:00` y `Persistent=true` lo ejecutaría cada media hora. El proceso decide cuándo corresponde el rastreo completo, normalmente cada 12 horas.
4. Comprobar la salida con `.venv/bin/python prototipo/fuentes/auditar.py`. Publicar solo los recursos públicos del prototipo y excluir `fuentes/`, la base de datos, informes y credenciales.
5. Tras 48 horas, comparar la última ejecución correcta, los errores repetidos, las lecturas parciales y el recuento por origen. Una fuente vacía puede carecer de próximas citas. Verificarlo antes de retirar datos.

Las alertas son incidencias del rastreo, por ejemplo tres lecturas incompletas consecutivas. Se pueden consultar localmente en el informe. Para avisar a alguien habría que definir expresamente `OSIX_ALERT_HOOK` con la ruta de un ejecutable del equipo que reciba la lista JSON por entrada estándar. Dejar la variable sin definir para trabajar sin avisos externos.

## Transición al catálogo estudiantil · Fase 1

La versión 2 de SQLite requiere SQLite 3.31 o posterior con JSON. `db.py` usa las instrucciones de `legacy.sql` y `schema.sql`. Antes de modificar una base anterior crea una copia consistente de nombre `datos/agenda-v0-*.sqlite3`. Reservar espacio para ambas bases y el diario. Proteger `datos/` y excluirlo del sitio público y de Git.

1. Detener los procesos escritores antes de una intervención manual. Ejecutar `.venv/bin/python prototipo/fuentes/actualizar.py --seed` bajo el bloqueo del actualizador. Una segunda ejecución conserva la versión y los identificadores.
2. Verificar `PRAGMA user_version` igual a 2, `PRAGMA integrity_check` igual a ok y `PRAGMA foreign_key_check` sin filas. Comparar IDs y recuentos de eventos, revisiones y enlaces de fuente con la copia. Consultar el campo `estudiantil` de `informe.json`. Un registro antiguo verificado por HTTP necesita evidencia estudiantil.
3. En esta fase los conectores generalistas están desactivados. Los ciclos de actualización conservan la última agenda publicada de ámbito anterior. La primera sustitución requiere revisión explícita de diferencias y se realizará en una fase posterior. Un ciclo sin lotes no registra un rastreo completo satisfactorio.
4. Si hay que volver atrás, detener los escritores, conservar por separado la base actual y sus diarios y restaurar la copia con la API de respaldo de SQLite a un archivo nuevo. Validar integridad, versión e IDs antes de sustituir la base con el servicio detenido. Volver también a la revisión anterior del código para evitar una nueva migración automática.

Para reproducir la CI con Python 3.12, instalar `requirements-ci.txt`, ejecutar `python -m unittest discover -s prototipo/fuentes` y después `python prototipo/fuentes/auditar.py`. Las pruebas de migración usan bases temporales. CairoSVG necesita la biblioteca de sistema Cairo.

## Formulario de la portada local

El servidor de desarrollo recibe JSON en `POST /api/contacto`. El único destino es `action@osix.tech`. La respuesta 204 significa que el servidor SMTP aceptó el mensaje. Sin configuración devuelve 503 y conserva los datos en el formulario del navegador.

Para habilitarlo, definir en el entorno del proceso de `servidor.py` las variables `OSIX_SMTP_HOST`, `OSIX_SMTP_FROM` (remitente autorizado por el proveedor), `OSIX_SMTP_PORT` (465 usa TLS directo, 587 usa STARTTLS) y, si el servidor requiere autenticación, `OSIX_SMTP_USER` y `OSIX_SMTP_PASSWORD`. Reiniciar el proceso después del cambio. Mantener las credenciales fuera del repositorio y de la carpeta pública. El formulario permite el mismo puerto de localhost o 127.0.0.1 y el origen exacto definido en `OSIX_PUBLIC_URL`. El límite de 10 segundos se aplica por IP de conexión. Tras un proxy se comparte su IP. No se confía en cabeceras reenviadas. Un error SMTP libera la reserva.
