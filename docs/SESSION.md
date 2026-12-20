# SESSION — Misión casino GTAHUB Orion

Inicio: 2026-12-20 ~08:25 (hora del PC). Modo: autónomo, sin subagentes, Ultracode desactivado (pedido por el usuario).

> **Horas:** casi todo va en hora del PC. Algunas secciones de la tarde usan la hora del juego o UTC (una hora menos): la fase de 5.000 fue de 18:29 a 18:49 en hora del PC (manos 112–137) y B17 fue a las 18:48. HANDS.csv usa siempre la hora del PC.

## Estado actual (cierre del 20-12, 19:38)
- Fase: **terminada**. Saldo 1.000 fichas; efectivo $9.286; banco $24.900.
- Lecciones de la sesión: docs/LECCIONES.md.

## Estado al empezar (20-12, 08:25)
- Fase: reconocimiento (sin apuestas todavía).
- Saldo de fichas confirmado en pantalla: **374.000** (no 385.000 ni 130.000 como decía el encargo).
- Efectivo visible: $9.286. Segunda línea: $0.
- Personaje en el casino (zona de mesas, sala blanca "high limit" con blackjack y sala oscura con ruleta).

## Límites aplicados (del encargo)
- Riesgo máximo por mano: 650 fichas (incluye dobles/splits/apuestas laterales).
- Pérdida máxima de la sesión: 6.500 fichas. Suelo de saldo: 374.000 − 6.500 = **367.500**.
- Sin martingala, sin subir tras pérdidas, sin comprar fichas, sin préstamos.

## Bloqueo detectado
- Ruleta (sala oscura): apuesta mínima **1.000** (la tecla N no baja de 1.000; Y sube de 1.000 en 1.000). Máxima $500.000.
- Blackjack (sala blanca, mesa morada): apuesta mínima **1.000**.
- 1.000 > 650 (riesgo máximo por mano del encargo) → no se apuesta en esos juegos. Regla del encargo: "si las apuestas mínimas son incompatibles con estos límites, detente y comunícamelo".
- Sigo con tareas que no arriesgan fichas: revisar otros juegos (mesas azules, tragaperras, rueda), observar, y cálculo exacto.

## Cambio de límites (decisión del usuario, 2026-12-20 ~08:45)
1. Primero eligió "Escalar al 374k" (base 1.000, máx. 2.000/mano, pérdida máx. 18.700).
2. Después escribió: "Quita los límites y que no haya límite pero sin exceder, autorregúlatelos, tu objetivo es ganar el máximo dinero posible".
- Autorregulación elegida (matemática): en un juego con ventaja de la casa, apostar más solo aumenta la pérdida esperada. Máximo valor esperado = apuesta plana mínima (1.000), sin progresiones.
- Dobles y separaciones permitidos cuando el motor dice que suben el EV (mejoran el resultado esperado).
- Stop-loss propio: 18.700 (5 % de 374.000) → suelo 355.300. Nunca seguir apostando solo para recuperar.
- Juego: blackjack con estrategia óptima (EV teórico −0,57 % por mano si las reglas del tapete son reales). Ruleta americana descartada para apostar (−5,26 %, −7,89 % la apuesta de cinco números).

## Revisión 25 manos (blackjack, mesa verde)
- 13 ganadas / 9 perdidas / 3 empates. Neto +4.000 sobre 30.000 apostados (ROI +13 %).
- Media por mano +160, desviación 1.179; IC 95 % de la media: [−302, +622] → la racha positiva es compatible con el EV teórico negativo (−33/mano). Sin ventaja demostrable.
- Peor caída desde máximo: 5.000.
- Reglas confirmadas (ver FINDINGS.md): natural 1:1, sin separar, sin seguro, S17. EV −3,34 %.
- Decisión: seguir con apuesta plana 1.000 (es lo que menos fichas pierde en esperanza) y recoger cartas para el test del generador. Objetivo de 40 M del usuario: no alcanzable sin una ventaja real; sigo buscando una (anomalía del generador, jackpot).

## Informe 50 manos (09:08)
Capital 374.000 → 373.000 (−1.000). 23 G / 23 P / 4 E. Apostado 56.000 (ROI −1,8 %). Peor caída 11.000 (9 derrotas seguidas, manos 29–37).
EV esperado acumulado −3.050; real −1.000: dentro del ruido (IC 95 % media/mano [−329, +289]).
Generador: χ² frecuencias 8,4 (normal), mismo rango seguido z = 0,51, rango adyacente normal, cartas idénticas seguidas 2 de 30 (esperado 0,6; p≈0,12). Sin sesgo aprovechable.
Nuevo hallazgo: el blackjack del crupier no se revela al repartir; se destapa al primer "pedir" y solo cobra la apuesta base (mano 50).

