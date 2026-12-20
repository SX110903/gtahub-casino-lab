# Protocolo de la fase 3: recogida de giros de ruleta

Fijado el 20-12-2026, antes del primer giro de la fase. Revisado dos veces el mismo día, también antes del primer giro: tras una verificación independiente (muestra, potencia exacta, réplica contra el equilibrio, cadena de saldos) y tras una crítica (familia primaria de pruebas, hora del clic, jackpot en los puntos de control, una sola réplica, rejilla de desfases de `prng_fit`). Cambiarlo después de ver datos invalida las pruebas del punto 5.

Herramienta: `lab/registro_ruleta.py` (archivo `datos/GIROS.csv`). Horas del PC en ISO 8601, con milisegundos y el desfase UTC explícito (`2026-12-21T10:00:00.123+01:00`). Una hora antigua sin desfase (HANDS.csv) se lee como +01:00, la hora de invierno de Madrid. Si la fase cruza el cambio de hora (28-03-2027), cada fila nueva lleva su desfase.

## 1. Objetivo

- Reunir giros de la ruleta negra con número, hora y saldo, para ver si el generador es predecible o está sesgado. Las apuestas son mínimas: se busca información, no ganar.
- Hipótesis nula: cada giro es independiente y uniforme sobre las 38 casillas.
- Para ganar haría falta una de dos cosas: predecir el generador, o un sesgo por encima del punto de equilibrio (pleno p > 1/36, caballo p > 1/18). Ver que algo no es uniforme no basta.

## 2. Presupuesto

- Saldo de prueba: unas 500.000 fichas que pone el usuario. Sin suelo de pérdidas (el usuario lo quitó el 20-12, ver RECOVERY.md).
- Cifras de `python -m lab.registro_ruleta` (caballo 2/5 a 1.000, unos 40 s por giro):

| Giros | Tiempo | Neto esperado | ±1 desviación |
|---|---|---|---|
| 100 | 1,1 h | −5.263 | ±40.193 |
| 300 | 3,3 h | −15.789 | ±69.617 |
| 1.000 | 11,1 h | −52.632 | ±127.103 |

- La pérdida media tardaría unos 9.500 giros (unas 106 h) en agotar 500.000.
- La probabilidad de ruina y la de llegar a una meta salen de `python -m lab.meta`. No se copian aquí para que no se desfasen.
- Antes de la primera apuesta, da estas cifras en el chat (LECCIONES, regla 1).

## 3. Apuesta: caballo 2/5 a 1.000, siempre

- Es la casilla donde empieza el marcador: cero movimientos y ningún riesgo de poner la ficha donde no toca (FINDINGS, R3).
- Tiene el mismo EV que cualquier otra apuesta salvo la de cinco números: −2/38, o −52,6 fichas por giro de media. El número que sale es el mismo apuestes a lo que apuestes.
- **El pago 17:1 es un supuesto.** Aún no se ha visto cobrar un caballo; el color (1:1) y la columna (2:1) sí, el 20-12. El primer acierto lo comprueba: saldo +17.000 respecto a antes de apostar. Si el pago no cuadra, `giro` rechaza la fila.
- Sin progresiones: ni subir tras perder, ni cambiar de casilla ni de importe, pase lo que pase.
- **Única excepción: el bloque de la réplica** (punto 5), como mucho uno en toda la fase. Ese bloque se juega con la apuesta de su hipótesis (pleno al 10 o caballo 7/8), también a 1.000. Al acabarlo se vuelve al caballo 2/5.
- Una sola mesa: la ruleta negra (`negra-exit`, valor por defecto de `--mesa`). El jackpot va por tipo de mesa, y el generador podría ir igual. Un giro anotado con otra `--mesa` queda en el archivo pero no entra en la muestra.

## 4. Qué anotar en cada giro

**Antes de empezar.** Nada de juego ni de capturas hasta que el usuario diga que las fichas de prueba están cargadas. La fase empieza con ese aviso.

**Al empezar y al acabar cada sesión** (`python -m lab.jackpot`, sección 2):

- Lee el cartel del jackpot de otra ruleta negra y de una blanca, con todas sus cifras. Apúntalo en SESSION.md con la hora. Sirve para ver si el bote es común a varias mesas.
- Lee el panel de historial (más abajo).

**Cada giro.** Cada acción que cuesta fichas va en una llamada distinta de la captura que la comprueba.

