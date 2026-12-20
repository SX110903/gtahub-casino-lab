# FINDINGS — Hallazgos y anomalías (GTAHUB Orion, casino)

Todo lo de aquí sale de lo visto en pantalla; nada del código del servidor.

## Blackjack (mesas de la sala blanca, mesa verde usada)
| # | Hallazgo | Evidencia | Impacto |
|---|---|---|---|
| B1 | **El blackjack natural paga 1:1, no 3:2** aunque el tapete dice "Blackjack pays 3 to 2". | Mano 4: K+A, saldo 375.000 → 377.000 (+1.000 neto, debería ser +1.500). | Sube la ventaja de la casa ~2,3 puntos. Incoherente con el tapete. |
| B2 | **El natural no se resuelve**: con A+K el juego ofrece "Pedir carta / Plantarse / Doblar" y el crupier juega su mano. | Mano 4. | Un jugador despistado puede pedir sobre 21. Fallo de lógica. |
| B3 | **No existe separar parejas** (ni con 4,4 ni con 2,2). | Manos 14 y 19: solo pedir/plantarse/doblar. | +~0,5 puntos de ventaja para la casa. |
| B4 | **No hay seguro ni rendición**, aunque el tapete dice "Insurance pays 2 to 1". | Manos 10, 15 (As del crupier). | Tapete engañoso (el seguro es malo para el jugador de todos modos). |
| B5 | Crupier **se planta en 17 blando** (S17). | Mano 11: A,6 se planta. | Coherente con el tapete. |
| B6 | Doblar: una sola carta, pago correcto 1:1 sobre 2.000. | Manos 1, 18, 21. | OK. |
| B7 | Empate devuelve la apuesta. | Manos 1, 11, 13. | OK. |
| B8 | Si se agota el tiempo de 30 s, el juego **planta automáticamente**. | Mano 3 (iba a doblar 9 vs 4). | Razonable, pero sin aviso. |
| B9 | **Panel del crupier dibuja solo 3 cartas** (casos: manos 9, 17, 77, 86, 93, 98, 106, 107, 116 y 129; la 46 es posible, sin confirmar; las 119 y 121 se marcaron por error y cuadran) a veces cuando tiene 4 (el total sí cuenta la 4.ª). | Manos 9 y 17 (3,4,3 = "21"; 7,2,4 = "23"). En la mano 26 sí dibujó 4. | Fallo visual: el jugador no ve la carta que le gana. | Repetido en la mano 77 (marca 19, dibuja 3+5+6) y en la 86 (marca 26, dibuja 5+5+6) y en la 93 (marca 19, dibuja A+3+A) y en la 98 (marca 25, dibuja 7+2+6). Siempre falta la 4.ª carta: el panel solo dibuja 3 cartas del crupier cuando roba una 4.ª muy rápido.
| B10 | Cartas repetidas en una misma mano (K♠ dos veces, 4♠ dos veces) → baraja infinita o varias barajas; **no se puede contar cartas**. | Manos 12, 14. | Normal si es intencionado. |
| B11 | ~~Racha rara: cinco 2 seguidos (1 entre 371.293)~~ → **descartado**. Esa cifra es la de una secuencia concreta elegida después de verla. La probabilidad de ver una racha así en algún punto de 127 manos es ≈ 1 entre 334 (analisis/edge_audit_out.txt). Compatible con azar. | Mano 19. | Ninguno. |
| B15 | **Mesas azules de la sala blanca = blackjack** con la misma interfaz (pedir/plantarse/doblar, sin separar). | Mano 101: 6,6 contra 6, el crupier se pasa, cobra +2.000 (apuesta + premio). | — |
| B17 | **Dos ases mal contados: el jugador pierde manos que no ha perdido.** Mano 137 (20-12, 18:48): A,A contra 8. El panel marca 12, correcto. Pido carta, sale K y el panel marca **22** en rojo: "Te pasaste de 21. Perdiste −5.000". El total real es 12 (1+1+10). Parece que al pasarse solo resta 10 una vez, aunque haya dos ases contados como 11. **Alcance confirmado: solo el par inicial A,A seguido de una carta de valor 10** (mano 137). No afecta a toda mano con dos ases: en la mano 6 (5,K +A +A) el juego dejó plantarse con 17, y en la 41 (9,5 +A +A) dejó pedir otra carta; con el fallo general las dos se habrían dado por pasadas (27 y 26). Hipótesis: el fallo está en cómo se guarda el total blando del par inicial A,A (12 con un as "ya reducido"). Si el crupier usa la misma función, también se pasaría de más con A,A inicial, a favor del jugador; no hay datos que lo confirmen. La mano 93 (crupier 3,A,A, marcado 19 con 3 cartas, ver B9) no lo confirma ni lo descarta. Prueba barata: repetir A,A y pedir carta cuando toque, ya avisados. | Mano 137; capturas ../evidencias/B17_mano137_AA_marca_12.jpg, B17_mano137_AAK_marca_22.jpg, B17_mano137_aviso_te_pasaste.jpg. | **Alto**: cambia el saldo de forma indebida. Arreglo: contar los ases restando 10 por cada as mientras el total pase de 21 (bucle, no un `if`). Apuestas detenidas por la regla de la misión. |
| B16 | ~~Aviso con importe distinto del real~~ → **descartado**: la cifra del aviso es un contador animado. En la mano 110 el texto dice "Ganaste 2000" y la cifra marca "+1.870" a la vez; los "−1.909" (mano 105) y "−982" (ruleta) eran capturas a medio contar. El saldo siempre cuadró. | Manos 102, 105, 108, 110. | Ninguno. |
| B12 | Apuesta mínima 1.000, sube en pasos de 1.000 (N/Y). Sin cola ni otros jugadores en la mesa. | — | — |
| B13 | **Blackjack del crupier se destapa tarde**: con 10 arriba y A oculta, el juego deja actuar al jugador y lo revela al pulsar "pedir" (la carta pedida no llega). Cobró solo 1.000. | Mano 50. | Equivale a "peek" en resultado, pero confunde. No se probó qué pasa si se dobla. |
| B14 | Natural 1:1 confirmado 3 veces. | Manos 4, 38, 44. | Ver B1. |

