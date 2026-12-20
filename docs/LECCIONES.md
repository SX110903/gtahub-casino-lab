# Lecciones de la sesión del casino (19–20 de diciembre de 2026)

Errores de la sesión, para no repetirlos. Seis agentes revisaron toda la sesión: cinco leyeron un tramo del registro cada uno y el sexto, los archivos de esta carpeta. Después, otros agentes comprobaron cada error contra el registro y los archivos.

- 96 posibles errores.
- 73 confirmados, 6 dudosos y 17 descartados.
- Las horas están en hora del PC.

## Resultado

- Se empezó con 374.000 fichas y se acabó con 1.000.
- Hasta la mano 137 (blackjack y pruebas de ruleta) se perdieron 25.000.
- El plan de pleno fijo de 12.000 al 10 perdió 348.000: 29 giros sin acertar.
- Perderlo todo era el resultado más probable del plan (≈72 %). No lo expliqué con números concretos antes de empezar.
- No se ha encontrado estrategia ganadora. Los dos juegos analizados tienen EV negativo: blackjack −3,34 % y ruleta −5,26 % (color 1:1 y columna 2:1 vistos el 20-12; el pleno 35:1 aún es un supuesto). Inside Track y los demás juegos del casino no se han estudiado: quedan como camino abierto.

## Las 10 reglas principales

1. **Explica el riesgo en el chat antes de la primera apuesta.** Incluye estos datos:
   - la probabilidad de llegar a la meta;
   - cuántas apuestas aguanta el saldo;
   - la probabilidad de fallarlas todas;
   - cuánto tarda en pasar.

   Ejemplo: «29 plenos; 46 % de no acertar ninguno; unos 20 min». Si un cálculo queda solo en SESSION.md, el usuario no lo ve.
2. **Separa lo comprobado de lo supuesto.** Antes de jugar el plan, nunca se vio el pago 35:1 del pleno en GTAHUB, ni ninguna apuesta de ruleta ganada. Antes de proponer un plan basado en un pago, compruébalo con la apuesta mínima o pregunta al usuario.
3. **No anuncies un bug sin dos lecturas estables.** Los avisos y el saldo se animan. Espera 2–3 s o cuadra la cuenta con la diferencia de saldo.
4. **Mira y actúa en llamadas distintas.** No pongas nunca una tecla que cuesta fichas (Enter) detrás de una captura del mismo lote. Las imágenes llegan solo cuando el lote termina.
5. **Haz zoom después de cada tecla y repítela solo una vez.** La primera tecla de la mano se perdió en 13 de las 35 manos entre la 103 y la 137.
6. **Cuadra cada fila antes de guardarla.** Comprueba que capital_before + net = capital_after, y que capital_before es igual al capital_after de la mano anterior. Usa siempre la hora del PC.
7. **Actualiza los archivos para retomar en el mismo momento del cambio.** Si cambia un límite, una regla o un lugar, corrige RECOVERY.md, STRATEGY.md y SESSION.md a la vez.
8. **Lee tus notas antes de moverte por el casino.** Si a los 2–3 min no encuentras un sitio, pregunta al usuario por una referencia o pídele que coloque al personaje.
9. **Avisa antes de pedir credenciales.** Di primero «escríbela tú en el juego; no la pegues en el chat».
10. **Si el usuario da dos límites distintos, cita los dos.** Aplica el menor y pregunta cuál vale.

## Por tema

### Estrategia y riesgo

