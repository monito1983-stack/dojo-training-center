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

## Correzione e verifiche

La chiave del riferimento è la terna ID gara, divisione normalizzata e stage
(normalizzando gli zeri iniziali e preservando eventuali lettere). Il numero
concorrente è locale alla gara. Le corrispondenze ambigue sono escluse. Le
divisioni Optics, Production Optics, Standard Optics e Open restano distinte.
Per la gara 1199 i numeri concorrente/stage del gruppo PCC corrispondono alle
184 righe PI del Verify. L'eccezione di nomenclatura vale solo per quell'evento.

Per ogni stage con HF individuale finito e non negativo si usa
`100 × HF / miglior HF di divisione`. La media dei risultati stage è ponderata
per i punti massimi. Si richiedono un riferimento positivo, un massimo positivo
e un'estrazione completa senza duplicati. Un HF zero esplicito è ammesso. Un
HF superiore al riferimento invalida il confronto. Non si arrotonda prima
dell'aggregazione. L'uso uniforme degli HF pubblicati può produrre differenze
di millesimi rispetto ai vecchi punti individuali precompilati.
La percentuale osservata nel Verify resta consultabile separatamente.

### Risultati sullo snapshot v7

Sono stati consultati i documenti Stage di 50 gare del 2023–2026, includendo
quelle di Ioppolo, gare storiche di Conversa e gare con molti partecipanti.
Nessuna nuova scansione integrale. I 3.440 HF di riferimento coincidono con
i migliori HF osservati nei Verify. Due combinazioni prive di un riferimento
completo restano escluse, gara 1380 Revolver stage 7 e gara 1634 Classic stage 4.
In quest'ultima la riga al 100% mostra 102,1084 punti e non dà un massimo
utilizzabile. Il catalogo riporta URL del PDF, data di fine gara e coppie
[HF, punti massimi]. I dati completi degli atleti restano fuori dal repository.

Il controllo locale del Worker ha contato 14.718 risultati calcolabili per
2.245 chiavi nominative. Le altre 3.012 chiavi non hanno un Benchmark completo
in questa versione. Il campione è mirato e non rappresenta una copertura
uniforme della stagione. Il numero di chiavi non equivale necessariamente
al numero di persone diverse.

| Ricerca | Prima | Con la modifica | Gare confermate |
| --- | ---: | ---: | ---: |
| Jacopo Ioppolo | 13 | 24 | 24 |
| Nicola Conversa | 6 | 44 | 66 |
| Campione con due divisioni | 0 | 45 | 119 |
| Campione con sette divisioni | 0 | 22 | 101 |
| Solo Standard | 0 | 39 | 97 |
| Solo Production | 0 | 38 | 93 |
| Campione con cinque divisioni | 0 | 35 | 90 |
| Una gara completa | 0 | 1 | 1 |
| Verify senza divisione né HF | 0 | 0 | 1 |
| Gara senza riferimento Stage | 0 | 0 | 1 |

La copertura per atleta è il rapporto fra risultati calcolabili e gare
confermate dopo i filtri. La copertura stage è riferita agli stage conosciuti.
La media per stagione dà lo stesso peso alle gare calcolabili. Le date del
confronto sono le date di fine gara, mai la data di stampa. I filtri temporali
sono inclusivi. La variazione confronta prima e ultima data (media per giorno
in caso di più gare). La regolarità usa la deviazione standard della popolazione
osservata in pp. Sotto due gare non viene stimata. Sotto due date distinte
manca la variazione. I campioni sotto tre risultati e le divisioni con meno
di tre Verify completi ricevono un avviso descrittivo.

Ioppolo e Conversa hanno sei gare comuni nella stessa divisione (1511, 1532,
1615, 1691, 1634, 1635). Nella selezione completa la media più alta è di
Ioppolo (89,79% contro 81,97%), l'incremento più alto di Conversa (+10,25 pp
contro +5,88 pp). Periodi, divisioni e copertura cambiano, quindi non si può
dedurre una graduatoria assoluta.

### Riproduzione dei test

Usare Node 22 o successivo e Python con pypdf. Dalla radice del ramo beta
eseguire i comandi seguenti. Il terzo richiede lo snapshot autorizzato.

```sh
node --test tests/*.test.cjs
python3 -m unittest discover -s tests
python3 tests/check_stage_catalog.py /percorso/base.json.gz
```

Per il test della PWA in Chromium è stata servita una copia di main con il
Worker candidato intercettato solo nel browser di prova. Salvataggio diario,
navigazione iframe, ritorno e ricarica hanno conservato il record e la chiave
di controllo in localStorage. Service worker attivo. Controlli del layout da
320 a 1280 px, selezione da tastiera, filtri, date invertite e dettaglio stage.
Nessun test su installazioni fisiche.
