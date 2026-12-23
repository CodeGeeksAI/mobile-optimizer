# Sviluppare Mobile Optimizer per Mac

[English](README.md) · [Manuale utente](../docs/desktop/guida-utente.md) · [Procedura di rilascio](../docs/releasing.md)

## Compilare e avviare l’app

Servono un Mac Apple Silicon con sessione grafica, gli strumenti da riga di comando di Xcode, Node.js 22.12 o successivo con npm e Python 3.10 o successivo. Make riusa Rust con Cargo e rustfmt. Se manca Cargo, la preparazione verifica l’installer di [rustup](https://rustup.rs/) e scarica una copia locale in `desktop/src-tauri/target/tools`. Solo `clean-all` la rimuove. Per i controlli del plugin servono anche uv, pre-commit e Docker. Esegui i comandi dalla root del repository.

```sh
make desktop-build
make desktop-open
```

Nel Finder trovi **dist/Mobile Optimizer.app**. Il primo comando esegue npm ci, compila il frontend e la parte Rust con le dipendenze fissate, integra il motore e prova ad avviare l’app in isolamento prima di esportarla. Chiudi la copia precedente prima di aprire quella nuova. La compilazione scarica le dipendenze e un [archivio CPython preciso](https://github.com/astral-sh/python-build-standalone/releases/tag/20261110) verificato con SHA-256. La sola build Tauri lascia fuori il motore.

| Comando | Risultato |
| --- | --- |
| `make desktop-setup` | Installa le dipendenze del frontend con npm ci |
| `make desktop-dev` | Installa le dipendenze e avvia la finestra nativa con ricarica automatica |
| `make desktop-check` | Dopo il setup esegue test UI, controllo dei tipi, Vite, rustfmt e test Rust |
| `make desktop-package` | Ricompila, esporta e verifica lo ZIP estratto e il checksum |
| `make check-all` | Esegue i controlli di plugin, workflow, desktop e packaging |
| `make desktop-clean` | Rimuove debug e cache di test conservando release ed esportazioni |
| `make clean-all` | Rimuove dipendenze locali, build, esportazioni e cache. Prima salva eventuali file aggiunti a dist |

Lo ZIP si trova in **dist/Mobile-Optimizer-macOS-arm64.zip**. Il file locale **dist/SHA256SUMS** riguarda lo ZIP. In release include anche l’archivio del plugin. Il bundle interno rimane in `desktop/src-tauri/target/release/bundle/macos/Mobile Optimizer.app`. Evita di distribuire una build di debug. La pulizia conserva profili, registri e cestino dell’utente.

## Seguire una richiesta nel codice

```text
Comandi React o richiesta interpretata
  → azione tipizzata e revisione visibile
  → comando Tauri
  → motore Python condiviso → ADB → Android
  ← risultato strutturato e registro locale
```

| Percorso dalla root | Responsabilità |
| --- | --- |
| `desktop/src/App.tsx`, `Settings.tsx`, `i18n.ts` | Navigazione, telefono attivo e controlli bilingui |
| `desktop/src/Transfer.tsx`, `transferBridge.ts` | Revisione della selezione e invio del trasferimento confermato |
| `desktop/src-tauri/src/lib.rs`, `engine.rs` | Registrazione dei comandi nativi, scelta del motore e avvio di Python |
| `plugins/mobile-optimizer/scripts/mobopt/` | Selezioni, piani, azioni Android, verifiche e registro |
| `plugins/mobile-optimizer/data/` | Regole di pulizia e dei produttori |
| `desktop/src-tauri/src/updates.rs` | Controllo manuale su GitHub e apertura della pagina o dello ZIP della versione |
| `desktop/package_macos.py`, `smoke_macos.py` | Assemblaggio e prova del bundle in un’altra cartella |
| `.github/scripts/release_assets.py` | Esportazione, archiviazione, verifica e pubblicazione coordinata |

In debug il motore proviene da `plugins/mobile-optimizer`. In release l’app usa `Contents/Resources/engine` con interprete, regole e licenze. ADB si installa separatamente dopo la scelta dell’utente e la lettura delle condizioni di Google. Il solo server Vite non esegue i comandi nativi.

Introduci il comportamento nel plugin, poi esponi un comando nativo specifico e restituisci un risultato strutturato. L’assistente interpreta la richiesta. Il motore condiviso controlla le conferme, verifica i file ed esegue le azioni. Vedi [ADR 0004](../docs/adr/0004-share-the-engine-with-the-desktop-app.md).

## Verifiche e problemi comuni

Dopo la build esegui `python3 -B desktop/compare_engines.py` per confrontare i due motori con ADB simulato. Con `python3 desktop/smoke_macos.py` ripeti la prova del bundle interno in un percorso con spazi, dati isolati e Python di sistema assente dal PATH. Serve una sessione grafica.

Se manca il motore ricompila con il Makefile. Se il controllo dell’archivio Python fallisce, riprova il download e verifica la causa in caso di nuovo errore. Conserva il checksum originale. Se GitHub è irraggiungibile restano disponibili le funzioni locali. Registra le prove fisiche nella [checklist di rilascio](../docs/desktop/release-1.0.md).