1. Zoom al saldo, con nada en juego. Ese es `saldo_antes`, y debe coincidir con el `saldo_despues` del giro anterior.
2. Zoom para confirmar que el marcador está en el caballo 2/5. Clic para poner la ficha sin mover el marcador.
3. En la llamada siguiente al clic, lee la hora del PC con milisegundos (por ejemplo `date +%H:%M:%S.%3N`). Es la hora del giro: va en `--hora`. Hazlo siempre igual, para que el retraso hasta el giro sea estable.
4. Zoom para comprobar «Apuesta actual 1.000» y que el saldo bajó 1.000. Si no cambió nada, repite el clic una sola vez y vuelve a leer la hora.
5. Mientras gira, ninguna captura. Espera un tiempo fijo y haz una sola captura con el aviso del resultado: el número. El tiempo fijo se mide en la primera sesión y se apunta en SESSION.md. Si no ves claro el número, aplica la regla 6.2.
6. 2–3 s después, otra captura con el contador del saldo parado: es `saldo_despues`. Lee también el cartel del jackpot, con todas sus cifras, aunque no cambie. Si el saldo aún se mueve, repite la captura una vez (B16).
7. Anótalo:
   `python -m lab.registro_ruleta giro <n> --hora HH:MM:SS.mmm --saldo-antes X --saldo-despues Y --jackpot J`
   La hora de la fila es la de `--hora` (el clic), no la de la orden. La orden comprueba la casilla, la apuesta, el pago, la cadena de saldos y que la hora avance. Si rechaza la fila, no escribe nada: para (punto 6.1).

**Jackpot** (`lab.jackpot`, sección 2):

- Si el cartel baja (reinicio) o sale un aviso de jackpot: captura, hora y texto exacto en `--nota`.
- Un acierto que pague más de lo normal es un jackpot candidato. Aplica la regla 6.1 (parar, releer, captura) y anótalo con `--forzar --nota`.
- **Tramo de pausa para T1.** Entre sesiones no se apuesta. Al menos una vez en la fase, deja más de 30 min entre dos giros, y anota el cartel en el último giro antes de la pausa y en el primero después. Ese tramo lleva una sola apuesta propia y todo lo que apostaron otros en la pausa. Es el que separa lo que suben el bote mis apuestas de lo que lo suben los demás. Sin él, T1 queda pendiente.

**Panel de historial** (`python -m lab.registro_ruleta historial n1 n2 …`, de izquierda a derecha):

- Léelo al sentarte, antes de la primera apuesta de cada sesión: son giros que no viste.
- La primera vez, léelo después de anotar 6 giros y compáralo con tus 6 últimos números. Así sabrás en qué lado queda el más reciente y si el panel es de esta mesa. Apúntalo en una nota.
- Si no viste el número de un giro con apuesta, léelo del panel y anótalo como `giro` (tienes el saldo), con `--nota "número leído del panel"`, no como `historial`.
- Las filas de historial no cuentan para las pruebas: su orden y su hora son inciertos.

## 5. Análisis fijado de antemano

- **Muestra confirmatoria.** Solo las filas de `datos/GIROS.csv` con `fuente=apuesta` y `mesa=negra-exit`, en el orden del archivo. Las filas forzadas cuentan: el número se vio, lo dudoso es el saldo.
- **Fuera de la prueba.** Los 30 giros de ruleta de HANDS.csv (29 de `negra-exit` y 1 de `high-limit-2`) se miraron antes de fijar este protocolo. `cargar_giros` los marca con `fuente=previo`. Son exploratorios: sirven para proponer hipótesis del generador, nunca entran en una prueba. Tampoco entran el panel de historial ni otras mesas. `cargar_giros(historial=False)` mezcla HANDS.csv y GIROS.csv, así que `python -m lab.rng_tests` o `python -m lab.prng_fit` lanzados a mano son exploración.
- **Puntos de control:** 100, 300 y 1.000 giros de la muestra. `giro` avisa al llegar a cada uno. Ejecuta entonces `python -m lab.registro_ruleta analizar` antes de seguir. Trabaja con los c primeros giros de la muestra (c = el último punto alcanzado), aunque ya haya más. Hace, por este orden: la familia primaria, `lab.rng_tests` (familia secundaria), `lab.prng_fit` y T1/T3 de `lab.jackpot`. Imprime cuántos giros probó cada módulo. `analizar --control 100` repite un punto anterior con los mismos datos. Lo que se mire fuera de esto es exploratorio y no sirve como prueba.
- **Familia primaria** (la que decide; fijada antes del primer giro). Cuatro binomiales exactas de una cola sobre los c giros:
  1. el 10, de más (H0 p = 1/38);
  2. el 2/5, de más (H0 p = 2/38);
  3. el 7/8, de más (H0 p = 2/38);
  4. la casilla apostada en cada giro, de menos (H0 p = la de su apuesta). Ve un servidor que enfría lo que se apuesta.
  - Las tres primeras son las casillas que alcanza la entrada automática (FINDINGS, R3): solo un sesgo hacia ellas se podría cobrar.
  - Holm entre las cuatro y α = 1 % en cada punto de control. Una prueba cuenta si su p Holm es ≤ 0,01 (marca `*` en `analizar`). Con 3 puntos de control, la probabilidad de alguna falsa alarma en la fase es ≤ 3 % (cota de la unión: vale aunque las muestras se solapen).
  - Potencia (de `python -m lab.registro_ruleta`). Un efecto solo se prueba a α/4 = 0,25 %, el primer escalón de Holm. «Giros para 80 %» es el menor número desde el que la potencia exacta, que va en diente de sierra, ya no baja de 80 % (margen del 5 %):

