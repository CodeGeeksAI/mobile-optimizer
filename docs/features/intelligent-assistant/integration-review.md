# Affidabilità dell’assistente e della UI di Mobile Optimizer

Revisione del 22 dicembre 2026 sul ramo `docs/desktop-experience`. Confronto da `943e630` a `042a0b4` con le 15 modifiche locali presenti all’avvio. Il diff comprende 286 file, inclusi desktop, bridge, motore, test e documentazione. Commit intermedi `95e79eb` e `6e53a24`. I numeri di riga si riferiscono alla copia di lavoro esaminata. Le proposte qui sotto sono raccomandazioni.

**Conclusione.** Il sistema cambia interpretazione al variare dell’ordine delle parole, della scheda e perfino dello spazio libero durante l’attesa. La ricerca locale e la conferma in UI sono scelte da conservare. Il punto da rifare è la decisione su cosa ha chiesto l’utente, quali dati servono e quando si può aggiornare la vista. Prima della release occorre anche correggere la selezione ereditata quando l’operazione diventa distruttiva e gli esiti mostrati in Attività.

## Come si arriva al messaggio generico

1. [Assistant.tsx](../../../desktop/src/Assistant.tsx) interroga prima la cronologia locale. Una sua risposta conclude il turno. La disponibilità del rapporto di memoria condiziona anche l’accesso alla ricerca dei file.
2. Il [motore](../../../plugins/mobile-optimizer/scripts/mobopt/assistant/__init__.py) controlla guida, diagnosi, [interpretazione locale](../../../plugins/mobile-optimizer/scripts/mobopt/assistant/proposals.py) e frasi apprese. Un risultato locale `clarify` conclude la richiesta. Senza domanda e scelte specifiche la UI ripiega sul suggerimento generico. Un risultato `explain` può invece avviare una spiegazione delle misure di memoria.
3. Per i filtri assistiti, [validation.py](../../../plugins/mobile-optimizer/scripts/mobopt/assistant/validation.py) offre solo `show`, `select` e `narrow`. Il [bridge Rust](../../../desktop/src-tauri/src/assistant.rs) e React scartano una proposta remota di trasferimento. Questa protezione è corretta. La spia verde indica disponibilità del provider, senza garantire che un dato turno lo consulti.
4. Anche per richieste ammesse il validatore ricostruisce i filtri dalle parole originali con `proposals.simple_filters`. Se la ricostruzione fallisce o differisce dai campi restituiti, la proposta viene scartata. La capacità del modello di capire una parafrasi può quindi risultare inutile.
5. [useGoals.ts](../../../desktop/src/useGoals.ts) applica la proposta a filtri, spunte e bozza. [Transfer.tsx](../../../desktop/src/Transfer.tsx) gestisce anteprima e conferma. Un cambiamento di operazione può riutilizzare spunte prodotte per un’operazione con regole diverse.

Gli adattatori [Codex](../../../plugins/mobile-optimizer/scripts/mobopt/assistant/codex.py) e [Claude](../../../plugins/mobile-optimizer/scripts/mobopt/assistant/claude.py) usano richieste HTTP in streaming. Il desktop non prosegue una conversazione aperta nella CLI di Codex o Claude Code. Il primo adattatore distingue piano e API, il secondo accetta solo API. Lo stato locale comprende anche i criteri attivi, le frasi salvate e l’eventuale domanda precedente legata a un chiarimento. Non serve cancellare la cronologia per riprodurre le fragilità linguistiche. Non abbiamo ricostruito la singola sessione degli screenshot.

## Prove riproducibili

Ho interrogato la CLI reale con profilo temporaneo e dati sintetici, offline e con le opzioni Codex/API e Claude/API, senza chiavi e senza `--confirm`. I due percorsi configurati hanno restituito gli stessi risultati prima di qualsiasi chiamata. La prima frase di ogni gruppo è il controllo. Il confronto misura l’uguaglianza della proposta, non la correttezza degli ID finali. Le frasi sono mirate ai punti deboli segnalati e non rappresentano statisticamente gli utenti.

| Sei frasi IT/EN per gruppo | Come il controllo | Chiarimento locale | Proposta diversa | Attesa consenso |
| --- | ---: | ---: | ---: | ---: |
| Copia immagini di novembre 2026 sul PC | 2 | 3 | 1 | 0 |
| Mostra i cinque video più grandi | 4 | 0 | 0 | 2 |
| Copia gli ultimi due video registrati sul disco di rete | 3 | 3 | 0 | 0 |
| Cerca PDF | 5 | 0 | 1 | 0 |
| Totale per ciascun provider configurato | 14 | 6 | 2 | 2 |
| Totale offline | 14 | 7 | 3 | 0 |

