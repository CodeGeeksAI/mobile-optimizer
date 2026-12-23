# Mobile Optimizer per Mac

[English](user-guide.md) · [Guida per sviluppatori](../../desktop/LEGGIMI.md)

Vuoi mettere al sicuro un video o liberare spazio per un viaggio? Parti da **Copia** se vuoi tenere l’originale sul telefono. Scegli **Sposta** solo se vuoi rimuoverlo dopo la verifica della copia. Per entrambe le operazioni bastano un Mac con chip Apple Silicon, un dispositivo Android e un cavo USB dati.

Le immagini sono ritagli dell’app aperta su un Mac con un tablet Android. Le quantità cambiano a ogni scansione. La prima distribuzione desktop è in preparazione.

## Installare l’app

1. Apri le [release del progetto](https://github.com/CodeGeeksAI/mobile-optimizer/releases). Cerca **Mobile-Optimizer-macOS-arm64.zip** nella stessa versione del manuale. Se trovi solo il plugin, quella versione non contiene l’app Mac.
2. Scarica lo ZIP. Per un controllo facoltativo scarica anche **SHA256SUMS**. In Terminale digita `shasum -a 256` lasciando uno spazio, trascina lo ZIP nella finestra e premi Invio. Confronta il risultato con la riga dello ZIP. Se differisce, fermati.
3. Apri lo ZIP, trascina **Mobile Optimizer** in **Applicazioni** e aprilo dal Finder. Python è incluso.
4. Questa versione usa una firma locale ad hoc. Apple non ha verificato l’identità dello sviluppatore né autenticato l’app. Se macOS blocca il primo avvio per sviluppatore sconosciuto, procedi solo se conosci la provenienza e ti fidi della copia. Dopo il primo tentativo apri **Impostazioni di Sistema → Privacy e sicurezza → Apri comunque**, se disponibile. Se macOS segnala danni o malware, fermati. [Indicazioni Apple](https://support.apple.com/it-it/102445).

## Collegare Android

1. Se l’app chiede ADB, leggi la licenza e scegli se installare gli strumenti di Google sul Mac. ADB è il collegamento tra computer e Android. Puoi rimandare e riprovare.
2. Sul telefono apri le informazioni sul dispositivo e tocca sette volte **Numero build** per abilitare le opzioni sviluppatore, se necessario. La posizione dipende dal produttore. Attiva **Debug USB** in **Opzioni sviluppatore**. [Guida Android](https://developer.android.com/tools/adb?hl=it).
3. Sblocca il telefono, collegalo e autorizza il debug USB solo per il tuo Mac. Controlla il dispositivo selezionato nella barra laterale. Se ce ne sono due, scegli quello giusto prima di lavorare.
4. Puoi disattivare il debug USB quando hai finito. Per una nuova lettura dovrai riattivarlo.

## Leggere lo spazio

In **Panoramica** scegli **Analizza il telefono** per raccogliere le letture locali. Per preparare un viaggio, apri **Piano per liberare spazio**, indica per esempio 5 GB e attiva **Conserva le foto**. Esamina gli interventi uno alla volta. Il piano stima lo spazio recuperabile. Dopo ogni intervento controlla quanto risulta davvero libero.

![Panoramica con 67,2 GB disponibili e accesso al piano per liberare spazio](images/overview-it.webp)

Apri **Spazio**. Nell’esempio il dispositivo ha 105 GB totali e 37,8 GB occupati. L’app può leggere direttamente 9,7 GB di file. La differenza comprende anche sistema e dati privati delle app.

![Intero dispositivo, file accessibili e distribuzione per tipo](images/storage-it.webp)

Per capire quanto pesa una cartella, scegli **File da misurare** e controlla il percorso e l’ora della lettura. Usa **Aggiorna** per rifare la misura. **Intero dispositivo** e le categorie memorizzate da Android riguardano sempre tutto il dispositivo. **File accessibili** e **File per tipo** seguono la cartella misurata. Una scansione parziale può lasciare fuori alcuni file.

## Copiare il primo file sul Mac o sul NAS

1. In **File** apri **Filtri**. Scegli il tipo di file, restringi il periodo se serve e controlla l’anteprima. Spunta un solo elemento per la prima prova. Aprire un’anteprima e selezionare un file sono due gesti diversi.
2. Scegli **Copia** e una cartella di destinazione. Per un NAS, apri prima la condivisione nel Finder. Puoi salvare un nome per riutilizzarla.
3. In **Rivedi copia** verifica telefono, quantità, dimensione e cartella. Per un controllo puntuale espandi i dettagli. Se mancano elementi, controlla i filtri e le esclusioni prima di confermare.
4. Conferma e lascia collegato il dispositivo. Aspetta l’esito verificato e apri il file di destinazione nel Finder. L’originale rimane sul telefono.

![Lista dei file condivisi con filtri, origini e selezione delle corrispondenze](images/files-it.webp)

**Sposta** libera spazio solo quando l’app ha verificato i dati e può rimuovere l’originale. Anche una copia identica già presente può permettere la rimozione. Se lo stesso nome identifica contenuti diversi, l’app non sovrascrive il file. Scegli una nuova cartella e controlla di nuovo.

### Cartelle e duplicati

In **Impostazioni → Trasferimenti**, scegli **Organizzazione predefinita delle cartelle** per tutti i telefoni. L’impostazione iniziale **Anno e mese** raggruppa foto e video per data. Gli altri file restano nella cartella scelta. Per disattivare la suddivisione per data, scegli **Tutti i file nella cartella scelta** oppure **Mantieni le cartelle originali**.

Per una cartella specifica, apri **Impostazioni → Destinazioni**. Puoi impostare **Organizzazione delle cartelle** prima di scegliere la cartella. Se la cartella ha già una regola salvata, l’app te la mostra. Puoi cambiarla prima di salvare o in seguito con **Modifica** accanto al nome della destinazione. La scelta vale per questo telefono anche quando selezioni direttamente la stessa cartella. Con **Usa predefinita** torni a seguire l’impostazione generale.

Per un solo trasferimento, premi **Modifica** nella revisione, cambia **Cartelle solo per questo trasferimento** e controlla i nuovi percorsi prima di confermare.

![Lingua, aspetto e ricerca duplicati disattivata nelle impostazioni](images/settings-it.webp)

**Cerca duplicati in tutta la destinazione** parte disattivato. Attivalo per trovare anche file rinominati in altre sottocartelle. Su un NAS grande la ricerca può richiedere minuti. La preferenza vale per tutti i telefoni e anche per il plugin. La verifica SHA-256 e la protezione dalle sovrascritture restano attive in entrambi i casi.

### Se il trasferimento si interrompe

Ricollega lo stesso telefono e lo stesso volume. In **File** cerca i trasferimenti interrotti, scegli **Riprendi** e controlla la nuova revisione. In **Attività** apri l’operazione per distinguere i file verificati da quelli rimasti sul telefono e consultare i tempi disponibili. Se l’esito è incerto, controlla entrambe le posizioni prima di ripetere l’operazione.

## Pulizia e recupero

Apri **Spazio → Pulizia**. Esamina ogni gruppo e distingui le cache dai contenuti personali. Un programma di installazione potrebbe ancora servirti. Per i file personali scegli il cestino locale quando disponibile e verifica lo spazio sul Mac prima di confermare.

### File temporanei

1. Apri **File temporanei**. L’elenco parte dai 50 file più grandi. **Mostra altri** carica il blocco successivo. Per gruppi numerosi puoi anche caricare tutti i file. Il caricamento da solo non seleziona nulla.
2. **Seleziona 100 file caricati** include tutte le 100 righe caricate, anche quelle fuori dallo schermo. Su 222 file, gli altri 122 restano esclusi. Controlla quantità e dimensione in **File selezionati per cartella**. Puoi togliere singole spunte o usare **Azzera selezione**. I contenuti personali si scelgono uno alla volta.
3. Scegli **Elimina** e poi **Cestino locale** per conservare sul computer una copia verificata, oppure **Eliminazione definitiva** per rinunciare al recupero. **Rivedi eliminazione** verifica i file sul telefono. Solo la conferma finale avvia la rimozione.
4. Se leggi **Nessun file eliminato**, controlla il motivo. I file assenti potrebbero essere già stati eliminati o spostati. Scegli **Aggiorna elenco** e consulta **Attività** per le operazioni precedenti.

Dopo la rimozione il riepilogo indica quanti file sono stati rimossi sul totale. La selezione si azzera e Pulizia ripete la scansione. Se la connessione si interrompe, controlla **Attività** e ripeti la scansione prima di riprovare.

### Recupero

- In **Cestino locale** seleziona una copia disponibile. Puoi recuperarla sul computer anche con il telefono scollegato.
- Per **Ripristina sul telefono** ricollega il dispositivo originale. Il percorso originario deve essere disponibile e libero. Controlla l’esito. La copia nel cestino resta disponibile.
- Per un file spostato cerca invece la destinazione in **Attività**. Cambiare la durata di conservazione non elimina le copie immediatamente. Lo svuotamento definitivo è irreversibile.

## Applicazioni

In **Applicazioni → Elenca app** ordina per spazio totale o inattività. Il filtro **Inutilizzate** considera l’ultimo uso registrato. **Uso sconosciuto** significa che mancano dati. Prima di disinstallare controlla nome e pacchetto, salva i dati necessari e leggi gli avvisi. Le app protette non possono essere rimosse. Ripristinare un pacchetto preinstallato non recupera i dati personali cancellati. L’azzeramento dei dati di un’app lascia l’app installata e cancella definitivamente i dati locali, inclusi account e contenuti offline.

## Salute e prestazioni

In **Diagnostica → Salute** controlla temperatura, stato della batteria, carica e spazio. Una carica dell’80% indica quanta energia resta. Per valutare la batteria leggi anche lo stato riportato dal dispositivo.

![Salute con spiegazione accanto a ogni lettura](images/health-it.webp)

In **Prestazioni** usa **Ripeti misurazione** quando si presenta il problema e a riposo. Una sola lettura della CPU non spiega un rallentamento. Consulta **Storico** per confrontare letture disponibili dello stesso dispositivo.

![Prestazioni con CPU, RAM e azioni da esaminare](images/performance-it.webp)

Esamina un solo intervento per volta. La ricompilazione può scaldare il telefono e durare diversi minuti. Android può ignorare alcune app. Se manca una conferma, controlla il dispositivo e **Attività** prima di riprovare. Un cambiamento della RAM da solo non dimostra un miglioramento.

## Assistente e privacy

Puoi usare i comandi grafici senza account AI. Per provare il campo delle richieste scrivi «Mostrami i PDF». Controlla i filtri ottenuti. Una richiesta può preparare un’operazione, ma la conferma avviene nella schermata di revisione.

Prima di attivare un servizio esterno consulta **Privacy** e controlla dati condivisi e costi. **Conversazioni** e **Attività** hanno scopi diversi. Eliminare una chat lascia disponibile il registro delle operazioni. Una conversazione temporanea riguarda la cronologia locale, non le regole del fornitore.

### Frasi salvate

Una frase salvata è una scorciatoia personale. Per esempio, puoi scrivere `pezzi grossi` ogni volta che vuoi trovare i cinque video più grandi. L’app salva la richiesta sul Mac per il profilo di questo telefono. A ogni uso ripete la ricerca in locale, senza consultare un servizio AI. Se nel frattempo hai registrato un video più grande, potresti trovarlo tra i risultati.

1. Apri **Impostazioni → Frasi salvate**. I testi grigi sono esempi. Compila entrambi i campi per attivare **Verifica significato**.
2. In **Frase** scrivi `pezzi grossi`. È il testo che userai per richiamare la scorciatoia.
3. In **Significato** scrivi `Mostra i 5 video più grandi`. Usa una richiesta completa che abbia senso da sola.
4. Premi **Verifica significato**. Se il riepilogo è **Mostra · Video · File più grandi · 5**, spunta **È quello che intendo**. Premi **Ricorda frase** quando compare.
5. Con lo stesso telefono collegato, scrivi `pezzi grossi` nel campo dell’assistente e invia la richiesta.

Scegli una frase univoca, senza nomi personali o percorsi. Nell’elenco l’app può nascondere una parola sconosciuta con `…` per tutelare la privacy. Per richiamare la frase, riscrivila per intero con la parola originale.

Usa **Modifica** per cambiare la scorciatoia, **Disattiva** per sospenderla, **Attiva** per riattivarla o **Dimentica** per rimuoverla. Puoi gestire le frasi anche da **Conversazioni** quando la chat non è temporanea.

**Salvare una frase non autorizza operazioni sui file.** Una scorciatoia può preparare una copia, uno spostamento o un’eliminazione. Ogni volta devi controllare i file e confermare l’operazione.

## Impostazioni e aggiornamenti

Scegli lingua e aspetto in **Impostazioni**. Il tema di sistema segue il Mac.

![Diagnostica in modalità scura](images/night-it.webp)

In **Aggiornamenti** premi **Verifica aggiornamenti** per contattare GitHub. Se è disponibile una nuova versione, leggi **Novità**, scegli **Scarica ZIP** e controlla il download. Termina i trasferimenti e chiudi l’app prima di sostituirla in Applicazioni.

## Domande frequenti

**Il telefono non compare.** Prova un cavo dati, sblocca il telefono e verifica debug USB e autorizzazione. Se vedi un profilo scollegato, controlla la data dell’ultima misura.

**La copia è riuscita ma lo spazio non cambia.** È il risultato atteso di Copia. Per liberare spazio usa Sposta dopo avere controllato la destinazione.

**Il disco di destinazione non compare.** Riaprilo nel Finder e controlla lo spazio libero. Un volume del cestino scollegato rende le sue copie temporaneamente indisponibili.

**Devo installare anche il plugin?** No. L’app contiene il motore necessario per le operazioni locali.
