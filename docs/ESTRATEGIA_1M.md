# Cómo llegar de 349.000 a 1.000.000 fichas

20-12-2026. Lo calcularon dos agentes en paralelo con un workflow: uno de estrategia y otro de auditoría. Comprobé sus cifras principales con un cálculo propio (`analisis/check.py`).

## Resumen

- El blackjack no sirve para esta meta. A 5.000 por mano, la probabilidad de llegar al millón es **0,057 %**. Con la mejor estrategia solo de blackjack es del 2,97 %.
- La mejor apuesta es el **pleno de ruleta**. El pleno al 10 se puede poner con entrada automática.
- Ninguna estrategia puede pasar del **34,9 %** (349.000 / 1.000.000), porque todas las apuestas pierden de media.
- Lo más probable en cualquier caso, entre un 67 % y un 74 %, es perder las 349.000.

## Opciones con el tope de 20.000 por jugada

Las horas salen de 28 s por mano de blackjack y 40 s por giro de ruleta, el ritmo que usa `lab/` (los 29 giros del pleno fijo duraron unos 20 min). La primera versión usaba 50 s por giro.

| Opción | P(llegar a 1 M) | Giros o manos | Tiempo | ¿Sube la apuesta tras perder? |
|---|---|---|---|---|
| Óptima por saldo (todas las apuestas) | 32,91 % | 23 | 15 min | Sí, en 91 saldos |
| Pleno "justo": lo que falta ÷ 35, máx. 20.000 | 32,40 % | 25 | 17 min | Sí, entre 300.000 y 999.000 |
| **Pleno 12.000 fijo** | **27,60 %** | 56 | 37 min | No |
| Caballo 7/8 20.000 fijo | 27,52 % | 40 | 27 min | No |
| Pleno 20.000 fijo | 26,15 % | 24 | 16 min | No |
| Docena o columna 20.000 fijo | 11,02 % | 226 | 2,5 h | No |
| Blackjack 20.000 sin doblar | 2,84 % | 343 | 2,7 h | No |
| Rojo o negro 20.000 fijo | 2,61 % | 307 | 3,4 h | No |
| Blackjack 10.000 (dobla a 20.000) | 2,02 % | 982 | 7,6 h | No |
| Blackjack 5.000 (lo que se jugaba) | 0,057 % | 2.084 | 16 h | No |

Sin el tope, la mejor estrategia llegaría a un 33,3 %. El tope solo cuesta unos 0,4 puntos.

**Comprobación.** Repetí el cálculo exacto por mi cuenta y salieron las mismas cifras: pleno 12.000 27,596 %, pleno 20.000 26,152 %, caballo 20.000 27,516 %, pleno "justo" 32,399 %, blackjack 5.000 0,057 % y blackjack 10.000 2,027 %. Además, el agente hizo 200.000 simulaciones por opción y todas cuadran (|z| ≤ 1,4).

**Por qué gana el pleno.** Por cada ficha que se espera perder, el pleno da mucha más varianza que el blackjack. Cuando hace falta casi triplicar el saldo con apuestas limitadas, lo que cuenta es la varianza, no una ventaja de la casa algo menor.

## La regla de la misión

La misión prohíbe "aumentar el riesgo después de una mala racha". Las dos opciones que superan el 32 % suben la apuesta tras perder en algunos saldos. Las apuestas fijas nunca lo hacen.

Si la regla se aplica en sentido estricto, la mejor opción es el **pleno fijo de 12.000** al 10. Si el usuario la levanta, la mejor opción es el pleno "justo", que añade 4,8 puntos.

## Auditoría: ¿hay alguna ventaja?

No hay ninguna ventaja demostrada, y nada de esto cambia la jugada recomendada.

- **Generador de cartas:** sin sesgo ni correlación, con 633 cartas y corrección de Holm.
- **Crupier:** cumple S17 en las 88 decisiones comprobadas. B9 es solo un fallo visual del panel.
- **Pagos:** todos cuadran. Natural a 1:1, dobles y empates correctos.
- **Pregunta abierta:** el crupier saca muy pocos blackjacks, 1 frente a 4,9 esperados (p = 0,031, que con Holm queda en 0,56). Ni con una tasa de 0 el EV pasaría de +0,64 %. Confirmarlo exigiría entre 200 y 290 manos más apuntando siempre la carta oculta.
- **Jackpot:** 18.000.000 = 36 × 500.000, justo el pago total de un pleno con la apuesta máxima. En la mesa negra, 3.600.000 = 36 × 100.000. Lo más probable es que el cartel solo muestre el premio máximo de la mesa y no sea un bote. Sin confirmar.
- **Lo que la auditoría no vio:** el bug **B17** (A,A,K contado como 22) apareció después de que el agente copiara los datos. Va en contra del jugador y no cambia el plan: con la ruleta no influye.

## Correcciones en el registro

Las hizo la auditoría:

- **Mano 116:** el saldo inicial era 349.000, no 344.000.
- **Manos 119 y 121:** no eran B9, sus cartas ya sumaban el total.
- **Palos de las cartas:** los tréboles se anotaron casi siempre como picas. Es un error al leer las cartas, no del juego.

## Archivos

Todo está en `analisis/`:

- `strat.py` y `run2.txt`: el cálculo exacto y la estrategia óptima.
- `mc.py` y `mc_run.txt`: la simulación.
- `edge_audit.py` y `edge_audit_out.txt`: la auditoría.
- `check.py`: mi comprobación.
