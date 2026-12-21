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

## Catálogo estudiantil v2 · fases 2 y 3

La instalación de desarrollo ya ha cambiado de ámbito. La sección de fase 1 describe el paso anterior. Para migrar otra instalación v1, detener antes los escritores HTTP y el temporizador, copiar el árbol público y conservar la base con la API de backup de SQLite. Ejecutar `python prototipo/fuentes/migrar.py` para ensayar y revisar los recuentos. Solo tras revisar el cambio de ámbito, usar el mismo comando con `--apply`. Crea además una copia en `datos/before-student-*.sqlite3`. La excepción de ámbito solo sirve al pasar de v1 a v2. Para revertir, restaurar la base y el árbol público de la misma revisión con todos los procesos detenidos.

Para una instalación limpia de la rama v2, instalar Python 3.12, curl y las dependencias de `requirements-ci.txt`. Ejecutar `python prototipo/fuentes/actualizar.py --full` y `python prototipo/fuentes/auditar.py`. Un servidor estático necesita además un proceso para los POST de contacto, alta y confirmación. El servidor de desarrollo se limita al equipo local. No exponer el árbol del repositorio ni servir `fuentes/` o `datos/`.

Las plantillas de `ops/` suponen el usuario osix, el repositorio en `/srv/osix-action` y un archivo privado `/etc/osix-action.env`. Ajustar rutas, preparar `datos/` con permisos 0700 y permitir escritura en los dos directorios indicados. Configurar el origen HTTPS en `OSIX_PUBLIC_URL`. Después de revisar las rutas y autorizar el servidor, instalar las unidades en `/etc/systemd/system`, recargar systemd y habilitar únicamente el timer. Evitar ejecutar también el bucle del servidor local. El tick procesa hasta cinco altas, realiza una copia diaria en `datos/backups/` y conserva 14. Verificar regularmente la restauración en una base temporal. Las copias locales requieren respaldo adicional fuera del servidor.

- El rastreo completo corre cada 12 horas. Revisar `monitorizacion` y `alertas` en el informe privado. `OSIX_HEARTBEAT_URL` es un GET HTTPS opcional al terminar correctamente. `OSIX_ALERT_HOOK` es una ruta ejecutable que recibe JSON por entrada estándar cuando cambian los incidentes.
- Para proponer una fuente, usar el formulario de la portada o `python prototipo/fuentes/submit.py https://example.org/ --kind organization`. Los tipos permitidos son auto, organization, event y startup. Revisar `submissions` y `review_queue` en SQLite. El alta nunca cambia el catálogo activo. Contrastar las citas y los vínculos con el original, incorporar la fuente aprobada en `student.json` mediante PR y ejecutar un ciclo completo. La estructura de cada adaptador se muestra en ese archivo.
- Sin configuración no hay inferencia. Para Ollama local usar `OSIX_OLLAMA_MODEL`. Para una API compatible con chat completions configurar `OSIX_LLM_URL`, `OSIX_LLM_KEY` y `OSIX_LLM_MODEL`. Limitar nuevas consultas mediante `OSIX_LLM_DAILY_LIMIT` (12 por defecto). Solo habilitar proveedores autorizados para recibir texto público. Una sugerencia no acredita una ficha.
- Para la reconfirmación registrar únicamente contactos autorizados en `startup_contacts(startup_id,email,authorized_at)`. SMTP y `OSIX_SEND_CONFIRMATIONS=1` son optativos. El plazo de 30 días empieza al aceptar SMTP la invitación. La confirmación requiere POST y el servidor conserva solo el hash del token. Sin web, archivar al vencer la reconfirmación enviada sin respuesta. Sin correo autorizado, revisar a mano. No guardar secretos en Git.
