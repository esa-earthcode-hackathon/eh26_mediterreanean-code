# Raggio di campionamento oceanico da RMW osservato

La [nota metodologica per il progetto](Procedura_stima_raggio_utile.docx)
descrive finalità, fonti, procedura e limiti della stima del raggio utile R.

Questa versione deriva dalle copie dei file di Christian del 3 dicembre 2026.
Le copie necessarie sono incluse in questo pacchetto autonomo. La stima usa

```text
R(t) = k * RMW(t)
```

con distanze in **km**, `k=3` come scelta operativa modificabile e scenari
`k=2,3,4,5`. R è un raggio esplorativo per selezionare la zona di analisi
oceanica: non è una misura del confine effettivo della risposta del mare.
Il centro del disco resta quello della traccia fornita; non viene sostituito
dal centro di rotazione MeRCAD, le cui coordinate non sono nella Tabella 2.

## Fonti e interpretazione

- **Sebastianelli et al. (2026)**, *Near-surface wind field characterization of
  medicanes using satellite observations*, Atmospheric Research 334, 108734,
  [DOI](https://doi.org/10.1016/j.atmosres.2025.108734).
  Il PDF è reperibile tramite il DOI; non serve includerlo nel pacchetto. Le 44 righe di
  `sebastianelli2026_rmw.csv` sono trascritte dalla **Tabella 2, pagina 6**:
  evento, UTC, RMW, Vmax e indicatori di simmetria/fase matura/TLC. I flag
  corrispondono alle X della tabella: 0 significa assenza della marcatura,
  non assenza fisica dimostrata. Sono conservate le note (*) e (**).
  Le tre classificazioni non sono sinonimi. Non sono disponibili dati per Helios.
  Il metodo (sezione 3, pp. 4–5) calcola il RMW come media delle distanze
  geodetiche dal centro di rotazione ai cinque massimi selezionati su anelli
  di 5 km entro 250 km. Nella fase di sviluppo è più propriamente una distanza
  dall'area dei venti massimi che un raggio di una struttura simmetrica.
- **Aksoy et al. (2017)**, *Axisymmetric Initialization of the Atmosphere and
  Ocean for Idealized Coupled Hurricane Simulations*, JAMES 9, 2672–2695,
  [testo completo](https://agupubs.onlinelibrary.wiley.com/doi/full/10.1002/2017MS000977).
  È un riferimento compatibile con il ricordo del fattore 2–5: le sezioni
  5.2–5.4 analizzano perturbazioni di SST e profondità dello strato rimescolato
  in fasce radiali fino a 5 RMW, distinguendo 0–2 e 2–5 RMW.
  Lo studio riguarda simulazioni idealizzate di uragani e non stabilisce un
  coefficiente universale di impatto per i medicanes. `k=3` è una nostra scelta
  di analisi; l'intervallo 2–5 è una sensibilità, non un intervallo di confidenza.

Non si usano più le relazioni pressione–vento di Atkinson/Holliday e RMW
di Willoughby, né il clipping all'intervallo globale di Sebastianelli.
Vmax viene conservato solo come metadato: non entra nel calcolo di R.

## File e uso

- `hurricane_track_matchup.py`: copia modificata del matchup e del diradamento.
- `hurricane_profile_plots.py`: copia dei grafici, con `plot_rmw_radius()` aggiunto.
- `start.ipynb`: esempio eseguibile sulla traccia Ianos a 5 minuti, con grafico,
  tabelle dei raggi osservati e diradamento giornaliero.
- `medicane_rmw.py`: lettura della Tabella 2, interpolazione e formula dei raggi.
- `update_ianos_radii.py`: aggiorna le colonne derivate in `ianos.csv` conservando
  ordine delle righe, coordinate, orari e altre colonne preesistenti.
- `test_medicane_rmw.py`: verifiche numeriche, temporali e del matchup su griglia.

Da questa cartella:

```python
from hurricane_track_matchup import medicane_radius, track_grid_matchup
from medicane_rmw import load_sebastianelli_rmw, attach_sebastianelli_rmw

medicane_radius(56.16, rmw_factor=3)  # R = 168.48 km; scenari 112.32–280.80 km
observations = load_sebastianelli_rmw("Ianos")
```

Per una traccia con `time, lat, lon` (pressione opzionale), scegliere **una**
delle due modalità:

```python
# 1. Lookup del paper per evento, con interpolazione temporale limitata:
profiles, layers, thinning = track_grid_matchup(
    track, ocean_dataset, storm="Ianos", rmw_factor=3,
    rmw_phase="all", max_rmw_gap_hours=36,
    missing_rmw="drop", overlap_scope="day", lags_days=range(-3, 8),
)

# 2. RMW già presenti (osservati o forniti esplicitamente dall'utente):
track_with_rmw = attach_sebastianelli_rmw(track, "Ianos")
profiles, layers, thinning = track_grid_matchup(
    track_with_rmw, ocean_dataset, rmw_factor=3,
)
```

Non passare `storm` se la traccia contiene già `rmw_km`: l'ambiguità genera
un errore. Un `radius_km` preesistente viene sempre ricalcolato dal RMW e dal
fattore richiesto. Le vecchie opzioni `p_env`, `willoughby`, `rmw_range` non
sono più supportate in questa copia; i vecchi argomenti non vengono ignorati.

Per usare direttamente il CSV aggiornato:

```python
import pandas as pd
track = pd.read_csv("ianos.csv").rename(columns={
    "datetime_utc": "time", "latitude": "lat", "longitude": "lon",
})
profiles, layers, thinning = track_grid_matchup(track, ocean_dataset, rmw_factor=3)
```

## Interpolazione, fase e copertura

- Tutti gli orari sono interpretati in UTC; internamente vengono memorizzati
  senza timezone per la compatibilità con le griglie giornaliere xarray.
- `rmw_method=observed` indica coincidenza esatta con un passaggio ASCAT;
  `interpolated` indica interpolazione lineare fra passaggi adiacenti;
  `missing` indica assenza di una stima supportata.
- **Nessuna estrapolazione** prima/dopo le osservazioni. Nessun fallback
  alla pressione o a un RMW medio. Il limite `max_rmw_gap_hours=36` è una
  politica configurabile di questa implementazione, non un dato del paper.
- `rmw_phase` permette `all`, `symmetric`, `mature`, `tlc`. Il filtro si applica
  alle marcature del paper; una riga esclusa interrompe l'interpolazione.
- `rmw_time_left` e `rmw_time_right` conservano gli orari dei due dati di
  riferimento (uguali per un'osservazione esatta).
- Nel CSV restano tutte le righe. Nel matchup/diradamento, `missing_rmw="drop"`
  esclude quelle mancanti emettendo un avviso; `"raise"` interrompe il calcolo.
  Se tutti i RMW sono mancanti il calcolo si interrompe anche con `"drop"`.

La traccia `ianos.csv` ha **1103 righe**, ogni **5 minuti**, dal
2020-09-14 23:50 al 2020-09-18 19:40 UTC. Con i valori del paper e `k=3`,
420 righe hanno una stima (1 esatta e 419 interpolate); 683 restano mancanti.
La copertura sulla griglia a 5 minuti è dal 16 settembre 08:15 al
17 settembre 19:10. I dati osservati originali sono:

| UTC | RMW (km) | 2 RMW (km) | R scelto, 3 RMW (km) | 5 RMW (km) |
|---|---:|---:|---:|---:|
| 2020-09-16 08:13 | 78.07 | 156.14 | 234.21 | 390.35 |
| 2020-09-16 20:20 | 74.50 | 149.00 | 223.50 | 372.50 |
| 2020-09-17 19:12 | 56.16 | 112.32 | 168.48 | 280.80 |

Colonne aggiunte al CSV: `rmw_km`, `R_km`, `rmw_factor`, `R_2rmw_km`,
`R_5rmw_km`, `rmw_method`, `rmw_source`, `rmw_time_left`, `rmw_time_right`,
`rmw_phase_filter`, `rmw_max_gap_hours`. I numeri mancanti sono campi vuoti.
Nel modulo matchup la colonna equivalente a `R_km` si chiama `radius_km`.

## Campionamento oceanico e sensibilità

Il diradamento confronta di default i cerchi **all'interno della stessa
giornata UTC** (`overlap_scope="day"`), conservando così esposizioni ripetute
in giorni diversi. `"all"` ripristina il confronto sull'intera traccia.
`overlap_max` riguarda l'ambito scelto; `overlap_prev` confronta sempre i due
punti consecutivi mantenuti e può superare la soglia al cambio di giorno.
L'assenza di forte sovrapposizione non garantisce indipendenza statistica.

Il controllo geometrico usa distanze sferiche; la media pesa per `cos(lat)`
ed esclude valori non finiti. La terra deve essere già mascherata nel dataset
oceanico. Il dataset deve avere una mappa per giorno UTC.

Per confrontare `k=2,3,4,5`, usare **gli stessi centri e tempi**, con
`target_overlap=None` su una traccia comune. Rideterminare il diradamento a
ogni fattore cambierebbe anche il campione, confondendo la sensibilità al raggio.
Le fasce radiali 0–2 e 2–5 RMW del paper di Aksoy sono anelli distinti: una
media su un disco 0–5 RMW non equivale alla media nell'anello 2–5 RMW.

## Rigenerazione e verifiche

Dalla radice del repository (usare il proprio interprete Python):

```powershell
.venv/Scripts/python.exe final_notebooks/ianos_support/update_ianos_radii.py --factor 3
.venv/Scripts/python.exe -m unittest discover -s final_notebooks/ianos_support -p test_medicane_rmw.py -v
```

Il notebook può essere eseguito dalla radice del repository o dalla cartella
`ianos_support`; salva grafico e tabelle in `rmw_estimates`. Non riscrive `ianos.csv`:
per cambiarne il fattore usare lo script precedente.

Sono stati confrontati tutti i 44 valori RMW/orari con il testo del PDF e
controllate visivamente le marcature della Tabella 2. I test verificano
trascrizione, interpolazione, UTC, lacune, fattori, conservazione delle coordinate,
aggiornamento ripetibile del CSV, esposizione giornaliera e selezione effettiva
dei pixel su griglia sintetica. La verifica del raggio fisico della risposta
oceanica richiede ancora il confronto con le anomalie osservate/modellate.