Dei 14 risultati coincidenti, 4 sono i controlli. Le due differenze con provider configurato sono l’alias «mio PC» invece di «PC» e la categoria documento aggiunta all’estensione PDF. Possono produrre lo stesso risultato effettivo. Il confronto normalizza solo maiuscole e la traduzione di «network drive» nel programma di prova. Il codice dell’app resta invariato.

- «Copia le immagini di novembre 2026 sul PC» produce una bozza corretta nella copia di lavoro. «Copia sul PC le immagini di novembre 2026» produce solo `clarify`. Sulle dodici frasi di copia sei si fermano così, prima del provider.
- «Copia gli ultimi 2 video registrati sulla NAS» produce ora una bozza per due video della fotocamera ordinati per data di acquisizione. Il nome della destinazione è ancora da risolvere localmente. Non dimostra che un volume sia collegato.
- «Fammi vedere i 5 video che occupano più spazio» diventa `explain` offline. Con un provider configurato arriva alla fase di consenso per una spiegazione. La parola «spazio» prevale sulla classifica richiesta.
- Per «Show me the top 5 videos by size» ho fornito direttamente al validatore la proposta corretta, con categoria video e limite 5 per dimensione. **Nessuna delle 32 suddivisioni possibili fra le parole** del testo residuo è accettata. «Show videos sorted by size, first five» passa anche senza suddivisione. Questo test isola il limite del validatore dalla qualità del modello.

### Controlli sulla UI e sugli effetti

Sette prove diagnostiche temporanee con React, Vitest e il banco di prova di [goals.test.tsx](../../../desktop/tests/goals.test.tsx). Stessi sorgenti e permessi di esecuzione sui 376 percorsi confrontati. CLI locale con telefono simulato, bridge sostitutivo e risposte remote simulate. Le asserzioni confermano il comportamento attuale, inclusi i difetti.

| Stato e azione | Risultato osservato |
| --- | --- |
| Spazio in misurazione oppure misura fallita, «ci sono dei PDF?» (2 prove) | Si apre il collegamento a ChatGPT. Nessuna ricerca o scansione avviata. |
| Un file spuntato manualmente, «Copia sul PC» da File oppure dopo il passaggio a Panoramica (2 prove) | Scelta cartella in File, «Apri file» in Panoramica. |
| Ricerca in corso, spazio libero da 500 a 501, risposta valida simulata | Avviso di vista cambiata. Nessuna scansione avviata. |
| «Copia le 2 immagini più grandi», poi Sposta e anteprima | Nella conferma resta anche l’immagine incerta della fixture, senza selezione manuale. Nessun avvio del trasferimento. |
| «Quanto spazio occupano i video dal 2024-01-01 al 2024-01-02?» | La UI segnala l’assenza di misure storiche. La CLI propone il totale dei video nell’intervallo. |

Due ulteriori simulazioni basate su [test_combined.py](../../../plugins/mobile-optimizer/tests/test_combined.py) verificano, prima della ripresa, i byte della copia pubblicata e il registro vuoto dopo arresto o perdita della risposta USB. Il trasferimento in pausa resta rintracciabile fra i lavori pendenti. Separatamente, `activity.normalize` restituisce `complete` per un evento sintetico `trash` con `outcome=copied` e `removal=uncertain`.

## Confronto con implementazioni pubbliche