- **Blackjack a 5.000 hacia 1 M.** El 0,1 % de llegar se escribió en SESSION.md a las 18:28. El usuario no lo supo hasta 26 manos después. Da ese número en el chat antes de la primera mano.
- **Probabilidad con apuestas de 20.000 inflada unas 4 veces.** Se dio un 12 % usando el EV con dobles, pero con el tope de 20.000 no se puede doblar. Sin dobles (EV −4,68 %) la probabilidad es 2,84 %. Aplica las restricciones del usuario antes de calcular.
- **Ruina mal explicada.** Se dijo «sin perder 6 seguidas», pero la ruina llega con unas 6 apuestas netas perdidas, seguidas o repartidas. Explica la ruina como saldo ÷ apuesta.
- **Rachas a posteriori presentadas como anomalías.**
  - Se dijo que cinco 2 seguidos eran «1 entre 371.293». La probabilidad de ver una racha así en algún punto de 127 manos es 1 entre 334.
  - El χ² de 19,7 a las 25 manos bajó a 8,4 a las 50.
  - Usa la probabilidad de ver una racha igual en cualquier punto de la muestra.
- **Regla del «peek» sin confirmar.** La mano 50 solo prueba el caso de pedir carta: se perdió solo la apuesta base. El caso de doblar contra un blackjack oculto no se probó. Marca cada regla del motor como «confirmada» o «supuesta» e indica la mano que la prueba.
- **Plan de 12.000 parado con 1.000 de saldo.** El cálculo suponía apostar el resto. Escribe la regla de fin antes de empezar.

### Comunicación con el usuario

- **Informe de 50 manos.** No se mandó al chat en el formato pedido. Pega el recuadro cada 50 manos y manda una línea de estado cada pocas manos.
- **Cifras mal dadas al usuario:**
  - Pérdida esperada: «−3.000» en vez de unas −2.000. La métrica «EV esperado» de casino.py suma EV condicionados al reparto y no sirve como pérdida esperada. Usa importe apostado × ventaja de la casa.
  - Probabilidad de la racha: se dio (37/38)^14 cuando había 15 giros.
  - Duración de la búsqueda de la caja: se dijo «20 min» y fueron unos 13 (11 de búsqueda activa).
  - El saldo se dio unas veces con la apuesta en juego descontada y otras sin descontar. Da siempre «Saldo X; Y en juego».
- **Generalizaciones con pocos datos.**
  - «El jackpot es común a todas las mesas», con 2 mesas del mismo tipo vistas. Cada tipo de mesa tiene el suyo.
  - B17, aplicado a «toda mano con dos ases». Las manos 6 y 41 lo contradicen. Acota cada hallazgo a lo que se vio.
- **Peticiones que quedaron a medias sin avisar.** La consulta a ChatGPT no se llegó a hacer y no se dijo. Tras lanzar agentes, Claude se quedó esperando sin retomar el juego.
- **Choque de órdenes sin aclarar.** «No pares» chocaba con la regla de la misión de parar ante un bug que altera el saldo. Plantea el choque al recibir la orden, no cuando ocurre.
- **Mensaje en inglés.** Escribe siempre en español.

### Registro de datos

- **Cartas del crupier sin ver.** En 49 de las 100 filas de CARDS.csv falta alguna carta («?»). La causa fueron las capturas a tiempos fijos. Haz zoom cada segundo hasta que salga el aviso del resultado. Si no se vio, escribe «no visto»; nunca un rango deducido.
- **Mano 6 (5,K,A,A) anotada sin mirar el total del panel.** Era un caso de B17, que no se descubrió hasta 10 h después. En manos con dos ases, anota el total que marca el juego.
- **Palos mal leídos.** Los tréboles se leyeron como picas: 137 picas frente a 7 tréboles. Distingue los palos por la forma y revisa el reparto de palos cada 25 manos.
- **B9 mal marcado.** Se marcó en manos que no lo eran (119 y 121) y faltó en otras (3 y 46). Suma las cartas del panel antes de marcar B9.
- **Filas que no cuadran.**
  - Mano 101: capital_before es 362.000 y la nota dice 363.000.
  - Mano 116: capital_before mal puesto (se corrigió).
  - Los 1.000 que faltaban tras la desconexión se atribuyeron al usuario sin pruebas. Anótalos como ajuste de causa desconocida.
