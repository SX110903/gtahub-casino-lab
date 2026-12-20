# Protocolo de la fase 3: recogida de giros de ruleta

Fijado el 20-12-2026, antes del primer giro de la fase. Revisado el mismo día, también antes del primer giro, tras una verificación independiente (muestra, potencia exacta, réplica contra el equilibrio, cadena de saldos). Cambiarlo después de ver datos invalida las pruebas del punto 5.

Herramienta: `lab/registro_ruleta.py` (archivo `datos/GIROS.csv`). Horas siempre del PC (UTC+1).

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
- **El pago 17:1 es un supuesto.** Nunca se ha visto ganar una apuesta de ruleta en GTAHUB. El primer acierto lo comprueba: saldo +17.000 respecto a antes de apostar. Si el pago no cuadra, `giro` rechaza la fila.
- Sin progresiones: ni subir tras perder, ni cambiar de casilla ni de importe, pase lo que pase.
- Una sola mesa: la ruleta negra (`negra-exit`, valor por defecto de `--mesa`). El jackpot va por tipo de mesa, y el generador podría ir igual. Un giro anotado con otra `--mesa` queda en el archivo pero no entra en la muestra.

## 4. Qué anotar en cada giro

Cada acción que cuesta fichas va en una llamada distinta de la captura que la comprueba.

1. Zoom al saldo, con nada en juego. Ese es `saldo_antes`, y debe coincidir con el `saldo_despues` del giro anterior.
2. Zoom para confirmar que el marcador está en el caballo 2/5. Clic para poner la ficha sin mover el marcador.
3. Zoom para comprobar «Apuesta actual 1.000» y que el saldo bajó 1.000. Si no cambió nada, repite el clic una sola vez.
4. Zoom cada segundo hasta el aviso del resultado y lee el número. Si no lo ves claro, aplica la regla 6.2.
5. Espera 2–3 s a que el contador del saldo se pare y léelo dos veces: es `saldo_despues`. Lee también el jackpot del cartel.
6. Anótalo enseguida, porque la hora de la fila es la del PC al ejecutar la orden (con milisegundos):
   `python -m lab.registro_ruleta giro <n> --saldo-antes X --saldo-despues Y --jackpot J`
   La orden comprueba la casilla, la apuesta, el pago y la cadena de saldos. Si rechaza la fila, no escribe nada: para (punto 6.1). Si avisa de un cambio de saldo entre sesiones (INFO), la fila sí se escribe; apunta la causa en SESSION.md antes de seguir.

**Panel de historial** (`python -m lab.registro_ruleta historial n1 n2 …`, de izquierda a derecha):

- Léelo al sentarte, antes de la primera apuesta de cada sesión: son giros que no viste.
- La primera vez, léelo después de anotar 6 giros y compáralo con tus 6 últimos números. Así sabrás en qué lado queda el más reciente y si el panel es de esta mesa. Apúntalo en una nota.
- Si no viste el número de un giro con apuesta, léelo del panel y anótalo como `giro` (tienes el saldo), con `--nota "número leído del panel"`, no como `historial`.
- Las filas de historial no cuentan para las pruebas: su orden y su hora son inciertos.

## 5. Análisis fijado de antemano

