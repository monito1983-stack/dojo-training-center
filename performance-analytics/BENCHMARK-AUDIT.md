# DOJO Benchmark 100 · diagnosi prima della modifica

La PWA su main (da2fa4c) incorpora il sito esterno. Il Worker di Sites v7
(a02677c, indice del 16 dicembre 2026) ha lo stesso HTML e lo stesso template
Worker del ramo fitds-beta-multiuser (776846b), una volta isolati i dati
incorporati. Il ramo contiene anche una dashboard v1 autonoma, diversa dalla beta.
Il deploy avviene separatamente mediante scripts/package_fitds_beta.py e Sites.

## Riproduzione

Recuperare l'indice dalla versione pubblicata con scripts/recover_fitds_snapshot.py.
Su 513 gare a catalogo, 485 Verify letti, 16 senza link e 12 irrisolti. Su
5.257 chiavi nominative, solo 179 hanno almeno un record completo con riferimento
ufficiale per tutti gli stage (396 record prima di risolvere eventuali omonimie).
615.772 righe hanno HF, 613.530 una percentuale osservata nel Verify, soltanto
3.010 un riferimento Stage. Altre 2.440 righe non hanno HF individuale.

Il workflow fitds-beta-index estrae il dataset dimostrativo di Jacopo Ioppolo
come unica sorgente ufficiale. build_fitds_beta.py prende stage_results[0] di
ciascuna delle sole 13 gare (2025–26), esige la stessa divisione e ha un ramo
speciale per il suo nome. L'aggiornamento incrementale passa una lista vuota.
Il campo 13 dello stage è solo la percentuale osservata. Il campo 14, che
contiene anche i punti massimi, rimane quasi sempre nullo. Non è lecito usare
la media del campo 13 per ricostruire un risultato ponderato.

Ioppolo ha quindi 13 risultati su 24, Nicola Conversa 6 su 66. Nella gara 1327
del 2024 entrambi ne sono privi anche se la classifica Stage riporta, ad esempio,
per lo stage 1 Classic HF 3,0752 e massimo 60, con HF individuale 2,6791 per
Conversa. Nella gara 1465 Ioppolo ha il riferimento Standard Optics e Conversa
non ha quello Open. Il problema dipende dai riferimenti importati, non dal nome
inserito nella ricerca né da un guasto del motore SVG.

## Altri riscontri

- normalize richiede anche officialPoints già calcolati per ogni atleta, non
  necessari se sono noti HF e massimi. La UI cambia automaticamente indicatore
  senza spiegare l'assenza del Benchmark. Il grafico omette le gare senza data
  e può fallire su date non valide. La gara 1688 ha anno 2026 ma data 2022.
- I Verify per stage senza divisione o HF, le tabelle non estratte e le righe
  discordanti richiedono esclusioni esplicite. Gli alias testuali non sono
  uniformi e alcune intestazioni corrotte risultano DIV:DIV:DIV:.
- Il builder e il vecchio merge usano quattro anni fissi anche se la procedura
  incrementale è già in grado di scoprire stagioni nuove.