- **Hallazgos retirados que siguen citados.** B16 se descartó, pero HANDS.csv aún lo cita. Al retirar un hallazgo, busca con grep todas sus menciones.
- **Revisión del plan hecha en el giro 26, no en el 25.** La nota de la mano 163 sigue diciendo «25 giros». Saca los recuentos de los hand_id.
- **Horas mezcladas.** SESSION.md mezcla hora del PC, UTC y hora del juego. Usa la hora del PC: las marcas de las herramientas van en UTC, que es la hora del PC menos 1 h.
- **CARDS.csv dejó de rellenarse en la mano 100.** STRATEGY.md pasó unas 100 manos sin actualizar.

### Controles del juego

- **FiveM solo acepta control a pantalla completa** (request_full_control). No mezcles herramientas app_* con las de pantalla completa. Si una ventana tapa el juego, cierra los FiveM_DumpServer viejos con Stop-Process.
- **Teclas perdidas.** Haz zoom al panel (0,250,240,620) después de cada tecla y repítela una vez si no cambió nada. Nunca encadenes dos E sin ver la carta entre medias.
- **Ruleta de sillas blancas.** E abre un menú: flecha izquierda y luego Enter («Jugar»).
- **Ruleta de sillas negras.**
  - La ficha máxima es 10.000. Sube con Y de una en una y mira el valor.
  - Para 12.000, pon dos fichas de 6.000.
  - Comprueba «Apuesta actual» y la bajada del saldo antes del giro.
- **Marcador de la ruleta.** Con entrada automática solo se mueve en diagonal. Se perdieron unos 45 min repitiendo «no puedo» mientras el usuario proponía alternativas (unos 15 min de intentos activos).
  - **Arreglo encontrado el 20-12 a las 21:36:** «Método de entrada del ratón» = Windows en los ajustes de GTA. Era una de las alternativas de la lista de abajo («el ajuste de entrada del ratón»).
  - Si un control falla dos veces, haz la lista completa de alternativas: teclas, rueda, el ajuste de entrada del ratón y mando.
  - Pregunta al usuario cómo se mueve ese control.
- **Antes de cada clic de apuesta**, haz zoom y confirma la casilla bajo el marcador. La apuesta a IMPAR se hizo sin mirar.
- **No pulses teclas que no estén en RECOVERY.md.** Las teclas de inventario 7 y 8 se pulsaron sin saber qué hacían.
- **Mapa.** Se abre con Escape; P no lo abre.

### Navegación por el casino

- **No uses el ratón para la cámara.**
  - Todo movimiento de ratón gira en diagonal hacia abajo a la derecha. Se intentó 24 veces en la sesión.
  - Muévete con W/A/S/D y shift en pulsaciones cortas, con una captura después de cada una.
  - S unos 2,5 s da media vuelta; A o D unos 2 s giran unos 90°.
  - Para enderezar la cámara, corre o siéntate y levántate de una mesa.
- **Lee SESSION.md, FINDINGS.md, RECOVERY.md y la última captura del trayecto antes de moverte.** Para ir a la ruleta se hicieron 51 llamadas antes de mirar las notas, y la ruta ya estaba apuntada.
- **Un nombre por sala.** Las notas usaban varios nombres para las mismas salas («sala blanca», «High Limit», «sala oscura», «mesas moradas», «mesa verde»), y eso mandó a Claude a la sala equivocada.
- **Apunta cada sitio útil en RECOVERY.md**, aunque hoy no se use: caja de fichas, entradas y mesas con mínimo, máximo y ficha máxima.
- **Usa las pistas del usuario al pie de la letra.**
  - Con «junto a la entrada», ve solo a la entrada; no cruces puertas que supones que son otra cosa.
  - Si dijo «dentro del casino», no ofrezcas «fuera del casino».
  - Para un servidor privado, pregunta al usuario antes que buscar en internet.