- **Muestra confirmatoria.** Solo las filas de `datos/GIROS.csv` con `fuente=apuesta` y `mesa=negra-exit`, en el orden del archivo. Las filas forzadas cuentan: el número se vio, lo dudoso es el saldo.
- **Fuera de la prueba.** Los 30 giros de ruleta de HANDS.csv (29 de `negra-exit` y 1 de `high-limit-2`) se miraron antes de fijar este protocolo. Son exploratorios: sirven para proponer hipótesis del generador, nunca entran en la prueba de sesgo. Tampoco entran el panel de historial ni otras mesas. `cargar_giros(historial=False)` sí mezcla HANDS.csv y GIROS.csv, así que `python -m lab.rng_tests` o `python -m lab.prng_fit` lanzados a mano son exploración.
- **Puntos de control:** 100, 300 y 1.000 giros de la muestra. `giro` avisa al llegar a cada uno. Ejecuta entonces `python -m lab.registro_ruleta analizar` antes de seguir. Corre `lab.rng_tests` y `lab.prng_fit` sobre los c primeros giros de la muestra (c = el último punto alcanzado), aunque ya haya más, e imprime cuántos giros probó cada módulo. `analizar --control 100` repite un punto anterior con los mismos datos. Lo que se mire fuera de esto es exploratorio y no sirve como prueba.
- **Sesgo** (`lab.rng_tests`). Una prueba cuenta solo si su p Holm es menor que 0,01 (Holm sobre las 22 pruebas de la batería; la marca `*` del módulo usa 0,05 y no decide). Con 3 puntos de control, la probabilidad de alguna falsa alarma en la fase es ≤ 3 % (cota de la unión: vale aunque las muestras se solapen). Una señal no es una ventaja. Para declarar ventaja:
  1. Antes del primer giro del bloque, escribe en SESSION.md una sola hipótesis: una apuesta de ALCANZABLES (pleno al 10, caballo 2/5 o caballo 7/8) y el tamaño del bloque (el del punto de control donde salió la señal).
  2. Juega ese bloque de giros nuevos.
  3. `python -m lab.registro_ruleta replica ACIERTOS GIROS --apuesta X`. Es una binomial exacta de una cola contra el punto de equilibrio: H0 p ≤ 1/36 para el pleno, H0 p ≤ 1/18 para un caballo (sus dos casillas juntas), α = 5 %. Da también la cota inferior al 95 % (Clopper-Pearson). Hay ventaja solo si esa cota supera el equilibrio, que es la misma condición que p ≤ 5 %.
  - Una réplica contra lo justo (1/38) no basta: puede pasar con un p real por debajo del equilibrio.
  - Aciertos mínimos en el bloque nuevo (de `python -m lab.registro_ruleta`):

| Apuesta | Equilibrio | 100 giros | 300 giros | 1.000 giros |
|---|---|---|---|---|
| pleno-10 | 1/36 = 0,0278 | 7 (0,070) | 14 (0,047) | 38 (0,038) |
| caballo-2-5 o caballo-7-8 | 1/18 = 0,0556 | 11 (0,110) | 24 (0,080) | 69 (0,069) |

- **Generador** (`lab.prng_fit`). Si propone un generador y una semilla, congela la hipótesis en SESSION.md, numerada y con la hora, antes del siguiente giro. Después cuenta los aciertos exactos en los 20 giros siguientes.
  - Como máximo 71 hipótesis congeladas en toda la fase 3. Cada una se acepta solo con p ≤ α/71 (Bonferroni, α = 1 %). Acertar ≥ 5 de 20 lo cumple: por azar ocurre con p = 1,41·10⁻⁴.
  - Es Bonferroni y no Holm porque cada hipótesis se decide al cerrar su ventana, en momentos distintos. El cupo es para toda la fase, no para cada ventana.
  - Las hipótesis se pueden ajustar con HANDS.csv y con los giros ya vistos. Los 20 giros de la prueba tienen que ser posteriores a la congelación.
- **Error total.** Falsas alarmas en toda la fase: ≤ 3 % (sesgo) + 1 % (generador) = 4 %. Para una falsa ventaja de sesgo tendría que fallar además la réplica (≤ 5 % si el p real no llega al equilibrio).
- **Potencia** (binomial exacta, potencia 80 %, de `python -m lab.registro_ruleta`). Lo justo es 1/38 = 0,0263. Una casilla solo se detecta si sale con p ≥:

