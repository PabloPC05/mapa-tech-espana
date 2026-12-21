# Impacthon Rush

Abre [index.html](index.html) en un navegador para jugar directamente. El archivo incluye el juego, los sprites, las fuentes y el audio sintetizado. Se puede copiar por separado y jugar sin conexión.

En el [mapa local](../campus.html), escribe `thony` en el buscador y pulsa Intro. Toca cinco veces a Thony. El botón de vuelta cierra la partida y conserva el punto de entrada en la portada, la ficha, el mapa o el calendario. El mapa carga el juego bajo demanda mediante [acceso.js](acceso.js). Para probar solo el desbloqueo, abre [la entrada secreta](index.html#secreto).

También puedes tocar cinco veces seguidas a Thony en la tarjeta de Impacthon de la portada o en su ficha del mapa. Entrarás directamente al menú de juego. Un toque en la tarjeta de portada abre la ficha habitual.

## Objetivo

Lleva a Thony hasta el escenario del Impacthon a 900 metros. Cada tramo de 300 metros empieza con tres vidas. Si las pierdes, puedes reintentar desde el último punto de control con las letras, los rayos y el escudo que tenías al entrar. El punto de control dura hasta cerrar la partida o empezar otra.

| Acción | Móvil | Teclado |
| --- | --- | --- |
| Cambiar de carril | Deslizar o pulsar ← y → | ← y → o A y D |
| Saltar | Deslizar hacia arriba o pulsar ↑ | ↑, W o espacio |
| Rodar | Deslizar hacia abajo o pulsar ↓ | ↓ o S |
| Pausar o continuar | Botón de pausa o Continuar | P o Escape |

Los rayos marcan una ruta segura. Cada nueve rayos sin protección se activa un escudo que absorbe un golpe. Con el escudo activo, los rayos siguen sumando al resultado. Hay 81 en total. Recoge también las cuatro letras de OSIX para conseguir la insignia dorada.

En la meta puedes descargar la insignia PNG, compartir el resultado si el navegador lo permite o abrir el Instagram de OSIX Action. El sonido empieza desactivado. El navegador guarda la preferencia, las victorias, el récord de rayos y la insignia dorada cuando permite almacenamiento local. El juego funciona también sin almacenamiento.

## Arte y pruebas

Los sprites y la paleta proceden de `components/thony/sprites.ts` en el repositorio de marca `OSIX-Tech/impacthon-web`. Las licencias de Silkscreen y Plus Jakarta Sans están incluidas en el HTML.

Para ejecutar las [pruebas locales](../../pruebas/impacthon-rush/juego.cjs) con Node.js 20 o posterior desde la raíz del proyecto:

```sh
cd pruebas/impacthon-rush
npm ci
npx playwright install chromium webkit
npm test
```

La prueba abre el acceso del mapa, comprueba controles, pausa, derrota, reintento y descarga del premio. Para verificar que el recorrido completo admite una partida sin golpes, acelera la simulación y cambia de carril con la función de movimiento del juego. Comprueba los 900 metros, las tres vidas, los 81 rayos y las cuatro letras.

Con el servidor local abierto, ejecuta `OSIX_TEST_URL=http://127.0.0.1:8753/ npm test` desde la carpeta de pruebas para comprobar además los cinco toques en portada y ficha, la apertura habitual del evento y el regreso al mapa.
