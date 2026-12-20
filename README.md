# GTAHUB Casino Lab

![estado](https://img.shields.io/badge/estado-fase%202%3A%20algoritmos-7C3AED)
![python](https://img.shields.io/badge/python-3.11%2B-7C3AED)
![licencia](https://img.shields.io/badge/licencia-MIT-7C3AED)
![fichas](https://img.shields.io/badge/fichas-virtuales%20(IC)-5B21B6)

Laboratorio matemático del casino del servidor de rol **GTAHUB Orion** (FiveM). Es un análisis independiente hecho jugando, solo con lo que se ve en pantalla. No toca el cliente, la memoria del juego, el tráfico de red ni el código del servidor.

**Objetivo del proyecto:** encontrar una forma real de ganar fichas en el casino o demostrar que no existe. Las fichas son virtuales (dentro del juego) y no tienen valor real.

> **Conclusión hasta hoy.** Todos los juegos tienen EV negativo: blackjack −3,34 % por mano y ruleta americana −5,26 %. Ningún sistema de apuestas (martingala, D'Alembert, Fibonacci…) cambia eso. Solo hay tres caminos posibles para ganar a largo plazo: un generador predecible o sesgado, un fallo del juego a favor del jugador, o un jackpot lo bastante grande. El repositorio estudia los tres.

## Resultados de la primera sesión (19–20 dic 2026)

| Dato | Valor |
|---|---|
| Manos registradas | 166 (136 de blackjack, 30 de ruleta) |
| Saldo | 374.000 → 1.000 fichas |
| Blackjack | −23.000 en 259.000 apostadas (dentro de lo esperado) |
| Ruleta | −349.000; el plan de pleno fijo de 12.000 al 10 falló 29 giros seguidos (46 % de probabilidad) |
| Fallos del juego | B17: con el par inicial A,A, una carta de valor 10 se cuenta como 22 y la mano se da por perdida |
| Generador | Sin sesgo detectable en 503 cartas (χ², rachas, correlaciones; corrección de Holm) |

Detalle de cada mano en [datos/HANDS.csv](datos/HANDS.csv). Errores de la sesión y reglas para no repetirlos en [docs/LECCIONES.md](docs/LECCIONES.md).

## Reglas reales del juego (comprobadas jugando)

| Regla | Lo que dice el tapete | Lo que pasa |
|---|---|---|
| Pago del blackjack natural | 3:2 | **1:1** |
| Separar pares | sí | **no existe** |
| Seguro | 2:1 | **no se ofrece** |
| Crupier con 17 blando | se planta | se planta (S17) |
| Barajas | — | infinitas (cartas repetidas en una mano): contar cartas no sirve |
| Ruleta | — | americana (0 y 00), 38 casillas, pleno 35:1 |

Con estas reglas el EV del blackjack es **−3,34 %** por mano con estrategia óptima (con las del tapete sería −0,57 %).

## Estructura

```
casino.py          motor exacto de blackjack (EV, estrategia, probabilidades) y registro de manos
datos/             HANDS.csv (todas las manos), CARDS.csv (cartas vistas), STATISTICS.json
docs/              FINDINGS (fallos), STRATEGY, ESTRATEGIA_1M, PROBABILIDADES, SESSION, RECOVERY, LECCIONES
analisis/          auditoría de ventajas, test del generador, cadenas de Markov hacia una meta, Monte Carlo
evidencias/        capturas del fallo B17
```

## Uso

```bash
pip install -r requirements.txt
python casino.py test                 # autotest del motor
python casino.py chart                # tabla de estrategia con las reglas de GTAHUB
python casino.py bj A,7 9             # mejor jugada: A,7 contra un 9
python casino.py log k=v ...          # añadir una mano a datos/HANDS.csv
python analisis/rng_check.py          # test del generador de cartas
python analisis/edge_audit.py         # auditoría completa de ventajas
python analisis/check.py              # probabilidad de llegar a 1.000.000 con cada plan
```

En Windows, ejecuta Python con `PYTHONIOENCODING=utf-8`.

## Hoja de ruta

- [x] **Fase 1 — Reconocimiento y blackjack.** Reglas reales, EV exacto, 136 manos, test del generador.
- [x] **Fase 1b — Plan hacia 1.000.000.** Cadena de Markov exacta por plan; pleno fijo de 12.000 jugado y perdido.
- [ ] **Fase 2 — Algoritmos.** Estrategia óptima hacia una meta (bold play), umbral de jackpot rentable, batería de tests de aleatoriedad para la ruleta y pruebas de generadores conocidos.
- [ ] **Fase 3 — Recogida de datos.** Apuestas mínimas de 1.000 sobre 500.000 fichas de prueba, con hora exacta de cada giro, para intentar deducir el generador.
- [ ] **Fase 4 — Informe.** Si aparece una ventaja, medirla con un test previo y fijo; si no, cerrar con la prueba de que no la hay.

## Aviso

Proyecto de análisis sobre fichas virtuales de un servidor de rol. No es un sistema para ganar dinero real ni una recomendación de apuestas. Las apuestas con dinero real tienen siempre ventaja para la casa.
