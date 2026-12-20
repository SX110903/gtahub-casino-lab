# Graph Report - GTAHUB-Casino-Analysis  (2026-12-20)

## Corpus Check
- 34 files · ~68,360 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 6 file(s) not represented in the graph (top: (none) 3, .csv 3)

## Summary
- 645 nodes · 1530 edges · 21 communities (20 shown, 1 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 122 edges (avg confidence: 0.86)
- Token cost: 610,233 input · 0 output

## Community Hubs (Navigation)
- Registro de giros y protocolo
- Batería de tests del RNG
- Ajuste de PRNG
- Chequeo RNG y estrategias
- Monte Carlo y jackpot
- Bug B17 (minimax)
- Meta y política óptima
- Matemáticas de las apuestas
- Hallazgos B1–B16
- Auditoría de ventaja
- CI y selftest
- Lecciones y B17
- Comparación de estrategias
- Recuperación y sesión
- Plan del millón
- Salida de la auditoría
- Reglas de sesión
- Evidencia B17 (A,A,K)
- Evidencia B17 (aviso)
- Jackpot y High Limit
- Evidencia B17 (A,A)

## God Nodes (most connected - your core abstractions)
1. `GTAHUB Casino Lab (README)` - 27 edges
2. `_selftest()` - 25 edges
3. `informe()` - 22 edges
4. `_selftest()` - 21 edges
5. `_selftest()` - 21 edges
6. `FINDINGS - findings and anomalies` - 21 edges
7. `informe()` - 19 edges
8. `informe()` - 18 edges
9. `LECCIONES.md - lecciones de la sesión del casino (19-20 dic 2026)` - 18 edges
10. `_selftest()` - 17 edges

## Surprising Connections (you probably didn't know these)
- `Bold play / optimal goal-reaching strategy` --semantically_similar_to--> `Optimal by-balance strategy (32.91%)`  [INFERRED] [semantically similar]
  README.md → docs/ESTRATEGIA_1M.md
- `χ² de las 100 manos jugadas frente al modelo (3,95; 4 gl)` --semantically_similar_to--> `Validación Monte Carlo frente al cálculo exacto`  [INFERRED] [semantically similar]
  docs/PROBABILIDADES.md → analisis/mc_run.txt
- `Ruina del jugador (P(meta) ≤ S/G)` --references--> `fija()`  [EXTRACTED]
  docs/MATEMATICAS.md → lab/meta.py
- `Ruina del jugador (P(meta) ≤ S/G)` --references--> `resumen()`  [EXTRACTED]
  docs/MATEMATICAS.md → lab/meta.py
- `Réplica única contra el punto de equilibrio (Clopper-Pearson, α = 5 %)` --references--> `replica()`  [EXTRACTED]
  docs/PROTOCOLO_FASE3.md → lab/registro_ruleta.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Observed blackjack rules yielding -3.34% EV** — docs_findings_b1, docs_findings_b3, docs_findings_b4, docs_findings_b5, docs_findings_b10, readme_blackjack_ev [EXTRACTED 1.00]
- **Candidate paths to a player edge (RNG, bug, jackpot)** — readme_three_paths_to_win, readme_phase_3_data_collection, docs_findings_b17, docs_estrategia_1m_jackpot_max_payout_hypothesis [INFERRED 0.85]
- **Choosing a plan to reach 1,000,000 under constraints** — docs_estrategia_1m_ceiling_34_9, docs_estrategia_1m_optimal_by_balance, docs_estrategia_1m_fair_straight, docs_estrategia_1m_fixed_straight_12000, docs_estrategia_1m_bet_cap_20000, docs_estrategia_1m_mission_rule [EXTRACTED 1.00]
- **Argumento de que ningún sistema de apuestas gana** — docs_matematicas_supermartingala, docs_matematicas_teorema_parada_opcional, docs_matematicas_identidad_total_apostado, docs_matematicas_martingala_doblar, docs_matematicas_criterio_kelly [EXTRACTED 1.00]
- **Tres únicos caminos hacia una ventaja (probabilidades, pagos, jackpot)** — docs_matematicas_tres_caminos_ventaja, docs_matematicas_generador_sesgado, docs_matematicas_generador_predecible, docs_matematicas_fallo_b17, docs_matematicas_modelos_jackpot [EXTRACTED 1.00]
- **Análisis de cada punto de control de la fase 3 (orden de analizar)** — docs_protocolo_fase3_puntos_control, docs_protocolo_fase3_familia_primaria, docs_protocolo_fase3_familia_secundaria, docs_protocolo_fase3_busqueda_h1, docs_protocolo_fase3_familia_jackpot [EXTRACTED 1.00]
- **Planes comparados para llegar a 1.000.000 fichas** — docs_session_plan_pleno_12000, analisis_run2_politica_optima_saldo, analisis_run2_bold_play, analisis_run2_bj_fijo_20000_sin_doblar, docs_session_ruina_jugador [INFERRED 0.85]
- **Auditoría estadística del blackjack de GTAHUB** — analisis_edge_audit_out_generador_sin_sesgo, analisis_edge_audit_out_t10_palos, analisis_edge_audit_out_d3_bj_crupier, analisis_edge_audit_out_potencia, analisis_edge_audit_out_holm [EXTRACTED 1.00]
- **Cuadre de la cadena de saldos (filas 101 y 116)** — docs_lecciones_cuadrar_filas, analisis_edge_audit_out_saltos_saldo, docs_session_desconexion_0945 [INFERRED 0.85]
- **Hand 137 state where B17 miscount occurs** — evidencias_b17_mano137_aak_marca_22_player_hand_a_a_k, evidencias_b17_mano137_aak_marca_22_dealer_upcard_8, evidencias_b17_mano137_aak_marca_22_bet_and_balance, evidencias_b17_mano137_aak_marca_22_bug_b17 [EXTRACTED 1.00]
- **B17 ace-valuation bug evidence: hand 137 A,A=12 is the pre-hit state before A,A,K shows 22** — evidencias_b17_mano137_aa_marca_12_hand_137, evidencias_b17_mano137_aa_marca_12_soft_ace_valuation, evidencias_b17_mano137_aa_marca_12_bug_b17 [INFERRED 0.75]
- **Blackjack round-end UI: bust result, balance debit, next-bet prompt** — evidencias_b17_mano137_aviso_te_pasaste_mala_suerte_popup, evidencias_b17_mano137_aviso_te_pasaste_balance_hud, evidencias_b17_mano137_aviso_te_pasaste_actualizar_apuesta_panel [INFERRED 0.85]

## Communities (21 total, 1 thin omitted)

### Community 0 - "Registro de giros y protocolo"
Cohesion: 0.05
Nodes (51): datos/GIROS.csv (registro de giros), Muestra confirmatoria (fuente=apuesta, mesa=negra-exit), Panel de historial (no cuenta para las pruebas), Procedimiento de anotación de cada giro, Puntos de control: 100, 300 y 1.000 giros, lecturas(), _acum(), analizar() (+43 more)

### Community 1 - "Batería de tests del RNG"
Cohesion: 0.05
Nodes (47): _acf(), bateria(), chi2_sf(), _chi2_tabla(), _colas(), contar(), _coste(), detectable() (+39 more)

### Community 2 - "Ajuste de PRNG"
Cohesion: 0.05
Nodes (38): aciertos_necesarios(), ajuste_hora(), una(), buscar(), _cadena(), casillas(), cobertura(), colas() (+30 more)

### Community 3 - "Chequeo RNG y estrategias"
Cohesion: 0.07
Nodes (30): add_bj(), add_r(), bj_fixed(), chain(), combo_fixed(), fixed(), optimise(), r_fixed() (+22 more)

### Community 4 - "Monte Carlo y jackpot"
Cohesion: 0.09
Nodes (25): bj_hand(), check_bj(), run(), Modelos del jackpot (a–d), Familia del jackpot: T1 y T3 (α = 5 % en la fase), Tramo de pausa para T1 (más de 30 min entre giros), cola_binomial(), _d() (+17 more)

### Community 5 - "Bug B17 (minimax)"
Cohesion: 0.08
Nodes (27): _accion(), carta(), _celdas(), crupier(), _crupier_aa(), dist(), datos_bj(), ev_juego() (+19 more)

### Community 6 - "Meta y política óptima"
Cohesion: 0.10
Nodes (26): Primera sesión: pleno fijo de 12.000 (P(meta) 27,60 %), Independencia de los giros (sin memoria), _acciones(), bold(), _cadena(), dec(), _denso(), dist_bj() (+18 more)

### Community 7 - "Matemáticas de las apuestas"
Cohesion: 0.08
Nodes (31): MATEMATICAS.md: matemáticas del casino, EV del blackjack con reglas reales (−3,342 %), Casillas alcanzables por la entrada automática (10, 2/5, 7/8; FINDINGS R3), Comprobado frente a supuesto (pagos 35:1 y 17:1 sin verificar), Corrección de Holm, Varianza y desviación típica por apuesta, Estrategia óptima de 1 apuesta por giro (48,03 %, residuo de Bellman), Fallo B17 del blackjack (A,A + K contado como 22) (+23 more)

### Community 8 - "Hallazgos B1–B16"
Cohesion: 0.13
Nodes (24): FINDINGS - findings and anomalies, B1: natural blackjack pays 1:1, not 3:2, B10: repeated cards - infinite deck, no card counting, B13: dealer blackjack revealed late, B16: notice amount vs balance (discarded, animated counter), B2: natural not auto-resolved, B3: no pair splitting, B4: no insurance or surrender (+16 more)

### Community 9 - "Auditoría de ventaja"
Cohesion: 0.10
Nodes (13): binom_cdf(), chi2_sf(), cont_stat(), f_ci(), cdf_le(), norm_p2(), pbinom_pmf(), pclass() (+5 more)

### Community 10 - "CI y selftest"
Cohesion: 0.19
Nodes (8): tests.yml CI workflow, LAB_REQUIERE_LUPA=1, tests job (Python 3.11 / 3.14 matrix), _casino(), _lab(), main(), lupa (optional real-Lua runtime), numpy>=2

### Community 11 - "Lecciones y B17"
Cohesion: 0.21
Nodes (13): Dealer blackjack shortfall (1 vs 4.9 expected), Edge audit (no advantage demonstrated), Log corrections (hand 116, hands 119/121, suits), B17: A,A + ten-value card counted as 22, B5: dealer stands on soft 17 (S17), B9: dealer panel draws only 3 cards, LECCIONES.md - lecciones de la sesión del casino (19-20 dic 2026), Ajuste «Método de entrada del ratón» = Windows (+5 more)

### Community 12 - "Comparación de estrategias"
Cohesion: 0.23
Nodes (13): Validación Monte Carlo frente al cálculo exacto, run2.txt - comparación de estrategias hacia 1.000.000, Blackjack fijo 20.000 sin doblar (2,84 % de llegar a 1 M), Blackjack sin dobles: EV -4,68 %, Bold play rojo/negro (Dubins-Savage), sin tope, Política óptima por saldo (tope 20.000; 32,9 %), PROBABILIDADES.md - probabilidades del blackjack de GTAHUB Orion, χ² de las 100 manos jugadas frente al modelo (3,95; 4 gl) (+5 more)

### Community 13 - "Recuperación y sesión"
Cohesion: 0.20
Nodes (13): B15: blue tables are blackjack, Caja de fichas («Cambio de divisas», 1:1 sin comisión), RECOVERY - how to resume, Chip cashier 'Cambio de divisas' (1:1, no fee), CitizenFX client logs, Reconnection procedure, Sala blanca (blackjack tables), Server restart recovery steps (+5 more)

### Community 14 - "Plan del millón"
Cohesion: 0.27
Nodes (7): justo(), solve(), ESTRATEGIA_1M - from 349,000 to 1,000,000 chips, 20,000 per-play stake cap, 'Fair' straight bet (remaining / 35, max 20,000; 32.40%), Fixed 12,000 straight bet on 10 (27.60%), Optimal by-balance strategy (32.91%)

### Community 15 - "Salida de la auditoría"
Cohesion: 0.39
Nodes (9): edge_audit_out.txt - auditoría de ventajas, D3: frecuencia de blackjack del crupier (1 confirmado de 127), EV de la ruleta americana -5,263 % por apuesta, Pruebas del generador de cartas (T1-T13): sin sesgo aprovechable, Corrección de Holm sobre todas las pruebas, Análisis de potencia (92.119 manos para detectar 1 punto de EV), T10: palos no uniformes (tréboles leídos como picas), B11: five-2s streak (discarded) (+1 more)

### Community 17 - "Evidencia B17 (A,A,K)"
Cohesion: 0.43
Nodes (6): Evidence B17: hand 137 A-A-K shown as 22, Bet 5.000 / Balance 349.000 at hand 137, GTAHUB Orion blackjack HUD (Dealer / Mano / Apuesta actual / Balance panels), Bug B17 (A,A,K counted as 22 instead of 12), Dealer: 8 of hearts up + hole card (badge 8), Player hand: A diamonds, A hearts, K spades (badge 22)

### Community 18 - "Evidencia B17 (aviso)"
Cohesion: 0.43
Nodes (7): B17 evidence: hand 137 bust notice screenshot, Actualizar apuesta panel (5.000 bet, 5s timer, N/Y keys, Apostar), Chip balance HUD (349.000), Casino blackjack table (GTAHUB Orion), Bug B17 (bust declared on hand 137), GTAHUB.GG 3.0 Orion server, MALA SUERTE bust popup (Te pasaste de 21, -5.000)

### Community 19 - "Jackpot y High Limit"
Cohesion: 0.60
Nodes (4): Jackpot = 36 x max bet hypothesis, R2: per-table jackpot (18M / 3.6M), High Limit room (white-chair roulettes, jackpot 18M), Ruleta negra (max 100,000, jackpot 3.6M)

### Community 20 - "Evidencia B17 (A,A)"
Cohesion: 0.70
Nodes (4): B17 evidence: hand 137 A,A shown as 12, Casino blackjack HUD (Dealer / Mano / Apuesta actual / Balance panels), Bug B17 (ace valuation: A,A,K counted as 22), Hand 137: player A-diamonds A-hearts = 12 vs dealer 8 (hole card down), bet 5.000, balance 349.000

## Ambiguous Edges - Review These
- `datos/HANDS.csv (hand log)` → `B17: A,A + ten-value card counted as 22`  [AMBIGUOUS]
  docs/FINDINGS.md · relation: references
- `Bug B17 (bust declared on hand 137)` → `Casino blackjack table (GTAHUB Orion)`  [AMBIGUOUS]
  evidencias/B17_mano137_aviso_te_pasaste.jpg · relation: conceptually_related_to

## Knowledge Gaps
- **11 isolated node(s):** `Inside Track (unstudied game)`, `Assumed straight 35:1 / split 17:1 payouts (unverified)`, `Phase 4 - report`, `numpy>=2`, `B2: natural not auto-resolved` (+6 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 191 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **What is the exact relationship between `datos/HANDS.csv (hand log)` and `B17: A,A + ten-value card counted as 22`?**
  _Edge tagged AMBIGUOUS (relation: references) - confidence is low._
- **Why does `GTAHUB Casino Lab (README)` connect `Hallazgos B1–B16` to `Registro de giros y protocolo`, `Batería de tests del RNG`, `Ajuste de PRNG`, `Chequeo RNG y estrategias`, `Monte Carlo y jackpot`, `Bug B17 (minimax)`, `Meta y política óptima`, `Matemáticas de las apuestas`, `CI y selftest`, `Lecciones y B17`, `Comparación de estrategias`, `Recuperación y sesión`, `Plan del millón`, `Jackpot y High Limit`?**
  _High betweenness centrality (0.192) - this node is a cross-community bridge._
- **What connects `Inside Track (unstudied game)`, `Assumed straight 35:1 / split 17:1 payouts (unverified)`, `Phase 4 - report` to the rest of the system?**
  _11 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Registro de giros y protocolo` be split into smaller, more focused modules?**
  _Cohesion score 0.05207835642618251 - nodes in this community are weakly interconnected._
- **What is the exact relationship between `Bug B17 (bust declared on hand 137)` and `Casino blackjack table (GTAHUB Orion)`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._
- **Why does `LECCIONES.md - lecciones de la sesión del casino (19-20 dic 2026)` connect `Lecciones y B17` to `Chequeo RNG y estrategias`, `Hallazgos B1–B16`, `Comparación de estrategias`, `Recuperación y sesión`, `Salida de la auditoría`, `Reglas de sesión`?**
  _High betweenness centrality (0.047) - this node is a cross-community bridge._
- **Should `Batería de tests del RNG` be split into smaller, more focused modules?**
  _Cohesion score 0.050580997949419004 - nodes in this community are weakly interconnected._