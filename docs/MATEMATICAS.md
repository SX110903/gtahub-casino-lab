# Matemáticas del casino: por qué no se gana y qué podría cambiarlo

Este documento explica, sin dar nada por sabido, la matemática que hay detrás del laboratorio (`lab/`). Cada cifra lleva su fuente entre corchetes: `[meta §2]` significa «sección 2 de lo que imprime `python -m lab.meta`». En Windows, ejecuta Python con `PYTHONIOENCODING=utf-8`. Las pocas cifras que no imprime ningún informe llevan la orden o la fórmula que las da.

Supuestos de todo el documento, salvo que se diga otra cosa: ruleta americana de 38 casillas con giros independientes y uniformes, y pagos 35:1 (pleno), 17:1 (caballo), etc. El 20-12 por la noche se vio pagar el color (1:1) y la columna (2:1) en GTAHUB; **el pleno 35:1 y el caballo 17:1 siguen siendo un supuesto** hasta el primer acierto. Las fichas son virtuales y no tienen valor real.

## Índice

1. [Resumen](#1-resumen)
2. [Valor esperado y varianza](#2-valor-esperado-y-varianza)
3. [Por qué ningún sistema de apuestas gana](#3-por-qué-ningún-sistema-de-apuestas-gana)
   - [3.1 Martingalas y supermartingalas](#31-martingalas-y-supermartingalas)
   - [3.2 El teorema de parada opcional](#32-el-teorema-de-parada-opcional)
   - [3.3 La identidad del total apostado](#33-la-identidad-del-total-apostado)
   - [3.4 Ejemplo: la martingala de doblar](#34-ejemplo-la-martingala-de-doblar)
   - [3.5 Kelly dice que hay que apostar 0](#35-kelly-dice-que-hay-que-apostar-0)
4. [La ruina del jugador](#4-la-ruina-del-jugador)
5. [Bold play y la mejor forma de buscar una meta](#5-bold-play-y-la-mejor-forma-de-buscar-una-meta)
6. [Los tres únicos caminos hacia una ventaja](#6-los-tres-únicos-caminos-hacia-una-ventaja)
   - [6.1 Un generador sesgado o predecible](#61-un-generador-sesgado-o-predecible) (y [si un predictor funcionara](#si-un-predictor-funcionara))
   - [6.2 Un fallo del juego a favor del jugador](#62-un-fallo-del-juego-a-favor-del-jugador)
   - [6.3 Un jackpot que compense](#63-un-jackpot-que-compense)
7. [El fallo B17 del blackjack](#7-el-fallo-b17-del-blackjack)
8. [Fase 3, coste y potencia](#8-fase-3-coste-y-potencia)
9. [Comprobado frente a supuesto](#9-comprobado-frente-a-supuesto)
10. [Cómo reproducir cada cifra](#10-cómo-reproducir-cada-cifra)

## 1. Resumen

- Cada ficha apostada en la ruleta pierde de media 2/38 = **5,26 %** (la apuesta de cinco números, 7,89 %). En el blackjack, con la mejor jugada y las reglas reales, **3,34 %** por mano.
- Ningún sistema (martingala, D'Alembert, Fibonacci, Labouchère, «el número que toca») cambia eso. Lo demuestra el teorema de parada opcional, y el criterio de Kelly dice que la apuesta óptima es **0**.
- Si aun así se busca una meta (por ejemplo, de 500.000 a 1.000.000), lo que más ayuda es apostar **poco en total**: pocas apuestas grandes y de pago alto. Con la mejor estrategia de una apuesta por giro se llega como mucho al **48,03 %**, por debajo del techo del 50 % [meta §2].
- Solo hay tres caminos hacia una ventaja real: un generador sesgado o predecible, un fallo del juego a favor del jugador, o un jackpot que compense. **Ninguno está demostrado.** El único fallo encontrado, B17, va en contra del jugador.
- La fase 3 (1.000 fichas por giro) cuesta **52,6 fichas por giro** de media [meta §4], y en 1.000 giros solo puede ver defectos gruesos. La batería de 22 pruebas solo ve una casilla que salga **×2,15 o más** [rng_tests, «POTENCIA»]. La familia primaria (binomial exacta de una cola sobre el 10, fijada en `registro_ruleta analizar`) ve un 10 que salga ×2 mucho antes, hacia los 714 giros (sección 8).

## 2. Valor esperado y varianza

**Valor esperado (EV)**: lo que se gana o pierde de media por apuesta si se repitiera muchísimas veces. En el pleno, con 1 ficha: se ganan 35 con probabilidad 1/38 y se pierde 1 con probabilidad 37/38.

    EV = 35 · 1/38 − 1 · 37/38 = −2/38 = −0,0526 por ficha apostada

Cubrir más casillas paga menos en proporción, y todas las apuestas quedan igual, salvo la de cinco números (función `ev()` de `lab/ruleta_base.py`):

| Apuesta | Casillas | Pago | P(ganar) | EV por ficha | Desviación típica por ficha |
|---|---|---|---|---|---|
| pleno | 1 | 35:1 | 2,63 % | −5,26 % | 5,76 |
| caballo | 2 | 17:1 | 5,26 % | −5,26 % | 4,02 |
| calle | 3 | 11:1 | 7,89 % | −5,26 % | 3,24 |
| cuadro | 4 | 8:1 | 10,53 % | −5,26 % | 2,76 |
| cinco números | 5 | 6:1 | 13,16 % | −7,89 % | 2,37 |
| línea | 6 | 5:1 | 15,79 % | −5,26 % | 2,19 |
| docena o columna | 12 | 2:1 | 31,58 % | −5,26 % | 1,39 |
| sencilla (rojo, par…) | 18 | 1:1 | 47,37 % | −5,26 % | 1,00 |

**Varianza y desviación típica**: cuánto se aleja cada resultado de la media. El pleno tiene la misma pérdida media que el rojo, pero oscila mucho más. La desviación típica sale de `sqrt(p·pago² + (1 − p) − EV²)`.

**Por qué la casa gana siempre a la larga.** Tras n apuestas iguales, la pérdida media crece como n y la oscilación solo como √n. Con el caballo a 1.000, la pérdida media supera dos desviaciones típicas a partir de unos 23.300 giros (con el pleno, unos 48.000; con el rojo, unos 1.440). La fórmula es `n = (2 · desviación / EV)²`. A partir de ahí, ir ganando es cada vez más raro.

**Sin memoria.** Cada giro es independiente: que el 10 no haya salido en 29 giros no lo hace más probable en el 30. La probabilidad de 29 fallos seguidos con un pleno es (37/38)^29 = **46,1 %**, y eso pasó en la primera sesión con el plan del pleno fijo de 12.000 (README, docs/SESSION.md).

**Blackjack.** Con las reglas reales (natural 1:1, sin separar, sin seguro, S17, baraja infinita) y la mejor jugada, el EV es **−3,342 %** por mano. Con las reglas que promete el tapete sería −0,57 % [`python casino.py test`].

## 3. Por qué ningún sistema de apuestas gana

### 3.1 Martingalas y supermartingalas

En matemáticas, una **martingala** es un juego justo: dado todo lo que ha pasado hasta ahora, el saldo esperado tras la próxima apuesta es igual al saldo actual. Una **supermartingala** es un juego desfavorable: el saldo esperado tras la próxima apuesta es menor o igual al actual.

En la ruleta, sea cual sea la apuesta que elijas (tipo e importe, decididos con todo lo visto hasta ese momento), el saldo esperado baja 0,0526 × lo apostado. El saldo es, por tanto, una supermartingala, y además nunca es negativo, porque no se puede apostar lo que no se tiene.

### 3.2 El teorema de parada opcional

Un **sistema de apuestas** es solo dos cosas: una regla para decidir cuánto y a qué apostar, y una regla para decidir cuándo parar. Las dos pueden usar todo lo que ya ha pasado, pero no el futuro. A una regla de parada así se la llama **tiempo de parada**.

> **Teorema (parada opcional, versión para saldos no negativos).** Si el saldo X es una supermartingala que nunca baja de 0, entonces para cualquier tiempo de parada τ se cumple E[X_τ] ≤ X_0: el saldo esperado al parar no supera el saldo inicial.

Ni cambiar la apuesta según las rachas ni parar «cuando voy ganando» lo evita. La martingala clásica de doblar parece burlar el teorema solo si se supone crédito infinito y ninguna apuesta máxima. Con un saldo finito y una mesa con tope, el teorema se aplica de lleno (ver 3.4).

### 3.3 La identidad del total apostado

`lab/meta.py` da una versión más fuerte, que además dice cuánto se pierde [meta §0]:

    E[saldo final] ≤ S − 0,0526 × E[total apostado]

S es el saldo inicial. Hay igualdad si no se usa la apuesta de cinco números. E[total apostado] es siempre finito, como mucho 19·S, porque el saldo final no puede ser negativo.

Leída en castellano: **la casa se queda de media con el 5,26 % de cada ficha que pasa por la mesa, la ganes o la pierdas.** Un sistema solo puede cambiar cuántas fichas pasan por la mesa y cómo se reparten los resultados (muchas ganancias pequeñas y una pérdida grande, o al revés). No puede cambiar el signo.

### 3.4 Ejemplo: la martingala de doblar

Es un cálculo hecho para este documento, con la fórmula de arriba. Se apuesta 1.000 a una sencilla y se dobla tras cada pérdida, en una mesa negra con tope de 100.000 por apuesta. Es solo una ilustración: con «Entrada simple» la entrada automática no llegaba al rojo ni al negro; con el ratón en modo Windows ya llega a las columnas, y el negro falta probarlo (FINDINGS R3).

- La serie es 1.000, 2.000, 4.000 … 64.000. La siguiente apuesta, 128.000, ya pasa del tope.
- Hay como mucho 7 apuestas por ciclo, con 127.000 fichas en juego.
- P(perder las 7 seguidas) = (20/38)^7 = **1,12 %**. Entonces se pierden 127.000.
- El resto de las veces, un 98,88 %, se gana 1.000.
- EV por ciclo = 0,9888 × 1.000 − 0,0112 × 127.000 = **−432 fichas**.
- Comprobación con la identidad: el total apostado medio por ciclo es 8.207, y 8.207 × 2/38 = 432. Cuadra.

La martingala no elimina la pérdida: la esconde en un suceso raro (de media 1 ciclo de cada 89) que se lleva 127 veces lo ganado en un ciclo bueno. D'Alembert, Fibonacci y Labouchère cambian la forma, pero cumplen la misma identidad.

### 3.5 Kelly dice que hay que apostar 0

El **criterio de Kelly** elige la fracción f del saldo que hay que apostar para que el saldo crezca lo más rápido posible a largo plazo. Maximiza el crecimiento medio del logaritmo del saldo por apuesta:

    g(f) = p · ln(1 + b·f) + (1 − p) · ln(1 − f)

Aquí p es la probabilidad de ganar y b el pago neto (35 en el pleno). La solución es f* = (p·(b + 1) − 1) / b = EV / b:

| Apuesta | f* de Kelly |
|---|---|
| pleno | −0,15 % |
| caballo | −0,31 % |
| sencilla | −5,26 % |

Todas salen negativas. Como g(0) = 0, g'(0) = EV < 0 y g es cóncava, cualquier apuesta f > 0 hace que el saldo **encoja exponencialmente** a largo plazo. Kelly dice que hay que apostar 0.

Kelly solo dice que se apueste algo cuando la ventaja existe y está demostrada. Por ejemplo, si se demostrara que el 10 sale el doble de lo normal (p = 2/38), el pleno tendría f* = (2/38 · 36 − 1)/35 = 2,56 % del saldo. Antes de eso hace falta la réplica fijada en `docs/PROTOCOLO_FASE3.md` §5.

## 4. La ruina del jugador

Es el problema clásico: se empieza con S, se apuesta hasta llegar a la meta G o arruinarse, y se pregunta por P(meta). De la identidad de 3.3, y como el saldo final es al menos G cuando se llega a la meta, sale una cota que lo resume todo:

    P(meta) ≤ (S − 0,0526 × E[total apostado]) / G ≤ S / G

**Cuanto menos se apuesta en total, más alta puede ser la P(meta).** El techo S/G solo se alcanzaría en un juego justo.

Con apuestas de 1 unidad a una sencilla, la fórmula clásica es P(meta) = (r^S − 1)/(r^G − 1), con r = (20/38)/(18/38) = 10/9. Desde 500.000 hasta 1.000.000, con unidades de 1.000, sale P = **1,3·10⁻²³**: prácticamente imposible. Comparado con otras formas de apostar [meta §2 y `resumen()` de `lab/meta.py`]:

| Plan (de 500.000 a 1.000.000) | P(meta) | Total apostado medio | Saldo final medio |
|---|---|---|---|
| 1.000 cada vez a una sencilla | 1,3·10⁻²³ | 9.500.000 | ≈ 0 |
| 1.000 cada vez al caballo | 3,98 % | 8.740.404 | 39.979 |
| 1.000 cada vez al pleno | 17,16 % | 6.203.179 | 173.517 |
| Bold play a una sencilla (500.000 de golpe) | 47,37 % | 500.000 | 473.684 |
| Pleno «justo», tope 100.000 | 47,09 % | 365.636 | 480.756 |
| Óptima, 1 apuesta por giro, tope 100.000 | 48,03 % | 371.663 | ≈ 480.439 |

Las tres primeras filas salen de `python -c "from lab import meta as m; print(m.resumen(m.fija(m.T['sencilla'], 1, 1000), 1000, 500)['P'])"`, cambiando `'sencilla'` por `'caballo'` o `'pleno'`. Las claves `'W'` y `'X'` dan el total apostado y el saldo final, en miles. La última fila usa la identidad, que es exacta porque la óptima no usa la apuesta de cinco números.

**Por qué apostar grande sube P(meta).** Para doblar el saldo hace falta que el azar te empuje hacia arriba antes de que el 5,26 % de cada ficha te hunda. Cada ficha apostada te hunde un poco. Pocas apuestas grandes y de pago alto llegan a la meta con poco apostado en total.

**Lo que no cambia y lo que empeora:**

- El EV por ficha sigue siendo −5,26 %, y el saldo final medio sigue por debajo del inicial en todas las filas.
- La pérdida esperada **de cada apuesta** y **por hora** crece con el importe. Una apuesta de 500.000 pierde de media 26.316 fichas en 40 segundos. 1.000 al caballo pierde 52,6 por giro.
- El resultado pasa a ser todo o nada: con bold play, el 52,6 % de las veces se pierde todo en un solo giro.
- Apostar grande mejora P(meta) solo si se **para** al llegar. Seguir jugando después lleva el saldo al mismo sitio que cualquier otro plan.

## 5. Bold play y la mejor forma de buscar una meta

**Teorema de Dubins y Savage.** En un juego desfavorable que paga 1:1, la estrategia que maximiza P(meta) es **bold play**: apostar en cada giro todo el saldo o, si basta menos, justo lo que falta para llegar. `lab/meta.py` lo comprueba con unidades de 1.000 y también con tope: la mejor estrategia entre sencillas da la misma P(meta) que bold play en todos los saldos, con una diferencia máxima de 10⁻¹³ en los 9 casos [meta §3].

Con 38 casillas, la sencilla no es la mejor apuesta, porque el pleno llega con menos apostado en total. Desde 500.000 [meta §3]:

| Meta | Tope por apuesta | Bold a sencilla | Pleno «justo» | Óptima (1 apuesta por giro) | Techo S/G |
|---|---|---|---|---|---|
| 1.000.000 | 20.000 | 6,70 % | 46,82 % | 47,68 % | 50 % |
| 1.000.000 | 100.000 | 37,13 % | 47,09 % | 48,03 % | 50 % |
| 1.000.000 | 500.000 | 47,37 % | 47,09 % | 48,03 % | 50 % |
| 2.000.000 | 100.000 | 9,60 % | 23,61 % | 23,79 % | 25 % |
| 5.000.000 | 100.000 | 0,36 % | 9,21 % | 9,24 % | 10 % |

- Los topes son estos: 20.000, la regla propia antigua; 100.000, el máximo de la mesa de sillas negras; 500.000, el máximo anotado en FINDINGS.
- «Pleno justo» significa apostar al pleno lo justo para llegar a la meta si sale, sin pasar del tope.
- La óptima se halla con iteración de políticas sobre los 8 tipos de apuesta y todos los importes. Está certificada con el residuo de Bellman: queda a menos de 2·10⁻⁸ del óptimo verdadero con una apuesta por giro [meta §2].
- Limitarse a lo que alcanzaba la entrada automática con «Entrada simple» (pleno al 10, caballos 2/5 y 7/8; con el ratón en modo Windows el límite desaparece) cuesta entre 0,004 y 0,171 puntos [meta §2].

**La regla de la misión.** La óptima y el pleno justo suben la apuesta después de perder en cientos de saldos (columna `sube*` de [meta §2]). La regla de la misión lo prohíbe. Las apuestas fijas nunca lo hacen. Desde 500.000 con tope 20.000, el pleno fijo de 20.000 da 39,96 % y el caballo fijo de 20.000 da 41,05 % [meta §2].

**La primera sesión, recalculada.** Desde 349.000 hasta 1.000.000 con tope 20.000 [meta §1]:

| Plan | P(meta) |
|---|---|
| Techo S/G | 34,9 % |
| Óptima (1 apuesta por giro) | 32,91 % |
| Pleno justo | 32,40 % |
| Pleno fijo de 12.000 (el que se jugó; falló 29 giros seguidos) | 27,60 % |
| Blackjack de 20.000 sin doblar | 2,84 % |
| Blackjack de 5.000 doblando | 0,057 % |

El blackjack es la peor forma de buscar una meta. Pierde menos por ficha (3,34 %), pero oscila tan poco que hace falta apostar muchísimo en total: 2.084 manos de media con 5.000 [meta §1].

## 6. Los tres únicos caminos hacia una ventaja

El EV de una apuesta es `Σ P(resultado) × pago(resultado)`, más cualquier premio extra. Para que sea positivo solo se puede tocar una de tres cosas:

1. **Las probabilidades**: un generador que no sea uniforme (sesgo) o que se pueda predecir.
2. **Los pagos**: un fallo del juego que pague de más o cuente mal a favor del jugador.
3. **Un premio extra**: un jackpot lo bastante grande y lo bastante probable.

Todo lo demás (sistemas, rachas, horarios, «sensaciones») deja las tres cosas como están y, por la sección 3, no puede funcionar.

### 6.1 Un generador sesgado o predecible

**Sesgo: cuánto haría falta.** Una apuesta gana a la larga solo si sus casillas salen al menos un 5,6 % más de lo justo. En el pleno eso es p > 1/36 en vez de 1/38; la de cinco números necesita un 8,6 % más [rng_tests, «UMBRAL DE EV POSITIVO»]. Con la entrada automática solo se puede apostar al 10, al caballo 2/5 y al caballo 7/8 (FINDINGS R3). Rentable sería que el 10 saliera ×1,056 (pleno), o que una casilla de 2, 5, 7 u 8 saliera ×1,114 (caballo) [rng_tests, «POTENCIA»]. Un sesgo en rojo o negro no se puede apostar.

**Sesgo: cuánto cuesta verlo.** Para detectar un sesgo justo en ese umbral del pleno hacen falta unos **77.220 giros**, unas 858 h y 4,06 millones de fichas de pérdida esperada. Es una prueba fijada de antemano, de una cola, con α = 5 % y potencia 80 % [rng_tests]. Con la prueba bilateral al 1 % salen ~141.850 giros [registro_ruleta]. Con 500.000 fichas no se puede comprobar. Lo que sí cabe en la fase 3 es un sesgo grueso (sección 8).

**Sesgo: qué dicen los datos de hoy.** Con los 30 giros anotados, ninguna de las 22 pruebas de la batería es significativa tras la corrección de Holm. El p más bajo sin corregir es 0,0251 (par/impar), que corregido queda en 0,5525 [rng_tests]. Con 30 giros solo se vería una casilla que saliera ×10,9 o más, así que «nada significativo» **no** prueba que el generador sea bueno.

**Generador predecible.** `lab/prng_fit.py` prueba si el número sale de un generador conocido sembrado con la hora: `math.randomseed(os.time())` justo antes de cada giro. Prueba 12 generadores sembrables y 8 formas de sacar el número. Los generadores son Lua 5.4, LuaJIT 2.1, Lua 5.1-5.3 sobre el `rand()` del C de Windows (MSVC), de glibc o de musl, y el `System.Random(int)` de C#. Quitando las combinaciones que dan siempre la misma casilla quedan 55 hipótesis distintas × 3 ventanas de retraso (±0, ±3 y ±10 s) = 165 pruebas, con Holm y α = 5 % [prng_fit, H1]. Cada generador está reimplementado y comprobado en su autotest: contra lupa, node y .NET Framework 4.8; glibc contra la salida publicada de `srand(1)` (y contra lupa en Linux), y musl contra su definición.

- **Búsqueda fijada antes de la fase 3.** Un solo desfase entre la hora anotada y la semilla para todos los giros: h horas enteras, con h de −12 a +14 (errores de huso horario), más δ s con |δ| ≤ 300 (desfase de reloj). Son 16.227 desfases. Antes se buscaba en ±2 días seguidos (345.601 desfases), y eso pedía más aciertos [prng_fit, H1].
- **Supuestos.** Se cree que el FXServer de Linux corre sobre musl (Alpine); no está verificado, y glibc también es un supuesto. No está modelado Lua 5.3 compilado con `LUA_USE_POSIX` sobre musl, que usa `random()`, otro generador [prng_fit, «Viabilidad»].
- La mejor coincidencia es 7 de 30 giros con ±0 s, p = 0,169; con Holm, 1. No es significativa.
- Con ±3 s, la hipótesis verdadera daría entre ~25/30 y 30/30. El máximo visto es 16/30 y hacen falta ≥ 20/30 para p Holm < 0,05. Estas 55 hipótesis quedan descartadas con ±3 s. Con ±10 s, ni 30/30 bastaría con 30 giros.
- Aciertos necesarios con ±3 s para p Holm < 0,05: 20 de 30, 43 de 100, 96 de 300 y 256 de 1.000 giros. Con la búsqueda antigua de ±2 días eran 22, 46, 100 y 262 [prng_fit, H1].
- Cobertura de la ventana: con ±3 s, un generador bien mezclado cubre de media 0,170 de las casillas, pero glibc y musl llegan a 0,184, porque su primera salida tras `srand` avanza casi en línea entre semillas seguidas. Con ±10 s llegan a 0,553, y con ±30 s a 0,998, casi todas las casillas [prng_fit, «Falsos positivos esperados»].
- La hora de cada giro de la fase 3 es la del clic de la apuesta (`registro_ruleta giro --hora`). El retraso hasta la siembra es el resto del tiempo de apuestas, estable si el clic se hace siempre igual (docs/PROTOCOLO_FASE3.md §4).
- Otras formas de sembrar no se pueden comprobar desde la pantalla. `GetGameTimer()` pide la hora al milisegundo. Con Lua 5.4 sin sembrar, o bien sembrado, predecir es imposible desde fuera [prng_fit, «Viabilidad»].
- Si `prng_fit` propone una hipótesis en la fase 3, se congela y debe acertar ≥ 5 de los 20 giros siguientes. Por azar eso pasa con p = 1,41·10⁻⁴, y caben como mucho 71 hipótesis en toda la fase [registro_ruleta].

#### Si un predictor funcionara

Es un cálculo hecho para este documento, con los pagos supuestos (35:1 y 17:1). Supón que una hipótesis de `prng_fit` es la verdadera y que pasó la prueba de los 20 giros. Aun así, solo da dinero si se apuesta bien:

- **Solo se apuesta si la predicción cae en lo alcanzable**: el 10, el caballo 2/5 o el caballo 7/8 (FINDINGS R3). Si predice otra casilla, ese giro no se apuesta.
- **Acierto mínimo.** Si a es la probabilidad de que salga lo apostado, el EV por ficha es 36·a − 1 en el pleno y 18·a − 1 en el caballo. El punto de equilibrio es a = **1/36** (2,78 %) en el pleno y a = **1/18** (5,56 %) en el caballo. Por azar, a vale 1/38 y 2/38.
- **Con incertidumbre en la hora.** Si la hora de la semilla solo se conoce con ±w s, hay 2w + 1 semillas candidatas, y cada una predice un número. Si la verdadera es cualquiera de ellas con la misma probabilidad, a es la fracción de candidatas que predicen lo apostado. Se apuesta al 10 solo si esa fracción pasa de 1/36, y a un caballo solo si pasa de 1/18. Ejemplo: con ±3 s hay 7 candidatas. Si una sola da el 10, a = 1/7 y el EV del pleno es 36/7 − 1 = +4,14 por ficha. Con una sola candidata a favor, el pleno compensa mientras 2w + 1 < 36, es decir, hasta ±17 s.
- **Hora del cierre.** Las apuestas se cierran antes de que salga el número. Si la semilla es la hora del servidor en el sorteo, hay que predecir ese segundo antes del cierre. El retraso entre el cierre y el sorteo entra en w. La ficha también tiene que estar puesta antes, y con la entrada automática eso pide varios pasos del marcador (FINDINGS R3).

### 6.2 Un fallo del juego a favor del jugador

- **B17** (sección 7) va **en contra** del jugador: entre −0,125 y −0,188 puntos de EV por mano [blackjack_b17 §1].
- **El mismo fallo en el crupier** (nunca visto) sí iría a favor, pero poco. Si el crupier se pasara siempre con A,A, que es la cota, el EV quedaría en −2,987 %, todavía negativo [blackjack_b17 §2]. Para llegar a EV = 0 con el B17 del jugador, el natural tendría que pagar 1,754:1 con el fallo b17 del crupier, o 1,690:1 con la cota, y hoy paga 1:1. Ni con las reglas del tapete (3:2 y separar) más la cota se gana: −0,207 %.
- **Los demás hallazgos** (B2, el natural que no se resuelve; B9, el panel que dibuja 3 cartas; B13, el blackjack del crupier que se destapa tarde) no cambian el EV a favor del jugador (FINDINGS).
- **Pagos de la ruleta.** Están sin comprobar. Si el caballo pagara más de 17:1 se vería en el primer acierto: con 1.000 al caballo hay un 95 % de acertar alguna vez en 56 giros [jackpot §4]. `registro_ruleta giro` rechaza una fila con un pago que no cuadre.

### 6.3 Un jackpot que compense

Nadie ha visto ganar el jackpot ni sabe cómo se gana: todo lo que sigue son modelos [jackpot]. La fórmula general es esta: si el jackpot J cae con probabilidad q por giro, el EV del giro con apuesta s es `s · (−2/38) + q · J`.

- **(a) Probabilidad fija por giro.** Con 1.000 por giro, es rentable si q > **1,46·10⁻⁵** en la mesa negra (J = 3.600.000; 1 jackpot cada 68.400 giros, 760 h). En la mesa blanca (J = 18.000.000), si q > 2,92·10⁻⁶ (1 cada 342.000 giros). Para ver un jackpot con un 80 % de probabilidad en la mesa negra harían falta 110.085 giros y arriesgar unos 5,8 millones de fichas, unas 11,6 veces el presupuesto. **No se resuelve jugando** [jackpot §1 y §3].
- **(b) Un suceso concreto.** «Pleno + número del jackpot» compensa si la apuesta mínima exigida es menor que 47.368 (negra) o 236.842 (blanca). Verlo una vez con un 95 % pide 4.325 giros al pleno, unas 48 h, con una pérdida esperada de 227.632 y un 37 % de ruina con 500.000 [jackpot §4].
- **(c) Bote progresivo.** Solo compensa si una fracción f de lo apostado alimenta el bote y f > 5,26 % × (1 − ρ), donde ρ = J0/J es lo que queda en el cartel tras cobrarse. Con ρ = 0, el cartel tendría que subir unas 53 fichas por cada apuesta de 1.000, y eso se vería en los primeros giros [jackpot §1].
- **(d) Cartel fijo, sin bote.** El EV sigue en −52,63 por 1.000, valga lo que valga el cartel. Es lo más probable: 3.600.000 = 36 × 100.000 y 18.000.000 = 36 × 500.000, justo lo que devuelve un pleno ganado con la apuesta máxima de cada mesa. Es un indicio visto a posteriori, no una prueba [jackpot §0].

## 7. El fallo B17 del blackjack

**Qué se vio.** En la mano 137, el jugador tenía A,A contra un 8. Pidió carta, salió un K, y el juego marcó 22 y cobró la mano como perdida, aunque el total real es 12. Se ha visto una sola vez. En las manos 6 y 41, ases que llegaron después se contaron bien (FINDINGS B17).

**Cuánto cuesta** (cálculo exacto, baraja infinita) [blackjack_b17 §1]:

| Alcance del fallo | EV por mano | Cambio |
|---|---|---|
| Sin fallo | −3,342 % | — |
| b17: solo A,A inicial + carta de 10 | −3,466 % | −0,125 puntos |
| duro12: A,A cuenta como 12 duro toda la mano, jugada corregida | −3,530 % | −0,188 puntos |
| duro12 con la tabla antigua | −3,573 % | −0,232 puntos |

- Una mano A,A sale 1 de cada 169. Por eso el coste total es pequeño: a 1.000 por mano, entre 1,3 y 1,9 fichas más de pérdida media por mano.
- Si no se sabe qué alcance tiene el fallo, la fila A,A que minimiza el peor coste es `H H H S S H H h h h` contra 2…A. Cuesta como mucho 0,0145 puntos por mano frente a jugar sabiéndolo [blackjack_b17 §4]. En esa notación, H es pedir y seguir como mano blanda, h es pedir y seguir como 12 duro, y S es plantarse.
- Confirmar B17 de nuevo con esa fila pide unas 2.059 manos (16 h) para verlo con un 95 %. Distinguir b17 de duro12 pide 3.025 manos con esa fila, o 1.871 pidiendo siempre [blackjack_b17 §5].
- Supuesto: B17 es determinista. Si fuera intermitente, harían falta más casos.

## 8. Fase 3, coste y potencia

**Tres palabras de estadística:**

- **p-valor**: la probabilidad de ver algo tan raro como lo observado si el generador fuera justo.
- **Corrección de Holm**: ajusta los p-valores cuando se hacen muchas pruebas a la vez. Con 22 pruebas, alguna saldría «rara» por puro azar.
- **Potencia**: la probabilidad de detectar un efecto si existe de verdad. Se fija en el 80 %.

**Coste.** Caballo 2/5 a 1.000, unos 40 s por giro, desde 500.000. Toda la tabla sale de [meta §4], que cuenta la ruina; `registro_ruleta` da 52.632 y ±127.103 a los 1.000 giros porque no la cuenta:

| Giros | Tiempo | Pérdida media | ±1 desviación | P(ir ganando) | P(bajar de 400.000) | P(ruina) |
|---|---|---|---|---|---|---|
| 100 | 1,1 h | 5.263 | ±40.193 | 43,1 % | 0,00 % | 0,000 % |
| 1.000 | 11,1 h | 52.631 | ±127.101 | 33,6 % | 56,91 % | 0,010 % |
| 3.000 | 33,3 h | 154.851 | ±212.811 | 23,9 % | 83,58 % | 9,085 % |

La pérdida media agotaría las 500.000 fichas en unos 9.500 giros, unas 106 h. Es exacto por la identidad de Wald, porque se baja de 1.000 en 1.000 [meta §4]. Se apuesta al caballo porque es la apuesta alcanzable que menos oscila: cuesta lo mismo por giro que el pleno.

**Dos familias de pruebas, fijadas antes del primer giro:**

- **Familia primaria** (`registro_ruleta analizar`): binomiales exactas de una cola sobre los aciertos del 10, de {2, 5} y de {7, 8} (cola alta: una posible ventaja), y una de cola baja sobre lo apostado (un servidor que «enfría» la casilla apostada). Holm dentro de la familia, α = 1 % en cada punto de control.
- **Familia secundaria**: la batería de 22 pruebas de `rng_tests` (rachas, correlaciones, cilindro y tiempo). Una prueba cuenta si su p Holm es menor que 0,01, que es la marca `*` del módulo.

**Qué puede detectar** (potencia 80 %) [rng_tests, «POTENCIA»]. La columna de la batería es su prueba de la casilla más frecuente, con Holm sobre 22 pruebas y α = 1 %. Las de la familia primaria son binomiales exactas de una cola al nivel más estricto de Holm con 4 pruebas (α/4 = 0,25 %); «2/5» quiere decir que una de sus dos casillas sale ×f. La autocorrelación sale de la fórmula de Fisher y es aproximada:

| Punto de control | Batería: casilla más frecuente | Familia primaria: el 10 | Familia primaria: 2/5 | Autocorrelación lag 1 |
|---|---|---|---|---|
| 100 giros | ×5,92 | ×4,25 | ×5,03 | ≈ 0,42 |
| 300 giros | ×3,38 | ×2,70 | ×3,25 | ≈ 0,25 |
| 1.000 giros | ×2,15 | ×1,83 | ×2,10 | ≈ 0,14 |

- Con la batería, ninguno de los escenarios estudiados cabe en los 1.000 giros de la fase. Una casilla cualquiera ×2, un rojo +3 pp, una autocorrelación de 0,1 (aproximada) o un sector del cilindro ×1,10 piden entre 1.318 y 8.555 giros [rng_tests, «ESCENARIOS»].
- Con la familia primaria caben dos: el 10 ×2, a los 714 giros (potencia de 8 % / 32 % / 93 % a los 100 / 300 / 1.000), y la casilla apostada enfriada a la mitad (2/5 ×0,5), a los 801 (0 % / 20 % / 92 %) [rng_tests, «ESCENARIOS»; registro_ruleta]. Un caballo cuyos aciertos suban ×1,5 pide 1.196 giros (74 % a los 1.000) [registro_ruleta], y el 10 ×1,5, 2.449 [rng_tests]: no caben.
- **Una señal no es una ventaja.** Para declarar ventaja hay que repetirla en giros nuevos, con una sola apuesta fijada antes y una prueba contra el punto de equilibrio, no contra lo justo. En un bloque de 100 / 300 / 1.000 giros hacen falta al menos 7 / 14 / 38 aciertos del pleno al 10, o 11 / 24 / 69 del caballo [registro_ruleta, «Ventaja»]. Solo vale una réplica en toda la fase.
- **Falsas alarmas en toda la fase**: como mucho 3 % por la familia primaria (tres puntos de control), 3 % por la batería y 1 % por el generador, en total **7 %** [registro_ruleta]. El jackpot lleva su propia familia de pruebas, con α = 5 % en toda la fase [jackpot §2]. Contando las dos, la cota de falsas alarmas de toda la fase es **12 %**.

**Conclusión honesta.** Si el servidor genera bien los números, lo esperado al acabar la fase 3 es «sin ventaja» y unas −52.600 fichas. La fase solo puede encontrar un defecto grueso o un generador predecible (docs/PROTOCOLO_FASE3.md §5 y §7).

## 9. Comprobado frente a supuesto

| Comprobado jugando | Supuesto o sin verificar |
|---|---|
| Reglas del blackjack: natural 1:1, sin separar, sin seguro, S17, baraja infinita | Peek: doblar contra un blackjack oculto pierde solo 1 (si no, −0,081 puntos [blackjack_b17 §3]) |
| B17 en la mano 137 (una vez) | Que B17 sea determinista; su alcance (b17 o duro12); el mismo fallo en el crupier |
| Ruleta americana de 38 casillas, mínimo 1.000, pasos de 1.000 | Pagos 35:1 y 17:1 (sin ver cobrar; el color 1:1 y la columna 2:1 sí se vieron el 20-12) |
| 30 giros anotados con hora del PC (precisión 1 s) | Giros independientes y uniformes; orden del cilindro americano estándar |
| Carteles de jackpot de 3.600.000 y 18.000.000, uno por tipo de mesa | Cómo se gana el jackpot (modelos a–d) |
| El marcador automático solo llega al pleno 10 y a los caballos 2/5 y 7/8 (R3) | Que el resultado no dependa de lo apostado |

## 10. Cómo reproducir cada cifra

Desde la raíz del repositorio:

| Orden | Qué da | Secciones de este documento |
|---|---|---|
| `python casino.py test` | EV del blackjack con las reglas reales y con las del tapete | 2 |
| `python -m lab.meta` | P(meta) exactas, bold play, estrategia óptima, coste de la fase 3 | 3.3, 4, 5, 8 |
| `python -m lab.rng_tests` | Batería de 22 pruebas, potencia, umbrales de EV positivo | 6.1, 8 |
| `python -m lab.prng_fit` | Ajuste de generadores conocidos (H1, H2, H3) | 6.1 |
| `python -m lab.jackpot` | Modelos del jackpot y cuándo serían rentables | 6.2, 6.3 |
| `python -m lab.blackjack_b17` | Coste de B17, escenario del crupier, fila A,A robusta | 6.2, 7 |
| `python -m lab.registro_ruleta` | Plan de la fase 3, potencia exacta, umbrales de réplica; `analizar` corre la familia primaria | 6.1, 8 |
| `python -m lab.selftest` | Autotest de todos los módulos (lo corre la integración continua) | — |

Las cifras de la tabla de la sección 2, la martingala de 3.4, Kelly de 3.5 y el predictor de 6.1 salen de las fórmulas escritas junto a ellas. Las de la familia primaria de la sección 8 las imprimen `python -m lab.rng_tests` («POTENCIA» y «ESCENARIOS») y `python -m lab.registro_ruleta` (plan), con la misma regla para el diente de sierra.
