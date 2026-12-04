# 4DMED-SEA: temperatura e stima del contenuto di calore intorno a Ianos

## Riproduzione dei video da un clone del repository

**I dati marini scaricati non sono inclusi nel repository.** Il codice
li seleziona dalle sorgenti pubbliche e li salva nelle cache ignorate da Git.
Nel pacchetto autonomo le copie effettive delle tracce Demetra e CL7 sono invece
conservate e versionate, come descritto nel README principale.
Le figure, i video, le GIF e i manifest sono risultati riproducibili.
Tutti i comandi seguenti partono dalla radice del repository.

Servono Python 3.12 o successivo e FFmpeg/ffprobe sul `PATH`.
`reproduction_environment.json` registra le versioni effettivamente usate.
I requirements e gli ambienti locali restano esclusi dal contributo.

```powershell
python -m venv final_notebooks/ianos_support/ocean_examples/.venv
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe -m pip install numpy pandas xarray zarr "dask[array]" fsspec aiohttp requests h5netcdf h5py matplotlib cartopy shapely pyproj scipy pillow pyarrow

# Usa la CL7 conservata e scarica i due ritagli marini necessari:
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/fetch_video_inputs.py

# Ianos: entrambe le formule, poi le GIF corrispondenti:
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/animate_ianos_cl7.py --offline
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/export_ianos_gifs.py

# Mese di controllo: differenza dal giorno precedente, poi GIF:
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/animate_reference_month.py --offline --mode daily
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/export_ianos_gifs.py --reference-month --mode daily
```