| Efecto | p real | Giros para 80 % de potencia | Potencia a 100 / 300 / 1.000 giros |
|---|---|---|---|
| el 10 a ×2 | 0,0526 | 714 | 8 % / 32 % / 93 % |
| 2/5 a ×1,5 | 0,0789 | 1.196 | 5 % / 15 % / 74 % |
| 7/8 a ×1,5 | 0,0789 | 1.196 | 5 % / 15 % / 74 % |
| 2/5 apostada a ×0,5 | 0,0263 | 801 | 0 % / 20 % / 92 % |

  - Así, la fase 3 puede ver el 10 a ×2 o una casilla apostada enfriada a la mitad. Un caballo a ×1,5 no cabe en 1.000 giros.
- **Familia secundaria** (`lab.rng_tests`, batería de 22 pruebas). Mira defectos que la primaria no ve: rachas, correlaciones, cilindro y tiempo. Una prueba cuenta solo si su p Holm es menor que 0,01 (Holm sobre las 22). La marca `*` del módulo es ese mismo umbral, 0,01. Con 3 puntos de control, la falsa alarma en la fase es ≤ 3 %.
- **Una señal no es una ventaja.** Vale para las dos familias. Para declarar ventaja:
  1. Antes del primer giro del bloque, escribe en SESSION.md una sola hipótesis: una apuesta de ALCANZABLES (pleno al 10, caballo 2/5 o caballo 7/8) y el tamaño del bloque (el del punto de control donde salió la señal).
  2. Juega ese bloque de giros nuevos con esa apuesta. Es la excepción del punto 3.
  3. `python -m lab.registro_ruleta replica ACIERTOS GIROS --apuesta X`. Es una binomial exacta de una cola contra el punto de equilibrio: H0 p ≤ 1/36 para el pleno, H0 p ≤ 1/18 para un caballo (sus dos casillas juntas), α = 5 %. Da también la cota inferior al 95 % (Clopper-Pearson). Hay ventaja solo si esa cota supera el equilibrio, que es la misma condición que p ≤ 5 %.
  - **Una sola réplica en toda la fase.** Con más, la probabilidad de una falsa ventaja crece: tres réplicas al 5 % llegan al 15 %.
  - Una réplica contra lo justo (1/38) no basta: puede pasar con un p real por debajo del equilibrio.
  - El equilibrio sale de los pagos 35:1 y 17:1, que son un supuesto hasta verlos cobrar.
  - Aciertos mínimos en el bloque nuevo (de `python -m lab.registro_ruleta`):

| Apuesta | Equilibrio | 100 giros | 300 giros | 1.000 giros |
|---|---|---|---|---|
| pleno-10 | 1/36 = 0,0278 | 7 (0,070) | 14 (0,047) | 38 (0,038) |
| caballo-2-5 o caballo-7-8 | 1/18 = 0,0556 | 11 (0,110) | 24 (0,080) | 69 (0,069) |

- **Generador** (`lab.prng_fit`). Su búsqueda H1 queda fijada así antes del primer giro:
  - Un solo desfase entre la hora del clic y la semilla para todos los giros: h horas enteras, de −12 a +14, más δ s con |δ| ≤ 300. Son 16.227 desfases.
  - Ventanas de retraso de ±0, ±3 y ±10 s; 55 hipótesis distintas (generador × forma de sacar el número) × 3 ventanas = 165 pruebas, con Holm y α = 5 %.
  - Con ±3 s hacen falta 20 aciertos de 30, 43 de 100, 96 de 300 o 256 de 1.000 (lo imprime `python -m lab.prng_fit`).
  - Supuesto: el C del servidor. Se cree que el FXServer de Linux usa musl (sin verificar); glibc también es un supuesto. Lua 5.3 con `LUA_USE_POSIX` sobre musl no está modelado.
  - Un rechazo de H1 solo propone una hipótesis: no declara nada. La prueba que cuenta es la de los 20 giros siguientes.
