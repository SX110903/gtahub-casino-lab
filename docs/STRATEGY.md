# STRATEGY — Estrategias estudiadas

## Blackjack (juego elegido)
Motor exacto en `casino.py` (baraja infinita: cada carta independiente; se comprobará si hay zapato observable).
Reglas reales comprobadas jugando (el tapete promete otras):
| Regla | Tapete | Real | Prueba |
|---|---|---|---|
| Pago blackjack natural | 3:2 | **1:1** | manos 4, 38, 44, 56, 68, 73, 75 |
| Crupier con 17 blando | se planta | se planta (S17) | manos 11, 89 |
| Blackjack del crupier | — | se destapa en la primera acción del jugador; al pedir carta cobró solo la apuesta base. **Sin probar: qué pasa si se dobla contra un blackjack oculto** (si se pierde el doble, el EV baja de −3,34 % a −3,42 %) | mano 50 (supuesta en el motor: `peek=True`) |
| Doblar | — | sí, solo con 2 cartas | manos 29, 53, 79, 87, 89, 91, 97 |
| Separar pares | — | **no existe** | mano 14 |
| Seguro | 2:1 | **no se ofrece** | manos 96 (As visible) y otras |
| Rendición | — | no | — |
| Barajas | — | infinitas o varias (cartas repetidas en una mano) | manos 41, 47, 69 |

EV con estas reglas y estrategia óptima: **−3,34 % por mano** (−33 fichas por mano de 1.000). Con las reglas del tapete sería −0,57 %.
Los pares se juegan como totales duros, porque no se puede separar.
Tabla de estrategia: `python casino.py chart`. Decisión de una mano: `python casino.py bj A,7 9`.

Probabilidades de cada resultado, por carta del crupier y por mano inicial: ver PROBABILIDADES.md.

Datos de desarrollo vs. prueba: las manos 1–50 se usan para confirmar reglas (desarrollo); a partir de la 51 la estrategia queda congelada y se mide (prueba).

## Ruleta (se jugó el plan del pleno fijo de 12.000: manos 138–166, ver docs/SESSION.md)
Americana (0 y 00, 38 casillas): todas las apuestas −5,26 %, la de cinco números −7,89 %, con los pagos supuestos (color 1:1 y columna 2:1 vistos el 20-12; 35:1 el pleno y 17:1 el caballo, supuestos). Ningún sistema de apuestas cambia eso (martingala, D'Alembert, etc. solo redistribuyen el riesgo). El jackpot de 18.000.000 podría cambiarlo: falta saber cómo se gana.
- Plan para llegar a 1.000.000 (probabilidades de cada apuesta, auditoría de ventajas): ver ESTRATEGIA_1M.md.