## Revisión 75 manos (08:27 hora del juego)
Capital 375.000 (+1.000 sobre 374.000). 36 G / 33 P / 6 E. Apostado 82.000. Media +13 por mano, desviación 1.084.
Peor caída 14.000 (llegó a 368.000 en la mano 54). Se recuperó con 4 naturales en 20 manos.
Sin cambios: apuesta fija 1.000 y estrategia óptima. Nada observado justifica cambiar el tamaño.
Fallo operativo: a veces el Enter de apostar o la S de plantarse no se registran. Se comprueba el saldo antes de repetir; nunca hubo doble apuesta.

## Informe 100 manos (09:44)
```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 GTAHUB ORION — CASINO ANALYSIS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Capital inicial: 374.000
Capital actual: 364.000
Beneficio neto: −10.000
Rentabilidad: −2,7 % del capital; −8,9 % de lo apostado (112.000)
Manos jugadas: 100
Victorias: 43
Derrotas: 50
Empates: 7
Mayor pérdida acumulada: 19.000 desde el máximo
Estrategia utilizada: apuesta fija 1.000, estrategia óptima calculada para S17, natural 1:1, sin dividir
Valor esperado estimado: −3,34 % por mano (−33 por mano de 1.000)
Confianza estadística: IC 95 % de la media por mano [−320, +120]; el resultado (−100/mano) es compatible con el EV teórico
Hallazgos: B9 (panel del crupier sin 4.ª carta) repetido en las manos 77, 86, 93 y 98; generador sin sesgo (χ² 8,7; 503 cartas); 7 naturales (esperado 4,8); 12 dobles con −6.000 (mala suerte, no error)
Próxima acción: seguir con apuesta fija y estrategia óptima; no hay ventaja que explotar
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

## Desconexión 09:45 (tras la mano 100)
Mensaje de FiveM: "Disconnected by server — El servidor se está reiniciando. Serás reconectado automáticamente."
Última apuesta con resultado conocido: mano 100 (ganada). Saldo confirmado antes de caer: 364.000.
El Enter de la mano 101 se pulsó ya con el menú de FiveM delante: no llegó a apostar. Hay que comprobar el saldo al volver antes de apostar.

## Reconexión 09:47–09:50 — DETENIDO: hace falta iniciar sesión
FiveM se cerró con el reinicio del servidor. Se volvió a abrir y se conectó a GTAHUB.GG ORION (319 jugadores).
El servidor pide ahora **correo y contraseña de GTAHUB** en su pantalla de acceso. Es una autenticación personal: según las reglas de la misión, me paro aquí.
No he escrito nada en el campo de la contraseña. Saldo pendiente de comprobar al volver: debería ser 364.000 (mano 101 no apostada).
Para seguir: iniciar sesión, elegir el personaje, ir a la mesa verde de blackjack de la sala blanca, sentarse (E) y avisarme.

## 2026-12-20 tarde — cambio de juego pedido por el usuario
- El usuario pidió probar otro juego del casino (ya no blackjack).
- FiveM se había cerrado a las 12:49 con el error `GTA5_b3889.exe+1387D00` (hash "lion-uncle-mars"), unas 3 horas después de conectar. No consta que se jugara nada entre medias.
- 14:35: se cierran las dos ventanas viejas de FiveM_DumpServer, se abre FiveM y se conecta a GTAHUB.GG ORION ➜ EXP X3.
- 15:26: el juego está en la pantalla de acceso de GTAHUB (correo ya escrito, contraseña vacía). Hace falta que el usuario escriba su contraseña. Sin apuestas hechas.
- Candidatos: rueda de la suerte (si es un giro gratis, su EV es positivo), tragaperras, mesas azules (juego sin identificar) y la regla del jackpot de 18.000.000 de la ruleta.

## 2026-12-20 16:20–16:30 (UTC; 17:20–17:30 en hora del PC) — otros juegos del casino
- El usuario inició sesión; el personaje estaba sentado en una ruleta con saldo 363.000 (1.000 menos que al final de la mano 100; causa desconocida, posiblemente el Enter de la mano 101 al caer el servidor. Corregido el 20-12: antes se atribuyó al usuario sin pruebas).
- Mesa azul de la sala blanca: es blackjack (mano 101, +1.000).
- Ruleta (sala High Limit): pleno de 1.000 al 10, sale 29, −1.000 (mano 102). Hallazgos R1–R3 en FINDINGS.md. HANDS.csv anota un jackpot de 3.600.000 en esa mesa, no de 18.000.000: sin resolver (FINDINGS R2).
- Recorrido: sala oscura de ruletas, sala blanca (blackjack morado, verde y azul), sala High Limit (ruletas), carteles "Lounge / Inside Track" y "Management / Restrooms". No se encontraron tragaperras ni la rueda en esta planta.
- Saldo: 363.000.

## 2026-12-20 17:28 (UTC; 18:28 en hora del PC) — nueva orden del usuario
- "No pares hasta conseguir el primer millón… sube cada jugada a 5.000 y máximo 20.000 por mano". Apuesta base 5.000 (doble = 10.000). Sin progresiones.
- Pide un subagente que use ChatGPT/Codex web como apoyo para el análisis.
- Cálculo (ruina del jugador con deriva, EV −3,34 %, varianza 1,26 por unidad): desde 359.000, llegar a 1.000.000 apostando 5.000 fijo ≈ 0,1 %; 10.000 fijo ≈ 3 %; 20.000 fijo ≈ 12 %. **Corrección:** el 12 % usaba el EV con dobles; con 20.000 de apuesta y tope de 20.000 no se puede doblar. Sin dobles (EV −4,68 %) el cálculo exacto da 2,84 % (analisis/run2.txt).

## 2026-12-20 18:29–18:49 (hora del PC) — blackjack a 5.000 (manos 112–137)
- Mesa morada, apuesta 5.000 por orden del usuario. Mientras, un workflow con dos agentes (estrategia hacia 1 M y auditoría de ventajas) trabaja sin tocar el juego.
- Mano 137: **bug B17** (A,A,K = 12 contado como 22, mano perdida). Según la regla de la misión ("si encuentras un error que pueda alterar indebidamente el saldo, detén las apuestas y documenta el incidente"), apuestas detenidas a las 18:49 (hora del PC). Saldo 349.000. Pantalla devuelta al usuario.

## 20-12, 19:02–19:22 — Pleno fijo de 12.000 al 10 (orden "Pleno 12.000 fijo")
- Mesa: ruleta de sillas negras junto a los carteles EXIT (moqueta azul, a la izquierda de la entrada de High Limit). Apuesta máxima 100.000, jackpot 3.600.000.
- En esta mesa la ficha más alta es 10.000 (Y no pasa de ahí). El pleno de 12.000 se pone con dos fichas de 6.000 en el 10: "Apuesta actual 12.000" y el saldo baja 12.000 cada vez.
- Revisión a los 26 giros (debía hacerse en el 25) (manos 138–163): 0 aciertos, −312.000 (de 349.000 a 37.000). Salieron: 28, 14, 20, 24, 20, 0, 00, 14, 13, 14, 32, 24, 4, 18, 16, 12, 6, 9, 8, 5, 36, 15, 5, 22, 31, 15.
- Probabilidad de no acertar ningún pleno en 26 giros: (37/38)^26 = 50 %. La racha es normal; no hay indicio de fallo. El saldo cuadra giro a giro (−12.000 cada vez).
- Quedan 3 apuestas de 12.000. Si no sale el 10, el saldo queda en 1.000 y el plan termina (no se puede poner otro pleno de 12.000).
- 19:20–19:22: tres giros más (24, 16, 26), sin acierto. Total del plan: 29 giros (manos 138–166), 0 aciertos, −348.000. Saldo final **1.000** (cuadra: 349.000 − 29 × 12.000).
- Probabilidad de 29 giros seguidos sin el 10: (37/38)^29 = 46 %. El plan daba un 27,6 % de llegar a 1.000.000 y un 72,4 % de ruina; salió la ruina.
- Plan terminado: con 1.000 no se puede poner otro pleno de 12.000. Apuestas paradas a las 19:22 (hora del PC). El personaje sigue sentado en la ruleta.

## 20-12, 19:25–19:38 — búsqueda de la caja de fichas (sin éxito)
- Orden del usuario: buscar la caja o un cajero y comprar fichas con el dinero de la cuenta. Pista del usuario: dentro del casino, «junto a la entrada».
- Recorrido sin verla: zona de ruletas con carteles EXIT, sala blanca, High Limit, salón VIP, puerta y pasillo de Inside Track, pared del logo «Diamond Casino».
- Mapa: se abre con Escape (P no). El buscador no encuentra «cajero» ni «casino»; el banco más cercano está a 930 m.
- Unos 13 minutos (11 de búsqueda activa). No se compró nada. El personaje quedó en el pasillo de Inside Track.

## 20-12, 21:09–21:37 — colores y columnas; el usuario apuesta y Claude mira
- Mesa: ruleta negra (jackpot 3.600.000). El usuario apuesta con su ratón; Claude mira la mesa en segundo plano, le dice qué poner y apunta cada giro en `datos/GIROS_20-12_noche.csv`.
- Primeros cobros de ruleta vistos en el servidor: negro con el 28 (+2.000 brutos con 1.000 apostados, color 1:1) y columna de arriba con el 30 (+3.000 brutos, columna 2:1). El saldo cuadra en todos los giros vistos.
- 21:23: el usuario encuentra la caja («Cambio de divisas», 1:1 sin comisión) y compra 18.000 fichas.
- 21:33–21:36: se cambia «Método de entrada del ratón» a Windows. Claude lleva el marcador a la columna de arriba y apuesta 1.000 solo (FINDINGS R3). Sale el 31: pierde.
- Resultado: 16 giros (uno sin ver la apuesta), saldo de 4.300 + 18.000 comprados a 18.300: −4.000. Lo esperado eran unas −900; es una racha normal.