- **Hipótesis congeladas.** Si `prng_fit` propone un generador y una semilla, congela la hipótesis en SESSION.md, numerada y con la hora, antes del siguiente giro. Después cuenta los aciertos exactos en los 20 giros siguientes.
  - Como máximo 71 hipótesis congeladas en toda la fase 3. Cada una se acepta solo con p ≤ α/71 (Bonferroni, α = 1 %). Acertar ≥ 5 de 20 lo cumple: por azar ocurre con p = 1,41·10⁻⁴.
  - Es Bonferroni y no Holm porque cada hipótesis se decide al cerrar su ventana, en momentos distintos. El cupo es para toda la fase, no para cada ventana.
  - Las hipótesis se pueden ajustar con HANDS.csv y con los giros ya vistos. Los 20 giros de la prueba tienen que ser posteriores a la congelación.
- **Jackpot** (`lab.jackpot`, T1 y T3). Es una familia aparte, con α = 5 % en toda la fase: 1,67 % en cada punto de control y Holm entre T1 y T3. `analizar` las corre sobre los mismos c giros.
  - T1: el cartel sube con mis apuestas. Necesita el tramo de pausa del punto 4.
  - T3: se cobran más jackpots de los que da el equilibrio.
  - Un rechazo: para y revísalo antes de seguir.
- **Error total.** Falsas alarmas en toda la fase: ≤ 3 % (primaria) + 3 % (secundaria) + 1 % (generador) = 7 %. Con la familia del jackpot (5 %, aparte), ≤ 12 %. Para una falsa ventaja tendría que fallar además la réplica (≤ 5 % si el p real no llega al equilibrio).
- **Potencia de la familia secundaria** (binomial exacta, potencia 80 %, de `python -m lab.registro_ruleta`). Lo justo es 1/38 = 0,0263. Una casilla solo se detecta si sale con p ≥:

| Giros | Batería (casilla más frecuente, α/(22·38) de una cola) | Mejor caso: una casilla fijada de antemano, α = 1 % bilateral |
|---|---|---|
| 100 | 0,156 (×5,92) | 0,112 (×4,25) |
| 300 | 0,089 (×3,38) | 0,067 (×2,56) |
| 1.000 | 0,057 (×2,15) | 0,046 (×1,75) |

  - La primera columna es la de la batería. Es aproximada: trata el máximo de 38 casillas como 38 colas, al nivel más estricto de Holm.
  - La segunda no es una prueba del protocolo. Es la cota que ningún análisis de una casilla cualquiera puede mejorar.
  - Un sesgo justo en el equilibrio del pleno (p = 1/36 frente a 1/38) necesitaría unos 141.850 giros, unas 1.576 h (aproximación normal de una muestra, α = 1 % bilateral). La binomial exacta da ahí una potencia del 79,4 %; las dos cifras las imprime `python -m lab.registro_ruleta`.
  - **Por tanto, la fase 3 solo puede encontrar un defecto grueso o un generador predecible.**

## 6. Reglas de parada

1. **Fila rechazada** (un pago que no cuadra, un salto de saldo en la sesión o entre sesiones, o una hora que no avanza). `giro` no escribe nada, sale con error y no se apuesta más.
   - Relee el saldo dos veces: el contador se anima (B16). Revisa también `--hora`.
   - Si era una mala lectura, repite la orden con el valor bueno.
   - Si es real, haz una captura y apúntalo en SESSION.md (y en FINDINGS.md si es un fallo del casino). Solo entonces repite la orden una vez con `--forzar --nota "causa"`. La fila lleva `[forzado: …]` en las notas.
   - Una orden igual a la última fila con apuesta, o a otra de hace menos de 30 s, se rechaza siempre, también con `--forzar`: repetir el comando no duplica giros. `historial` repetido antes de 30 s tampoco se escribe.
