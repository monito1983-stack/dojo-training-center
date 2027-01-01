# Aggiornare DOJO Performance Analytics su richiesta

La beta pubblica usa il progetto Sites `appgprj_6b19847c3a448191b54d641de3bc60ff` e l’indirizzo https://dojo-fitds-beta.handygait130.chatgpt.site/. Il codice dell’aggiornamento è nel branch `fitds-beta-multiuser` di `monito1983-stack/dojo-training-center`. Avviare la procedura solo su richiesta. Il branch `main` del repository della PWA è fuori dal flusso.

1. In una nuova sessione Work, leggere la versione pubblicata del progetto Sites e ottenere una nuova credenziale di scrittura per quel progetto tramite Sites. Clonare il repository sorgente Sites in una cartella separata usando la modalità di autenticazione restituita. Conservare le credenziali solo in memoria. Usare il commit dell’ultima pubblicazione riuscita anche se il branch sorgente contiene un tentativo successivo.
2. Dalla copia del codice DOJO, eseguire `python3 scripts/recover_fitds_snapshot.py /path/to/site/dist/server/index.js base.json.gz`. Il programma ricompone l’indice dalle parti incluse nel Worker. Conservare la versione pubblicata precedente come riferimento di recupero.
3. In un ambiente autorizzato a raggiungere l’archivio pubblico FITDS, installare `pypdf>=5,<7` ed eseguire `python3 scripts/refresh_fitds_weekly.py --base base.json.gz --output candidate.json.gz`. Il comando si può avviare manualmente. Aggiorna la stagione più recente dell’indice e quelle successive fino all’anno corrente in Italia, salta i Verify già acquisiti e si arresta in caso di limitazioni del portale. Se il runner Work non raggiunge il portale, usare un job GitHub Actions sul branch della beta basato sul workflow incrementale esistente, con le stagioni e gli ID già acquisiti calcolati dalla base. Caricare come artefatto il solo delta, riconciliarlo in Work e verificare la conservazione dello storico. Non esporre l’indice integrale come artefatto del repository pubblico.
4. Dopo la validazione della copertura e dello storico, impostare `updated_at` nel candidato al timestamp UTC della preparazione della nuova pubblicazione. Eseguire `python3 scripts/package_fitds_beta.py --index candidate.json.gz --ui performance-analytics/beta --output /path/to/site/dist/server/index.js`. Prima del deploy, provare le ricerche note e il caso senza corrispondenze, confrontandoli con la base. Verificare anche la data e la copertura.
5. Salvare la versione dal sorgente Sites e pubblicarla sullo stesso progetto e con lo stesso pubblico. Controllare il successo del deploy e ripetere le verifiche sull’URL pubblico. In caso di errore di acquisizione, riconciliazione o validazione, interrompere prima del deploy. Se i controlli pubblici falliscono dopo il deploy, ripubblicare la versione Sites precedente e verificare il recupero. Non cambiare la PWA principale.

## Riferimenti Stage

Per l'aggiornamento incrementale installare anche Poppler (`pdftotext`).
Solo per i nuovi ID o gli ID da recuperare, il processo cerca il link STAGE
nella stessa pagina ranking del Verify. Conserva separatamente i PDF e i
metadati delle due fonti e importa i riferimenti in `stage_catalog`. Il
packaging aggiunge il catalogo storico in `performance-analytics/beta/stage-references.json`
senza cambiare le righe originali dei Verify. Non sovrascrivere l'indice
pubblicato se la riconciliazione fallisce.

Per recuperi mirati di gare già indicizzate si può preparare una directory
locale con tre file per ogni ID, `ID.html` (pagina ranking FITDS), `ID.pdf`
(classifica Stage) e `ID.url` (URL del PDF). Verificare che il PDF provenga
dal link indicato. Eseguire i comandi seguenti sulla copia di lavoro e
controllare le eventuali discordanze prima del packaging.

```sh
python3 scripts/fitds_stage_references.py /percorso/stage performance-analytics/beta/stage-references.json
python3 tests/check_stage_catalog.py /percorso/base.json.gz
```

Le classifiche assenti o non supportate non autorizzano a dedurre il punteggio
massimo dai colpi o dalla media Verify. Per una prova privata fermarsi al
packaging e usare l'anteprima isolata. La PR non esegue un deploy Sites.
