<p><a href="README.md">English</a> · <strong>Italiano</strong></p>

# Theme Studio

## Modella l'interfaccia di Blender, a modo tuo

Theme Studio raggruppa i controlli del tema Blender per funzione, mostra le
modifiche dal vivo e mantiene reversibili le sessioni di modifica.

## Scarica 0.6.0 — Blender Extension stabile

**[Scarica Theme Studio 0.6.0](https://github.com/charliepvc/blender-theme-studio/releases/download/v0.6.0/theme_studio-0.6.0-extension.zip)**

La 0.6.0 è una **release stabile**, non una prerelease. Usa il formato
**Extension** di Blender al posto dello ZIP addon legacy. Scarica lo ZIP
Extension, non l'archivio sorgente generato automaticamente da GitHub.

Consulta le [note della 0.6.0](docs/releases/0.6.0.md) e la
[release GitHub](https://github.com/charliepvc/blender-theme-studio/releases/tag/v0.6.0).
I vecchi download 0.5.0 restano addon legacy e non includono il nuovo Manager.

**Schermate aggiornate e una nuova dimostrazione arriveranno in seguito.**
La release GitHub è distinta dall'inserimento o approvazione su Blender Extensions.

## Funzioni incluse

- **Theme Manager flottante:** anteprime dei temi reali, ricerca, ordinamento,
  preferiti, tag personali e Apply esplicito. Selezionare non applica un tema.
- **Azioni sui temi:** importazione/esportazione XML, duplicazione/eliminazione
  protette ed Edit Theme. Termina la sessione corrente prima di usare Edit Theme.
- **Sync gestito:** coppie esplicite libreria/preset personali, salvataggi
  abbinati protetti e operazioni pendenti per destinazioni non disponibili.
  L'importazione da sola non crea abbinamenti.
- **Workspace nativo:** Theme, 3D View e Details per categoria/contesto, con
  modalità pannello N, Ibrida predefinita e Preferenze.
- **Interface Style:** forma, shading, ombre, icone, testo, fusione degli stati
  e scacchiera di trasparenza raggruppati.
- **Viewport Elements:** controlli mirati per facce, spigoli, vertici, wireframe
  e orientamento in nove gruppi richiudibili, con Background sopra.
- **Navigazione facoltativa:** icona nella barra superiore ed Edit → Themes
  attivabili separatamente; entrambi visibili per impostazione predefinita.
- **Modifica live:** Compare, Undo/Redo di Theme Studio, reset, Discard diretto e
  Finish. I ridisegni invariati riusano i calcoli senza rallentare il live editing.

La UI predefinita è inglese. L'italiano segue le impostazioni separate di Blender
per la traduzione dell'interfaccia e dei suggerimenti.

## Installazione

1. Termina o scarta ogni sessione Theme Studio e conserva copie dei temi XML
   e dei progetti importanti.
2. Se è installato Theme Studio legacy, disattivalo prima di attivare
   l'Extension. Non eseguire entrambe le versioni contemporaneamente.
3. Apri **Edit → Preferences → Get Extensions**, scegli **Install from Disk**
   dal relativo menu e seleziona `theme_studio-0.6.0-extension.zip`.
4. Attiva Theme Studio e riavvia Blender dopo la sostituzione di una versione.
5. Apri **Edit → Themes** oppure l'icona tema nella barra superiore.
   **Theme Studio Workspace** apre l'editor; **Manage Themes** apre il gestore.

Non installare l'archivio sorgente generato automaticamente da GitHub.
Il Manager richiede una Vista 3D esistente: non converte altri editor e non apre
una finestra indipendente del sistema operativo.

### Migrazione dall'addon legacy

L'Extension ha un'identità Blender diversa. Le preferenze dell'addon, come
workspace, libreria e visibilità dei menu, **non vengono migrate automaticamente**.
Controllale in Preferences → Add-ons → Theme Studio.
Preferiti, tag, abbinamenti e dati di recupero conservano le directory CONFIG
esistenti. Non avvengono importazioni XML, spostamenti o cancellazioni automatiche.

Termina l'editing prima di cambiare versione. Risolvi eventuali recuperi con la
versione/build appropriata; non cancellare i dati per aggirare gli avvisi.

### Aggiornamenti

Blender gestisce gli aggiornamenti delle Extension installate da un repository
configurato. Uno ZIP installato da disco non configura da solo un repository.
Finché non sarà disponibile un repository di distribuzione, gli ZIP successivi
si installano manualmente. Theme Studio non ha un updater proprio.

## Compatibilità e verifiche

La versione minima dichiarata è **Blender 5.2.1**. La build di riferimento è
5.2.1 LTS `9e2066aef7ef`; 5.3 resta una famiglia di sviluppo, senza dichiarazione
generale di compatibilità. Il fallback del catalogo non dimostra compatibilità.

Il sorgente finale supera **989 test offline**. L'utente ha accettato il
candidato Extension 0.6.0 corretto, compreso il seguito sulla conferma Delete.
Questa è accettazione manuale, non validazione CLI Blender o copertura completa
di aggiornamento, dialoghi nativi, GPU e recupero da crash. Le
[note di rilascio](docs/releases/0.6.0.md) riportano checksum, verifiche e limiti.

## Importante: le modifiche al tema sono globali

- Tutti gli editor Blender possono riflettere una sessione live.
- Nascondere il pannello o chiudere Preferenze **non** termina l'editing.
- **Compare** mostra temporaneamente il tema iniziale.
- **Discard** tenta di ripristinare i campi ancora posseduti dalla sessione,
  preservando le modifiche esterne rilevate.
- **Finish** salva un nuovo tema o aggiorna un tema esistente verificato e termina
  l'editing. Cancel/Escape chiude solo il dialogo. Finish non contiene alternative
  interne Keep/Discard.
- Salvare XML non equivale a salvare le preferenze Blender. Non usare Save
  Preferences durante un'anteprima temporanea.
- Il recupero riduce il rischio, ma non garantisce il ripristino dopo ogni
  guasto. Conserva copie separate dei temi importanti.

La [guida utente](docs/user/README.it.md) descrive flussi sicuri e limiti nativi.

## Build dal sorgente

Il builder usa la libreria standard, include solo i file consentiti e rifiuta
di sovrascrivere un pacchetto esistente:

```bash
python -c "from pathlib import Path; Path('dist').mkdir(exist_ok=True)"
python tools/build_extension.py --output dist/theme_studio-0.6.0-extension.zip
```

Il comando assembla il formato Extension offline. La verifica Blender
`blender --command extension validate <ZIP>` è separata e richiede un eseguibile
Blender: l'assemblaggio offline non è una validazione Blender.
Il builder legacy resta disponibile per prove esplicitamente legacy.

## Documentazione e segnalazioni

- [Guida utente](docs/user/README.it.md) · [English](docs/user/README.md)
- [Roadmap](ROADMAP.it.md) · [English](ROADMAP.md)
- [Note della 0.6.0](docs/releases/0.6.0.md)
- [Segnala un problema](https://github.com/charliepvc/blender-theme-studio/issues)

Indica versione/build Blender, versione Theme Studio, sistema operativo e
passaggi per riprodurre il problema. Non caricare preferenze personali o dati
privati di recupero.

## Licenza

Il codice Theme Studio è **GPL-3.0-or-later**; vedi [LICENSE](LICENSE).
Le icone Line 01 incluse sono CC0, con provenienza e licenza in
`theme_studio/assets/line01/`. Viene usato il font integrato di Blender, senza
distribuire file-font. Theme Studio è indipendente e non approvato da Blender.