La traccia principale Demetra `../ianos.csv` è già versionata nel progetto.
La CL7 può essere riscaricata dal
[parquet pubblico Ifremer](https://data-cersat.ifremer.fr/data/storms/medicanes/tracks/climatology/medicanes_cl7.parquet),
documentato nel [catalogo ESA](https://esa-earthcode.github.io/ocean_hackathon/datasets/medicanes/access/),
selezionando `track00001702` e **latitudine ≥30°N**, lo stesso filtro della
copia usata nei video approvati. Il CSV `../ianos_CL7_full_track.csv` è
conservato nel pacchetto e non richiede rete. `--refresh-cl7` verifica
orari e coordinate rispetto alla sorgente, senza sovrascriverlo.
Tutti i NetCDF in `data/` sono ignorati da Git.

**Chiarimento sulla cadenza CL7:** il parquet originale contiene 206 punti
consecutivi ogni ora, senza lacune. La selezione a nord di 30°N ne conserva
189: i 17 punti esclusi spiegano i due intervalli locali di 6 e 13 ore.
Non sono osservazioni mancanti nell'originale. Le discontinuità restano nei
video per riprodurre la selezione geografica approvata. Il downloader salva
questa provenienza in `data/cl7_download_provenance.json`.

La temperatura proviene esclusivamente dal
[Zarr fisico 4DMED usato dall'hackathon](https://s3.waw4-1.cloudferro.com/EarthCODE/OSCAssets/ocean_datasets/tsgeo150.zarr/).
Le selezioni di tempo, regione, variabile e livelli avvengono prima del
caricamento. Le due cache attuali occupano circa 7,4 MB e 21 MB, ma il
trasferimento iniziale è maggiore per la granularità dei chunk sorgente:
ogni chunk comprende sette giorni e l'intero dominio, circa 426 MB decodificati.
L'elaborazione avviene un chunk alla volta; prevedere circa 1–2 GB di RAM.
Cartopy scarica automaticamente costa e terra Natural Earth a 50 m al primo
utilizzo. `--offline` richiede che mare e cartografia siano già in cache.

Per rigenerare anche gli esempi e le analisi precedenti, aggiungere
`--legacy` al comando `fetch_video_inputs.py`: vengono scaricati anche
`ianos_temperature_3days.nc` e `ianos_temperature_daily_track.nc`. Quindi
usare i comandi delle sezioni corrispondenti. Gli aggregati a 12/20 km sono
derivati da questi campioni, non input da pubblicare. Il PDF dello studio
non è richiesto: le stime RMW trascritte e il relativo codice sono già nel repo.

Le sorgenti di temperatura presentano le discrepanze descrittive già
riportate nella sezione di provenienza sotto; riprodurre i video non risolve
quelle discrepanze né stabilisce un'ora di acquisizione istantanea.

## Data UTC del frame e copie GIF per presentazioni

I due MP4 correnti `ianos_cl7_temperature_anomaly_*_stride2_en.mp4` mostrano
in alto a destra **data e ora UTC dell'osservazione della traccia attiva**, nel
formato `YYYY-MM-DD HH:MM UTC`. È lo stesso istante della posizione del
marcatore rappresentato nel frame, distinto dal
timestamp nominale del campo oceanico giornaliero che rimane fisso fino
al successivo aggiornamento. I manifest registrano questa convenzione;
i CSV dei frame conservano entrambi gli orari.

La verifica sulle tracce originali conferma che Demetra ha 1.103 punti
consecutivi esattamente ogni cinque minuti (minuti 00, 05, …, 55; secondi
zero) e nessuna lacuna. CL7 ha 189 punti tutti su minuti e secondi zero;
186 intervalli sono di un'ora, uno di 6 ore e uno di 13 ore. I due intervalli
più lunghi sono discontinuità della selezione locale a latitudine ≥30°N,
non lacune del parquet originale, e non vengono riempiti.
`track_timing_audit.json` registra l'esito e gli estremi delle lacune.

La sequenza uniforme di istanti usata inizialmente dal video poteva creare
timestamp fra due osservazioni, ad esempio 11:44, anche se il marcatore era
quello dell'osservazione precedente. La versione corrente seleziona invece
per ciascun target video **l'ultima osservazione reale precedente nella
traccia composta CL7/Demetra**, mantenendo anche gli estremi esatti del
periodo Demetra. Il tempo del frame, l'orologio e il marcatore coincidono;
anche il campo marino è scelto rispetto a quel tempo. Tutti i timestamp sono
quindi sulla griglia dei cinque minuti durante Demetra e sulle ore intere
prima e dopo. Durante le lacune CL7 si mantengono l'ultima posizione e il
suo orario effettivo fino alla prossima osservazione disponibile: l'orologio
non scorre su posizioni inventate. La traccia progressiva conserva tutti i
punti originali fino al tempo selezionato, anche quando il frame rate video
non consente di mostrare separatamente ciascuna osservazione.

Gli MP4 sono a **24 fps**, 432 fotogrammi in 18 secondi, 1920×1080.
Le copie GIF mantengono lo stesso contenuto e la stessa durata, con
risoluzione **1280×720**, **12 fps medi**, 216 fotogrammi e loop infinito:

| File | Dimensione |
|---|---:|
| `ianos_cl7_temperature_anomaly_daily_stride2_en.gif` | 3.889.755 byte (circa 3,9 MB) |
| `ianos_cl7_temperature_anomaly_initial_stride2_en.gif` | 3.813.713 byte (circa 3,8 MB) |

La GIF codifica ritardi in centesimi di secondo. A 12 fps alterna ritardi
di 80 e 90 ms: la durata totale è esattamente 18 secondi e anche il ritardo
minimo corrisponde a soli 12,5 fps, entro il limite richiesto di 24 fps.
La palette a 256 colori è unica per ciascuna GIF, con dithering ordinato
per limitare variazioni di colore fra frame. Le GIF sono copie visive;
i valori quantitativi rimangono nei dati originali.

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/animate_ianos_cl7.py --offline
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/export_ianos_gifs.py
```

Rigenerare le GIF dopo aver aggiornato gli MP4. L'esportatore accetta anche
`--mode daily`, `--mode initial`, `--fps` e `--width`. I manifest GIF
conservano dimensioni, ritardi effettivi, durata, loop e hash SHA-256
del video sorgente. Palette e immagini di controllo usano il prefisso
`video_frame_` e restano ignorate da Git.

Per inserire una GIF in Google Presentazioni: **Inserisci → Immagine →
Carica dal computer**, selezionando il file `.gif`. Il supporto alle GIF
e al caricamento di immagini è descritto nella
[guida ufficiale Google](https://support.google.com/docs/answer/97447?hl=en).
Le stesse GIF sono file immagine utilizzabili per l'inserimento in Docs;
per la presentazione animata il destinatario previsto è Google Presentazioni.

Verifiche: codec, dimensioni e 24 fps degli MP4, decodifica di tutti i
432 frame; decodifica di tutti i frame GIF, ritardi, durata totale, loop,
limite massimo di frequenza e ispezione visiva dei fotogrammi esportati.

## Video correnti senza fasce e con passaggio CL7 Demetra

Le versioni correnti sono
`ianos_cl7_temperature_anomaly_daily_stride2_en.mp4` e
`ianos_cl7_temperature_anomaly_initial_stride2_en.mp4`, generate da
`animate_ianos_cl7.py --offline`. Non mostrano nessuna delle tre fasce RMW;
i relativi file e la verifica geometrica rimangono disponibili come analisi
precedenti. Per questi video non viene richiamata la procedura RMW.

La traccia nera CL7 è esclusa, in tutti i frame e anche nel riferimento
statico, nell'intervallo inclusivo della traccia principale Demetra
(`../ianos.csv`): **14 settembre 2020 23:50 UTC–18 settembre 2020 19:40 UTC**.
I due tratti CL7 residui sono separati, senza tracciare una linea attraverso
il periodo escluso. Il punto del centro è nero prima del periodo principale,
rosso durante, quindi di nuovo nero dopo: i due marcatori sono mutuamente
esclusivi. Le lacune della CL7 restano tali, senza posizioni inventate;
durante una lacuna il frame rimane agganciato all'ultima osservazione reale,
con marcatore nero e orario entrambi fermi a quell'osservazione.
La traccia principale resta rossa e viene disegnata sopra quella nera.

I titoli sono `Ianos | Temperature anomaly from previous day` e
`Ianos | Temperature anomaly from 2020-09-14 12:00 UTC`. Il cambiamento
del testo non modifica le formule: differenza dal campo giornaliero
precedente oppure dal riferimento iniziale fisso, non da una climatologia.
Rimangono invariati il periodo CL7 12–20 settembre, i sei livelli separati
1, 5, 10, 16, 22 e 37 m, le profondità in grassetto, il crop completo, la
durata di **18 secondi** e la scala **−3,5 / +3,5 °C**.

Manifest e CSV dei frame riportano l'intervallo escluso dalla CL7, la
presenza dei due marcatori e la traccia attiva a ciascun frame. I controlli
verificano l'esclusione temporale, l'assenza di marcatori simultanei, la
separazione dei segmenti, la codifica MP4 e la leggibilità dei fotogrammi.
Le sezioni successive descrivono anche versioni precedenti con fasce.

## Riferimento mensile precedente alla prima posizione CL7

La versione **giornaliera** del riferimento mensile è stata aggiornata al
layout corrente: titolo inglese `Reference month | Temperature anomaly from
previous day`, profondità in grassetto e data/ora UTC in alto a destra.
Poiché questo controllo non ha una traccia del ciclone, il timestamp
visualizzato è quello nominale del **campo marino effettivamente mostrato**,
sempre alle **12:00 UTC**, e cambia soltanto al cambio del campo giornaliero.
Non compaiono ore o minuti intermedi generati dal video. Non si tratta
di un'ora di acquisizione verificata delle osservazioni che alimentano 4DMED.

La finestra di confronto richiesta resta 12 agosto 05 UTC–12 settembre
05 UTC. Con la convenzione dell'ultimo campo disponibile, il primo frame
usa il campo dell'11 agosto alle 12 UTC e l'ultimo quello dell'11 settembre
alle 12 UTC; l'orologio mostra questi timestamp reali del prodotto. I CSV
conservano separatamente l'istante richiesto nella finestra, l'istante
visualizzato e il riferimento del ΔT. Gli MP4 restano a 24 fps, 18 secondi;
la nuova GIF giornaliera è 1280×720, 12 fps medi, 18 secondi, loop infinito.

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/animate_reference_month.py --offline --mode daily
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/export_ianos_gifs.py --reference-month --mode daily
```

La copia animata è `reference_month_pre_ianos_delta_daily_stride2_en.gif`.
Entrambi i formati mantengono scala ±3,5 °C, crop e sei livelli separati;
non mostrano tracce, punti, raggi o fasce. Il manifest GIF ne verifica
dimensioni, durata, ritardi e corrispondenza con l'MP4 sorgente tramite hash.
La precedente versione mensile a riferimento iniziale fisso resta separata.

`animate_reference_month.py` produce due video senza tracce, marcatori,
fasce RMW o maschere del ciclone, mantenendo lo stesso crop e i livelli
**1, 5, 10, 16, 22 e 37 m**. La finestra è **12 agosto 2020 05 UTC–12
settembre 2020 05 UTC**, con estremo finale escluso: un mese di calendario
(31 giorni) prima della prima posizione CL7. Questa scelta termina prima
anche della fase iniziale della traccia estesa, non soltanto prima della
traccia principale che comincia il 14 settembre.

| Video | Variabile | Riferimento |
|---|---|---|
| `reference_month_pre_ianos_delta_daily_stride2_en.mp4` | `T(t)-T(t-24h)` | Campo giornaliero precedente |
| `reference_month_pre_ianos_delta_initial_stride2_en.mp4` | `T(t)-T(t0)` | Campo fisso dell'11 agosto 2020 alle 12 UTC |

Il riferimento fisso del controllo è il campo nominale più recente non
successivo all'inizio del mese, e rimane immutato nel suo video. Non usa
il campo del 14 settembre, che appartiene al periodo di Ianos. Le sorgenti
del campione locale comprendono 10 agosto–11 settembre alle 12 UTC, con
due giorni iniziali necessari per la convenzione di visualizzazione:
il primo frame del 12 agosto alle 05 UTC usa il campo dell'11 agosto
alle 12 UTC, e la differenza giornaliera richiede quello del 10 agosto.

Entrambi durano **18 secondi**, 432 frame a 24 fps, 1920×1080, e usano
la stessa scala **−3,5 / +3,5 °C** dei video di Ianos. Valori oltre scala
sono saturati soltanto nella rappresentazione, con triangoli alle estremità
delle colorbar. Tutti i campi restano sulla griglia originale, senza medie
verticali/spaziali o interpolazione temporale. Si mantiene il campo fino
al successivo timestamp nominale. Titoli inglesi, profondità in grassetto,
unità e assenza di descrizioni nel layout seguono lo stile precedente.

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/animate_reference_month.py --offline
```

Il campione è `data/temperature_null_month_pre_cl7.nc`; omettere `--offline`
per scaricarlo dalla medesima sorgente 4DMED, sempre con selezione preventiva
di variabile, livelli, date e crop. I manifest e i CSV dei frame riportano
date, formule, riferimento fisso, copertura e frazione dei valori oltre scala
per profondità. NetCDF, log e fotogrammi di controllo restano ignorati da Git.

Questo è un **controllo temporale descrittivo precedente a Ianos**, utile
per vedere la variabilità ordinaria rappresentata dal prodotto. La scelta
del mese non certifica l'assenza di altri cicloni o perturbazioni. Un test
nullo statistico richiede più periodi di confronto e criteri meteorologici
espliciti. Inoltre il ΔT cumulato su 31 giorni non va interpretato come
direttamente equivalente a quello dell'evento, che copre una durata minore:
per confrontare quantitativamente le variazioni cumulate servono finestre
di uguale durata e controllo della stagionalità.

Verifiche: coordinate e livelli, continuità giornaliera, differenze numeriche
esatte, zero iniziale del riferimento fisso, periodo precedente alla prima
posizione CL7, assenza di linee di traccia nella figura, durata e decodifica
di tutti i frame MP4, ispezione di fotogrammi codificati.

## Verifica della dimensione dei raggi RMW

La Tabella 2 di Sebastianelli et al. nel PDF locale
[`../1-s2.0-S0169809525008269-main.pdf`](../1-s2.0-S0169809525008269-main.pdf)
riporta per Ianos 78,07, 74,50 e 56,16 km (16 settembre 08:13 e 20:20 UTC,
17 settembre 19:12 UTC). La metodologia alle pagine 4–5 misura la distanza
fra il centro di rotazione MeRCAD e la zona dei venti massimi, usando una
media delle distanze geodetiche ai cinque massimi selezionati su anelli.
Questa grandezza non identifica automaticamente il raggio dell'occhio
nuvoloso. Lo studio distingue il significato della stima durante le diverse
fasi del ciclone; durante la fase matura il RMW è associato alla fascia di
venti intensi intorno alla regione centrale relativamente calma.

`check_rmw_geometry.py` verifica la conversione km/metri e misura nuovamente
la distanza centro-vertici su WGS84. All'istante 16 settembre 20:20 UTC,
i tre dischi hanno raggi 74,50 / 149,00 / 223,50 km, quindi diametri
149 / 298 / 447 km. Non è stato applicato per errore un fattore due al
raggio di base. La figura `rmw_geometry_check.png` confronta questi dischi
istantanei con le fasce dell'intera traiettoria, nella stessa estensione
geografica e con una barra geodetica di 100 km.

Il disco istantaneo RMW misura circa 17.433 km²; l'unione dei dischi con
RMW locale lungo tutta la traccia principale misura circa 172.212 km²,
**9,88 volte** tanto. È questa unione quella rappresentata dal contorno
continuo nei video: non l'area istantanea dell'occhio o del ciclone.
Gli altri due contorni usano raggi 2 e 3 volte maggiori. I centri sono
quelli della nostra traccia, non una ricostruzione delle posizioni MeRCAD
del paper; l'identificazione dell'occhio richiederebbe un confronto dedicato.
`rmw_geometry_check.json` conserva distanze, aree e hash delle sorgenti.

## Video estesi alla CL7 con fasce RMW e campo sul crop completo

Le versioni correnti sono `ianos_cl7_delta_daily_rmw_stride2_en.mp4` e
`ianos_cl7_delta_initial_rmw_stride2_en.mp4`. Mostrano i sei livelli separati
**1, 5, 10, 16, 22 e 37 m**, con profondità in grassetto e titolo inglese.
Le due formule rimangono `T(t)-T(t-24h)` e `T(t)-T(14/09/2020 12 UTC)`.
Il riferimento fisso rimane quello dell'inizio della traccia principale,
anche nei fotogrammi che precedono il medicane: la finestra CL7 più ampia
non sposta la baseline al 12 settembre.

La finestra temporale segue `../ianos_CL7_full_track.csv`, dal **12 settembre
2020 alle 05 UTC al 20 settembre alle 18 UTC**. La traccia CL7 è nera; la
traccia principale `../ianos.csv` è rossa e viene ridisegnata sopra il nero
a ogni frame. Entrambe hanno un riferimento completo visibile e un tratto
progressivo più spesso. Il marcatore rosso avanza soltanto durante il periodo
della traccia principale. Le lacune CL7 di 6 e 13 ore interrompono le linee;
non vengono inventate posizioni nelle lacune. I tratti esterni al crop sono
tagliati dalla vista, senza cambiare le coordinate originali.

Il crop geografico rimane **11,8–25,8°E e 30,1–41,3°N**. I campi ΔT sono
visibili in tutte le celle marine valide di questo rettangolo, anche fuori
dalle fasce. Le fasce RMW sono soltanto contorni sovrapposti: non mascherano
i dati. Per il campo superficiale del 14 settembre risultano 51.102 celle
valide nel crop, delle quali 27.663 esterne alla vecchia selezione di 200 km.

### Costruzione dei tre contorni complessivi

La sorgente RMW è `../rmw_estimates/observed_radii.csv`, filtrata per Ianos:
16/09 08:13 UTC, 78,07 km; 16/09 20:20 UTC, 74,50 km; 17/09 19:12 UTC,
56,16 km. Sono i valori trascritti dalla Tabella 2 di Sebastianelli et al.
(2026), descritti in `../README_rmw.md`.

Si interpola RMW linearmente nel tempo fra queste osservazioni e lo si
associa ai centri della traccia principale a cinque minuti. Per coprire
l'intera traccia, come richiesto, prima della prima osservazione si mantiene
78,07 km e dopo l'ultima si mantiene 56,16 km. Queste estensioni sono una
convenzione grafica autorizzata, non nuove misure né estrapolazioni della
dinamica fisica. Delle 1.103 posizioni, una coincide con un'osservazione,
419 sono interpolate e 683 usano un valore mantenuto agli estremi.

Per ciascun fattore 1, 2 e 3 si costruisce l'unione dei dischi geodetici
centrati in tutte le posizioni della **traccia principale**, con raggio
locale `fattore * RMW(t)`. I tre contorni sono quindi fasce fisse dell'intero
percorso, non cerchi mobili e non fasce della CL7. Ogni disco usa 180 vertici
su WGS84; non si semplificano le curve dopo l'unione.

| Contorno viola | Raggio dei dischi lungo la traccia | Stile |
|---|---|---|
| RMW | 56,16–78,07 km | Continuo |
| 2 RMW | 112,32–156,14 km | Tratteggiato |
| 3 RMW | 168,48–234,21 km | Puntinato |

I contorni servono a confrontare visivamente le variazioni interne ed
esterne alla zona esplorativa del medicane. Non rappresentano un confine
misurato dell'effetto oceanico. Le fasce sono salvate in
`ianos_rmw_footprints.geojson`; `cl7_video_rmw_radii.csv` registra valore
e metodo per ogni centro. Le impronte sono rigenerate quando cambiano
traccia o tabella osservativa, tramite hash SHA-256 dei file sorgente.

### Rigenerazione e verifica

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/animate_ianos_cl7.py --offline
```

Omettere `--offline` se manca `data/ianos_temperature_cl7_crop.nc`. Il primo
caricamento legge soltanto temperatura, sei profondità e crop dal medesimo
Zarr 4DMED, senza usare altri prodotti oceanici. Il campione locale include
10–20 settembre alle 12 UTC: i giorni precedenti servono perché il primo
fotogramma CL7, il 12/09 alle 05 UTC, usa il campo nominale dell'11/09 alle
12 UTC; la sua differenza giornaliera richiede il campo del 10/09 alle 12.

I video durano **18 secondi**, 432 frame a 24 fps, 1920×1080. La scala condivisa
è **−3,5 / +3,5 °C**, ripristinata per rendere più visibili le variazioni.
I valori esterni restano saturati ai colori estremi soltanto nella
visualizzazione; i triangoli alle estremità delle colorbar indicano
l'estensione oltre scala. I dati non vengono tagliati o modificati.
Il marcatore del centro rosso misura 6,5 punti tipografici, quello CL7 nero
5 punti, entrambi ingranditi rispetto alla prima versione. I campi restano
giornalieri, mantenuti fino al successivo timestamp nominale. Nessuna media
verticale o spaziale, interpolazione temporale o riempimento dei mancanti.
Il timestamp nominale non certifica l'ora di acquisizione.

I file `ianos_cl7_delta_*_manifest.json` conservano sorgenti, periodi, scale,
formule, convenzioni RMW e stili; i corrispondenti `*_frames.csv` associano
tempo del video, timestamp del campo, riferimento ΔT e avanzamento delle
due tracce. NetCDF, log e fotogrammi di controllo restano ignorati da Git.

Verifiche: coordinate e date dei campioni, differenze punto per punto e zero
del riferimento fisso, esistenza di dati esterni alla vecchia maschera,
corrispondenza di RMW interpolato con le stime già presenti nella traccia,
validità e inclusione reciproca delle tre geometrie, mantenimento delle
lacune CL7, codifica e ispezione di fotogrammi estratti dagli MP4.

## Video inglesi essenziali con passo verticale 2

Le versioni `ianos_4dmed_evolution_delta_daily_six_depths_stride2_en.mp4`
e `ianos_4dmed_evolution_delta_initial_six_depths_stride2_en.mp4` usano sei
livelli originali selezionati con stride 2 sull'indice verticale:
**1, 5, 10, 16, 22 e 37 m** (indici 0, 2, 4, 6, 8, 10). Il passo non è una
distanza costante in metri, perché i livelli originali non sono equidistanti.
Le profondità rimangono separate, senza medie o interpolazioni verticali.

Il layout contiene soltanto il titolo inglese, le profondità dei pannelli,
le coordinate geografiche e l'unità **°C** sulle colorbar. Non contiene
sottotitoli, descrizioni, legenda o annotazioni temporali. Il video giornaliero
è intitolato `Ianos | ΔT from previous day`; quello a riferimento fisso
`Ianos | ΔT from 2020-09-14 12:00 UTC`. Le associazioni temporali complete
rimangono nei rispettivi CSV e manifest JSON con suffisso `_stride2_en`.

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/animate_ianos.py --offline --delta-mode both --depth-stride 2 --minimal-english
```

Entrambi mantengono durata di 12 secondi, 1920×1080 a 24 fps, fascia di
200 km, campi originali e scala comune **−3,5 / +3,5 °C**. Formula giornaliera
e riferimento fisso sono quelli descritti sotto. Le nuove versioni vengono
salvate separatamente dai video precedenti. Verifiche: sei livelli effettivi
nei manifest, codifica MP4 e ispezione dei fotogrammi.

## Due video di variazione della temperatura a sei profondità

I video ΔT mostrano **1, 3, 5, 7, 10 e 13 m** in sei riquadri separati,
senza media, integrale o interpolazione lungo la profondità. Ogni differenza
è calcolata nella stessa cella della griglia originale e alla stessa quota.
La fascia è l'unione fissa dei buffer di raggio 200 km dell'intera traccia,
con terraferma visibile e senza aggregazione spaziale.

| File MP4 | Formula | Riferimento |
|---|---|---|
| `ianos_4dmed_evolution_delta_daily_six_depths.mp4` | `T(t) - T(t-24h)` | Campo giornaliero precedente, aggiornato a ogni nuovo campo |
| `ianos_4dmed_evolution_delta_initial_six_depths.mp4` | `T(t) - T(t0)` | Campo fisso del 14/09/2020 alle 12 UTC |

`t` indica la data del **campo giornaliero**, non il frame video o il punto
della traccia a cinque minuti. Per il primo ΔT giornaliero, 14/09 meno 13/09,
si usa il campo reale del 13 settembre alle 12 UTC già presente nel campione
`data/ianos_temperature_3days.nc`. Il riferimento iniziale fisso è invece
il campo più recente disponibile all'inizio della traccia (14 settembre
alle 23:50 UTC), cioè il 14 settembre alle 12 UTC. Nel secondo video, il
primo campo ha ΔT uguale a zero nelle celle valide; il riferimento resta
immutato per tutti i giorni successivi.

Entrambi durano **12 secondi**, 288 frame a 24 fps, risoluzione 1920×1080.
La scala comune a tutti i pannelli e a entrambi i video è **−3,5 / +3,5 °C**:
blu per il raffreddamento, rosso per il riscaldamento. La scala è simmetrica
e calcolata arrotondando verso l'esterno al mezzo grado il massimo valore
assoluto delle due serie nella fascia, a tutti e sei i livelli.

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/animate_ianos.py --offline --delta-mode both
```

Per generare solo uno dei due, usare `--delta-mode daily` oppure
`--delta-mode initial`. Ogni variante salva un proprio `video_manifest_*.json`
con formule, scala e riferimenti giornalieri e un `video_frames_*.csv` che
registra anche il timestamp di riferimento di ogni frame. I fotogrammi di
controllo e i log di codifica sono ignorati da Git.

La convenzione temporale di visualizzazione rimane quella precedente:
ogni campo è mantenuto fino al timestamp nominale del successivo, senza
interpolazione temporale. Gli orari sono nominali e non indicano una
acquisizione istantanea verificata. La sottrazione conserva i mancanti di
entrambi i campi; non riempie terra o dati assenti. Questi ΔT descrivono
cambiamenti nel prodotto, senza attribuirli automaticamente al medicane.

Verifiche: differenze numeriche esatte rispetto ai campi originali, zero
iniziale del caso a riferimento fisso, somma delle differenze giornaliere
dal secondo giorno uguale alla differenza dal riferimento iniziale,
timestamp di partenza, codifica e ispezione dei fotogrammi MP4.

## Video dei primi quattro livelli originali

La visualizzazione corrente è `ianos_4dmed_evolution_first_four_depths.mp4`:
quattro pannelli di temperatura ai livelli originali **1, 3, 5 e 7 m**,
mostrati separatamente. Non contiene medie o integrali lungo la profondità,
aggregazioni spaziali a 12/20 km o interpolazione temporale. Usa i valori
della griglia originale nella fascia fissa di 200 km dell'intera traccia,
con terraferma visibile e scala colore comune **13–30 °C**.

Il centro e la traccia percorsa avanzano lungo Ianos. Il campo giornaliero
resta quello con timestamp nominale più recente non successivo al punto
della traccia, fino al campo seguente: è una convenzione di visualizzazione,
non un'ora di acquisizione verificata. La durata è **12 secondi**, 288 frame
a 24 fps, risoluzione **1920×1080**. Il file pesa **504.039 byte**.

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/animate_ianos.py --offline --first-four-depths
```

Il comando usa il campione giornaliero locale. La nuova versione mantiene
separato il video precedente con le stime di calore 1–50 e 50–150 m.
`video_manifest_first_four_depths.json` descrive livelli e convenzioni;
`video_frames_first_four_depths.csv` registra l'associazione fra ogni frame,
orario della traccia e timestamp del campo marino. I pochi fotogrammi di
controllo `video_frame_first_four_depths_*.png` sono ignorati da Git.

Controlli: selezione esatta dei quattro livelli e identità dei valori
visualizzati con la sorgente mascherata, verifica MP4 con ffprobe e
ispezione di un fotogramma estratto dal video codificato. Le analisi di
aggregazione e abbinamento temporale documentate sotto rimangono esplorative
e non sono applicate a questo video.

## Gestire il supporto temporale del dato giornaliero

Il timestamp delle 12 UTC dei campioni è una coordinata nominale. Nei
metadati della sorgente salvati in `source_zarr_metadata.json` non sono
presenti limiti temporali `time_bounds`/`time_bnds` né un attributo `cell_methods`
che definisca la media temporale della temperatura. Il
[catalogo ESA](https://esa-earthcode.github.io/ocean_hackathon/datasets/datasets-sumary/)
indica la cadenza giornaliera; questo non stabilisce un'ora unica di
acquisizione o la finestra effettiva delle osservazioni che alimentano la
ricostruzione. Le precedenti interpolazioni fra timestamp sono esperimenti
matematici e non abbinamenti subgiornalieri verificati.

Per il progetto conviene associare un campo giornaliero a una distribuzione
di posizioni del ciclone nella finestra temporale ipotizzata. Il centro
medio può sintetizzare questa distribuzione, ma la sua estensione va
conservata. La media dei soli estremi perde l'informazione su curve e soste:
usare tutte le posizioni con pesi proporzionali al tempo, non al numero di
campioni. Il calcolo locale usa coordinate metriche LAEA e pesi trapezoidali
fra gli istanti della traccia, normalizzati sulla durata della finestra.

Per una finestra `W`, siano `q_i` i pesi temporali normalizzati e `x_i` le
posizioni. Si salvano il centro medio `sum(q_i*x_i)`, la dispersione spaziale
e il peso di permanenza di ciascuna cella aggregata:

```text
w_c = sum(q_i per cui x_i appartiene alla cella c)
```

Questi pesi descrivono dove si trova il centro. Non sono probabilità di
impatto sull'intera area e non includono il raggio dei venti o dell'effetto
oceanico. Per rappresentare l'area intorno al ciclone si possono applicare,
separatamente, dischi o pesi radiali intorno a ogni posizione: il supporto
risulta una fascia percorsa, non un singolo disco intorno al centro medio.
Conservare distinti il lato delle celle (12/20 km), il raggio fisico scelto
per la selezione e la dispersione delle posizioni nella giornata.

`daily_track_support.py` confronta tre finestre assunte di 24 ore: 16/09
12 UTC–17/09 12 UTC, 17/09 00 UTC–18/09 00 UTC e 17/09 12 UTC–18/09 12 UTC.
In tutti i casi usa **lo stesso campo originale del 17/09 alle 12 UTC**,
senza interpolazione temporale. Le traslazioni −12/0/+12 ore sono scenari
di sensibilità; non sono un errore temporale misurato o un intervallo di
confidenza. Anche durata di 24 ore e pesi uniformi nel tempo sono ipotesi,
da sostituire quando sarà documentata la rappresentatività del prodotto.

| Finestra UTC | Distanza RMS dal centro medio | Massima distanza dal centro medio | Distanza fra media degli estremi e media della traccia |
|---|---:|---:|---:|
| 16/09 12 → 17/09 12 | 68,9 km | 147,8 km | 42,2 km |
| 17/09 00 → 18/09 00 | 83,4 km | 144,8 km | 9,0 km |
| 17/09 12 → 18/09 12 | 68,2 km | 133,6 km | 27,4 km |

La dispersione descrive l'estensione del percorso, non l'incertezza della
posizione del centro. Questi risultati non giustificano un raggio fisico
di 83 o 145 km e non sostituiscono il confronto delle aggregazioni spaziali.

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/daily_track_support.py
```

Sono richiesti il campione giornaliero e i prodotti aggregati a 12 e 20 km.
`daily_track_support.png` confronta tracce, centri medi, dispersione e
profili. `daily_track_support.json` conserva le finestre, le coordinate,
la dispersione, i pesi di permanenza per cella a entrambe le scale e la
frazione temporale priva di supporto valido.

Le medie dei profili mostrate nella figura sono diagnostiche aggiuntive,
ottenute pesando i campioni marini secondo il tempo trascorso nelle celle.
Introducono quindi un'aggregazione lungo il percorso, diversa dal semplice
campionamento mobile delle sezioni precedenti. Si normalizzano sulla sola
durata valida a ogni profondità, riportando tale copertura: l'ultima finestra
ha circa il 95,5% di supporto superficiale valido. Non interpretare la
differenza fra profili come evoluzione del mare, perché il campo resta fisso
e cambiano soltanto le posizioni associate.

Per il dataset mantenere più celle da 12 o 20 km con i rispettivi pesi, invece
di collassare tutto in un unico profilo. Confrontare i risultati fra finestre
e memorizzare l'intervallo ottenuto come sensibilità all'abbinamento assunto,
senza presentarlo come errore osservativo. Il centro medio rimane un metadato
utile per visualizzare la distribuzione. La verifica del supporto temporale
effettivo richiede documentazione del produttore del campo 4DMED specifico.

Controlli eseguiti: copertura esatta delle tre finestre, pesi temporali per
24 ore, somma dei pesi di permanenza più quota mancante uguale a uno,
corrispondenza dei gruppi con i NetCDF aggregati e ispezione della figura.

## Campionamento lungo la traccia e confronto fra 12 e 20 km

La procedura serve a scegliere una **scala spaziale utile al dataset del
progetto**, controllando la perdita aggiunta rispetto alla griglia 4DMED.
Le scale qui testate sono lati di celle quadrate: non sono raggi del
medicane o dei dischi di selezione intorno al centro.

Occorre distinguere tre operazioni:

1. **Aggregare nello spazio**: a ogni data originale e profondità, calcolare
   una media pesata delle celle native dentro ciascuna cella da 12 o 20 km.
   Questa operazione attenua i contrasti interni e riduce il numero di valori.
2. **Interpolare nel tempo**: stimare un valore fra due date giornaliere,
   combinando i campi nella stessa posizione. Alla mezzanotte fra le due
   analisi delle 12 UTC, i pesi sono 50% e 50%. Può attenuare un contrasto
   che cambia fra le due date e non ricostruisce oscillazioni subgiornaliere.
3. **Campionare lungo la traccia**: ripetere l'estrazione nella posizione
   corrente del ciclone, producendo un valore per ogni punto. Non si calcola
   una media di tutti i punti incontrati lungo il percorso. Una serie così
   ottenuta contiene sia differenze spaziali sia l'evoluzione temporale stimata.

Indicando con `x(t)` la posizione corrente del centro e con `A_L` la media
spaziale a lato `L`, il campionamento utilizzato è:

```text
alpha = (t - t0) / (t1 - t0)
S_L(t,z) = (1-alpha) * A_L[T(t0,z)](x(t))
         + alpha     * A_L[T(t1,z)](x(t))
```

Entrambi i campi sono letti nella **stessa posizione corrente `x(t)`**.
Interpolare fra il valore al centro iniziale `x(t0)` e quello al centro finale
`x(t1)` mescolerebbe invece due luoghi diversi. Nella prova si seleziona la
cella nativa più vicina e, per il prodotto aggregato, la componente marina
del tile che contiene quella cella. Non si effettua un'ulteriore interpolazione
spaziale fra medie di tile vicini, né si sposta un punto sulla terra alla
colonna marina più vicina. I valori mancanti rimangono tali.

Su supporto e pesi fissi, media spaziale e interpolazione temporale lineare
commutano: interpolare una volta le medie equivale a mediare una volta il
campo interpolato. L'ordine non aggiunge una seconda media spaziale. I due
passaggi eliminano però dettagli diversi: i contrasti sotto la scala della
cella e l'evoluzione non risolta fra le date. Se si applicasse anche
un'interpolazione bilineare alle celle già aggregate, si mescolerebbero tile
adiacenti e si potrebbe introdurre ulteriore attenuazione spaziale.

### Prova a 12 km e campionamento mobile

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/spatial_aggregation_4dmed.py --core-rmse-tolerance 0.15 --output-tag 12km
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/sample_along_track_4dmed.py
```

Il primo comando conserva figura e JSON del caso a 20 km e produce
`spatial_aggregation_comparison_12km.png`, `spatial_aggregation_results_12km.json`
e `data/ianos_4dmed_aggregated_12km_2020-09-17.nc`. Il secondo richiede entrambi
i NetCDF aggregati e produce `along_track_12km_20km.png` e il corrispondente
JSON: confronto fra centro mobile e colonna fissa, più errore per profondità.
Il periodo è sempre 17/09/2020 12 UTC–18/09/2020 12 UTC; la sola fonte è 4DMED.

| Misura | 12 km | 20 km |
|---|---:|---:|
| Celle superficiali aggregate | 2.984 | 1.122 |
| Riduzione del numero di celle | 7,85× | 20,89× |
| Dimensione prodotto con dispersione e copertura | 943.387 byte | 382.659 byte |
| Peggiore RMSE di ΔT a 1 m nel corridoio, quattro origini | 0,117 °C | 0,182 °C |
| Minima varianza di ΔT superficiale conservata nell'intera fascia | 96,68% | 93,40% |
| RMSE di T a 1 m campionata lungo il centro mobile, origine fissa | 0,048 °C | 0,071 °C |

Le ultime due metriche di errore hanno oggetti diversi: variazione nelle
24 ore su un corridoio contro temperatura estratta lungo i soli centri.
Non vanno confrontate come se misurassero la stessa perdita. Nel confronto
mobile la stessa interpolazione temporale viene applicata a tutte le scale:
la differenza isola l'effetto dell'aggregazione rispetto a 4DMED, senza
quantificare l'errore dell'interpolazione temporale rispetto al mare reale.

La traccia contiene 289 punti a cinque minuti nel periodo: 276 hanno una
cella superficiale valida nel supporto scelto; la copertura diminuisce ad
alcune profondità. I conteggi per livello sono salvati nel JSON. Campioni
consecutivi sono correlati e non rappresentano 289 misure indipendenti.
Le discontinuità visibili possono dipendere dal cambio di cella, dalla
maschera costiera o dagli zigzag dei centri; non dimostrano variazioni
oceaniche a cinque minuti. Entrambe le nuove figure sono state ispezionate.

## Scelta della scala di aggregazione spaziale

`spatial_aggregation_4dmed.py` confronta aggregazioni da 8 a 100 km di **lato**
(non raggio) sui due campi originali 4DMED del 17 e 18 settembre 2020, ore
12 UTC. L'esperimento usa la fascia fissa di 200 km dell'intera traccia,
23.439 celle superficiali valide a entrambe le date e tutti i 20 livelli.
Non scarica dati e scrive soltanto in questa cartella e nella sua `data/`.

Nelle stesse 24 ore il centro di Ianos ha uno spostamento netto WGS84 di
213,09 km; la polilinea dei centri campionati ogni ora misura 252,77 km.
Quest'ultima è una stima del percorso, distinta dallo spostamento netto;
non si sommano gli zigzag dei punti a cinque minuti. L'interpolazione temporale
di una colonna fissa non è una media spaziale lungo questo percorso. La scala
`velocità * 24 ore` quantifica lo spostamento associato al limite temporale,
non giustifica celle larghe 200 km e non consente di ricostruire gli effetti
ora per ora. Con due campi giornalieri misuriamo qui soltanto la perdita
aggiuntiva dovuta all'aggregazione spaziale.

### Metodo e criteri dichiarati

- Griglia quadrata in proiezione locale equivalente LAEA, centro 18°E/36°N;
  assegnazione tramite centro della cella nativa. Pesi pari all'area WGS84
  della cella originale; non è un'intersezione esatta fra poligoni.
- Media separata per ogni profondità e data. Stessa maschera valida nelle
  due date a ciascun livello. Nessun riempimento di terra o dati mancanti.
- Componenti marine non connesse da vicini ortogonali dentro uno stesso
  quadrato vengono tenute separate, per evitare di unire bacini separati
  dalla maschera terrestre del prodotto.
- Quattro origini della griglia: traslazioni di zero o mezzo lato lungo
  ciascun asse. La scelta deve rispettare i criteri in tutte e quattro.
- Ricostruzione costante a tratti delle medie sulle celle native, quindi
  confronto con il campo originale: RMSE di temperatura e variazione nelle
  24 ore, varianza conservata, conservazione delle zone con raffreddamento
  almeno 1 °C, errore sulla variazione del calore 1–50 m e sui gradienti
  verticali superiori. Questi errori sono rispetto a 4DMED, non alla verità
  oceanica; non misurano l'errore intrinseco del prodotto.
- Diagnostica specifica vicino alla traccia: celle entro 50 km da uno dei
  centri campionati durante le 24 ore, distanza nella proiezione locale.
  Il corridoio contiene 1.477 celle. I 50 km sono una scelta diagnostica,
  non una misura del raggio di impatto del medicane.

La soglia operativa predefinita è RMSE aggiunto di ΔT superficiale nel
corridoio ≤0,20 °C, RMSE di T ≤0,30 °C a ogni profondità e data, almeno il
90% della varianza spaziale di ΔT superficiale conservata nell'intera fascia
e almeno l'80% dell'area originariamente raffreddata di ≥1 °C ancora
classificata così. Sono tolleranze di analisi modificabili, non soglie
universali o incertezze strumentali. Si sceglie il lato maggiore che passa
tutti i controlli in tutte le origini: **20 km** in questo caso.

| Lato km | Celle, origine non traslata | Riduzione celle | Peggiore RMSE ΔT vicino alla traccia °C | Minima varianza di ΔT conservata |
|---:|---:|---:|---:|---:|
| 12 | 2.984 | 7,85× | 0,117 | 96,68% |
| 16 | 1.722 | 13,61× | 0,151 | 94,95% |
| 20 | 1.122 | 20,89× | 0,182 | 93,40% |
| 25 | 736 | 31,85× | 0,218 | 91,33% |
| 50 | 210 | 111,61× | 0,386 | 81,26% |
| 100 | 71 | 330,13× | 0,531 | 62,55% |

I conteggi dipendono anche da celle parziali e componenti marine separate.
Gli errori in tabella sono il caso peggiore fra quattro origini; non sono
intervalli di confidenza. Il 93,40% è varianza conservata di una variabile
specifica, non una percentuale di tutta l'informazione del dataset.

A 20 km, il peggiore RMSE di temperatura è 0,217 °C; vicino alla traccia il
95° percentile dell'errore assoluto su ΔT superficiale arriva a 0,395 °C.
Si conserva almeno l'87,95% dell'area originariamente raffreddata di ≥1 °C.
La perdita verticale maggiore compare intorno a 29–37 m: mantenere tutti
i livelli, invece di mediare insieme superficie e termoclino. L'errore RMS
sulla variazione del calore 1–50 m arriva a 20,60 MJ/m².

Con una tolleranza più prudente di 0,15 °C sul RMSE di ΔT nel corridoio,
il massimo lato accettato è 12 km. I 16 km sono appena oltre la soglia
(0,151 °C): non c'è una discontinuità fisica fra le due scelte. La selezione
è provvisoria, basata su una giornata; verificare altre giornate prima di
fissare uno standard per tutti i medicanes.

### Esecuzione e prodotto compatto

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/spatial_aggregation_4dmed.py
# Scenario più prudente; aggiorna figura e JSON con questa selezione:
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/spatial_aggregation_4dmed.py --core-rmse-tolerance 0.15
```

Output predefiniti:

- `spatial_aggregation_comparison.png`: mappe e curve di perdita;
- `spatial_aggregation_results.json`: tutte le scale, origini, metriche,
  soglie, errori per profondità, spostamento della traccia e dimensioni file;
- `data/ianos_4dmed_aggregated_20km_2020-09-17.nc`: due timestamp **originali**,
  20 livelli, temperatura media, deviazione standard spaziale dentro ciascuna
  cella, conteggio dei campioni validi, area valida, coordinate e indici tile;
- `data/ianos_4dmed_native_24h_reference.nc`: riferimento per il confronto
  delle dimensioni, stessa maschera e date, float32 e compressione livello 4.

Il campione compatto pesa 382.659 byte, contro 2.180.207 byte del riferimento:
**5,70× meno spazio effettivo**, distinto dalla riduzione di 20,89× delle
sole celle. Il compatto include statistiche aggiuntive e le medie hanno
comprimibilità diversa dai valori originali. I NetCDF restano ignorati da Git.
La deviazione standard salvata è dispersione spaziale, non errore della media.

L'area valida può diminuire con la profondità, soprattutto vicino alla costa:
conservarla e consultarla per interpretare i profili. La MLD o altri indicatori
non lineari calcolati da un profilo medio non equivalgono necessariamente alla
media degli indicatori calcolati sui profili originali. Per questi indicatori
conviene derivare prima e aggregare dopo, dichiarando la convenzione.

Controlli: conservazione della media pesata e partizione varianza/errore,
separazione di componenti marine sconnesse, identità fra aggregazione del
punto temporale intermedio e interpolazione delle medie (supporto fisso),
riapertura NetCDF con confronto numerico, verifica dei timestamp e dei livelli,
ispezione della figura. Gli originali rimangono disponibili localmente per
confrontare le scelte; il nuovo prodotto utilizzabile è quello aggregato.

## Prova attuale: solo 4DMED, due campi consecutivi e 24 ore

La prova `single_day_4dmed.py` usa esclusivamente i dati 4DMED già scaricati,
dal **17 settembre 2020 alle 12 UTC al 18 settembre alle 12 UTC**. Conserva
la griglia nella fascia fissa di 200 km, senza media spaziale e senza media
sull'intera durata del medicane. La variazione mostrata è la differenza tra
due campi originali consecutivi. I profili verticali sono di una singola
colonna fissa, scelta vicino al centro della traccia alla mezzanotte intermedia.

| Istante UTC | Peso campo 17/09 12 UTC | Peso campo 18/09 12 UTC | Tipo |
|---|---:|---:|---|
| 17/09 12:00 | 100% | 0% | Originale |
| 17/09 18:00 | 75% | 25% | Interpolato |
| 18/09 00:00 | 50% | 50% | Interpolato, punto a metà |
| 18/09 06:00 | 25% | 75% | Interpolato |
| 18/09 12:00 | 0% | 100% | Originale |

Per ogni cella e profondità, `T(t) = (1-alpha) * T0 + alpha * T1`, con
`alpha = (t-t0)/(t1-t0)`. Questi pesi descrivono un'interpolazione temporale,
non una nuova risoluzione osservativa a sei ore. Non permettono di ricostruire
picchi, ritardi o oscillazioni nell'arco della giornata. Il timestamp del campo
giornaliero non implica che si tratti di una misura istantanea.

La finestra va da mezzogiorno a mezzogiorno per utilizzare solo due sorgenti
distanti 24 ore. Una finestra fra due mezzanotti interpolate richiederebbe
invece tre sorgenti distese su 48 ore: la differenza fra quelle mezzanotti
sarebbe metà della differenza fra i campi giornalieri esterni. Qui questo
allargamento della base temporale viene evitato.

Dalla radice del repository:

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/single_day_4dmed.py --day 2020-09-17
```

`--day` indica la data iniziale alle 12 UTC. Il campione locale deve contenere
quel campo e quello delle 12 UTC del giorno successivo; non viene effettuato
alcun download. Gli output, tutti in questa cartella, sono:

- `single_day_4dmed_2020-09-17.png`: tre mappe a 1 m, differenza nelle 24 ore,
  profili verticali e diagramma tempo-profondità della colonna fissa;
- `single_day_4dmed_2020-09-17.json`: timestamp originali e interpolati, pesi,
  posizione della colonna, temperature dei profili e limiti del metodo.

Le mappe di temperatura condividono la scala 13–30 °C; le due rappresentazioni
della variazione condividono la scala −2 / +2 °C, con estremi saturati indicati.
Le mappe superficiali usano celle valide a entrambe le date. La colonna dei
profili è valida su tutti i 20 livelli, da 1 a 153 m. Non si riempiono terra o
valori mancanti, e non si estrapola nel tempo. Lo script verifica che gli
originali restino identici, che i tre orari intermedi abbiano i pesi corretti
e che i mancanti si propaghino. La figura è stata ispezionata visivamente.

Le sezioni seguenti documentano gli esempi e le indagini precedenti; questa
prova non utilizza altri prodotti oceanici.

## Esempi precedenti

Esempi reali scaricati dal catalogo dell'Ocean Hackathon ESA: **13, 16 e
19 settembre 2020, alle 12 UTC**, prima, durante e dopo il periodo della traccia
Ianos. Il ritaglio copre la fascia di 200 km già costruita, con un margine di
0,25° sul rettangolo di estrazione. Le mappe e le statistiche usano la fascia;
il NetCDF della temperatura conserva anche il margine per ulteriori analisi.

## Dove sono i dati

Il prodotto scelto è **4DMED-SEA 3D Physical Fields**, collezione STAC
`4dmed-t-s-geo-150`. La variabile della temperatura si chiama **`to`**, ha unità
`degrees_C` e dimensioni `time, depth, latitude, longitude`.

- [Riepilogo dataset dell'hackathon](https://esa-earthcode.github.io/ocean_hackathon/datasets/datasets-sumary/)
- [Notebook ESA del prodotto fisico](https://esa-earthcode.github.io/ocean_hackathon/datasets/dmed-t-s-geo-150/access/)
- [Collezione STAC](https://eoapi.workspace.earthcode.eox.at/stac/collections/4dmed-t-s-geo-150)
- [Archivio Zarr 3: metadati](https://s3.waw4-1.cloudferro.com/EarthCODE/OSCAssets/ocean_datasets/tsgeo150.zarr/zarr.json)

URL dell'archivio, accessibile senza credenziali:

```text
https://s3.waw4-1.cloudferro.com/EarthCODE/OSCAssets/ocean_datasets/tsgeo150.zarr/
```

Copertura verificata: giornaliera, gennaio 2016–luglio 2022; griglia effettiva
circa 1/24°. I 20 livelli sono:

```text
1, 3, 5, 7, 10, 13, 16, 19, 22, 29, 37, 46, 56, 66, 78, 91, 104, 119, 135, 153 m
```

Il livello a **1 m** rappresenta la temperatura prossima alla superficie,
non la temperatura della pellicola superficiale (*skin SST*). Le mappe mostrano
1, 46 e 104 m, che sono livelli effettivamente presenti, senza rinominarli 0,
50 e 100 m.

La collezione contiene anche `so` (salinità), `mlotst` (spessore dello strato
mescolato), `ugo`, `vgo` e `zo`. Non contiene un campo nativo di contenuto o
flusso di calore. Qui viene scaricata solo `to`; il calore descritto sotto è
**derivato**. Un secondo prodotto del catalogo,
[3D Biophysical Fields](https://esa-earthcode.github.io/ocean_hackathon/datasets/dmed-t-s-a-geo-150/access/),
offre temperatura `TEMP3D` su una griglia verticale più fitta; non è stato
scaricato in questo primo esempio. Il prodotto Atlantic Ocean Heat Content
del riepilogo è distinto da 4DMED e non è stato usato.

## File pronti

| File | Contenuto |
| --- | --- |
| [data/ianos_temperature_3days.nc](data/ianos_temperature_3days.nc) | Temperatura originale ritagliata, 3 date × 20 livelli × 238 latitudini × 267 longitudini; circa 5,43 MB |
| [data/ianos_heat_examples.nc](data/ianos_heat_examples.nc) | Stime per strato, differenze dal 13 settembre e maschere; circa 1,73 MB |
| [temperature_maps.png](temperature_maps.png) | Nove mappe: tre date e tre profondità, con scala comune |
| [heat_content.png](heat_content.png) | Calore stimato il 16 settembre e variazione 19−13 settembre, per due strati |
| [temperature_profiles.png](temperature_profiles.png) | Profili medi e differenze rispetto al 13 settembre |
| [regional_summary.csv](regional_summary.csv) | Medie regionali di temperatura e calore |
| [explore_4dmed.ipynb](explore_4dmed.ipynb) | Notebook per esplorare i campioni locali |
| [download_and_plot.py](download_and_plot.py) | Download, elaborazione, verifiche e figure riproducibili |
| [download_manifest.json](download_manifest.json) | Coordinate, date, statistiche, verifiche, dimensioni e SHA-256 dei NetCDF |
| [source_stac_item.json](source_stac_item.json), [source_zarr_metadata.json](source_zarr_metadata.json) | Copia dei metadati della sorgente usata |

I NetCDF, i frame PNG del video, i log, gli ambienti virtuali e i file
requirements sono esclusi da Git. I dati e i frame sono disponibili localmente
e rigenerabili con gli script; il repository contiene codice, notebook,
metadati, figure statiche e il video MP4 leggero (circa 482 kB).

![Temperatura nei tre giorni](temperature_maps.png)

![Calore per strato](heat_content.png)

![Profili verticali](temperature_profiles.png)

## Video lungo la traccia

È disponibile [ianos_4dmed_evolution.mp4](ianos_4dmed_evolution.mp4): **12 secondi,
1920×1080, 24 fps**. Mostra tutti i **1.103 punti** dal
14 settembre 2020 alle 23:50 UTC al 18 settembre alle 19:40 UTC, con i campi
ritagliati nella fascia complessiva di 200 km intorno alla traccia e il suo
contorno fisso. Non è presente un cerchio mobile. Le mappe sono campi spaziali giornalieri,
senza media temporale o regionale. I pannelli mostrano temperatura a 1 e 104 m
e variazione del calore stimato negli strati 1–50 e 50–150 m.

**Limite temporale: un campo oceanico ogni 24 ore.** I punti della traccia
sono invece distanziati di 5 minuti. Il video usa 288 fotogrammi: 276 posizioni
osservate selezionate lungo l'intero intervallo, più una pausa di 0,25 secondi
all'inizio e alla fine. Il centro avanza normalmente di circa quattro punti
originali per fotogramma (circa 20 minuti); la traccia percorsa disegnata conserva
tutti i punti originali fino all'istante mostrato. Le 24 immagini al secondo
sono la velocità di riproduzione, non la frequenza dei dati oceanici.

Sono stati scaricati tutti i campi del **14, 15, 16, 17 e 18 settembre alle
12 UTC**, nel file [data/ianos_temperature_daily_track.nc](data/ianos_temperature_daily_track.nc)
(circa 9,02 MB). Il video mostra l'ultimo campo con timestamp precedente o
uguale all'orario della traccia e lo mantiene fino al successivo. Questa è una
convenzione di visualizzazione, non l'affermazione che l'oceano resti fermo fra
due campioni. I due orari sono riportati separatamente. Non viene interpolata
la temperatura e non vengono inventati campi ogni cinque minuti.

Nel video il riferimento di ΔH è **14 settembre alle 12 UTC**: differisce
dal riferimento del 13 settembre usato nei primi esempi statici. La formula
approssimata di H resta la stessa. Ogni pannello mantiene una scala cromatica
fissa lungo l'intero video: entrambe le temperature usano **13–30 °C** ed
entrambe le variazioni di calore **−400–400 MJ/m²**. La maschera geografica usa il centro delle celle
entro l'unione dei dischi di 200 km, come nelle figure statiche: fuori dalla
fascia i campi non sono colorati. Il rettangolo di estrazione rimane solo nel
NetCDF locale. Centro e traccia percorsa avanzano nel tempo sopra i campi
giornalieri; coste e terraferma restano visibili.

Per rigenerare il video, serve anche **FFmpeg** disponibile nel `PATH`:

```powershell
.\final_notebooks\ianos_support\ocean_examples\.venv\Scripts\python.exe final_notebooks/ianos_support/ocean_examples/animate_ianos.py --offline
```

Su un nuovo checkout omettere `--offline` per scaricare i cinque campi.
`--download-only` scarica il campione senza codificare il video.
[video_frames.csv](video_frames.csv) associa ogni fotogramma a posizione e
timestamp della traccia e del campo oceanico;
[video_manifest.json](video_manifest.json) registra risoluzione, durata e metodo.
Le immagini `video_frame_0000.png`, `video_frame_0551.png` e
`video_frame_1102.png` sono fotogrammi effettivamente inviati al codificatore,
generati soltanto in locale ed esclusi dal repository.

La griglia orizzontale è circa **1/24°**, pari, lungo questa traccia, a
**4,62 km nord–sud e 3,65–3,92 km est–ovest**. È il passo di campionamento
della griglia, non una garanzia sulla risoluzione effettiva dei fenomeni.
Nel prodotto fisico usato qui, i 20 livelli fra 1 e 153 m hanno distanza
variabile, da 2 m vicino alla superficie fino a 18 m verso il fondo del profilo.
Il prodotto biogeofisico offre 148 livelli con passo di 1 m: nelle coordinate
effettivamente verificate vanno da **−3 a −150 m**. La sua cadenza rimane
comunque giornaliera; più livelli verticali non significano maggiore risoluzione
temporale. Per processi subgiornalieri serve un'altra sorgente.

## Primi risultati del campione

Medie pesate per `cos(latitudine)`, su **22.140 colonne d'acqua** interne alla
fascia, valide a tutte le profondità e in tutte le date. La maschera comune
evita che cambiamenti dell'area valida alterino il confronto.

| Data (12 UTC) | T a 1 m | T a 46 m | T a 104 m |
| --- | ---: | ---: | ---: |
| 13 settembre | 27,38 °C | 19,21 °C | 16,12 °C |
| 16 settembre | 26,82 °C | 19,27 °C | 16,10 °C |
| 19 settembre | 26,00 °C | 19,26 °C | 16,11 °C |

Dal 13 al 19 settembre, la variazione media stimata del contenuto di calore è
circa **−82,26 MJ/m² nello strato 1–50 m** e **−19,38 MJ/m² nello strato
50–150 m**. Sono variazioni nel periodo selezionato, non una dimostrazione di
causalità o un bilancio energetico del medicane. La fascia è fissa e complessiva
nel tempo, non segue il centro istante per istante.

## Come viene stimato il calore

Per ogni colonna e ciascuno strato `[z1,z2]`:

```text
H = rho_ref * cp_ref * integral(T(z) - T_ref, z1, z2) / 1e6  [MJ/m²]
rho_ref = 1025 kg/m³
cp_ref  = 3990 J/(kg K)
T_ref   = 0 °C
DeltaH(t) = H(t) - H(2020-09-13 12:00 UTC)
```

È una **stima a densità e capacità termica costanti rispetto a 0 °C**, non una
variabile osservata nel prodotto, né un calcolo termodinamico TEOS-10 completo.
Per quest'ultimo occorrono salinità e una conversione coerente delle variabili
termodinamiche: vedere il [riferimento TEOS-10](https://www.teos-10.org/).
Le variazioni non sono anomalie rispetto a una climatologia.

L'integrazione è trapezoidale; a 50 e 150 m si interpola linearmente fra i
livelli adiacenti. Non si estrapola fra 0 e 1 m o oltre 153 m. Se mancano
livelli necessari, lo strato resta `NaN`: non si sostituiscono i dati mancanti
con zeri e non si integrano colonne incomplete. Gli strati hanno spessori
diversi, quindi un H maggiore non implica necessariamente una T maggiore.
Un flusso di calore mare-atmosfera avrebbe unità W/m² ed è un'altra grandezza.

## Esecuzione

Serve **Python 3.12 o successivo** per l'ambiente usato qui, compatibile con
Zarr 3. Dalla radice del repository, l'ambiente locale è già pronto:

```powershell
.\final_notebooks\ianos_support\ocean_examples\.venv\Scripts\python.exe final_notebooks/ianos_support/ocean_examples/download_and_plot.py --offline
```

`--offline` riusa il NetCDF locale e impedisce il download del dataset. Cartopy
usa le coste Natural Earth già nella cache; su un nuovo computer può doverle
scaricare una volta. Per ricreare l'ambiente altrove:

```console
python -m venv final_notebooks/ianos_support/ocean_examples/.venv
```

Quindi attivarlo e installare:

```console
python -m pip install "xarray>=2025.1" "zarr>=3,<4" "dask[array]" fsspec aiohttp requests h5netcdf h5py scipy numpy matplotlib cartopy shapely
python final_notebooks/ianos_support/ocean_examples/download_and_plot.py
```

Il download avviene solo se manca `data/ianos_temperature_3days.nc`. Lo script
riusa altrimenti il file locale e rigenera calore, figure, CSV e manifest.
Per adattarlo a un altro periodo modificare `DATES`, le etichette delle figure
e il riferimento temporale nei metadati, quindi spostare/rinominare il campione
precedente; i controlli verificano che le date del campione siano quelle richieste.
Per il notebook selezionare questo ambiente come kernel; se manca il supporto
Jupyter, installarlo nell'ambiente con `python -m pip install ipykernel`.

L'archivio remoto pesa centinaia di GB, ma viene aperto in modo lazy. Per
queste tre date lo script legge due blocchi compressi di temperatura, circa
81,3 MB complessivi, più i metadati. Ogni blocco comprende sette giorni e
l'intero Mediterraneo; il piccolo ritaglio non riduce il trasferimento sotto
questa granularità. La decodifica di un blocco richiede circa 426 MB: prevedere
circa 1–2 GB di RAM. I blocchi vengono elaborati uno alla volta.

### Aprire i campioni locali

```python
from pathlib import Path
import xarray as xr

folder = Path("final_notebooks/ianos_support/ocean_examples")
ds = xr.open_dataset(folder / "data/ianos_temperature_3days.nc", engine="h5netcdf")
heat = xr.open_dataset(folder / "data/ianos_heat_examples.nc", engine="h5netcdf")

surface = ds["to"].sel(time="2020-09-16T12:00:00", depth=1)
deep = ds["to"].sel(time="2020-09-16T12:00:00", depth=104)
surface_in_buffer = surface.where(heat["inside_buffer"] == 1)
surface_in_buffer.plot(x="longitude", y="latitude", cmap="turbo")

upper_heat = heat["heat_1_50m"]
deep_heat = heat["heat_50_150m"]
```

### Aprire direttamente la sorgente

```python
import xarray as xr

url = "https://s3.waw4-1.cloudferro.com/EarthCODE/OSCAssets/ocean_datasets/tsgeo150.zarr/"
remote = xr.open_zarr(url, consolidated=True)
example = remote["to"].sel(
    time="2020-09-16T12:00:00", depth=1,
    longitude=slice(13, 24), latitude=slice(31, 40),
).compute(scheduler="single-threaded")
```

Selezionare date, variabile e regione **prima** di `compute()`; non caricare
l'intero dataset in memoria.

## Provenienza, limiti e controlli

Licenza dichiarata nel notebook ESA: **CC-BY-4.0**. Attribuire al prodotto
4DMED-SEA, ai produttori e ai riferimenti riportati nel catalogo; conservare i
metadati scaricati. Le coste delle figure provengono da Natural Earth.

È presente una **discrepanza nei metadati sorgente**: il collegamento del
catalogo identifica 4DMED, mentre gli attributi globali del file riportano
ARMOR3D/GLO e gli attributi `step` delle coordinate indicano 0,25°. Le coordinate
effettivamente lette sono mediterranee, con passo circa 0,041667° (1/24°).
Queste etichette originali sono conservate, non corrette arbitrariamente;
prima di una pubblicazione scientifica va chiarita la provenienza con i
responsabili del prodotto. I campi sono un prodotto grigliato/ricostruito,
non singole misure in situ di Ianos.

Le mappe seguono la maschera di validità del dataset e il centro delle celle
entro il buffer; le coste cartografiche possono non coincidere esattamente con
la maschera oceanica. Il NetCDF derivato contiene `inside_buffer` e
`common_column_mask`, con significati distinti.

Controlli eseguiti: date esatte, 20 profondità ordinate, range fisico della
temperatura, integrale analitico su profilo costante, propagazione dei mancanti,
additività degli strati, variazione nulla alla data di riferimento e riapertura
dei NetCDF. Le tre figure sono state anche ispezionate visivamente.


## Diagnosi temporale e verticale (3 dicembre 2026)

`diagnose_resolution.py` combina i campioni locali di temperatura gi? scaricati
in sette date, dal 13 al 19 settembre 2020, alle 12 UTC. Non riscarica 4DMED.
Dalla radice del repository, in PowerShell:

```powershell
& final_notebooks/ianos_support/ocean_examples/.venv/Scripts/python.exe final_notebooks/ianos_support/ocean_examples/diagnose_resolution.py
```

Produce `vertical_spatial_diagnostics.png`, `resolution_diagnostics.json` e
`track_displacement_24h.csv`. La figura include la variazione a 1 m, i profili
con quantili spaziali 10?90%, la distribuzione delle variazioni locali e tre
colonne fisse scelte vicino alla traccia alle 12 UTC del 15, 16 e 17 settembre.
Le colonne rimangono fisse nelle serie temporali: spostare il punto campionato
confonderebbe evoluzione temporale e differenze spaziali. I quantili sono
pesati per il coseno della latitudine, un'approssimazione dell'area delle celle
su questa griglia regolare; non rappresentano intervalli di confidenza.

Il supporto comune comprende 22.140 colonne valide a tutte le sette date e
alle 20 profondit?. Esclude quindi i bassi fondali: questi vanno studiati
separatamente usando maschere appropriate per ciascuna profondit?. La figura
non interpola nel tempo; le celle disegnate attorno ai timestamp non aggiungono
osservazioni. Non interpreta automaticamente la differenza 19?13 settembre
come effetto causale del ciclone: per questo servono baseline pi? estese,
controlli spaziali e confronto con altre fonti.

Risultati esplorativi sulla maschera comune:

- A 1 m: variazione media -1,378 ?C, mediana -1,180 ?C e quantili 10?90%
  da -2,759 a -0,435 ?C.
- A 29 m: media +0,441 ?C, ma quantili da -0,647 a +1,646 ?C.
- A 104 m: media -0,016 ?C e quantili da -0,253 a +0,236 ?C.

Questi numeri mostrano perch? mediare subito l'intera fascia o tutta la
colonna pu? nascondere risposte diverse. Conservare la griglia, i livelli
verticali e i timestamp nativi; aggiungere statistiche per settori e fasce di
distanza come prodotti derivati. Provare 25, 50 e 100 km come scale di analisi,
poi scegliere in base a gradienti, correlazione spaziale, raggio dei venti e
sensibilit? dei risultati. I 200 km definiscono la regione selezionata, non
una scala fisica uniforme n? una prova dell'area effettivamente colpita.

### Quanto si sposta Ianos in un giorno

Il CSV locale fornisce spostamenti geodetici WGS84 fra gli estremi distanti
24 ore: 166,1 km fra il 15 e il 16 settembre, 321,8 km fra il 16 e il 17,
282,1 km fra il 17 e il 18 (mezzanotte UTC). Sulle 815 finestre sovrapposte
valide, minimo/mediana/massimo sono 136,5 / 271,0 / 345,5 km.
Sono spostamenti netti, non lunghezze percorse. Non si sommano gli zigzag
fra i campioni a cinque minuti, e le finestre sovrapposte non sono campioni
statisticamente indipendenti. La traccia Atlas degli altri contributor ha
centri differenti: standardizzare la provenienza prima dei confronti.

### Alternative subgiornaliere che coprono settembre 2020

| Fonte | Variabili e frequenza | Interpretazione |
|---|---|---|
| [Copernicus MED diurnal SST](https://data.marine.copernicus.eu/product/SST_MED_PHY_SUBSKIN_L4_NRT_010_036/services) | SST subskin, medie orarie, 0,0625?, dal 2019 | L4 combinato satellite/modello; non un'osservazione nuova indipendente in ogni cella ogni ora |
| [HYCOM GOFS 3.1](https://www.hycom.org/dataserver/gofs-3pt1/analysis) | Temperatura in situ, salinit? e correnti 3D ogni 3 ore; griglia distribuita 0,08? lon ? 0,04? lat, 40 livelli 0?5000 m | Analisi con assimilazione; expt_93.0 comprende Ianos; risoluzione effettiva non uguale al passo della griglia distribuita |
| [Morlenn UpperDyn](https://esa-earthcode.github.io/ocean_hackathon/datasets/upperdyn-morlenn/access/) | MLD e massimo verticale di N? ogni 3 ore, 0,25?, 2011?2023 | Ricostruzione delle propriet? dello strato mescolato; non fornisce T(z) n? N?(z) completi |
| [Copernicus MED Waves Reanalysis](https://data.marine.copernicus.eu/product/MEDSEA_MULTIYEAR_WAV_006_012/services) | Onde orarie, circa 4,2 km, dal 1985 | Altezza, periodo, direzione e altre variabili del moto ondoso; non temperatura |

ID del dataset SST:
`cmems_obs-sst_med_phy-sst_nrt_diurnal-oi-0.0625deg_PT1H-m`.
La [descrizione scientifica del prodotto SST](https://essd.copernicus.org/articles/14/4111/2022/)
spiega la combinazione tra SEVIRI e modello. Sotto le nubi del ciclone diminuisce
il vincolo satellitare; consultare le informazioni di errore/qualit? disponibili.
SST subskin e temperatura a 1 m non sono grandezze perfettamente equivalenti.

Non confondere l'etichetta generale ?orario? del prodotto
[MED Physics Reanalysis](https://documentation.marine.copernicus.eu/PUM/CMEMS-MED-PUM-006-004.pdf)
con la cadenza della sua temperatura 3D: questa ? distribuita giornalmente;
alcuni campi superficiali sono orari.

Verifica tecnica: l'asse temporale dell'aggregato HYCOM 2020 contiene tutti i
56 timestamp ogni tre ore dal 13/09 00 UTC al 19/09 21 UTC. ? stato anche
scaricato e verificato un campione di otto profili del 16 settembre, 00?21 UTC,
con temperatura e salinit?: 16.419 byte nel NetCDF locale. Il download
settimanale ha incontrato timeout; il campione effettivo ? limitato a una
giornata e una colonna, non all'intera fascia. Dettagli in
`resolution_diagnostics.json`.

L'opzione `--fetch-hycom` scarica un solo punto in mare aperto, vicino a
18,48?E / 35,48?N, con temperatura e salinit? a 22 livelli da 0 a 150 m,
ogni tre ore il 16 settembre (00?21 UTC). La richiesta usa vincoli OPeNDAP
espliciti e decodifica scale factor, offset e mancanti dai metadati sorgente.
La colonna ? salvata in `data/ianos_hycom_3hourly_probe.nc` (ignorata da Git).
Quando il campione ? presente, lo script produce anche
`hycom_subdaily_probe.png`: confronto esplorativo con 4DMED e variazione
verticale rispetto al primo timestamp HYCOM. Non ? una validazione tra
prodotti, perch? profondit?, celle e metodi di ricostruzione differiscono.

Metadati Morlenn effettivamente letti dal suo Zarr: `mld`, `N2`, rispettive
incertezze, `valid_input`, `interp_fraction`, `N2_quality_flag` e informazioni
sui profili Argo vicini. Conservare queste informazioni di qualit?. La MLD
usa un criterio equivalente a 0,2 ?C riferito a 10 m, diverso da altre
convenzioni: non confrontare direttamente MLD di definizioni diverse.

### Gestione dei salti giornalieri e analisi proposta

Per un'animazione fluida si pu? interpolare linearmente tra due campi validi,
indicando chiaramente ?interpolazione tra analisi giornaliere? e gli orari
originali. Non riempire terra o dati mancanti, non usare valori estrapolati e
non considerare i frame intermedi come misure. L'interpolazione non recupera
picchi, ritardi o cicli subgiornalieri; per medie giornaliere ? soltanto una
scelta visiva, non la ricostruzione di stati istantanei. Per l'analisi usare
sempre la cadenza nativa oppure i prodotti realmente subgiornalieri.

Conservare T e salinit? lungo tutta la colonna; stimare densit?, MLD, gradiente
termico/termoclino e N? con metodi e convenzioni dichiarati. Non ricavare una
stratificazione di densit? dalla sola temperatura. Separare il contenuto
termico integrato (J/m?) dai flussi aria-mare (W/m?). Per il confronto con
4DMED integrare su intervalli verticali comuni senza inventare il livello
0?1 m mancante.

Per ogni cella calcolare distanza dalla traccia e tempo dal passaggio pi?
vicino, poi confrontare prima/durante/dopo nella stessa colonna. Affiancare
anelli di distanza, lato destro/sinistro e sezioni trasversali alla traccia;
valutare la stabilit? del risultato cambiando le scale e mantenendo distinti
mare aperto e costa. Campionare centri ogni cinque minuti non crea altrettanti
stati oceanici indipendenti quando il campo ? giornaliero.

Un riferimento specifico ? [Brumer et al., 2026](https://doi.org/10.1029/2025JD046105):
le simulazioni accoppiate di Ianos mostrano un ruolo importante del mescolamento
alla base dello strato mescolato e una struttura oceanica calda che interrompe
la scia fredda. I [dati delle figure su Zenodo](https://doi.org/10.5281/zenodo.17856919)
sono distribuiti in un archivio da circa 38,7 GB (simulazione a 1,8 km), non
scaricato per questa diagnosi. Non sono un sostituto osservativo indipendente.

Nel campione HYCOM a 18,48?E / 35,48?N, la temperatura superficiale va da
26,599 a 26,890 ?C nel corso della giornata; a 50 m va da 17,240 a 18,694 ?C.
Sono variazioni rappresentate da un modello con assimilazione: non bastano a
stabilire quali oscillazioni siano fisiche e quali dipendano dal sistema di
analisi. I profili sono mantenuti alla frequenza nativa. Controlli del campione:
otto timestamp regolari a 3 ore, 22 livelli, temperatura e salinit? finite,
applicazione di fill value/scale factor/offset verificata su valori packed,
riapertura NetCDF e ispezione della figura.
