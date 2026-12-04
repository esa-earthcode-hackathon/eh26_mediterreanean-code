# Ianos: pacchetto autonomo del contributo di Daniele

Aprire [il notebook principale](../ianos_workflow.ipynb). Questa cartella contiene
gli script importati, gli input essenziali, i risultati e i documenti: va conservata
insieme al notebook. Non importa nulla dalla cartella originaria né dai file di
altri contributor. `project_result.ipynb`, già presente in `final_notebooks`, non è
stato modificato.

## Consultare o rigenerare

Il notebook parte in consultazione (`REBUILD = False`): mostra tabelle e figure
salvate e collega video/GIF. Impostare `REBUILD = True` e **Run All** per scaricare
i campi marini mancanti e riprodurre le analisi. `REBUILD_LEGACY = True` include
le versioni intermedie dei video. Il flusso può richiedere diversi minuti.

Da terminale, dalla radice del repository:

```console
python -m pip install numpy pandas xarray zarr "dask[array]" fsspec aiohttp requests h5netcdf h5py matplotlib cartopy shapely pyproj scipy pillow pyarrow ipykernel
python final_notebooks/ianos_support/reproduce.py --check
python final_notebooks/ianos_support/reproduce.py --all --plan
python final_notebooks/ianos_support/reproduce.py --all
```

Python 3.12+ e FFmpeg/ffprobe sul `PATH`. Per aprire il notebook serve un frontend
Jupyter oppure VS Code con supporto notebook; selezionare il kernel con queste
dipendenze. Le versioni scientifiche usate sono registrate in
[reproduction_environment.json](ocean_examples/reproduction_environment.json).
Le dipendenze del frontend non alterano il calcolo scientifico.

Ogni stadio è anche eseguibile separatamente:

```console
python final_notebooks/ianos_support/reproduce.py buffer rmw download static
python final_notebooks/ianos_support/reproduce.py resolution single-day aggregation along-track time-support geometry
python final_notebooks/ianos_support/reproduce.py ianos-videos reference-video gifs tests
```

Il download conserva solo periodo, area e profondità richiesti, ma i chunk Zarr
sorgente sono grandi: prevedere circa 1–2 GB di RAM e una connessione internet.
Natural Earth viene scaricato automaticamente da Cartopy al primo utilizzo.
I NetCDF vengono scritti in `ocean_examples/data/`, ignorata da Git. Gli stadi di
rendering usano poi le cache con `--offline`. La rigenerazione sovrascrive i risultati
omonimi **in questo pacchetto**, senza modificare gli input conservati.

## Cosa è stato salvato

| Contenuto | Posizione |
|---|---|
| Traccia Demetra esatta e colonne derivate RMW | `ianos.csv` |
| Copia CL7 esatta impiegata nei video, comprese le colonne originali | `ianos_CL7_full_track.csv` |
| 44 osservazioni RMW trascritte dalla pubblicazione | `sebastianelli2026_rmw.csv` |
| Funzione fascia 200 km, figura, contorno e statistiche | `track_buffer.py`, `plot_ianos_buffer.py`, `ianos_buffer_200km.*` |
| Codice RMW, diradamento e matchup; test originali | `medicane_rmw.py`, `hurricane_*.py`, `test_*.py`, `update_ianos_radii.py` |
| Risultati RMW e notebook adattato | `rmw_estimates/`, `start.ipynb` |
| Analisi 4DMED, video, GIF, tabelle dei frame e manifest | `ocean_examples/` |
| Nota metodologica originale e trascrizione testuale | `Procedura_stima_raggio_utile.docx`, `.md` |
| README e notebook esplorativo originali con percorsi aggiornati | `README_buffer.md`, `README_rmw.md`, `ocean_examples/README.md`, `ocean_examples/explore_4dmed.ipynb` |
| Programmazione originale dei video storici | `provenance/*_frames.csv`, `provenance/*_manifest.json` |
| Provenienza e hash della migrazione | `migration_manifest.json` |

I file di input sono mantenuti byte per byte. CL7 sarebbe recuperabile dal
[parquet Ifremer](https://data-cersat.ifremer.fr/data/storms/medicanes/tracks/climatology/medicanes_cl7.parquet),
ma ne salviamo anche la selezione effettiva usata nei video, come richiesto.
Il flusso non richiede rete per leggere le tracce. Per verificarla contro l'originale:

```console
python final_notebooks/ianos_support/ocean_examples/fetch_video_inputs.py --tracks-only --refresh-cl7
```

La copia locale ha 189 punti dopo il filtro **latitudine ≥30°N**; il parquet ha 206
punti orari consecutivi. I due salti locali di 6 e 13 ore dipendono da questo filtro,
non da lacune della sorgente. Questo chiarimento è preservato nel notebook e
nell'audit temporale. L'audit precedente delle sorgenti alternative è conservato in
`provenance/resolution_diagnostics_original.json`; il flusso attuale usa solo 4DMED.

## Copertura della riproduzione

Tutti i prodotti scientifici della cartella originaria hanno uno stadio nel
notebook: buffer, RMW e diradamento, temperatura e calore, struttura verticale,
singola giornata, aggregazione 12/20 km, campionamento lungo la traccia, supporto
temporale ignoto, geometria RMW, video intermedi, video finali e GIF.

Le versioni superate con fasce RMW e il controllo a riferimento iniziale usano
`replay_archived_videos.py`, perché il produttore originale era stato modificato
durante lo sviluppo. Il riproduttore usa le tabelle dei frame e i manifest salvati
per ricostruire gli stessi campi, tempi, marker e layout storico. Le versioni finali
usano direttamente gli script approvati. La riproduzione è scientifica e grafica:
non garantisce byte MP4/PNG identici fra versioni di encoder, font e librerie.

Le analisi di aggregazione restano esplorative: **non** vengono applicate ai video
finali. Questi mantengono le singole celle e i livelli nativi 1, 5, 10, 16, 22, 37 m.
Il controllo del mese precedente non dimostra l'assenza di altri fenomeni meteo.

`update_ianos_radii.py` è preservato, ma non viene applicato automaticamente al CSV
conservato: cambierebbe l'hash degli input dei video. Per esperimenti con altri
fattori usare una copia del CSV e passare `--track`.

## Esclusioni deliberate

Non si copiano ambienti, requirements, cache marine riscaricabili, aggregati NetCDF
rigenerabili, immagini dei singoli frame, log e file temporanei. Il PDF dello studio
è un riferimento pubblicato, non un documento scritto dal progetto: è reperibile via
[DOI](https://doi.org/10.1016/j.atmosres.2025.108734); le cifre necessarie sono già nel
CSV RMW. Il file di prova di otto byte non contiene lavoro scientifico.
Le esclusioni sono elencate nell'inventario. Nessun file della cartella originaria
è stato cancellato dalla migrazione.

`build_notebook.py` ricostruisce il notebook narrativo e la trascrizione Markdown
dal DOCX. La sua esecuzione azzera gli output memorizzati del notebook: rieseguire
quindi il notebook per aggiornarli.

## Verifiche della migrazione

[validation_report.json](validation_report.json) registra la rigenerazione di tutti
gli stadi con le cache 4DMED locali, i 20 test superati e la decodifica completa di
12 MP4 e 3 GIF. I tre MP4 finali sono risultati identici agli originali anche nei
byte. Il notebook principale e i due notebook adattati sono stati eseguiti senza
errori; una copia isolata senza cache marine ha superato preflight, buffer, RMW e
test. Il download remoto completo del mare non è stato ripetuto nella verifica:
gli input rimangono riscaricabili tramite il codice incluso.