- **Di «no lo he encontrado», no «no hay».**

### Herramientas

- **No hagas grep sobre el .jsonl crudo de la sesión:** devuelve base64. Extrae los textos con un parser JSON.
- **Mira 3–5 filas reales de HANDS.csv antes de escribir un conteo.** Los naturales van como texto en player_cards, no como decision=BJ.
- **Ejecuta Python con PYTHONIOENCODING=utf-8 en Windows.** Para manos sin cartas vistas, omite pc y up y usa decision=auto.
- **Comprueba el valor de retorno de los helpers de entrada.** mouse_rel.ps1 lo descartaba; mouse_rel2.ps1 cuenta los envíos aceptados.
- **No apuestes mientras se cambia o se prueba el motor.** Espera a que casino.py test pase.
- **Para servicios donde el usuario tiene sesión (ChatGPT)**, usa su Chrome o su app, no el navegador integrado.

### Seguridad

- **Avisa antes de pedir un dato secreto.** Di qué campo no se pega en el chat antes de que el usuario vaya a buscarlo.
- **Ante una desconexión, para en el login.** Apunta la última mano y el saldo, reconecta solo a GTAHUB Orion y, si pide credenciales, para y avisa. Así se hizo a las 09:45 y funcionó.

## Lo que funcionó (repetir)

- **Cuadrar cada pago nuevo con el saldo antes y después.** Así se vio que el natural paga 1:1 y no 3:2 (confirmado 3 veces).
- **Hacer zoom después de cada tecla y repetirla solo si nada cambió.** Nunca hubo dobles apuestas.
- **Usar logr.sh en cada giro** y comprobar que el saldo bajaba 12.000 cada vez.
- **Pedir a un agente que audite HANDS.csv.** Encontró las filas 101 y 116 y los falsos B9.
- **Si sale el aviso de que el usuario está escribiendo**, esperar unos 8 s y repetir la acción.
- **Tras una compactación, hacer una captura antes de pulsar nada.** La primera vez no se hizo; la segunda sí.

## Datos corregidos el 20-12 (tras esta revisión)

- datos/HANDS.csv: mano 101 (capital_before 363.000; los 1.000 que faltan respecto a la mano 100 quedan como causa desconocida, es el único salto de la cadena de saldos), notas de las manos 102, 105 y 108 (B16 descartado), nota de la 163 (26 giros) y la 46 (posible B9).
- docs/FINDINGS.md: B11 descartado (cifra a posteriori), χ² de las 25 manos corregido, B17 acotado al par inicial A,A + carta de valor 10, fila B9 completada.
- docs/STRATEGY.md: el caso de doblar contra un blackjack oculto queda marcado como sin probar.
- docs/SESSION.md: cabecera de estado, horas de la fase de 5.000, cálculo del 12 % corregido a 2,84 % y búsqueda de la caja añadida.
- docs/RECOVERY.md: sin suelo de 367.500, un nombre por sala, controles de navegación y lo que se sabe de la caja.

## Dónde quedó la búsqueda de la caja de fichas

- **Encontrada el 20-12 a las 21:23 por el usuario:** menú «Cambio de divisas», dinero a fichas 1:1 sin comisión. El sitio exacto no se apuntó.
- **Pista del usuario.** Dentro del casino, «junto a la entrada»: la puerta principal y el vestíbulo con el logo Diamond.
- **Recorrido sin verla:**
  - la zona de ruletas con los carteles EXIT;
  - la sala blanca;
  - High Limit;
  - el salón VIP;
  - la puerta de Inside Track y su pasillo;
  - la pared del logo «Diamond Casino».
- **Mapa.** Con Escape. El buscador no encuentra «cajero» ni «casino». El banco más cercano está a 930 m.
- **Personaje.** Quedó en el pasillo de Inside Track.
- **Saldo al cerrar:** 1.000 fichas, $9.286 en efectivo y $24.900 en el banco.
