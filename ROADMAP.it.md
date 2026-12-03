# Roadmap

<p><a href="ROADMAP.md">English</a> · <strong>Italiano</strong></p>

Theme Studio segue tre principi: **sicuro, reversibile e semantico**.
Questa roadmap descrive stato e backlog, non autorizza sviluppo o pubblicazione.
Aggiornata il 2026-12-03. I vecchi piani restano nella cronologia del repository;
non sono istruzioni per riprendere prototipi rifiutati.

## v0.6.0 — Extension locale accettata

- [x] Manager flottante con anteprime reali, Apply esplicito, ricerca/ordinamento,
  preferiti, tag personali e azioni contestuali.
- [x] Import/Export XML, Duplicate/Delete, Edit Theme e Sync gestito con protezioni.
- [x] Modifica Theme / 3D View / Details, sessioni reversibili e salvataggio nativo.
- [x] Viewport Elements mirato, effetti Interface Style e Details in riquadri.
- [x] Accessi topbar/Edit facoltativi e ottimizzazione dei ridisegni invariati.
- [x] Ricerca colori circoscritta chiusa con consumer incerti documentati;
  nessun difetto confermato giustifica modifiche al catalogo.
- [x] Manifest/build Extension, codice GPL-3.0-or-later e provenienza icone CC0.
  Rimossi vecchio marchio Blender dimostrativo e segnaposto Supporto.
- [x] Fix degli eventi Delete, suite offline finale di 989 test, corrispondenza
  archivio/sorgente e accettazione utente del candidato corretto.
- [x] README, guida e note di rilascio EN/IT allineati.

Pacchetto stabile: `theme_studio-0.6.0-extension.zip`.
Le [note di rilascio](docs/releases/0.6.0.md) riportano checksum e limiti.
La [v0.6.0 GitHub](https://github.com/charliepvc/blender-theme-studio/releases/tag/v0.6.0)
usa il formato Extension; i vecchi download 0.5.0 restano addon legacy.

### Verifiche di distribuzione ancora aperte

- [ ] Validazione CLI Blender dell'archivio Extension finale.
- [ ] Prove mirate di aggiornamento/ciclo di vita sulle build supportate scelte
  esplicitamente. L'accettazione manuale non certifica ogni build o scenario.
- Sorgente, tag e release pubblici usano una cronologia indipendente dallo sviluppo
  privato. Le pubblicazioni future richiedono comunque autorizzazione esplicita.
- [ ] Eventuale invio al catalogo Blender Extensions e moderazione.

Schermate/demo aggiornate sono rinviate dall'utente. Non bloccano build locale
o aggiornamento sorgenti GitHub; prepara i media appropriati prima dell'invio al
catalogo. Non inventare URL di download e non dichiarare approvazione Blender.

## v0.7.0 — Workspace Palette

- [ ] Progettare una pagina Palette accanto a Theme, 3D View e Details.
- [ ] Offrire palette semantiche curate, applicabili in modo reversibile.
- [ ] Generare palette complementari, analoghe e triadiche con Python `colorsys`,
  non con generazione AI.
- [ ] Salvare/caricare palette personali e applicarle ai gruppi scelti,
  integrandole con i profili dove utile.

## v1.0 — stabilità e chiarezza

- [ ] Rifinire problemi concreti di usabilità, casi limite, messaggi e coerenza.
- [ ] Privilegiare robustezza rispetto alle funzioni; mantenere guide ed esempi.
- [ ] Verificare le build supportate senza dedurre compatibilità dal fallback.

## Decisioni future separate

- Sfogliare/scaricare temi ufficiali online dal Manager.
- Fattibilità dell'integrazione Asset Browser: XML non è automaticamente un asset `.blend`.
- Popover di modifica rapida, campi recenti e navigazione dei singoli campi.
- Informazioni sul contrasto, mai correzioni forzate.
- Picker sperimentale accantonato. Non riprendere il picker o l'organizzazione
  Details per elementi già rifiutata senza una nuova decisione.

La 1.0 non richiede ogni idea dell'elenco.