### EV teórico con las reglas observadas
Estrategia óptima, baraja infinita, S17, natural 1:1, doblar con 2 cartas, sin separar, sin seguro, sin rendición:
**−3,34 % por mano** (≈ −33 fichas por mano de 1.000). Con las reglas que promete el tapete (3:2, separar) sería −0,57 %.

### Test del generador (actualizado cada 25 manos)
- 25 manos / 134 cartas: frecuencia por rango chi² = 19,7 (crítico 5 % = 16,9; pocos dieces: 32 vs 41 esperados). Sesgo posible pero con muestra pequeña y con cartas del crupier sin ver; no concluyente. **Corrección:** a las 50 manos el χ² bajó a 8,4 (normal); el 19,7 era ruido de muestra pequeña, sesgada además por las cartas del crupier sin ver.
- Mismo rango seguido dentro de una mano: 12 vs 10,2 esperado (z = 0,64): sin evidencia de "cartas pegajosas".

### Test del generador a 50 manos (252 cartas)
χ² frecuencias = 8,4 (normal). Mismo rango seguido 23 vs 20,9 (z = 0,51). Rango adyacente 43 vs 42,5. Cartas idénticas (rango+palo) seguidas 2 de 30 pares con palo (esperado 0,58). **Sin sesgo detectable.** Las rachas raras (cinco 2, 9 derrotas) son compatibles con azar en esta muestra.

## Ruleta (sala oscura)

Horas de esta sección en hora del PC. R1–R3 se anotaron con la hora UTC de las herramientas (16:27, 16:55, 16:57 y 17:00), una hora menos; aquí van convertidas. Cuadra con HANDS.csv, que anota la mano 102 a las 17:30.

