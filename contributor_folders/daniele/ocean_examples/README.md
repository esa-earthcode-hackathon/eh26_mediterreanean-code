# 4DMED-SEA: temperatura e stima del contenuto di calore intorno a Ianos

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
.\contributor_folders\daniele\ocean_examples\.venv\Scripts\python.exe contributor_folders/daniele/ocean_examples/animate_ianos.py --offline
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
.\contributor_folders\daniele\ocean_examples\.venv\Scripts\python.exe contributor_folders/daniele/ocean_examples/download_and_plot.py --offline
```

`--offline` riusa il NetCDF locale e impedisce il download del dataset. Cartopy
usa le coste Natural Earth già nella cache; su un nuovo computer può doverle
scaricare una volta. Per ricreare l'ambiente altrove:

```console
python -m venv contributor_folders/daniele/ocean_examples/.venv
```

Quindi attivarlo e installare:

```console
python -m pip install "xarray>=2025.1" "zarr>=3,<4" "dask[array]" fsspec aiohttp requests h5netcdf h5py scipy numpy matplotlib cartopy shapely
python contributor_folders/daniele/ocean_examples/download_and_plot.py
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

folder = Path("contributor_folders/daniele/ocean_examples")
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