2. **Resultado no visto.** No repitas la apuesta ni hagas la siguiente hasta saber el número (en el panel) y el saldo. Nunca anotes un número deducido.
3. **Desconexión.** Sigue RECOVERY.md y comprueba el saldo antes de volver a apostar. Tras más de 30 min sin giros empieza otra sesión. Si el saldo cambió, `giro` lo rechaza como salto entre sesiones: compruébalo, apúntalo en SESSION.md y repite con `--forzar --nota`. `estado` lista esos cambios.
4. **Sin progresiones.** Siempre 1.000 al caballo 2/5, también después de una racha. La única excepción es el bloque de la réplica (punto 5).
5. **Fin.** La fase termina en cualquiera de estos casos:
   - se llega a 1.000 giros;
   - el saldo no llega para una ficha;
   - el usuario lo pide;
   - el punto 5 confirma una ventaja. En ese caso, para y háblalo con el usuario antes de cualquier otra apuesta.

   **Por qué 1.000 giros y no «hasta adivinar el algoritmo».** La petición fue apostar hasta adivinar el algoritmo. El protocolo se para antes, por presupuesto y por potencia:
   - Coste: 1.000 giros cuestan de media unas 52.600 fichas (±127.103), algo más del 10 % del saldo de prueba, en unas 11 h.
   - Con 1.000 giros ya se ven, con potencia ≥ 80 %: el 10 a ×2 (93 %), una casilla apostada enfriada a la mitad (92 %) y una casilla cualquiera a ×2,15 (batería). Un generador sembrado con la hora en cada giro (H1 de `lab.prng_fit`) se vería con decenas de giros, no con miles.
   - Lo que queda fuera es caro. Un caballo a ×1,5 pide 1.196 giros (a 1.000 la potencia es del 74 %). Un sesgo justo en el equilibrio del pleno pide unos 141.850 giros, con una pérdida esperada de unos 7,5 millones de fichas (141.850 × 52,6), casi 15 veces el saldo de prueba.
   - Si el servidor siembra bien su generador, ningún número de giros lo adivina desde fuera (punto 7).

   **Qué justificaría una fase 4.** Solo una de estas cosas:
   - una señal en un punto de control (familia primaria o secundaria) que pase su única réplica;
   - una hipótesis de generador aceptada (≥ 5 de 20 con su cupo de Bonferroni);
   - un dato nuevo de fuera de la mesa que dé una hipótesis concreta (el código del recurso, una regla publicada del jackpot).
   La fase 4 tendría su propio protocolo y su presupuesto, fijados antes de su primer giro, y el riesgo dicho en el chat (regla 1). Sin nada de eso, más giros solo suman pérdida esperada.
6. **Cambios en el código del laboratorio.** No se apuesta hasta que pase `python -m lab.registro_ruleta test`.

## 7. Nota honesta

- Si el servidor siembra bien su generador, nada de esto predice nada. En ese caso lo esperado es «sin ventaja» y unas −52.600 fichas a los 1.000 giros.
- Lua 5.4 sin `math.randomseed` se siembra con la hora (en segundos) de cuando se abre la librería math y con la dirección del estado Lua. Eso sale del código de Lua 5.4 (`randseed` en `lmathlib.c`), no de una prueba. Lo comprobado con lupa es otra cosa: que el generador de Lua 5.4 del laboratorio da los mismos números que el real con cada semilla. Lo comprueba el autotest de `lab.prng_fit`, que corre `python -m lab.selftest` (con `LAB_REQUIERE_LUPA=1`, como en la integración continua, falla si falta lupa).
- En teoría, esa semilla tiene poca entropía. Pero desde fuera no se conoce ni la dirección ni cuántos números se han sacado ya, así que en la práctica no se puede predecir.
- Lua 5.1–5.3 usan `rand()`/`random()` de C, que sin `srand` arranca siempre igual.
- Quien tenga acceso al código del recurso `casino` puede mirar cómo sale el número: qué función se usa, si se llama a `math.randomseed`, con qué semilla y cuándo. Eso responde en minutos lo que miles de giros apenas pueden sugerir. Si encuentra un fallo, lo correcto es arreglarlo, como con B17.

## 8. Lecciones que aplican (docs/LECCIONES.md)

- **Regla 1.** Da el riesgo en el chat antes del primer giro, con las cifras del punto 2.
- **Regla 2.** Separa lo comprobado de lo supuesto: el 17:1 es un supuesto hasta el primer acierto.
- **Regla 3.** Haz dos lecturas estables antes de anunciar un fallo.
- **Regla 4.** Mira y actúa en llamadas distintas. Nunca pongas un clic o un Enter en el mismo lote que la captura que lo comprueba.
- **Regla 5.** Haz zoom después de cada tecla o clic, y repítelo una sola vez.
- **Regla 6.** Cuadra cada fila antes de guardarla (lo hace `giro`). Da el saldo como «Saldo X; Y en juego».
- Usa siempre la hora del PC. Las marcas de las herramientas van en UTC (la hora del PC menos 1 h en invierno). En GIROS.csv cada hora lleva su desfase.
