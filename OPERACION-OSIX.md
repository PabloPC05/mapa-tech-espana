# Operación opcional para el equipo de OSIX

Este documento describe cómo mantener el catálogo si OSIX decide alojarlo. No configura servidores ni envía avisos.

1. Preparar Python, curl y las dependencias de `requirements.txt` en un entorno virtual. Conservar `datos/` en disco persistente y respaldar SQLite antes de migrar.
2. Definir `OSIX_PUBLIC_URL` con el origen HTTPS definitivo. Ejecutar `.venv/bin/python prototipo/fuentes/actualizar.py --full` desde la raíz y revisar `prototipo/fuentes/informe.json`.
3. Si se usa systemd, crear un servicio de tipo `oneshot` con el directorio de trabajo del repositorio y las rutas absolutas del intérprete y de `actualizar.py --tick`. Un temporizador con `OnCalendar=*-*-* *:00,30:00` y `Persistent=true` lo ejecutaría cada media hora. El proceso decide cuándo corresponde el rastreo completo, normalmente cada 12 horas.
4. Comprobar la salida con `.venv/bin/python prototipo/fuentes/auditar.py`. Publicar solo los recursos públicos del prototipo y excluir `fuentes/`, la base de datos, informes y credenciales.
5. Tras 48 horas, comparar la última ejecución correcta, los errores repetidos, las lecturas parciales y el recuento por origen. Una fuente vacía puede carecer de próximas citas. Verificarlo antes de retirar datos.

Las alertas son incidencias del rastreo, por ejemplo tres lecturas incompletas consecutivas. Se pueden consultar localmente en el informe. Para avisar a alguien habría que definir expresamente `OSIX_ALERT_HOOK` con la ruta de un ejecutable del equipo que reciba la lista JSON por entrada estándar. Dejar la variable sin definir para trabajar sin avisos externos.

## Formulario de la portada local

El servidor de desarrollo recibe JSON en `POST /api/contacto`. El único destino es `action@osix.tech`. La respuesta 204 significa que el servidor SMTP aceptó el mensaje. Sin configuración devuelve 503 y conserva los datos en el formulario del navegador.

Para habilitarlo, definir en el entorno del proceso de `servidor.py` las variables `OSIX_SMTP_HOST`, `OSIX_SMTP_FROM` (remitente autorizado por el proveedor), `OSIX_SMTP_PORT` (465 usa TLS directo, 587 usa STARTTLS) y, si el servidor requiere autenticación, `OSIX_SMTP_USER` y `OSIX_SMTP_PASSWORD`. Reiniciar el proceso después del cambio. Mantener las credenciales fuera del repositorio y de la carpeta pública. El servidor local acepta solicitudes desde su propio puerto en localhost o 127.0.0.1.
