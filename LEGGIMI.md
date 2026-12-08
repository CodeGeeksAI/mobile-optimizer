# mobile-optimizer

![Telefono Android collegato via USB a un computer che mostra lo spazio occupato](docs/assets/mobile-optimizer.jpg)

Un plugin per [Claude Code](https://claude.com/claude-code) e Codex che analizza e ottimizza un telefono dal computer. Colleghi il telefono, chiedi in italiano, e l'agente misura, spiega e modifica solo ciò che approvi.

Oggi è supportato Android. Sul telefono non viene installato nulla.

> Questa è l'edizione italiana. Il testo ufficiale è [README.md](README.md), in inglese.

## Indice

- [Cosa fa](#cosa-fa)
- [Perché non un'app di pulizia dello store](#perché-non-unapp-di-pulizia-dello-store)
- [Cosa non può fare](#cosa-non-può-fare)
- [Che cos'è adb](#che-cosè-adb)
- [Requisiti](#requisiti)
- [Passo 1: installare adb sul computer](#passo-1-installare-adb-sul-computer)
- [Passo 2: attivare le Opzioni sviluppatore sul telefono](#passo-2-attivare-le-opzioni-sviluppatore-sul-telefono)
- [Passo 3: attivare il Debug USB](#passo-3-attivare-il-debug-usb)
- [Passo 4: collegare il telefono e autorizzare il computer](#passo-4-collegare-il-telefono-e-autorizzare-il-computer)
- [Passo 5: installare il plugin](#passo-5-installare-il-plugin)
- [Guida ai comandi](#guida-ai-comandi)
  - [Comandi di sicurezza](#mobile-security)
- [Una sessione tipo](#una-sessione-tipo)
- [Come vengono protette le modifiche](#come-vengono-protette-le-modifiche)
- [Dove finiscono i report](#dove-finiscono-i-report)
- [Usarlo senza un agente](#usarlo-senza-un-agente)
- [Problemi frequenti](#problemi-frequenti)
- [Su cosa è stato provato](#su-cosa-è-stato-provato)
- [Sviluppo](#sviluppo)
- [Licenza](#licenza)

## Cosa fa

| Comando | Cosa ottieni | Modifica il telefono |
| --- | --- | --- |
| `/mobile-doctor` | Controlla adb, il collegamento via cavo e l'autorizzazione | no |
| `/mobile-storage` | Dove è finito lo spazio: totali, spazio per categoria, cartelle più pesanti, file più grandi | no |
| `/mobile-cleanup` | Cosa si può eliminare, per gruppi: cache delle app, file temporanei, installer, copie dei media inviati, cartelle vuote | solo i gruppi che approvi |
| `/mobile-performance` | Memoria e CPU, le prime 5 app per ciascuna, poi pulizia cache, chiusura delle app in background, animazioni più brevi, ricompilazione delle app | solo le azioni che approvi |
| `/mobile-apps` | App per dimensione e ultimo utilizzo, app preinstallate rimovibili, disinstallazione e azzeramento dei dati | solo le app che approvi |
| `/mobile-offload` | Sposta foto e video in una cartella del computer o della NAS, in `anno/mese`, verificando ogni copia prima di cancellarla dal telefono | solo dopo una copia verificata |
| `/mobile-health` | Segni di manomissione, aggiornamenti di sicurezza mancanti, impostazioni rischiose, usura della batteria | no |
| `/mobile-security` | Scansione locale APK, verifica guidata dei popup, rimozione con evidenze e filtro DNS facoltativo | solo rimozioni e cambi DNS approvati separatamente |

Il plugin è scritto in inglese, ma l'agente risponde nella lingua in cui scrivi: se scrivi in italiano, tabelle e spiegazioni arrivano in italiano.

## Perché non un'app di pulizia dello store

Le app di pulizia e i "booster" girano *dentro* il telefono, come app qualsiasi, e Android limita ciò che possono fare. Questo plugin lavora *da fuori*, attraverso l'interfaccia di debug che Android mette a disposizione proprio per questo genere di lavoro. Le differenze qui sotto sono caratteristiche dei due approcci che puoi verificare, non opinioni.

| | App di pulizia dello store | mobile-optimizer |
| --- | --- | --- |
| Installata sul telefono | Sì, e occupa a sua volta spazio, memoria e batteria | Sul telefono non si installa nulla |
| Pubblicità, tracciamento, account | Frequenti nelle app gratuite; le versioni a pagamento tolgono la pubblicità | Nessuna pubblicità, tracciamento o account. Il filtro DNS facoltativo usa il resolver che scegli |
| Permessi che concedi | Spesso "accesso a tutti i file", accesso ai dati di utilizzo, accessibilità, notifiche | Uno solo: il Debug USB verso il tuo computer, che puoi spegnere a lavoro finito |
| Cache delle altre app | Da Android 6 un'app non può svuotare la cache di un'altra app; può solo mandarti nelle Impostazioni | Svuota la cache di tutte le app con il comando di Android `pm trim-caches` |
| File sotto `Android/data` | Irraggiungibili per le app da Android 11 | Elencati e misurati |
| App preinstallate | Un'app non può rimuoverle | Rimosse dal tuo profilo, con il comando che le ripristina una per una |
| "Boost della RAM" | Chiude processi che Android spesso riavvia subito, a volte a intervalli fissi | Chiude le app in cache una volta, quando lo chiedi, e mostra la memoria prima e dopo |
| Foto e video | Propone di cancellare elementi "simili" o "grandi" | Li sposta sul tuo disco e cancella un file solo dopo che esiste una copia con SHA-256 identico |
| Prima di cancellare | Un totale e un pulsante | L'elenco esatto, salvato in un piano; si può applicare solo quel piano |
| Dopo | Di solito niente | Un registro di ogni modifica, con il comando per annullarla quando esiste |
| Spiegazioni | Schermate fisse | Un agente che legge i numeri insieme a te, nella tua lingua |
| Codice sorgente | Chiuso | Aperto, licenza MIT |

C'è un'altra differenza: questo plugin non ha nulla da venderti dopo la scansione, quindi non ha motivo di far sembrare il telefono messo peggio di com'è. Quando non c'è niente da pulire, lo dice.

## Cosa non può fare

- **Servono un computer e un cavo**, e un agente (Claude Code o Codex) che lo guidi. Gli script sono gratuiti; l'agente che usi può non esserlo.
- **Niente root.** Le partizioni di sistema e i dati privati delle altre app (`/data/data`) restano fuori portata. Lo stesso vale per la Cartella sicura e per i profili di lavoro.
- **I file cancellati non tornano.** Dietro `cleanup` e `apps clear-data` non c'è un cestino.
- **Copertura antivirus.** `/mobile-health` riporta indicatori sul dispositivo. `/mobile-security scan` controlla gli APK installati accessibili con ClamAV e le firme configurate sul computer.
- **Nessun miracolo di velocità.** Un telefono lento perché ha la memoria quasi piena, o perché un'app si comporta male, si può aiutare. Un telefono lento perché l'hardware è vecchio no. Il plugin riporta i numeri misurati e non promette percentuali.
- **Solo Android, per ora.** iOS espone molto meno a un computer; il supporto non è ancora scritto.
- **I suggerimenti specifici per marca esistono solo per Samsung.** Le altre marche hanno le funzioni generiche di Android, che sono la maggior parte.

## Che cos'è adb

adb, Android Debug Bridge, è lo strumento a riga di comando ufficiale di Google per parlare con un dispositivo Android dal computer. Fa parte del kit per sviluppatori Android, in un pacchetto chiamato "SDK Platform-Tools". Gli sviluppatori lo usano ogni giorno per installare e ispezionare le app; Android Studio lo usa dietro le quinte.

Tre fatti contano qui:

- **Va attivato da te.** adb parla solo con un telefono su cui hai acceso il *Debug USB*, un'opzione nascosta nel menu *Opzioni sviluppatore*.
- **Vale per un computer alla volta.** Al primo collegamento il telefono mostra l'impronta della chiave del computer e chiede se fidarsi. Senza il tuo sì, nessun accesso.
- **Non è il root.** Attraverso adb il computer agisce come utente `shell`: può fare più di un'app (elencare tutti i file della memoria condivisa, chiedere al gestore dei pacchetti di rimuovere un'app, leggere le statistiche di sistema), ma molto meno del sistema stesso.

Questo plugin invia comandi adb al posto tuo. Senza adb installato sul computer non può fare nulla.

## Requisiti

| Dove | Cosa |
| --- | --- |
| Computer | macOS, Linux o Windows |
| Computer | adb (Android SDK Platform-Tools): vedi il passo 1 |
| Computer | Python 3.10 o successivo; nessun pacchetto aggiuntivo |
| Computer | Claude Code oppure Codex |
| Telefono | Android con il Debug USB attivo: vedi i passi da 2 a 4 |
| Tra i due | Un cavo USB che trasporti i dati; molti cavi economici servono solo a caricare |

## Passo 1: installare adb sul computer

**macOS** (con [Homebrew](https://brew.sh)):

```bash
brew install --cask android-platform-tools
```

**Debian, Ubuntu:**

```bash
sudo apt install adb
```

**Fedora:**

```bash
sudo dnf install android-tools
```

**Arch:**

```bash
sudo pacman -S android-tools
```

**Windows** (PowerShell):

```powershell
winget install Google.PlatformTools
```

**Qualsiasi sistema, a mano:** scarica "SDK Platform-Tools" da <https://developer.android.com/tools/releases/platform-tools>, estrai l'archivio e aggiungi la cartella al `PATH`.

Verifica che funzioni:

```bash
adb version
python3 --version
```

Il primo comando stampa `Android Debug Bridge version ...`; il secondo deve stampare 3.10 o successivo. Su Windows il comando di Python può essere `python` oppure `py -3`.

## Passo 2: attivare le Opzioni sviluppatore sul telefono

Le Opzioni sviluppatore sono un menu delle impostazioni che Android tiene nascosto finché non lo chiedi.

1. Apri **Impostazioni** e vai in **Informazioni sul telefono**.
2. Cerca **Numero build** (su alcuni telefoni: *Numero versione* o *Versione build*):
   - Samsung: **Informazioni sul telefono > Informazioni software > Numero build**
   - Google Pixel, Motorola: **Informazioni sul telefono > Numero build**
   - Xiaomi, Redmi, POCO: **Info sul telefono > Versione OS** (sui telefoni meno recenti: **Versione MIUI**)
   - OnePlus, OPPO, realme: **Info sul dispositivo > Versione > Numero build**
3. Tocca la voce **sette volte** di seguito. Il telefono fa il conto alla rovescia, chiede il PIN e conferma che la modalità sviluppatore è attiva.

I nomi esatti delle voci cambiano leggermente tra marche e versioni di Android. Se non trovi la voce, cerca "build" nella barra di ricerca delle Impostazioni.

## Passo 3: attivare il Debug USB

1. Apri **Opzioni sviluppatore**. È una nuova voce in fondo a **Impostazioni** (Samsung), sotto **Impostazioni > Sistema** (Pixel) oppure sotto **Impostazioni > Impostazioni aggiuntive** (Xiaomi).
2. Scorri fino a **Debug USB**, attivalo e accetta l'avviso.

Due ostacoli legati alla marca:

- **Samsung, da One UI 6 in poi:** con il *Blocco automatico* (Auto Blocker) attivo, la voce Debug USB è grigia. Disattivalo in **Impostazioni > Sicurezza e privacy > Blocco automatico**, poi torna qui.
- **Xiaomi, Redmi, POCO:** attiva anche **Debug USB (Impostazioni di sicurezza)** nello stesso menu. Senza, il telefono rifiuta le modifiche alle impostazioni e la rimozione delle app.

## Passo 4: collegare il telefono e autorizzare il computer

1. Collega il telefono al computer e **sblocca lo schermo**.
2. Il telefono mostra **Consentire debug USB?** con l'impronta della chiave del computer.
3. Spunta **Consenti sempre da questo computer** e tocca **Consenti**.
4. Sul computer esegui:

   ```bash
   adb devices
   ```

   Devi vedere una riga con un numero di serie seguito da `device`:

   ```text
   List of devices attached
   R58N12ABCDE    device
   ```

Se nella seconda colonna c'è `unauthorized`, la richiesta sul telefono non è ancora stata accettata. Se l'elenco è vuoto, vai a [Problemi frequenti](#problemi-frequenti). `/mobile-doctor` fa questi controlli per te e ti dice quale passo manca.

**A lavoro finito** spegni di nuovo il Debug USB, a meno che tu non lo usi regolarmente: dà a un computer autorizzato un controllo ampio sul telefono.

## Passo 5: installare il plugin

**Claude Code** (dentro una sessione):

```text
/plugin marketplace add CodeGeeksAI/mobile-optimizer
/plugin install mobile-optimizer@codegeeks-mobile-optimizer
```

**Codex:**

```bash
codex plugin marketplace add CodeGeeksAI/mobile-optimizer
codex plugin add mobile-optimizer@codegeeks-mobile-optimizer
```

Dopo l'installazione apri una nuova sessione. In Claude Code i comandi compaiono come `/mobile-doctor` e così via (oppure con il prefisso del plugin, `/mobile-optimizer:mobile-doctor`, quando un altro plugin usa lo stesso nome). In Codex sono skill: `$mobile-doctor`.

### Aggiornare il plugin

Se hai installato il plugin dal marketplace GitHub indicato sopra, esegui
questi comandi da terminale.

#### Claude Code

```bash
claude plugin marketplace update codegeeks-mobile-optimizer
claude plugin update mobile-optimizer@codegeeks-mobile-optimizer
claude plugin list
```

#### Codex

```bash
codex plugin marketplace upgrade codegeeks-mobile-optimizer
codex plugin add mobile-optimizer@codegeeks-mobile-optimizer
codex plugin list --marketplace codegeeks-mobile-optimizer --json
```

Confronta la versione installata con l'[ultima release su GitHub](https://github.com/CodeGeeksAI/mobile-optimizer/releases/latest),
poi apri una nuova sessione di Claude Code o Codex per caricare il plugin aggiornato.

## Guida ai comandi

Puoi digitare un comando, oppure dire semplicemente cosa vuoi: "perché il telefono è pieno?", "sposta i video vecchi sulla NAS". Per ogni comando trovi qui sotto: cosa fa, come si lancia, frasi in italiano che avviano lo stesso lavoro, e un esempio di ciò che torna indietro. Le cifre sono indicative.

### `/mobile-doctor`

È il primo comando da lanciare. Controlla che adb sia installato, che il telefono sia collegato e autorizzato, e stampa modello, versione di Android, livello delle patch di sicurezza, batteria e spazio libero. Se manca qualcosa, indica il passo da fare.

```text
/mobile-doctor
```

> "Il telefono è collegato bene?" · "Controlla se vedi il mio telefono."

| Voce | Valore |
| --- | --- |
| Produttore | samsung |
| Modello | SM-G998B |
| Versione di Android | 15 |
| Patch di sicurezza | 2026-10-01 |
| Batteria | 85% |

Se il telefono non è pronto, la risposta lo dice in chiaro, per esempio: *"Il telefono risulta `unauthorized`: sblocca lo schermo e accetta la richiesta 'Consentire debug USB?'"*.

### `/mobile-storage`

Un report di sola lettura in cinque tabelle: totali, spazio per categoria secondo i conti di Android, file per tipo, cartelle più pesanti, file più grandi.

```text
/mobile-storage
/mobile-storage 50
```

Il numero indica quanti file grandi elencare (20 se non lo scrivi).

> "Fammi vedere i 50 file più grandi del telefono." · "Quanto spazio occupano i video?" · "Quali cartelle pesano di più?"

| Tipo | File | Dimensione |
| --- | ---: | ---: |
| Video | 1.127 | 48,0 GB |
| Immagini | 18.420 | 21,4 GB |
| Audio | 310 | 0,8 GB |

| File | Tipo | Modificato | Dimensione |
| --- | --- | --- | ---: |
| /sdcard/DCIM/Camera/20240815_101500.mp4 | Video | 2024-08-15 | 3,9 GB |
| /sdcard/DCIM/Camera/20230710_183000.mp4 | Video | 2023-07-10 | 2,7 GB |

Dopo le tabelle l'agente indica cosa conviene fare: se lo spazio è preso da foto e video propone `/mobile-offload`, se è preso da cache e residui propone `/mobile-cleanup`, se è preso dalle app propone `/mobile-apps`. Da qui non si cancella nulla.

### `/mobile-cleanup`

Trova ciò che si può eliminare e lo raggruppa. I gruppi li scegli tu, e prima di decidere puoi chiedere cosa c'è dentro un gruppo.

```text
/mobile-cleanup
```

> "Cosa posso cancellare senza rischi?" · "Fammi vedere cosa c'è nel gruppo whatsapp-sent." · "Elimina i temporanei e gli installer."

| Gruppo | Cosa | Elementi | Dimensione | Contiene media |
| --- | --- | ---: | ---: | --- |
| app-caches | Cache delle app | - | 1,0 GB | no |
| whatsapp-sent | Copie WhatsApp dei media inviati | 3.769 | 1,9 GB | sì |
| app-installers | File di installazione delle app | 4 | 310,0 MB | no |
| temp-files | File temporanei | 7 | 12,4 MB | no |
| empty-folders | Cartelle vuote | 5 | 0 B | no |

I gruppi:

- `app-caches`: la cache di tutte le app. Le app ricostruiscono ciò che serve.
- `temp-files`: residui `.tmp` e `.temp`.
- `thumbnail-cache`: miniature che la galleria ricrea da sola.
- `gallery-bin`: elementi già nel cestino della galleria.
- `app-installers`: file `.apk` rimasti dopo un'installazione.
- `whatsapp-sent`: le copie che WhatsApp conserva di ciò che hai inviato.
- `empty-folders`: cartelle senza nulla dentro.

Come procede la conversazione:

1. L'agente mostra la tabella. Non è stato toccato nulla.
2. Tu indichi i gruppi: *"elimina temp-files e app-installers"*.
3. Se vuoi il dettaglio: *"cosa c'è in app-installers?"*, e l'agente elenca i file con le dimensioni.
4. Dopo il tuo sì, l'agente cancella solo quei gruppi e mostra il risultato: elementi rimossi, spazio liberato, eventuali file che il telefono non ha lasciato cancellare.

Un gruppo che contiene foto, video o audio viene cancellato solo se lo chiedi esplicitamente per quel gruppo, dopo che l'agente ti ha avvisato che quei file potrebbero non esistere altrove. Le cartelle private delle app (`Android/data`, `Android/obb`) non vengono mai toccate. Un gruppo si elimina intero oppure si lascia stare: non si cancellano singoli file di un gruppo.

### `/mobile-performance`

Prima misura: memoria, swap, i cinque processi che usano più memoria, i cinque che usano più CPU, le impostazioni delle animazioni, la temperatura della batteria. Poi propone solo le azioni che i numeri giustificano, applica quelle che approvi e misura di nuovo.

```text
/mobile-performance
```

> "Il telefono è lento, puoi controllare?" · "Dimezza le animazioni." · "Quali app usano più RAM?"

| RAM totale | RAM disponibile | Swap totale | Swap libero |
| ---: | ---: | ---: | ---: |
| 10,3 GB | 2,9 GB | 4,0 GB | 0,8 GB |

| Processo | Memoria |
| --- | ---: |
| system | 601,4 MB |
| com.google.android.gms | 463,7 MB |
| com.android.systemui | 384,8 MB |

Le azioni disponibili:

| Azione | Cosa fa | Come si annulla |
| --- | --- | --- |
| `kill-background` | Chiude le app rimaste in cache in background. Le app con un servizio attivo continuano a girare, quindi le notifiche continuano ad arrivare | non serve |
| `trim-caches` | Svuota la cache di tutte le app | non serve; le cache si ricostruiscono |
| `animations` | Imposta le tre scale di animazione a 0.5, 0 oppure 1.0 | annotato nel registro |
| `compile` | Ricompila le app a partire dal loro profilo d'uso; utile quando Android non l'ha già fatto durante la ricarica | non serve |

**Che cos'è la ricompilazione.** Android installa le app in una forma che viene tradotta in codice macchina poco alla volta. Mentre usi un'app, il sistema annota quali parti usi davvero; quando il telefono è in carica e fermo, ricompila proprio quelle parti perché partano più in fretta. L'azione `compile` chiede di farlo subito per tutte le app. Se Android l'ha già fatto da solo, finisce in meno di un minuto e non cambia nulla.

L'agente non promette percentuali: mostra i numeri prima e dopo, anche quando non è migliorato niente.

### `/mobile-apps`

Elenca le app che hai installato per dimensione e per tempo trascorso dall'ultima apertura, le app preinstallate di cui è nota la possibilità di rimozione, e le app preinstallate che conservano più dati.

```text
/mobile-apps
/mobile-apps 90
```

Il numero indica i giorni minimi dall'ultimo utilizzo (60 se non lo scrivi).

> "Quali app non apro da tre mesi?" · "Togli il feed di notizie che era già sul telefono." · "Azzera i dati di Smart Switch."

| Pacchetto | Totale | Dati | Ultima apertura | Giorni di inattività |
| --- | ---: | ---: | --- | ---: |
| com.example.news | 652,0 MB | 498,1 MB | 2026-03-02 14:10:09 | 271 |
| com.example.game | 118,3 MB | 22,0 MB | mai | - |

Tre operazioni, ciascuna su un'app alla volta e solo dopo il tuo sì:

- **Disinstallare un'app che hai installato tu.** L'app e i suoi dati vengono cancellati. Non si annulla; l'app si reinstalla dallo store.
- **Rimuovere un'app preinstallata dal tuo profilo.** La copia di fabbrica resta nella partizione di sistema, quindi il report stampa il comando che da solo la ripristina.
- **Azzerare i dati di un'app.** L'app torna come appena installata: account, impostazioni e contenuti offline al suo interno vengono cancellati.

Il plugin rifiuta di toccare ciò che serve al telefono per funzionare: l'interfaccia di sistema, le app telefono e messaggi, i servizi Google, la tastiera e la schermata Home in uso.

"Mai" nella colonna dell'ultima apertura significa "mai aperta nel periodo di cui Android conserva la cronologia", non necessariamente mai in assoluto.

### `/mobile-offload`

Sposta foto e video fuori dal telefono, in una cartella a tua scelta: un disco locale, un disco esterno, una condivisione di rete montata (una NAS). I file finiscono in cartelle `anno/mese`; la data viene dal nome del file oppure, se nel nome non c'è, dalla data di modifica.

```text
/mobile-offload /Volumes/nas/photos
/mobile-offload ~/Pictures/telefono video before 2026
```

> "Sposta sulla NAS in /Volumes/nas/photos tutti i video precedenti al 2026, poi cancellali dal telefono." · "Copia le foto del 2023 sul disco esterno, ma lasciale anche sul telefono."

Per ogni file lo strumento:

1. calcola lo SHA-256 sul telefono;
2. cerca nella destinazione un file con la stessa dimensione e lo stesso SHA-256, con qualsiasi nome: se esiste, il file è considerato già archiviato e non viene copiato di nuovo;
3. altrimenti lo copia con un nome provvisorio, calcola lo SHA-256 della copia e la tiene solo se i due coincidono;
4. cancella il file dal telefono solo dopo che il passo 2 o il passo 3 è riuscito.

| Esito | File | Dimensione |
| --- | ---: | ---: |
| ALREADY-ARCHIVED | 365 | 41,2 GB |
| COPIED | 15 | 2,8 GB |

Gli esiti possibili:

| Esito | Significato | Il file è ancora sul telefono |
| --- | --- | --- |
| `ALREADY-ARCHIVED` | Nella destinazione c'era già una copia identica | no |
| `COPIED` | Copiato e verificato | no |
| `KEPT-NAME-TAKEN` | Nella cartella di destinazione c'è un file *diverso* con lo stesso nome | sì |
| `KEPT-COPY-DIFFERS` | La copia non coincideva ed è stata scartata | sì |
| `MISSING-ON-PHONE` | Il file non c'era più quando è arrivato il suo turno | - |
| `...-DELETE-FAILED` | Copia verificata, ma il telefono ha rifiutato la cancellazione | sì |

Non viene mai sovrascritto nulla. I media ricevuti nelle app di chat vengono lasciati dove sono, a meno che tu non indichi la loro cartella. Con librerie grandi il lavoro dura a lungo, soprattutto per la velocità di copia; se si interrompe puoi rilanciarlo senza rischi, perché i file già spostati vengono saltati.

### `/mobile-health`

Uno sguardo rapido, di sola lettura, allo stato del telefono.

```text
/mobile-health
```

> "C'è qualcosa di strano su questo telefono?" · "Il telefono è aggiornato?"

| Controllo | Valore | Stato |
| --- | --- | --- |
| Avvio verificato | green | ok |
| Bootloader | bloccato | ok |
| Patch di sicurezza | 2026-10-01 (59 giorni) | ok |
| Servizi di accessibilità | nessuno | ok |
| Debug wireless | spento | ok |
| App installate fuori da uno store | com.example.byhand | info |
| Salute della batteria | buona | ok |
| Spazio libero | 54% | ok |
| Giorni dall'ultimo riavvio | 20 | info |

Per ogni riga in stato `warning` o `info` l'agente spiega cosa significa e dove intervenire nelle impostazioni. È un insieme di indicatori rapidi: non è una scansione antimalware né un'analisi forense.

### `/mobile-security`

| Comando da terminale | Cosa fa | Modifica il telefono |
| --- | --- | --- |
| [`security scan`](#scansionare-le-app-installate) | Inventaria le app e controlla gli APK installati accessibili con le firme locali di ClamAV | No |
| [`security check-aura`](#verificare-la-presenza-di-unity-aura) | Cerca varianti documentate di Unity Aura, tra cui AppCloud | No |
| [`security observe-ad [--after ANTEPRIMA]`](#verificare-un-popup-e-valutare-una-rimozione) | Confronta la finestra dell'app visibile prima e dopo la chiusura del popup | No |
| [`security uninstall --report REPORT PACCHETTO`](#valutare-e-disinstallare-unapp) | Mostra l'anteprima di rimozione di un'app individuata dalla scansione, dal controllo Aura o dalla verifica di un popup | Con `--confirm` |
| [`dns plan`](#attivare-o-ripristinare-il-filtro-dns) | Salva le impostazioni del DNS privato e mostra l'anteprima per il provider scelto | No |
| [`dns apply --plan PIANO`](#attivare-o-ripristinare-il-filtro-dns) | Mostra l'anteprima o applica il cambio DNS e verifica la risoluzione dopo il cambio | Con `--confirm` |
| [`dns restore --plan PIANO`](#attivare-o-ripristinare-il-filtro-dns) | Mostra l'anteprima o ripristina le impostazioni DNS precedenti usando lo stesso piano | Con `--confirm` |

Per eseguire gli esempi da terminale, parti dalla radice del repository e lancia `cd plugins/mobile-optimizer/scripts`. Tieni il telefono collegato via USB. Se hai più dispositivi collegati, passa `--serial SERIALE` prima di `security` o `dns`. In chat, usa `$mobile-security` in Codex oppure `/mobile-optimizer:mobile-security` in Claude Code e descrivi l'azione che vuoi eseguire.

#### Scansionare le app installate

```bash
python3 mobile_optimizer.py security scan
```

Per la scansione, scrivi `$mobile-security scan` in Codex oppure `/mobile-optimizer:mobile-security scan` in Claude Code. La scansione inventaria le app del profilo personale principale (utente Android 0). Il report elenca pacchetto, versione, installer e nome visualizzato quando disponibile. Il computer usa ClamAV per controllare gli APK installati accessibili, inclusi gli split. Conserva le copie temporanee in una cartella locale privata per la durata della scansione. Sono esclusi Download, dati privati delle app, profili di lavoro e Cartella sicura.

Il comando mostra la copertura della scansione e salva il report completo sul computer. Usa il percorso indicato nel risultato se vuoi valutare la rimozione di un'app rilevata.

##### Configurare ClamAV sul computer

###### macOS con Homebrew

Installa ClamAV e crea la configurazione per il download delle firme se manca.

```bash
brew install clamav
cd "$(brew --prefix)/etc/clamav"
if [ ! -e freshclam.conf ]; then
  cp freshclam.conf.sample freshclam.conf
fi
```

Apri `freshclam.conf` con `nano freshclam.conf` o un altro editor. Commenta
la riga che contiene solo `Example` cambiandola in `#Example`, poi salva.
Esegui `freshclam` con l'utente con cui usi Homebrew per scaricare le prime
firme. La cartella predefinita dei database è
`$(brew --prefix)/var/lib/clamav`.
[Configurazione di ClamAV con Homebrew](https://docs.clamav.net/manual/Installing/Packages.html#homebrew)

###### Linux e Windows

- **Debian o Ubuntu.** Esegui `sudo apt install clamav clamav-freshclam`. Il
  pacchetto fornisce `/etc/clamav/freshclam.conf` e usa `/var/lib/clamav` per
  i database. Di norma il servizio `clamav-freshclam` scarica le firme iniziali.
  Sulle altre distribuzioni Linux, segui la procedura dei pacchetti che
  forniscono `clamscan` e `freshclam`.
- **Windows.** Installa la versione ufficiale o estrai lo ZIP in una cartella
  scrivibile. Aggiungi al PATH la cartella che contiene `clamscan.exe` e
  `freshclam.exe`, poi riapri il terminale e l'agente. Nella cartella di
  installazione, se manca `freshclam.conf`, copialo da
  `conf_examples\freshclam.conf.sample` e commenta la riga `Example`. Esegui
  `freshclam.exe` con i permessi di scrittura sulla cartella del database, che
  per impostazione predefinita è `database` dentro la cartella di installazione.

[Installazione ClamAV](https://docs.clamav.net/manual/Installing.html) ·
[Configurazione di FreshClam](https://docs.clamav.net/manual/Usage/Configuration.html)

##### Aggiornare le firme già installate

Con Homebrew, esegui di nuovo `freshclam` da qualsiasi cartella. Il comando usa
la configurazione creata al primo avvio. Su Windows usa `freshclam.exe`.

```bash
freshclam
```

Su Debian o Ubuntu con systemd, se il servizio è attivo, forza un controllo
con `sudo systemctl restart clamav-freshclam` e leggi l'esito con
`journalctl -u clamav-freshclam -n 30`. Se gestisci gli aggiornamenti a mano
e il servizio è fermo, esegui `sudo freshclam`.

Attendi la fine del comando. Una riga che termina con `is up-to-date` indica
che quel database è già alla revisione più recente. Se compaiono errori,
controllali prima di lanciare la scansione.
[Aggiornamento delle firme](https://docs.clamav.net/manual/Usage/SignatureManagement.html)

##### Verificare che le firme siano disponibili

Dopo il primo download e dopo ogni aggiornamento, esegui
`clamscan --version` oppure `clamscan.exe --version` su Windows. Con le firme
disponibili, l'output ha questo formato.

```text
ClamAV 1.5.5/28204/Mon Dec  7 07:25:44 2026
```

`1.5.5` è la versione del motore, `28204` è la revisione del database
giornaliero locale e la data indica quando quel database è stato generato.
Se compare solo la versione del motore, ClamAV non è riuscito a leggere un
database giornaliero. Esegui l'aggiornamento e ripeti il controllo. Per
verificare che il motore carichi le firme e completi una scansione, usa questo
comando dalla radice del repository oppure sostituisci `README.md` con il
percorso di un piccolo file di testo noto e innocuo.

```bash
clamscan --no-summary README.md
```

Il risultato atteso è `OK` con codice di uscita `0`.

La scansione usa le firme locali. Una rilevazione indica componente e firma. “No detection” riguarda solo i componenti esaminati. “Incomplete coverage” indica componenti saltati anche quando un altro split ha prodotto una rilevazione. Se il motore o le firme non sono utilizzabili, il report mostra comunque l'inventario e il motivo dell'assenza di copertura antivirus. La scansione non interroga servizi di reputazione online e non modifica il DNS.

#### Verificare la presenza di Unity Aura

Scrivi `$mobile-security check-aura` in Codex o `/mobile-optimizer:mobile-security check-aura` in Claude Code.

```bash
python3 mobile_optimizer.py security check-aura
```

Il controllo usa un catalogo locale degli identificativi Android associati a Unity Aura, tra cui AppCloud e le varianti degli operatori. Cerca gli identificativi documentati su tutte le marche e usa il produttore e il modello per aggiungere contesto e cercare altri candidati. I pacchetti sconosciuti riconosciuti solo dal nome o dalla famiglia sono segnalati per una verifica. Il controllo legge i metadati via USB. Si svolge sul computer e non analizza gli APK.

Il report parte dal profilo personale principale (utente Android 0) e mostra gli eventuali altri profili, così puoi scegliere quali controllare. Aggiungi un `--profile` per ogni ID richiesto, per esempio `--profile 10`. Se Android non rende disponibile l'inventario di un profilo, il report lo indica come non verificato. I profili aggiuntivi si controllano in sola lettura.

Il report mostra il pacchetto, la versione quando disponibile, lo stato attivo o disattivato e alcuni permessi, con lo stato di concessione quando Android lo espone. Android può applicare anche altri controlli di accesso. Per un identificativo esatto nel profilo principale, l'anteprima di rimozione è disponibile se il plugin verifica l'identità installata e il pacchetto supera i controlli di protezione. L'agente può mostrare l'anteprima per un pacchetto attivo. Se è già disattivato, chiedi tu l'anteprima.

#### Verificare un popup e valutare una rimozione

Dal terminale, avvia la prima osservazione mentre il popup è ancora visibile.

```bash
python3 mobile_optimizer.py security observe-ad
```

Se trova una finestra candidata, lo strumento indica il pacchetto, il tipo di finestra, l'ora di osservazione e il percorso di un'anteprima locale. Chiudi a mano solo il popup, poi avvia subito la seconda osservazione. Sostituisci `ANTEPRIMA` con il percorso indicato. L'anteprima scade dopo due minuti.

```bash
python3 mobile_optimizer.py security observe-ad --after "ANTEPRIMA"
```

Lo strumento verifica che la finestra sia scomparsa e che l'app installata corrisponda ancora a quella osservata. Se riesce ad attribuire il popup all'app, salva il report finale. Un'attribuzione incerta resta **da verificare**.

Apri una chat **locale** in Codex o Claude Code sul computer a cui hai
collegato il telefono via USB. Tieni il telefono sbloccato. Quando compare il
popup, lascialo aperto e invia il messaggio per il tuo agente.

| Agente | Messaggio da inviare in chat |
| --- | --- |
| Codex | `$mobile-security Sul telefono è visibile un popup pubblicitario. Avvia la verifica guidata.` |
| Claude Code | `/mobile-optimizer:mobile-security Sul telefono è visibile un popup pubblicitario. Avvia la verifica guidata.` |

1. **Aspetta la prima osservazione.** Se l'agente trova una finestra candidata,
   ti chiederà di chiudere solo il popup a mano sul telefono.
2. **Completa il controllo nella stessa chat.** Subito dopo averlo chiuso,
   rispondi «Ho chiuso solo il popup. Completa la verifica di prima.» L'agente
   riusa l'anteprima salvata. Se la finestra candidata è scomparsa e
   l'attribuzione è attendibile, ti mostra l'app e l'evidenza. Se l'origine
   rimane incerta, l'esito resta **da verificare**. Riparti dal primo controllo
   se l'anteprima è scaduta.
3. **Chiedi l'anteprima di rimozione.** Se il report attribuisce il popup a
   un'app, scrivi «Mostrami l'anteprima di rimozione per `com.example.app`.»
   Usa il pacchetto indicato nel report. L'agente ti mostra versione,
   evidenza, impatto sui dati e possibilità di ripristino.
4. **Approva solo dopo aver letto l'anteprima.** Se decidi di procedere, scrivi
   «Confermo la disinstallazione di `com.example.app` come da anteprima.»
   La conferma vale per l'app e la versione mostrate. Se l'app si aggiorna o
   viene sostituita, servono un nuovo report e una nuova approvazione.

Per una notifica, tienila premuta su Android per vedere quale app l'ha inviata.
Se proviene da un sito noto tramite il browser, rivedi i permessi di notifica
di quel sito.

#### Valutare e disinstallare un'app

Passa a `--report` il percorso indicato da `security scan`, `security check-aura` o dalla seconda osservazione di `security observe-ad` se ha attribuito il popup a un'app. Sostituisci `com.example.app` con il nome esatto del pacchetto nel report.

```bash
python3 mobile_optimizer.py security uninstall --report "REPORT" com.example.app
```

Il report della scansione deve contenere una rilevazione antivirus per quel pacchetto. Il report Aura deve contenere una corrispondenza esatta documentata con identità verificata nel profilo principale. Il report del popup deve attribuirlo a un'app sulla base di entrambe le osservazioni. Il comando verifica che l'app installata corrisponda ancora a quella del report e mostra le evidenze, la versione, l'impatto sui dati e le opzioni di ripristino disponibili. Se decidi di procedere dopo aver letto l'anteprima, ripeti lo stesso comando con `--confirm`. Se l'app è cambiata, genera un nuovo report e una nuova anteprima.

#### Attivare o ripristinare il filtro DNS

Esegui uno di questi comandi per creare un piano per AdGuard DNS pubblico o per un provider personalizzato. Sostituisci `dns.example.org` con il solo hostname del provider scelto.

```bash
python3 mobile_optimizer.py dns plan --provider adguard
python3 mobile_optimizer.py dns plan --hostname dns.example.org
```

Sostituisci `PIANO` con il percorso indicato da `dns plan`. `dns apply` verifica che le impostazioni attuali corrispondano al piano. Leggi l'anteprima e ripeti il comando con `--confirm` per applicare la modifica.

```bash
python3 mobile_optimizer.py dns apply --plan "PIANO"
```

Per ripristinare le impostazioni salvate dopo una modifica riuscita o interrotta, usa `dns restore` con il piano originale. Dopo aver letto l'anteprima, ripeti il comando con `--confirm` per ripristinare la modalità e l'hostname precedenti.

```bash
python3 mobile_optimizer.py dns restore --plan "PIANO"
```

Scegli **AdGuard DNS pubblico** o indica un hostname DNS privato personalizzato
solo se vuoi attivare il filtro. Il provider riceve i domini richiesti dal
telefono. Le app e i browser che usano un resolver proprio e gli annunci
serviti dallo stesso dominio del contenuto possono sfuggire al filtro.

L'anteprima mostra la modalità e l'hostname precedenti e come ripristinarli
da **Impostazioni → DNS privato**. Tieni il telefono collegato via USB dopo
l'approvazione. Lo strumento verifica la risoluzione dal telefono e tenta di
ripristinare i valori salvati se la verifica fallisce. La verifica invia normali
richieste DNS, compreso un hostname casuale nel dominio di Google usato per la
validazione DNS di Android. Se il cavo si scollega, usa le istruzioni salvate e
cerca **DNS privato** nelle impostazioni Android. Ripristina la modalità e
l'hostname esatti mostrati nell'anteprima. Il registro conserva il piano per
annullare una modifica riuscita.
[DNS privato Android](https://support.google.com/android/answer/9654714?hl=it) · [AdGuard DNS pubblico](https://adguard-dns.io/en/public-dns.html).

## Una sessione tipo

Un esempio di come si svolge il lavoro quando il telefono è pieno:

1. **"Controlla il telefono."** L'agente lancia `/mobile-doctor` e conferma modello e spazio libero.
2. **"Perché è pieno?"** `/mobile-storage` mostra che 48 GB sono video nella cartella della fotocamera.
3. **"Sposta sulla NAS i video fino al 2025."** `/mobile-offload` prepara il piano: 380 file, 44 GB. Tu confermi. A fine lavoro: 365 erano già sulla NAS, 15 sono stati copiati, tutti verificati e poi cancellati dal telefono.
4. **"C'è altro da togliere?"** `/mobile-cleanup` propone cache, installer e copie dei media inviati. Scegli i gruppi, uno per uno.
5. **"E le app?"** `/mobile-apps` elenca quelle che non apri da mesi. Ne disinstalli due e rimuovi dal profilo un'app preinstallata.
6. **"Cosa hai cambiato?"** L'agente legge il registro e ti elenca ogni modifica, con il comando per annullare quelle reversibili.

## Come vengono protette le modifiche

- **Simulazione per impostazione predefinita.** Ogni operazione che modifica il telefono si limita a descrivere ciò che farebbe, a meno che non venga lanciata con `--confirm`. L'agente aggiunge quel flag dopo la tua approvazione, mai prima.
- **Piani.** Pulizia e spostamento scrivono prima un file di piano con l'elenco esatto dei file. Il passo che cancella riceve il piano in ingresso: non può cancellare nulla che non ti sia stato mostrato. Un piano fatto per un telefono viene rifiutato su un altro.
- **Approvazione per gruppo.** Approvi gruppi, non singoli file, e puoi guardare dentro un gruppo prima di decidere.
- **Per i media serve di più.** Foto, video e audio vengono cancellati solo con una copia verificata altrove oppure su tua richiesta esplicita.
- **Protezioni nel codice.** I percorsi fuori dalla memoria condivisa vengono rifiutati. I pacchetti protetti vengono rifiutati. Questi controlli stanno negli script, non nella buona volontà dell'agente.
- **Registro.** Ogni modifica applicata viene annotata con il comando che la annulla, quando esiste. Chiedi "cosa hai modificato sul telefono?" per vederlo.

## Dove finiscono i report

Piani, report per file e registro vengono scritti sul computer, in:

```text
~/.mobile-optimizer/<numero di serie>/<data-ora>/
```

La scansione conserva localmente i risultati per pacchetto e componente. L'aggiornamento delle firme contatta il servizio database di ClamAV. Questi file elencano i nomi dei tuoi file e le app installate: tienili fuori da cartelle condivise e repository. Imposta `MOBILE_OPTIMIZER_HOME` per usare un'altra cartella.

## Usarlo senza un agente

Gli script funzionano anche da soli:

```bash
git clone https://github.com/CodeGeeksAI/mobile-optimizer.git
cd mobile-optimizer/plugins/mobile-optimizer/scripts
python3 mobile_optimizer.py doctor
python3 mobile_optimizer.py storage --top 50
python3 mobile_optimizer.py cleanup plan
python3 mobile_optimizer.py --help
```

Aggiungi `--json` prima del comando per avere un output leggibile da un programma. I report degli script sono in inglese.

## Problemi frequenti

| Sintomo | Causa | Rimedio |
| --- | --- | --- |
| `adb not found on PATH` | adb non è installato, oppure il terminale era aperto da prima dell'installazione | Passo 1, poi apri un nuovo terminale |
| `adb devices` non elenca nulla | Cavo di sola ricarica, Debug USB spento o schermo bloccato | Prova un altro cavo e un'altra porta; ripeti il passo 3; sblocca il telefono |
| `unauthorized` | La richiesta sul telefono non è stata accettata | Sblocca e accetta. Se la richiesta non compare: **Opzioni sviluppatore > Revoca autorizzazioni debug USB**, poi ricollega |
| `offline` | Collegamento rimasto appeso | Scollega, esegui `adb kill-server`, ricollega |
| `no permissions` su Linux | Mancano le regole udev | Installa le regole udev per Android della tua distribuzione (`android-sdk-platform-tools-common` su Debian e Ubuntu, `android-udev` su Arch), poi ricollega |
| Debug USB in grigio (Samsung) | Blocco automatico attivo | Disattivalo in **Sicurezza e privacy** |
| Modifiche rifiutate su Xiaomi | **Debug USB (Impostazioni di sicurezza)** spento | Attivalo nelle Opzioni sviluppatore |
| `several devices attached` | Più di un telefono o un emulatore collegato | Di' all'agente quale numero di serie usare |
| Il collegamento cade a metà | Il telefono si è bloccato o il cavo si è mosso | Tieni lo schermo sbloccato e rilancia il comando |

## Su cosa è stato provato

| Computer | Telefono | Risultato |
| --- | --- | --- |
| macOS (Apple Silicon), adb 1.0.41, Python 3.15 | Samsung Galaxy S21 Ultra (SM-G998B), Android 15, One UI 7 | i flussi di lavoro che il plugin automatizza sono stati eseguiti a mano su questo telefono |

Linux e Windows sono documentati e coperti dai test automatici, che girano contro un telefono simulato, ma gli autori non li hanno provati su hardware reale. Le segnalazioni da altri telefoni e sistemi sono benvenute nelle issue.

## Sviluppo

```bash
make hooks      # una volta: installa gli hook di pre-commit
make check      # tutto ciò che esegue la CI: lint, lint dei workflow, test, validazione
make codex      # rigenera le skill di Codex dopo aver modificato un comando o la skill
```

- I comandi di Claude Code in `plugins/mobile-optimizer/commands/` e la skill in `plugins/mobile-optimizer/skills/` sono la sorgente. Le skill di Codex in `codex-skills/` sono generate: non vanno modificate a mano.
- Il supporto a un'altra marca di telefono è un file JSON in `plugins/mobile-optimizer/data/vendors/`.
- `README.md` e `LEGGIMI.md` vanno tenuti allineati: una pull request che modifica l'uno modifica anche l'altro.
- Ogni pull request verso `main` richiede un'etichetta di rilascio. Usa `patch_release`, `minor_release` o `major_release` per pubblicare dopo il merge, oppure `no_release` per un merge senza pubblicazione. Vedi la [procedura di rilascio](docs/releasing.md).

## Licenza

[MIT](LICENSE). Copyright (c) 2026 CodeGeeks.
