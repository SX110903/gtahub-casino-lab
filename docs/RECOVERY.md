# RECOVERY — Cómo retomar

## Herramientas y permisos concedidos (2026-12-20)
- computer-use: FiveM (fivem.exe), proceso del juego `fivem_b3889_gtaprocess.exe`, Rockstar Games Launcher. Control a pantalla completa aprobado. Atajos de sistema aprobados.
- Mantener PC despierto: concedido (session_idle).

## Controles verificados
- `E` interactuar / sentarse en mesa (hay que estar pegado a la silla; el aviso "E Jugar" aparece encima de la mesa).
- `Backspace` levantarse de la mesa.
- En mesa: `N` baja la apuesta, `Y` la sube (pasos de 1.000), `Enter` apuesta (blackjack), clic coloca ficha (ruleta).
- `V` cambia la cámara (cerca / media / lejos / primera persona).
- **Ratón para la cámara: NO usarlo.** Cada evento de ratón automático (absoluto o SendInput relativo) gira en diagonal hacia abajo a la derecha. Moverse con W/A/S/D y shift en pulsaciones cortas, con una captura después de cada una: S ~2,5 s da media vuelta; A o D ~2 s giran ~90°. Para enderezar la cámara, correr o sentarse y levantarse.
- **Marcador de la ruleta:** poner antes «Método de entrada del ratón» = Windows (menú de pausa de GTA → Ajustes → Ratón/teclado). Así el marcador sigue al ratón automático: cada movimiento cuenta desde el centro de la pantalla. Para apostar, botón abajo y arriba sin mover el ratón (FINDINGS R3).
- Antes de moverse, leer esta sección de Lugares y la última captura del trayecto.
- FiveM solo acepta control a pantalla completa. Si otra ventana tapa el juego, cerrar los FiveM_DumpServer viejos.

## Lugares (nombres fijos)
- **Sala blanca** (elevada, suelo de mármol, ventanales): blackjack. Mesas moradas, verdes y azules: todas son blackjack (mín. 1.000, misma interfaz).
- **Ruleta negra** (sillas negras, moqueta azul, junto a los carteles EXIT, a la izquierda de la entrada de High Limit): ruleta americana (0 y 00), máx. 100.000, ficha máxima 10.000, jackpot 3.600.000. Sentarse con E.
- **High Limit**: ruletas de sillas blancas (jackpot 18.000.000; E abre un menú: flecha izquierda + Enter = «Jugar») y blackjack de 10.000 mínimo. Sin resolver: la mano 102, anotada en «high-limit-2», marca un jackpot de 3.600.000 (otra mesa o una lectura en otro momento; ver FINDINGS R2).
- **Vestíbulo**: logo «Diamond Casino» en la pared, cartel «< INSIDE TRACK / ↑ LOUNGE / TABLE GAMES / HIGH LIMIT TABLES», mesas verdes con crupier («E jugar»).
- **Caja de fichas: menú «Cambio de divisas».** Dinero a fichas 1:1 sin comisión, y fichas a dinero. La encontró el usuario el 20-12 a las 21:23, «junto a la entrada»; el sitio exacto no se apuntó (búsqueda fallida anterior: docs/SESSION.md, 20-12, 19:25–19:38).
- Mapa: Escape (P no lo abre). El buscador no encuentra «cajero» ni «casino».

## Reconexión
- Proceso del juego: `FiveM_b3889_GTAProcess.exe`, ventana "FiveM® by Cfx.re - GTAHUB.GG ORION ➜ EXP X3".
- Lanzador: `%LOCALAPPDATA%\FiveM\FiveM.exe`. Reconectar desde el historial del menú de FiveM ("GTAHUB.GG ORION").
- Logs del cliente: `%LOCALAPPDATA%\FiveM\FiveM.app\logs\CitizenFX_log_*.log`. El recurso del casino se llama `casino`.
- Nunca repetir una apuesta cuyo resultado no se vio. Tras reconectar, comprobar el saldo antes de apostar. (El suelo de 367.500 del encargo se quitó el 20-12 por orden del usuario: no hay límite de pérdidas.)

## Tras un reinicio del servidor (visto el 20-12 a las 09:45)
1. FiveM se cierra solo con el aviso "Disconnected by server — El servidor se está reiniciando". Queda un FiveM_DumpServer con una ventana "Disconnected".
2. Abrir FiveM. En "Last connected server" pulsar **Conectar** en GTAHUB.GG ORION ➜ EXP X3.
3. Tras la carga, GTAHUB pide correo y **contraseña**. Ese paso lo hace el usuario. Claude no escribe contraseñas.
4. Después: elegir el personaje, ir al casino y a la mesa que toque (ver Lugares). Comprobar el saldo antes de apostar.
