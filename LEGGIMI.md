# mobile-optimizer

![Telefono Android collegato via USB a un computer che mostra lo spazio occupato](docs/assets/mobile-optimizer.jpg)

Un plugin per [Claude Code](https://claude.com/claude-code) e Codex che analizza e ottimizza un telefono dal computer. Colleghi il telefono, chiedi in italiano, e l'agente misura, spiega e modifica solo ciò che approvi.

Oggi è supportato Android. Sul telefono non viene installato nulla.

> Questa è l'edizione italiana. Il testo ufficiale è [README.md](README.md), in inglese.

[Manuale per Mac](docs/desktop/guida-utente.md) · [Sviluppo desktop](desktop/LEGGIMI.md) · [Interfaccia, operazioni locali e ruolo dell’AI](docs/desktop.md)

## Installazione su Mac (Apple Silicon)

Scarica `Mobile-Optimizer-macOS-arm64.zip` e `SHA256SUMS` dalla
[release ufficiale](https://github.com/CodeGeeksAI/mobile-optimizer/releases/latest).
[Verifica il checksum dello ZIP](docs/desktop/guida-utente.md#installare-lapp),
apri lo ZIP, trascina **Mobile Optimizer** in **Applicazioni** e aprilo dal Finder.

> [!WARNING]
> **Primo avvio su macOS**
>
> Mobile Optimizer usa una firma ad hoc e Apple non ha autenticato l’app.
> Se macOS avvisa che Apple non può verificare l’assenza di malware, procedi
> solo se ti fidi della provenienza e il checksum dello ZIP corrisponde.
>
> 1. Fai clic su **Fine** (**Done**) per conservare l’app. **Sposta nel Cestino** la rimuove.
> 2. Apri **Impostazioni di Sistema → Privacy e sicurezza** e scorri fino a **Sicurezza**.
> 3. Accanto a **Mobile Optimizer**, fai clic su **Apri comunque** (**Open Anyway**), se disponibile.
> 4. Autenticati se richiesto e conferma con **Apri**.
>
> **Fermati** se macOS segnala che l’app è danneggiata o contiene malware.
> [Guida Apple per aprire le app in sicurezza](https://support.apple.com/it-it/102445)

Collega il telefono Android con un cavo USB dati. Python è incluso. Se manca
ADB puoi leggere i termini e scegliere se scaricarlo. Segui le indicazioni
per il debug USB e l’autorizzazione sul telefono. Per sfogliare i file in
locale non occorre un account AI.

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
| `/mobile-files` | Esamina, copia, sposta o elimina file selezionati | spostamento o eliminazione dopo conferma |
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

- **Per i dati aggiornati servono un computer e un cavo.** La CLI e i controlli locali dell’app funzionano senza account AI. Per usare il plugin serve un ambiente Codex o Claude Code.
- **Niente root.** Le partizioni di sistema e i dati privati delle altre app (`/data/data`) restano fuori portata. Lo stesso vale per la Cartella sicura e per i profili di lavoro.
- **La pulizia per gruppi e l’azzeramento dei dati delle app sono definitivi.** Il cestino si applica ai file selezionati con `/mobile-files`.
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

Su macOS, se ADB manca, puoi usare la procedura guidata dell’app o chiedere
a `/mobile-doctor` di mostrarti l’anteprima di `setup adb`. Controlla la
destinazione e leggi i [termini di Google](https://developer.android.com/studio/terms).
Solo dopo il consenso esplicito, `setup adb --confirm` scarica e verifica
Platform-Tools per Mobile Optimizer. Non serve modificare il `PATH`.
Ripeti il controllo con `doctor`.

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

Se hai usato la procedura guidata, verifica ADB con `/mobile-doctor`
anche nei passaggi successivi. Per un’installazione nel `PATH` puoi usare
questi comandi.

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

La Panoramica dell’app desktop e il plugin usano lo stesso controllo locale,
senza richiedere un account AI. Il controllo può terminare anche se manca
l’autorizzazione. Per le automazioni usa `--json doctor` e verifica che
`data.status` sia `ready` prima di leggere `data.phone`. Se ci sono più dispositivi,
scegline uno con `--serial`. Se non compare nessun telefono, prova un cavo dati
e controlla il debug USB. Accetta la richiesta di autorizzazione solo su un
computer di cui ti fidi.

Scegli **Analizza il telefono** in Panoramica per un controllo completo
in locale. Da terminale usa `analyze`. Spazio, pulizia, app, salute e
prestazioni confluiscono in un rapporto unico. Puoi cambiare sezione
durante i controlli. Se interrompi l’analisi o un controllo fallisce,
verifica i risultati parziali e i dati mancanti prima di decidere.
Il motore mostra prima fino a tre priorità. Apri un risultato per vedere
i dati su cui si basa oppure espandi l’elenco per vedere gli altri.
Aprire un risultato non modifica il telefono.

Apri i dettagli del telefono in Panoramica per vedere produttore, livello
API di Android, data della patch e versione di ADB, quando disponibili.

Con `profiles` puoi vedere i telefoni salvati sul computer anche a cavo
scollegato. Per assegnare un nome locale, chiedi all’agente di mostrarti
l’anteprima con `--serial SERIAL profiles --name "Telefono di lavoro"` e
conferma il dispositivo. Due profili possono avere lo stesso nome.

### `/mobile-storage`

Spazio parte da tutti i file condivisi (`/sdcard/`) e mostra i 20 più
grandi. Scegli una cartella per aggiornare automaticamente conteggi,
dimensioni e classifiche. Per un percorso personalizzato o un limite
diverso premi **Aggiorna**. L’anello e le stime di Android riguardano
l’intero dispositivo. Per consultarli mentre esamini una singola cartella,
apri **Intero dispositivo**. Per vedere gli otto file più grandi della
fotocamera da terminale usa `storage --root /sdcard/DCIM/Camera/ --top 8`.

Il report di sola lettura mostra totali, stime di Android per categoria, copertura della scansione, file per tipo, cartelle più pesanti e file più grandi.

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

Controlla quando è stato misurato lo spazio. Le categorie di Android possono
essere meno recenti della scansione dei file. I valori mancanti restano
sconosciuti e una scansione parziale mostra solo ciò che è stato possibile leggere.

In Panoramica scegli **Cerca file da esaminare**. L’app misura in locale
lo spazio occupato dagli screenshot e dai video di almeno 100 MiB.
Apri un suggerimento per vedere i file corrispondenti. La selezione
resta invariata e l’operazione non usa l’AI. Ottieni le stesse misure
nel plugin con `storage --suggestions`.

L’app salva le misure con la data in `storage-reports/` nella cartella
dati locale. I report possono contenere nomi di file personali. Anche
senza cavo, seleziona il profilo e apri Spazio per leggere l’ultimo report.
Controlla la data e la copertura. Ricollega quel telefono per una misura
aggiornata.

### Gestire più clienti sullo stesso Mac

Prima di collegare il telefono del cliente scegli **Impostazioni → Avvia
sessione cliente**. Registra tra le destinazioni professionali solo cartelle
principali condivise. Se il cavo si stacca, ricollega il telefono originale
e scegli se riprendere il lavoro o chiudere la sessione.

In **Destinazioni professionali** usa un modello come
`{date}_{device}_{session}`. Verifica il nome proposto e modifica
l’etichetta del dispositivo se necessario. Alla conferma l’app crea una
cartella separata che conserva la struttura originale. Se nel frattempo
il nome è stato occupato, serve una nuova anteprima.

Per riutilizzare una richiesta con più clienti, apri **Scorciatoie
professionali** in **Impostazioni** o **Chat temporanea**. Scegli un nome
neutro e inserisci una richiesta autonoma, per esempio «Mostrami i 5 video
più grandi». Verifica il significato e scegli **Salva per tutti i clienti**.
Usa solo destinazioni professionali.
La scorciatoia ripete la ricerca sul telefono attivo e richiede una nuova
verifica prima di ogni operazione sui file.

Scegli **Termina sessione** prima di passare al cliente successivo. L’app
elimina chat temporanea, ricerche, selezioni e anteprime. Restano sul disco
gli archivi, il registro isolato, il cestino gestito e i dati di recupero.
La modalità operatore separa le sessioni nell’app. Chi ha accesso all’account
del Mac potrebbe comunque leggere i file locali. Tieni sotto controllo
il computer e i supporti di archiviazione.

### Assistente desktop e costi

Controllo del telefono, scansione, filtri e anteprime funzionano sul Mac.
Nel plugin la domanda fa già parte della conversazione con Codex o Claude Code.
Nell’app desktop scegli tu quando inviare una domanda al provider.

- **Codex** propone [Accedi con ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source/sign-in)
  per i piani idonei. Apri la pagina di autorizzazione nel browser e controlla
  il nome dell’app prima di procedere.
- **Claude** nell’app usa una chiave personale di Claude Console con
  fatturazione API. Il plugin rimane utilizzabile nel client ufficiale
  Claude Code con la sua [procedura di accesso](https://code.claude.com/docs/en/legal-and-compliance).
  L’app non importa le credenziali del client.
- **API personale** richiede una scelta separata e può comportare addebiti.
  Inserisci la chiave nel campo dedicato. Non incollarla in chat. Un limite
  del piano non attiva la fatturazione API.
- Per spiegare lo spazio occupato, l’assistente riceve la domanda e le misure
  aggregate. Evita dettagli personali nella richiesta. I risultati restano
  disponibili sul computer se il provider non risponde.

Le ricerche più comuni sono locali. Dopo il collegamento, l’app può inviare
le normali domande sul telefono e le misure necessarie per rispondere.
In caso di dubbi sulla riservatezza, controlla il destinatario e i dati
proposti prima di autorizzare l’invio. L’app può sostituire i valori
riconosciuti con riferimenti locali. Il riconoscimento ha limiti, quindi
evita di inserire segreti. Stop interrompe la richiesta all’assistente.
I trasferimenti hanno comandi separati.

Il pallino verde accanto a Codex indica che la sessione ChatGPT è disponibile
sul Mac. Alla riapertura l’app esegue `assistant status --provider codex --billing plan`
in locale. OpenAI verifica l’accesso alla prossima richiesta. Scegli **Usa solo
funzioni locali** per sospendere Codex anche dopo il riavvio.

In Codex o Claude Code, il modello in uso può tradurre la domanda in una
[richiesta strutturata](plugins/mobile-optimizer/skills/mobile-optimizer/requests.md).
Il plugin la confronta con le tue parole e misura i file corrispondenti
senza interrogare un secondo modello. La conversazione nel client può
comunque consumare token. Nell’app desktop l’assistente collegato può
aiutarti a interpretare i filtri di una frase nuova. L’elenco dei file e
la destinazione del trasferimento restano sul computer.

Prova «Quali app non uso da sei mesi?» per aprire l’elenco filtrato.
Le app senza dati di utilizzo restano separate. «Qual era la temperatura
della batteria ieri?» cerca le letture salvate per quel telefono. Puoi
anche chiedere di aprire un gruppo di pulizia o controllare le prestazioni.
Queste richieste funzionano in locale anche senza account AI.

Se chiedi «Mi porti sul computer le foto di novembre?», scegli **Copia**
o **Sposta** e indica l’anno se manca. Se i file selezionati non
coincidono con i risultati, scegli quale dei due gruppi usare. Quando
passi da **Copia** a **Sposta** o **Elimina**, le immagini di origine
incerta selezionate in automatico perdono la spunta. Puoi controllarle e aggiungerle singolarmente.

Con la matita nella barra laterale puoi salvare un nome sul Mac.
In Panoramica trovi anche il modello originale. Salva il nome vuoto
per tornare al modello.

«Ci sono dei PDF?» mostra i documenti trovati e lo spazio che occupano.
Nel plugin usa `files scan --extension pdf`. Ripeti l’opzione per includere
altri formati come GPX. Conta solo l’estensione finale.

«Mostrami i 5 video più grandi» applica un filtro modificabile sul Mac. Nel
plugin equivale a `files scan --category video --largest 5`. I risultati sono
in ordine decrescente di dimensione. Nessun file viene selezionato e la domanda
resta sul Mac. «Mostrami le ultime 5 foto» sostituisce il filtro precedente
con `files scan --category photo --latest 5`. Usa le date disponibili per
ogni origine e tiene separati i file con data incerta. Per includere gli
screenshot chiedi tutte le immagini. Una nuova ricerca riuscita azzera le
spunte precedenti. Puoi annullarla. Quando restringi una ricerca, le
esclusioni manuali restano valide.

Se cerchi foto o immagini in tutte le origini e manca la data di download,
l’app può usare la data di scatto verificata. Se chiedi espressamente la
data di download, i file privi di questa informazione restano separati.

«Copia le 5 immagini più grandi» seleziona i file e attiva **Copia**.
Puoi anche selezionare i file a mano e scrivere «Copia sul disco di rete».
Se non hai selezionato o indicato i file, l’app ti chiede cosa vuoi copiare.

«Copia sul PC gli ultimi 2 video registrati» usa i video della fotocamera
con data di ripresa disponibile. In **Impostazioni**, apri **Destinazioni**. Per la cartella salvata, scegli **Computer** o **Disco di rete**
nel campo **Tipo di destinazione**. Se più cartelle corrispondono alla
richiesta, scegli quale usare. Scrivi un nome tra virgolette per cercare solo
quel nome. Puoi anche scegliere una cartella o un volume montato e premere
**Rivedi copia**. Puoi salvare la destinazione per riutilizzarla in futuro.
Solo **Conferma copia** avvia il trasferimento.

In **Filtri** puoi cambiare categoria, origine, ordine e quantità. Apri **Nome
file**, **Date** o **Dimensioni** per affinare la ricerca. **Solo cartelle
accessibili** spiega la copertura della scansione e indica, quando sono note,
le cartelle escluse.

Per una risposta di Codex prova «Che percentuale di spazio è libera?».

Prova «Perché il telefono è lento?» per controllare spazio, memoria,
temperatura della batteria e attività della CPU. Una sola lettura non
permette di stabilire la causa. «Quali sono le priorità?» mostra i risultati
dell’analisi locale. «Liberami 10 GB senza toccare le foto» apre il piano
modificabile sul desktop con l’esclusione già attiva. Per limitare la ricerca
a video, audio e pacchetti di installazione, prova «Libera 20 GB solo dai
file senza perdere fotografie».

«Imposta le animazioni a 0,5x» apre la revisione. Per intervenire su un’app
indica il nome esatto o il pacchetto di una sola app e l’operazione richiesta.
Per ripristinare l’accesso a un’app preinstallata serve il pacchetto registrato.
Verifica le conseguenze nella sezione corrispondente. Scrivere «sì» non
applica modifiche.

Il budget iniziale è di 10.000 token per richiesta. Puoi cambiarlo nelle
impostazioni dell’assistente. I dettagli indicano il consumo comunicato
dal provider o la stima disponibile. Con il piano ChatGPT il limite locale
è indicativo e il consumo effettivo può superarlo. Le ricerche locali non
chiamano il provider. Se una risposta è parziale, leggi il motivo e le
verifiche già svolte. Continuare dopo un limite rinnova il budget con lo
stesso provider e la stessa modalità di pagamento.

Chiedi «Cosa puoi fare?» per vedere le funzioni disponibili con il
telefono attivo. «Torna ai PDF» recupera una ricerca dopo aver verificato
i file. Ogni conversazione conserva fino a 20 viste locali. Se i file
sono cambiati o la vista non è disponibile, ripeti la ricerca.
Le autorizzazioni precedenti non vengono ripristinate.

Apri **Frasi salvate** in **Impostazioni** o **Conversazioni**. Prova
«pezzi grossi» con il significato «Mostrami i 5 video più grandi».
Verifica il significato e salvalo. Ripeti la frase per rifare la ricerca sul
telefono in locale. Nello stesso pannello puoi modificare, disattivare
o dimenticare la frase. Evita nomi e percorsi. Se accetti un tipo di file
suggerito, apri **Conversazioni** per verificare a parte i filtri prima
di salvarli. Le parole sconosciute restano nascoste. Se una destinazione
diventa ambigua, controlla le cartelle in **Impostazioni**. Confermare un
trasferimento non insegna frasi all’app. Una frase salvata può aprire l’anteprima,
ma la conferma spetta sempre a te.

Per usare un NAS già montato sul Mac, salva la cartella come **Disco di rete**
in Impostazioni. Scrivi «Spostami tutte le foto sulla NAS» e controlla
telefono, destinazione e quantità. Lo spostamento rimuove ogni originale
solo dopo averne verificato la copia. Scegli Copia per tenere gli originali.
Se la condivisione non è disponibile, ricollegala o scegli una destinazione.

Il modello predefinito è automatico. Puoi cambiarlo per la prossima domanda.
La presenza nel catalogo non garantisce l’accesso. Apri i dettagli della
risposta per controllare modello effettivo, dati condivisi e token della
richiesta e della sessione. Un dato assente resta sconosciuto. Le eventuali
stime dei costi non sostituiscono il conto del provider.

Prova a scrivere «Sposta tutte le foto dell’estate 2024». La richiesta
apre File e mostra i criteri e la selezione. Togli una foto e scrivi
«Escludi luglio». Puoi annullare l’ultima modifica. Le richieste riconosciute
localmente non richiedono un account. Per quelle più complesse il provider
può proporre filtri che il motore convalida. La conferma finale resta tua.
Cercare «mare» nel nome di un video è diverso da riconoscere il mare nelle
immagini. Il riconoscimento del contenuto non è disponibile.

Prova «Libera 20 GB senza toccare foto o video dal 2024 in poi».
Puoi cambiare i file proposti o l’obiettivo e vedere quanto manca.
Per esempio, escludendo il 2023 da una selezione di 20,4 GB potrebbero
rimanere 7,5 GB. Mancherebbero ancora 12,5 GB. Copiare libera zero byte
sul telefono. Per spostare i file scegli la destinazione, verifica la
lista e confronta la variazione misurata alla fine con la stima iniziale.

#### Conversazioni su questo computer

Apri **Conversazioni** nel profilo del telefono per riaprire o eliminare
una chat. La cronologia è attiva all’inizio. Puoi disattivarla o iniziare
una chat temporanea. L’app salva i testi in `conversations/history.sqlite3`
nella cartella dati locale, con accesso riservato al tuo utente e senza
cifratura aggiuntiva. Riaprire una
chat non ripristina le autorizzazioni. Eliminarla lascia intatti il registro
attività, le preferenze salvate e l’eventuale cronologia del provider.

A telefono scollegato prova «Cosa ho fatto ieri?» o «Quanto spazio libero
avevo?». La risposta locale usa le attività del profilo scelto o l’ultima
misura salvata con la sua data. Per conoscere lo spazio attuale ricollega
il telefono.

### `/mobile-files`

«Mostrami i file del telefono». Puoi consultare l’elenco, inclusi i download e
i media delle chat accessibili, senza selezionare nulla. L’app mostra i primi
risultati durante la scansione. Se la interrompi o una cartella non è leggibile,
i totali potrebbero essere incompleti.

```sh
python3 plugins/mobile-optimizer/scripts/mobile_optimizer.py --json files scan --stream
```

«Seleziona questi file» spunta le righe e calcola lo spazio. Puoi togliere
elementi, restringere la ricerca e annullare l’ultima modifica. Se la scansione
è in corso, «Seleziona tutti» include soltanto i risultati già disponibili.
Per le automazioni, `--json files select` riceve la selezione su input standard.
La selezione da sola non sposta né cancella file.

«Mostrami i video di WhatsApp con mare nel nome». Combina origine, tipo,
nome e dimensione. WhatsApp Business ha un’origine distinta. Un nome simile
a quello di uno screenshot può essere un indizio. Controlla i risultati
incerti prima di selezionarli.

```sh
python3 plugins/mobile-optimizer/scripts/mobile_optimizer.py files scan --source whatsapp --category video --name mare
```

«Mostrami le foto dell’estate 2024» usa l’intervallo modificabile dal
1° giugno al 31 agosto, estremi inclusi. Per le foto della fotocamera
contano prima i dati di scatto e poi una data valida nel nome. Per
«WhatsApp del 2026» controlla l’origine della data. La data del file
non dimostra quando hai ricevuto il messaggio. I casi incerti restano
separati.

```sh
python3 plugins/mobile-optimizer/scripts/mobile_optimizer.py files scan --category camera-photo --date-from 2024-06-01 --date-to 2024-08-31
```

Per copiare, spunta i file, scegli **Copia** e indica una cartella del Mac,
un disco esterno o una NAS montata. Puoi salvare o dimenticare la destinazione
per quel telefono. Controlla elenco, percorso e dimensione prima di confermare.
L’app verifica il contenuto con SHA-256 e lascia gli originali sul telefono.
Se nel percorso previsto esiste già una copia identica, la riutilizza.
Non sovrascrive mai un file diverso.

Inizialmente foto e video vanno in cartelle per anno e mese. Gli altri file
restano nella cartella scelta. In **Impostazioni → Trasferimenti** imposta
la regola per tutti i telefoni. Puoi mantenere le cartelle originali o riunire
tutti i file in una cartella. In **Impostazioni → Destinazioni** puoi scegliere
una regola diversa per questo telefono e questa cartella oppure selezionare
**Usa predefinita**. **Modifica** nella revisione vale solo per il trasferimento
in corso. Da terminale consulta la regola generale con `transfer default-layout`
e quella effettiva per una cartella con
`--serial SERIAL transfer layout --dest CARTELLA`.

In **Impostazioni → Trasferimenti** puoi cercare copie rinominate in tutta
la destinazione. Su un NAS la ricerca può richiedere tempo. È disattivata
di default e vale per i nuovi piani di copia, spostamento e archiviazione
di tutti i telefoni. Un piano interrotto mantiene la scelta iniziale. Le
sessioni operatore restano isolate. Per vedere la stessa impostazione dal
plugin o da terminale usa `transfer duplicate-search`. Prova la modifica
con `transfer duplicate-search --set on` oppure `--set off` e aggiungi
`--confirm` per salvarla.

**Sposta** richiede una nuova anteprima e una conferma specifica. Anche un
originale già archiviato con un altro nome può essere rimosso dopo la verifica.
Se il file è cambiato o la verifica fallisce, l’originale resta sul telefono.
In **Attività** puoi rivedere le operazioni del profilo scelto. Per un riepilogo
locale usa `--serial SERIAL journal --summary` ed eventualmente indica
`--date-from` e `--date-to`. Lo spazio libero misurato può variare anche per
altre attività del telefono.

Durante il trasferimento puoi seguire la fase in corso e il numero di file
completati. In **Attività**, apri **Tempo attivo totale** per confrontare
l’anteprima e l’esecuzione. Sono escluse le attese per conferma e ripresa.
Il tempo di copia include la scrittura a destinazione, quindi può risentire
della lentezza del NAS. Per le vecchie operazioni i tempi possono mancare.
Con `--json` aggiungi `--phases` per seguire le fasi su stderr separatamente
dal risultato.

Se interrompi un trasferimento, attendi il risultato prima di scollegare
il telefono. L’app può dover terminare la verifica del file in corso.
Se il trasferimento fallisce, l’eventuale eliminazione successiva resta
bloccata. Rivedila separatamente dopo il recupero.
Alcune condivisioni NAS richiedono spazio temporaneo per due copie del
file più grande. Dopo un’interruzione può rimanere un file incompleto.
Controlla i conflitti prima di riprendere. Se necessario, scegli una
nuova cartella e rivedi il piano. Se la copia non è verificabile,
l’originale resta sul telefono.

Se un cavo si scollega, ricollega il telefono e l’unità originali. Controlla
il trasferimento interrotto con `--serial SERIAL transfer pending` e rivedi
il piano prima di riprendere. L’app verifica di nuovo le copie completate.

Per vedere una foto, apri la griglia o scorri l’elenco. Aprire l’anteprima
non spunta il file. Le miniature restano in memoria durante la sessione.
In **Impostazioni** puoi conservarle sul computer per il singolo telefono
o svuotarle senza cancellare cronologia e file recuperabili.

Apri audio, video e PDF dal pannello dei dettagli. Per limitare l’uso della
memoria, l’anteprima locale supporta fino a 16 MiB per foto o PDF e 48 MiB
per audio o video. La riproduzione dipende anche dai codec del Mac. Puoi
consultare i dettagli e selezionare un file anche quando non è riproducibile.

«Seleziona tutti gli screenshot e cancellali dal telefono» prepara una
selezione modificabile. Controlla la lista e la destinazione del cestino.
Solo dopo la tua conferma il motore copia ogni file nel cestino sul computer
o sul disco esterno scelto, ne verifica il contenuto e rimuove l’originale.
Se l’unità manca o è piena, non passa alla cancellazione definitiva.

**Eliminazione definitiva** richiede una scelta separata e una nuova
conferma. Non crea copie e non si può annullare. Nella CLI, `--permanent`
deve comparire sia nel piano sia nell’esecuzione.

#### Cestino sul computer

Apri **Cestino locale** per vedere lo spazio occupato dalle copie su
ogni disco. La durata iniziale è di 30 giorni. Per ogni disco puoi scegliere
7, 15, 30, 60 o 90 giorni oppure la sola rimozione manuale. Ridurre la durata
anticipa la scadenza delle copie più vecchie. Per rimuovere le copie scadute
o svuotare il cestino devi controllare l’elenco e confermare la cancellazione
definitiva. Se manca un disco, ricollegalo per verificare le copie.

Con **Recupera sul computer** salvi una copia verificata in una cartella
anche senza USB. Controlla la destinazione prima di confermare. Se esiste
già un file con lo stesso nome, scegli un’altra cartella. La copia nel
cestino rimane intatta.

**Ripristina sul telefono** è l’unico modo per scrivere un file sul dispositivo.
Ricollega il telefono originale e verifica la singola voce del cestino e il
percorso di provenienza nella memoria condivisa. La cartella deve esistere
e il nome deve essere libero. Dopo la conferma l’app scrive e verifica il file.
Serve spazio temporaneo sul computer per una copia. La copia nel cestino
resta disponibile. Android può assegnare una nuova data di modifica
anche se il contenuto è identico. Questo può cambiare i risultati dei
filtri per data e la cartella di archivio se dipende da quella data.
Un’interruzione può lasciare un file
incompleto. Controllalo prima di riprovare, oppure recuperalo sul computer.

#### Più richieste insieme

«Sposta le foto del 2023 sul NAS ed elimina gli screenshot dello stesso
anno» può includere due volte lo stesso screenshot. Per i soli file in
comune, scegli se spostarli, metterli nel cestino o saltarli. La stima li
conta una volta sola. Verifica la cartella sul NAS e controlla ogni operazione
separatamente. Rifiutarne una non autorizza l’altra. Se un file cambia o la
destinazione diventa indisponibile, rivedi il piano prima di proseguire.

### `/mobile-cleanup`

In **Panoramica → Piano per liberare spazio** imposta un obiettivo e
scegli file, interventi di pulizia e app. Puoi riutilizzare l’analisi o
misurare le opzioni sul momento. Se scegli 8,2 GB su 10 GB, mancano
1,8 GB. La copia non libera spazio. La stima conta ogni file o cache una
volta sola. **Conserva le foto** esclude anche i file non classificati
e la rimozione di app che potrebbero contenere originali. Rivedi ogni
operazione separatamente. Da terminale usa `space scan` e `space edit`
per preparare il piano. Scegli **Esamina il prossimo passaggio** o usa
`space step` per verificare gli elementi e le possibilità di recupero.
Ogni conferma vale per una sola operazione. Un trasferimento incompleto
blocca le modifiche che ne dipendono. Dopo ogni passaggio confronta lo
spazio libero misurato con l’obiettivo iniziale.

In **Spazio → Pulizia** apri un gruppo ed escludi i file da conservare.
Per i file personali puoi lasciare l’originale sul telefono, archiviarlo
o usare il cestino locale con verifica. Se il disco del cestino è scollegato
o pieno, ricollegalo o libera spazio prima di riprovare. L’eliminazione
permanente è irreversibile. Rimuovere cartelle vuote non libera spazio
occupato da file. I percorsi esclusi dall’accesso pubblico ai file, tra cui
le cartelle cache protette, sono solo consultabili. Per le miniature
rigenerabili o le cartelle vuote usa
`cleanup technical`. Controlla e conferma un gruppo alla volta. Queste
operazioni non creano copie di recupero.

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

Un gruppo che contiene foto, video o audio viene cancellato solo se lo chiedi esplicitamente per quel gruppo, dopo che l'agente ti ha avvisato che quei file potrebbero non esistere altrove. Le cartelle private delle app (`Android/data`, `Android/obb`) non vengono mai toccate. Il comando esplicito `cleanup apply` elimina definitivamente i gruppi scelti per intero.

### `/mobile-performance`

In **Diagnostica → Storico** trovi le misure e i confronti del telefono
selezionato, anche quando è scollegato. Scegli 7, 30 o 90 giorni oppure
indica le date. Da terminale usa `--serial SERIALE diagnostics --days 30`.
La durata iniziale è di 90 giorni. Ridurla elimina definitivamente i dati
diagnostici più vecchi del telefono. Cestino, Attività, conversazioni e
report dello spazio hanno durate separate. Le letture automatiche restano
fuori dallo Storico.

Apri **Diagnostica → Prestazioni** per esaminare i processi su richiesta.
Ogni elenco parte da cinque processi e puoi variare il limite. Per la chat
il plugin usa `performance report --top 5 --redact-processes`. Consulta i
nomi solo in locale. Per un processo il 100% equivale a un core intero.
Apri **Dettagli tecnici** per le classifiche dei processi. Dopo la
ricompilazione, **Confronta misurazioni** mostra i due campioni. Solo
Android può confermare la richiesta e potrebbe saltare alcune app.
Se l’esito è incerto non serve ripetere l’operazione per controllare.
Una singola variazione
della CPU non basta a spiegare un rallentamento. La pulizia delle cache
riguarda tutte le app, che potrebbero avviarsi più lentamente mentre le
ricostruiscono.

**Pulizia** e **Prestazioni** condividono la stessa operazione sulle cache.
Non si può annullare. Chiudere le app in background memorizzate nella cache
può liberare RAM solo per poco tempo. Compilare le app può richiedere diversi
minuti e scaldare il telefono. Per l’anteprima scegli `performance apply trim-caches`,
`performance apply kill-background` o `performance apply compile`. Dopo
la verifica, ripeti il comando scelto con `--review TOKEN --confirm`.
Se il telefono si scollega, verifica l’esito prima di un altro intervento.

In **Prestazioni** scegli **Durata animazioni** per disattivarle, dimezzarne
la durata o usare la durata standard. L’anteprima mostra tre impostazioni.
Cambia l’aspetto delle transizioni. La velocità del processore resta invariata.
Da **Attività** puoi rivedere il ripristino dei valori originali finché
il telefono conserva quelli registrati. Da terminale usa
`performance apply animations --scale 0.5` e
`performance apply restore-animations --record ID` per le anteprime.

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

In **Applicazioni** cerca per nome o pacchetto e modifica la soglia di
inattività, inizialmente di 60 giorni. Android può non avere dati sull’uso.
Queste app sono indicate a parte. Per la chat il plugin usa
`apps list --unused-days 60 --summary` e riporta dati aggregati.
Per vedere l’elenco locale completo usa `apps list --unused-days 0`.
Le stime delle dimensioni possono aggiornarsi
in ritardo. Controlla pacchetto e profilo prima della conferma. Azzerare
i dati elimina account locali, impostazioni e contenuti offline, lasciando
l’app installata.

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
| com.example.game | 118,3 MB | 22,0 MB | dato assente | - |

Tre operazioni, ciascuna su un'app alla volta e solo dopo il tuo sì:

- **Disinstallare un'app che hai installato tu.** L'app e i suoi dati vengono cancellati. Non si annulla; l'app si reinstalla dallo store.
- **Rimuovere un’app preinstallata dal tuo profilo.** La copia di fabbrica rimane. Ripristinare l’accesso non recupera i dati eliminati.
- **Azzerare i dati di un'app.** L'app torna come appena installata: account, impostazioni e contenuti offline al suo interno vengono cancellati.

Il plugin rifiuta di toccare ciò che serve al telefono per funzionare: l'interfaccia di sistema, le app telefono e messaggi, i servizi Google, la tastiera e la schermata Home in uso.

"Mai" nella colonna dell'ultima apertura significa "mai aperta nel periodo di cui Android conserva la cronologia", non necessariamente mai in assoluto.

Da terminale apri l’anteprima con `apps uninstall PACCHETTO` oppure
`apps clear-data PACCHETTO`. Controlla telefono, pacchetto, versione ed
effetto. Per confermare ripeti il comando con `--review TOKEN --confirm`
usando il codice dell’anteprima. Se l’app o le protezioni cambiano,
richiedi una nuova anteprima.

Se la copia di fabbrica è disponibile, apri **Attività** con il telefono
originale e rivedi il ripristino dell’accesso. Da terminale usa
`apps restore-access RECORD` con l’identificativo della rimozione e conferma
separatamente la nuova anteprima. I dati eliminati restano persi.

### `/mobile-offload`

Sposta foto e video fuori dal telefono, in una cartella a tua scelta: un disco locale, un disco esterno, una condivisione di rete montata (una NAS). Di default i file finiscono in cartelle `anno/mese`. La data viene dal nome del file oppure, se nel nome non c'è, dalla data di modifica.

```text
/mobile-offload /Volumes/nas/photos
/mobile-offload ~/Pictures/telefono video before 2026
```

> "Sposta sulla NAS in /Volumes/nas/photos tutti i video precedenti al 2026, poi cancellali dal telefono." · "Copia le foto del 2023 sul disco esterno, ma lasciale anche sul telefono."

In **File → Archivia per anno** puoi modificare le cartelle iniziali
DCIM, Pictures e Movies. Scegli foto, video o entrambi. L’anno indicato e
quelli successivi sono esclusi. Puoi impostare una dimensione minima e
controllare i totali per anno prima di scegliere Copia o Sposta. Se la
scansione è parziale, i totali includono solo i file accessibili.
Aggiungi esplicitamente le cartelle delle chat che vuoi includere.

L’anteprima calcola l’hash di ogni sorgente selezionata. Per i video
grandi può richiedere tempo. Ripeti l’anteprima se il vecchio piano di
archiviazione manca dei dati di verifica della sorgente, dell’identità del
volume o della preferenza di ricerca.

Per ogni file lo strumento:

1. calcola lo SHA-256 sul telefono;
2. cerca una copia nel percorso previsto e, solo se hai attivato la ricerca ricorsiva, anche nelle altre cartelle della destinazione. La riutilizza solo se lo SHA-256 coincide.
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

In **Panoramica** apri una misura per i dettagli in **Diagnostica → Salute**.
Usa `health --summary` per leggere gli stessi indicatori da terminale.
La carica e lo stato della batteria sono due dati distinti. Se manca la
temperatura, il telefono non ha fornito la misura. I controlli di sicurezza
aggiuntivi restano nel rapporto da riga di comando.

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

Nella stessa cartella di base, `profiles.sqlite3` contiene i nomi locali,
`transfers/` conserva piani, avanzamento e riferimenti per il recupero e
`chatgpt/` può contenere dati della sessione autorizzata. Proteggi l’intera
cartella. Spostare il cestino su un altro disco lascia questi dati sul Mac.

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