| Pratica documentata | Applicazione proposta |
| --- | --- |
| [Home Assistant Assist](https://contributors.home-assistant.io/translate/voice/how-assist-understands/) combina varianti linguistiche e parametri in intenti condivisi. Può [provare prima in locale](https://www.home-assistant.io/voice_control/) e usa [test per lingua](https://contributors.home-assistant.io/translate/voice/test-syntax/) con ambienti dichiarati. | Comporre azione, insieme, filtri e destinazione indipendentemente dall’ordine. Distinguere una frase sconosciuta da una ricerca che ha davvero trovato zero file. Mantenere il runtime Python standard del progetto. |
| [Apple App Intents](https://developer.apple.com/videos/play/wwdc2022/10032/) separa identità, nome visualizzato, ricerca, disambiguazione e conferma. [Dialogflow CX](https://docs.cloud.google.com/dialogflow/cx/docs/concept/parameter) raccoglie i parametri mancanti con domande mirate. | «PC», «disco di rete» o un alias sono indicazioni. Solo il catalogo locale risolve la destinazione. Se manca, offrire «Scegli cartella». Con due corrispondenze presentare i due nomi. La scelta non autorizza il trasferimento. |
| [Anthropic](https://www.anthropic.com/engineering/building-effective-agents) raccomanda flussi predefiniti per compiti ben delimitati e sottolinea che lo smistamento dipende da una classificazione affidabile. | Decidere in un solo punto se si parla dei file attuali, di una misura storica o di un’operazione. Un termine come «spazio» o una data da soli non decidono. |
| [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) e [Claude Structured Outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) consentono di vincolare il formato nei percorsi supportati. | I due adattatori oggi chiedono JSON con istruzioni testuali. Verificare lo schema nativo per ciascun modello e canale, compreso separatamente il piano ChatGPT. Gestire rifiuto, troncamento e formato errato. Uno schema valido può comunque perdere un anno o invertire un filtro. Mai passare implicitamente alla fatturazione API. |
| [OpenAI sulle valutazioni](https://developers.openai.com/api/docs/guides/evaluation-best-practices) raccomanda casi realistici e valutazione continua. [Anthropic sulle prove degli agenti](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) distingue ciò che viene detto dallo stato finale osservabile. | Affiancare ai [casi esistenti](regression.md) parafrasi tenute fuori dallo sviluppo e verifiche su identità, spunte, destinazione, autorizzazioni e registro. Una risposta plausibile non basta. |

## Intervento consigliato

1. **Proteggere selezioni e registro.** Conservare l’origine di ciascuna spunta. Rivalutare nel plugin quelle automatiche al cambio di operazione. Chiedere quale insieme usare se i risultati differiscono dalla selezione. Invalidare la conferma a ogni variazione rilevante. Registrare copia verificata e rimozione separatamente, riconciliando la ripresa senza duplicare gli eventi.
2. **Unificare il turno nel plugin.** Estendere il contratto esistente con azione, insieme di riferimento, condizioni riconosciute, informazioni mancanti, destinazione da risolvere ed esito motivato. Usare lo stesso contratto tramite CLI e UI. Conservare una revisione per telefono e sessione, una per file e selezione e una per misure. Scartare risposte obsolete solo rispetto alle dipendenze della richiesta. Contabilizzare ogni tentativo a parte.
3. **Migliorare le frasi comuni a zero token.** Riconoscere separatamente i parametri IT/EN e le frasi apprese con conferma esplicita. Per «Copia sul PC le immagini di novembre 2026» produrre la stessa bozza dell’ordine inverso. Se manca l’anno chiedere solo «Di quale anno?». Se mancano i file offrire la selezione in File. Distinguere conflitto, funzione assente, frase non riconosciuta e misura incompleta. Una nuova ricerca riuscita sostituisce risultati e spunte. In caso di errore etichettare esplicitamente la vista precedente.
4. **Usare l’AI per l’ambiguità residua nei limiti del consenso.** Solo per filtri ammessi e dopo i controlli di privacy, proporre dati strutturati. Verificare numeri, intervalli, negazioni, categoria e capacità con controlli mirati evitando di richiedere nuovamente l’intera grammatica. Se una condizione resta senza prova, chiedere conferma del significato prima di cambiare vista. Tenere nomi, percorsi, identità e risoluzione delle destinazioni in locale. Per la copia conservare verbo e destinazione locali. Qualsiasi futura assistenza remota sui soli filtri di una copia richiede prima una revisione del contratto di condivisione. Mantenere intatti i limiti di budget e la conferma separata in UI.
5. **Misurare prima di pubblicare.** Provare «video → ultime foto → PDF → copiali» in più schede, poi modificare una spunta, cambiare operazione e simulare un cambio cliente. Confrontare ID esatti, ordinamento, byte e messaggi sia con CLI sia in UI. Usare più di cinque elementi con date e dimensioni diverse. Verificare zero scritture prima della conferma, zero condizioni perse in silenzio, zero riusi fra clienti e zero chiamate per i comandi locali concordati. Registrare il motivo tecnico per turno senza conservare testo privato. Ripetere infine sul pacchetto nativo e con provider autorizzati.

## Ripetere il confronto linguistico

Eseguire il blocco con Python 3.10 o successivo dalla radice del progetto. Ogni processo CLI riceve solo un ambiente temporaneo minimale. I due alias tradotti servono esclusivamente al confronto. Il controllo finale sulle frasi inglesi chiama il validatore senza provider.

```python
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter

groups = [
    [
        "Copia le immagini di novembre 2026 sul PC",
        "Copia sul PC le immagini di novembre 2026",
        "Mi copi le immagini di novembre 2026 sul PC?",
        "Copia le immagini del mese di novembre 2026 sul PC",
        "Copia le immagini di novembre 2026 sul mio PC",
        "Copy the images from November 2026 to the PC",
    ],
    [
        "Mostrami i 5 video più grandi",
        "Quali sono i cinque video più grandi?",
        "Fammi vedere i 5 video che occupano più spazio",
        "Mostrami i cinque video più pesanti",
        "Show the five largest videos",
        "Show me the top 5 videos by size",
    ],
    [
        "Copia gli ultimi 2 video registrati sul disco di rete",
        "Copia sul disco di rete gli ultimi 2 video registrati",
        "Copia i due video registrati più di recente sul disco di rete",
        "Copia gli ultimi due filmati registrati sul disco di rete",
        "Copy the last 2 recorded videos to the network drive",
        "Copy the two most recently recorded videos to the network drive",
    ],
    [
        "Ci sono dei PDF?",
        "Mostrami i PDF",
        "Mi fai vedere i documenti in formato PDF?",
        "Vorrei vedere tutti i file PDF",
        "Show me PDFs",
        "Do I have any PDF files?",
    ],
]

def run(question, provider, home, **state):
    args = [sys.executable, "-B", "plugins/mobile-optimizer/scripts/mobile_optimizer.py",
            "--json", "assistant", "propose"]
    if provider:
        args += ["--provider", provider, "--billing", "api"]
    payload = {"question": question, "report": {"serial": "FAKE123",
               "total_bytes": 1000, "free_bytes": 200}, **state}
    proc = subprocess.run(args, input=json.dumps(payload), text=True, capture_output=True,
                          env={"HOME": home, "MOBILE_OPTIMIZER_HOME": home, "PATH": os.defpath},
                          check=True, timeout=10)
    return json.loads(proc.stdout)["data"]

def signature(data):
    p = data.get("proposal", {}).copy()
    if "destination_alias" in p:
        p["destination_alias"] = p["destination_alias"].casefold()
        if p["destination_alias"] == "network drive":
            p["destination_alias"] = "disco di rete"
    return p

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home:
        for provider in [None, "codex", "claude"]:
            for index, group in enumerate(groups, 1):
                expected = signature(run(group[0], None, home))
                assert expected
                counts = Counter()
                for q in group:
                    data = run(q, provider, home)
                    proposal = signature(data)
                    outcome = "same" if proposal == expected else "different" if proposal else data["status"]
                    counts[outcome] += 1
                    if provider == "codex":
                        print(q, outcome, proposal if outcome == "different" else "")
                print(provider, index, dict(counts))

sys.path.insert(0, "plugins/mobile-optimizer/scripts")
sys.dont_write_bytecode = True
from mobopt.android.file_filters import Criteria
from mobopt.assistant import capabilities, validation

catalog = capabilities.catalog(connected=True, profile=True)
ideal = {"action": "show", "criteria": {"category": "video", "largest": 5}}
for text in ["Show me the top 5 videos by size", "Show videos sorted by size, first five"]:
    request = validation.request(text, Criteria(), catalog)
    words = request[1].split()
    accepted = 0
    variants = 1 << (len(words) - 1)
    for bits in range(variants):
        parts = [words[0]]
        for index, word in enumerate(words[1:]):
            if bits & (1 << index):
                parts.append(word)
            else:
                parts[-1] += " " + word
        reply = json.dumps(dict(ideal, clauses=parts))
        result = validation.validated_reply(request, reply, Criteria())
        accepted += result["status"] == "proposed"
    print(text, accepted, "/", variants)
```

## Standards

I riferimenti al motore partono da [mobopt](../../../plugins/mobile-optimizer/scripts/mobopt/), quelli a React da [desktop/src](../../../desktop/src/). Regole applicate dal [contratto del repository](../../../AGENTS.md), dal [progetto desktop](../../desktop.md) e dall’[ADR 0004](../../adr/0004-share-the-engine-with-the-desktop-app.md).

1. **P1 · Immagini ambigue preselezionate per eliminazione.** `assistant/proposals.py:380–388,502–506` e `useGoals.ts:260,274–300`. L’eccezione `image_copy` include l’immagine incerta nella copia per dimensione. La richiesta diretta di eliminazione la separa, ma «Eliminali» dopo la copia conserva le spunte automatiche tramite `proposal.action === "show" ? undefined : current`. Anche il cambio operazione in `Transfer.tsx:193–200,231–237` conserva la selezione. Rimane necessaria la conferma finale. Contrasta con la separazione dei candidati incerti prescritta in `docs/desktop.md:225–226`.
2. **P1 · Registro incompleto dopo interruzione.** In [transfer.py](../../../plugins/mobile-optimizer/scripts/mobopt/transfer.py) alle righe 341–355 e 409–425, `if not cause or (...)` rinvia la registrazione di una copia già pubblicata o di una rimozione dall’esito incerto fino alla ripresa. Se si chiude l’app, Attività può omettere il cambiamento. Simulazioni in `tests/test_combined.py:262–288,299–324`. Contrasta con `AGENTS.md:39`, «Every applied change is journaled».
3. **P2 · Risposte diverse cambiando scheda.** `useGoals.ts:159–171` usa `active && ready ? filters.matching : []` ma conserva i criteri e le misure. Con dieci video e due spunte, il parser in File propone entrambi i conteggi per «quanto occupano?». Da Panoramica risponde solo sui due e «copia su NAS» chiede di selezionare di nuovo. Contrasta con la continuità del contesto in `docs/desktop.md:127–136,326–330`.
4. **P2 · Cronologia intercetta richieste di conteggio.** `Assistant.tsx:254–266,286–289` si ferma su `saved?.status === "answered"` da `assistant/history.py:56–63,111–135`. Il caso dei video fra due date e «How much space do the last 5 videos occupy?» interrogano la memoria storica anche a telefono pronto. `proposals.local` restituisce `total` con data o limite. Contrasta con la parità del motore prescritta in ADR 0004, righe 18–21.
5. **P2 · Risposte valide scartate dal polling.** `useConnection.ts:37–40`, `App.tsx:79–82`, `Assistant.tsx:162–165,228–230,303–304,322`. Confrontare `JSON.stringify([measuredAt, report])` invalida la ricerca se cambia lo spazio libero durante l’attesa. La risposta viene scartata prima della contabilizzazione dell’utilizzo. Contrasta con la rendicontazione in `docs/desktop.md:350–357`.
6. **P2 · La scheda Spazio blocca il parser locale.** `App.tsx:79–82,93` lascia il rapporto assente durante la misura o dopo un errore. In `Assistant.tsx:290–294` il ramo `if (!report || (!goals && !connected))` apre la configurazione provider anche per una semplice ricerca PDF. Contrasta con l’uso senza account richiesto in `docs/desktop.md:132–136`.
7. **P2 · Attività indica completata una rimozione incerta.** [deletion.py](../../../plugins/mobile-optimizer/scripts/mobopt/deletion.py) alle righe 222–229 e 292 conserva `outcome="copied"` con rimozione incerta o rifiutata. [activity.py](../../../plugins/mobile-optimizer/scripts/mobopt/activity.py) alle righe 74–88 tratta il caso come parziale soltanto per `entry["action"] == "move"`. Per `trash` il riepilogo indica completato. Contrasta con l’ispezione degli esiti in `docs/desktop.md:84–90`.
8. **Valutazione Fowler · Possibile Duplicated Code.** [questionLanguage.ts](../../../desktop/src/questionLanguage.ts) alle righe 7–16 e `assistant/clarifications.py:11–14,30–32` riconoscono separatamente la lingua. La UI usa `sposta(mi)?`, il motore `sposta\w*`. «Spostali» ed «eliminali» sono italiani per il parser, mentre la UI può usare la lingua predefinita negli errori generici. Conviene condividere la lingua rilevata dal motore per soddisfare `docs/desktop.md:50–52`.

## Spec

Confronto con la [specifica dell’assistente](spec.md) e quella [desktop](../mobile-optimizer-desktop/spec.md), inclusi i cambiamenti locali.

1. **Alta · La copia può usare spunte nascoste.** Con due file visibili e tre selezionati diversi, «copia sul NAS» restituisce `scope=marked`, mentre «copia questi sul NAS» chiede quale gruppo usare. Il desktop può preparare il piano per le tre spunte. Resta necessaria la conferma. Stato di conflitto iniettato nel parser, senza dimostrare ogni passaggio per produrlo in UI. `assistant/proposals.py:454–458`, `useGoals.ts:311–318`. La specifica IA, riga 85, richiede «When results and marks conflict, show both counts and ask».
2. **Alta · Le immagini incerte passano dalla copia a una proposta distruttiva.** «Copia le 2 immagini più grandi sul PC» include `unknown.png` classificato `uncertain=['photo']`. Con gli stessi risultati, «spostale sul NAS» e «cancellale» ereditano le spunte senza ripetere il filtro. Anche i pulsanti Sposta ed Elimina riusano la selezione. `assistant/proposals.py:380–388,478–506`, `useGoals.ts:260,274–300`, `Transfer.tsx:193–204,230–237`. Il [ticket IA 03](issues/03-photos.md), righe 27–28, esclude le immagini ambigue «out of automatic move or deletion candidates». La conferma finale resta obbligatoria.
3. **Alta · La cronologia intercetta richieste sui file correnti.** «Quanto spazio occupano i video dal 2024-01-01 al 2024-08-31?» produce il totale video con le date corrette nel parser. Il desktop interroga prima la cronologia, che risponde con lo spazio libero storico oppure con l’assenza di misure. Suggerisce persino di ricollegare il telefono già connesso. `Assistant.tsx:254–268,286–288`, `mobopt/conversations.py:181–183`, `assistant/history.py:56–72,111–135`. La specifica IA, righe 36 e 66, richiede «numeric questions answered from the relevant results» e parità col plugin.
4. **Media · Una risposta generica del provider appare come successo.** «How much space will videos from 2025 use?» entra in `explain`. Anche una risposta simulata `{}` genera `answered` con la capacità globale. Il modello può solo orientare la spiegazione e il sistema perde l’anno richiesto. `assistant/proposals.py:742–746`, `assistant/observations.py:19–25,73–126`, `assistant/__init__.py:259–266`, `Assistant.tsx:379–388,557–560`. La specifica IA, riga 86, richiede «Never silently omit a condition».
5. **Media · Errori del provider e consumi non sono attribuiti correttamente.** Dopo una chiamata simulata, un rifiuto restituisce `rejected` senza dettagli, un flusso JSON malformato restituisce `invalid` senza consumo né dati condivisi. Ripetendo una domanda già riuscita, la UI può mostrare ancora i dettagli del successo precedente. `assistant/__init__.py:270–285,309–317`, `assistant/network.py:45–48`, `AssistantBudget.tsx:40–44`, `Assistant.tsx:221–222,421,562`. La specifica IA, righe 88 e 101, richiede «Handle … malformed replies … separately» e «inspect model, provider, calls, elapsed time, disclosed data».
6. **Media · Il controllo periodico può invalidare richieste indipendenti dallo spazio libero.** Ogni tre secondi l’app aggiorna la capacità. Una variazione di `free_bytes` fa scartare anche una proposta sui file o una diagnosi senza modifiche manuali, prima della contabilizzazione. `useConnection.ts:37–40`, `App.tsx:73–82`, `Assistant.tsx:162–165,228–230,303–304,322`. La specifica IA, riga 88, richiede di scartare risposte dopo «an incompatible manual edit».

**Verifica parziale dell’operatore.** Il [ticket 24](issues/24-acceptance.md), righe 25–27, richiede «Confirm old conversations and previews disappear from the next operator session». La [prova registrata](acceptance.md) ha usato un telefono, un processo browser nuovo per cliente e un bridge sostitutivo. Il passaggio tra clienti nello stesso processo dell’app distribuita resta da dimostrare, così come i [provider reali sul candidato di rilascio](../mobile-optimizer-desktop/acceptance.md#required-before-release).

Nessuna estensione estranea al perimetro dimostrata.

**Sintesi** — Standards, 8 rilievi inclusa una valutazione di manutenzione, con preselezioni distruttive e registro incompleto in P1. Spec, 6 rilievi, con rischio di usare l’insieme sbagliato, candidati incerti e interrogazione della cronologia al posto dei file in fascia alta.