| Giros | Batería real (casilla más frecuente, α/(22·38) de una cola) | Mejor caso: una casilla fijada de antemano, α = 1 % bilateral |
|---|---|---|
| 100 | 0,156 (×5,92) | 0,112 (×4,25) |
| 300 | 0,089 (×3,38) | 0,067 (×2,56) |
| 1.000 | 0,057 (×2,15) | 0,046 (×1,75) |

  - La primera columna es la de la prueba que de verdad se hace. Es aproximada: trata el máximo de 38 casillas como 38 colas, al nivel más estricto de Holm.
  - La segunda no es una prueba del protocolo. Es la cota que ningún análisis puede mejorar.
  - Un sesgo justo en el equilibrio del pleno (p = 1/36 frente a 1/38) necesitaría unos 141.850 giros, unas 1.576 h (aproximación normal de una muestra, α = 1 % bilateral; la binomial exacta da ahí una potencia del 79 %).
  - **Por tanto, la fase 3 solo puede encontrar un defecto grueso o un generador predecible.**

## 6. Reglas de parada

1. **Fila rechazada** (un pago que no cuadra, o un salto de saldo dentro de la sesión). `giro` no escribe nada y no se apuesta más.
   - Relee el saldo dos veces: el contador se anima (B16).
   - Si era una mala lectura, repite la orden con el valor bueno.
   - Si es real, haz una captura y apúntalo en SESSION.md (y en FINDINGS.md si es un fallo del casino). Solo entonces repite la orden una vez con `--forzar --nota "causa"`. La fila lleva `[forzado: …]` en las notas.
   - Una orden idéntica a la fila anterior se rechaza siempre, también con `--forzar`: repetir el comando no duplica giros.
2. **Resultado no visto.** No repitas la apuesta ni hagas la siguiente hasta saber el número (en el panel) y el saldo. Nunca anotes un número deducido.
3. **Desconexión.** Sigue RECOVERY.md y comprueba el saldo antes de volver a apostar. Tras más de 30 min sin giros empieza otra sesión: `giro` no rechaza un saldo distinto, pero lo avisa (INFO), y `estado` lista esos cambios.
4. **Sin progresiones.** Siempre 1.000 al caballo 2/5, también después de una racha.
5. **Fin.** La fase termina en cualquiera de estos casos:
   - se llega a 1.000 giros;
   - el saldo no llega para una ficha;
   - el usuario lo pide;
   - el punto 5 confirma una ventaja. En ese caso, para y háblalo con el usuario antes de cualquier otra apuesta.
6. **Cambios en el código del laboratorio.** No se apuesta hasta que pase `python -m lab.registro_ruleta test`.

## 7. Nota honesta

- Si el servidor siembra bien su generador, nada de esto predice nada. En ese caso lo esperado es «sin ventaja» y unas −52.600 fichas a los 1.000 giros.
- Lua 5.4 sin `math.randomseed` se siembra con el segundo de arranque y la dirección del estado Lua (comprobado con lupa). En teoría es poca entropía. Pero desde fuera no se conoce ni la dirección ni cuántos números se han sacado ya, así que en la práctica no se puede predecir.
- Lua 5.1–5.3 usan `rand()`/`random()` de C, que sin `srand` arranca siempre igual.
- Quien tenga acceso al código del recurso `casino` puede mirar cómo sale el número: qué función se usa, si se llama a `math.randomseed`, con qué semilla y cuándo. Eso responde en minutos lo que miles de giros apenas pueden sugerir. Si encuentra un fallo, lo correcto es arreglarlo, como con B17.

## 8. Lecciones que aplican (docs/LECCIONES.md)

- **Regla 1.** Da el riesgo en el chat antes del primer giro, con las cifras del punto 2.
- **Regla 2.** Separa lo comprobado de lo supuesto: el 17:1 es un supuesto hasta el primer acierto.
- **Regla 3.** Haz dos lecturas estables antes de anunciar un fallo.
- **Regla 4.** Mira y actúa en llamadas distintas. Nunca pongas un clic o un Enter en el mismo lote que la captura que lo comprueba.
- **Regla 5.** Haz zoom después de cada tecla o clic, y repítelo una sola vez.
- **Regla 6.** Cuadra cada fila antes de guardarla (lo hace `giro`). Da el saldo como «Saldo X; Y en juego».
- Usa siempre la hora del PC. Las marcas de las herramientas van en UTC (la hora del PC menos 1 h).