- Americana: 0 y 00 (38 casillas). Todas las apuestas −5,26 %, la de cinco números −7,89 %, con los pagos de la ruleta americana (35:1 el pleno), comprobados el 20-12 por la noche para el color (1:1) y la columna (2:1); el pleno y el caballo siguen sin verse cobrar.
- Mínimo 1.000, máximo 500.000. Jackpot visible de 18.000.000 (regla de cómo se gana: desconocida).
- Historial mostrado al sentarse: 2, 4, 10, 1, 34, 34.
- **R1 — (descartado, ver B16: contador animado)** El aviso de pérdida no cuadra con el saldo (20-12, 17:27): pleno de 1.000 al 10, sale 29. El aviso dice "Has perdido tu apuesta… −982", pero el saldo baja de 364.000 a 363.000 (−1.000). Faltan 18 (1,8 %). Puede ser la parte que va al jackpot, sin explicar en el aviso, o un fallo de texto.
- **R2 — Jackpot por mesa**: a las 17:55, las ruletas de sillas blancas de la sala High Limit marcan 18.000.000 y las de sillas negras 3.600.000. Cada tipo de mesa tiene su propio jackpot. Sigue sin saberse cómo se gana. **Duda sin resolver:** HANDS.csv anota la mano 102 en la mesa «high-limit-2» con un jackpot de 3.600.000, no de 18.000.000. Puede que fuera otra mesa o que el cartel se leyera en otro momento. Hay dos lecturas y no se sabe cuál es la buena.
- **R3 — Control del marcador de fichas con ratón automático**: el marcador es el cursor interno del juego y empieza en el centro de la mesa (caballo 2/5). Cada evento de ratón enviado por la herramienta lo mueve siempre en diagonal abajo a la derecha (~42 px), sea cual sea la dirección. Además, un clic con el marcador debajo del panel "Actualizar apuesta" no coloca la ficha (se probó en 2nd 12 y en rojo/negro). Un jugador con ratón real no tiene este problema; afecta solo a la prueba automática. Pero el panel tapa 1st 12, 2nd 12, 1-18, EVEN y RED: si el clic sobre el panel tampoco funciona con ratón real, esas apuestas son difíciles de hacer.
- Al acabar cada giro, y al sentarse, el marcador vuelve al centro de la mesa (caballo 2/5).
- 17:57: con movimientos de ratón relativos (SendInput, como un ratón físico) pasa lo mismo: cada evento mueve el marcador en diagonal unos 41 px, sea cual sea la dirección o el tamaño. Desde el centro solo se llega a: caballo 7/8 (1 paso), pleno al 10 (2), segunda docena (3, bajo el panel), borde rojo/negro (4, bajo el panel). Con el marcador en el negro, pegado al panel, el clic no coloca ficha. **No se puede apostar a rojo/negro con entrada automática.** 18:00: tampoco a columna ("2 to 1", a la derecha del tapete): la diagonal se sale por abajo antes de llegar. Las flechas del teclado no mueven el marcador. Probado moviendo el cursor arriba a la izquierda y arriba a la derecha: el marcador baja en diagonal igualmente.
- **20-12, 21:36 — arreglo de R3:** en los ajustes de GTA (menú de pausa de GTA → Ajustes → Ratón/teclado), «Método de entrada del ratón» = **Windows**. Con eso el marcador sigue al ratón automático. El juego devuelve el cursor al centro de la pantalla en cada fotograma, así que cada movimiento cuenta como un desplazamiento desde el centro: unos 300 px a la derecha mueven el marcador 1,3 casillas. Se llevó el marcador a la columna de arriba (3…36) y se apostó con botón abajo y arriba sin mover el ratón: «Apuesta actual 1.000», saldo −1.000. Con «Entrada simple» pasaba lo descrito arriba. El negro no se ha probado aún.
 E abre un menú radial (Jugar 1 / Jugar 2 / Cerrar); flecha izquierda + Enter elige Jugar.
