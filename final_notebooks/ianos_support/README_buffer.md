# Fascia di 200 km intorno alla traccia di un medicane

`track_buffer.py` legge un CSV di centri osservati e restituisce i punti che
delimitano l'unione delle aree entro **200 km di raggio da ciascun centro**.
Il raggio e il passo di campionamento sono configurabili. Le coordinate sono
longitudine e latitudine WGS84 (`EPSG:4326`), espresse in gradi decimali.

## Risultato già generato per Ianos

Sorgente: `ianos.csv`, dal 14 settembre 2020 alle 23:50 UTC al 18 settembre
2020 alle 19:40 UTC.

| Grandezza | Valore |
| --- | ---: |
| Osservazioni della traccia | 1.103 |
| Posizioni distinte | 494 |
| Raggio | 200 km |
| Distanza media tra osservazioni consecutive | 2,892308 km |
| Punti restituiti sul contorno | 1.099 |
| Passo lungo il contorno | 2,892180 km |
| Perimetro complessivo | 3.178,506 km |
| Aree connesse / buchi | 1 / 0 |

File disponibili in questa cartella:

- [ianos_buffer_200km.csv](ianos_buffer_200km.csv): punti ordinati sul contorno.
- [ianos_buffer_200km.geojson](ianos_buffer_200km.geojson): area delimitata, con
  contorno più dettagliato, da usare come filtro spaziale o aprire in QGIS.
- [ianos_buffer_200km.metadata.json](ianos_buffer_200km.metadata.json): parametri,
  intervallo temporale e statistiche di ciascun contorno.
- [ianos_buffer_200km.png](ianos_buffer_200km.png): mappa panoramica della traccia e
  della fascia con coste e terraferma del Mediterraneo.

![Traccia Ianos e fascia di 200 km](ianos_buffer_200km.png)

Per rigenerare la figura con il contesto geografico:

```console
python -m pip install "pyproj>=3.6,<4" "shapely>=2.0,<3" "matplotlib>=3.7,<4" "cartopy>=0.22,<0.24"
python final_notebooks/ianos_support/plot_ianos_buffer.py
```

La mappa usa Cartopy e i dati Natural Earth alla scala 1:50 milioni, scaricati
automaticamente e conservati nella cache di Cartopy alla prima esecuzione
(serve una connessione internet). La terraferma rimane visibile anche sotto
la fascia semitrasparente. Il nuovo grafico sovrascrive il PNG precedente.
Fonte cartografica: [Natural Earth tramite Cartopy](https://cartopy.readthedocs.io/stable/reference/generated/cartopy.feature.NaturalEarthFeature.html).

## Installazione ed esecuzione

Richiede Python 3.9 o successivo. Eseguire i comandi **dalla radice del repository**.
Per installare nell'ambiente Python attivo:

```console
python -m pip install "pyproj>=3.6,<4" "shapely>=2.0,<3"
python final_notebooks/ianos_support/track_buffer.py final_notebooks/ianos_support/ianos.csv
```

Nel workspace è già disponibile un ambiente locale `.venv` con le dipendenze.
In PowerShell si può eseguire direttamente:

```powershell
.\.venv\Scripts\python.exe final_notebooks/ianos_support/track_buffer.py final_notebooks/ianos_support/ianos.csv
```

Il comando genera i tre file CSV, GeoJSON e JSON elencati sopra. Le esecuzioni
successive sovrascrivono gli output omonimi; il CSV di input viene preservato.
Per scegliere passo e destinazione:

```console
python final_notebooks/ianos_support/track_buffer.py final_notebooks/ianos_support/ianos.csv --radius-km 200 --spacing-km 3 --output final_notebooks/ianos_support/output/ianos_3km.csv
```

## Formato del CSV di input

Separatore virgola, decimali con il punto, intestazioni obbligatorie:

```csv
datetime_utc,longitude,latitude
2020-09-14T23:50:00Z,16.4,32.4
2020-09-14T23:55:00Z,16.44,32.47
2020-09-15T00:00:00Z,16.47,32.47
```

Le colonne aggiuntive sono ignorate. I timestamp devono essere ISO 8601 con `Z`
o un offset esplicito, poi vengono convertiti in UTC. Le righe vengono ordinate
per tempo; a parità di timestamp si conserva l'ordine del file. Valori mancanti,
coordinate non finite o fuori intervallo e date non valide causano un errore
con il numero di riga. L'input originale non viene modificato.

## Uso della funzione in Python o in un notebook

Avviare Python o il notebook dalla radice del repository:

```python
from final_notebooks.ianos_support.track_buffer import generate_buffer_points

points = generate_buffer_points(
    "final_notebooks/ianos_support/ianos.csv",
    radius_km=200,
    spacing_km=None,  # usa la distanza media tra osservazioni consecutive
)

print(len(points))
print(points[0])
lon_lat = [(p["longitude"], p["latitude"]) for p in points]
```

La funzione restituisce una `list[dict]` e non scrive file. Ogni dizionario
ha gli stessi campi del CSV prodotto dalla riga di comando:

| Campo | Significato |
| --- | --- |
| `polygon_id` | Area connessa, numerata da 0 |
| `ring_id` | Contorno nell'area: 0 esterno, successivi eventuali buchi |
| `point_id` | Ordine del punto lungo quel contorno, a partire da 0 |
| `is_hole` | 0 per il contorno esterno, 1 per un buco |
| `longitude` | Longitudine WGS84 in gradi |
| `latitude` | Latitudine WGS84 in gradi |

Per disegnare o ricostruire un contorno, raggruppare per
`(polygon_id, ring_id)`, ordinare per `point_id` e aggiungere in fondo il primo
punto. Il CSV non ripete il punto iniziale. Non collegare contorni di gruppi
diversi. Nel GeoJSON i contorni sono già chiusi e i buchi sono già rappresentati.

## Metodo e precisione

1. Ordina le osservazioni per timestamp e misura le distanze geodetiche WGS84
   tra coppie consecutive con `pyproj.Geod.inv`.
2. Usa la media aritmetica di tutte queste distanze, **inclusi gli spostamenti
   nulli**, come passo obiettivo. Non è la distanza media fra tutte le coppie
   possibili, né un passo temporale. `spacing_km` permette di sostituirla.
3. Costruisce un disco per ogni posizione distinta: 720 vertici calcolati con
   `pyproj.Geod.fwd`, tutti alla distanza richiesta dal centro. Shapely unisce
   questi poligoni; non viene applicato un buffer in gradi. Le posizioni ripetute
   sono eliminate solo in questa fase geometrica.
4. Misura il perimetro di ogni contorno e lo campiona a intervalli regolari.
   Usa `N = max(16, ceil(perimetro / passo_obiettivo))`, così la chiusura ha lo
   stesso passo degli altri intervalli. Ogni contorno può avere un passo
   leggermente diverso. La distanza diretta fra due campioni può essere più
   corta del percorso lungo un angolo del contorno.

I dischi sono approssimati mediante segmenti fra vertici. Nel risultato Ianos
ogni campione dista dal **centro osservato più vicino** tra 199,998090 e 200 km:
lo scarto massimo misurato è circa 1,91 m. Le distanze dirette fra campioni
consecutivi sono fra 2,728 e 2,892 km, con media 2,891 km.
Queste misure descrivono questo input, non una garanzia per qualsiasi traccia.

Il GeoJSON conserva i vertici dettagliati dell'unione, indipendentemente dal
passo scelto per il CSV. Ricostruire un poligono dai soli punti del CSV introduce
un'ulteriore approssimazione: per il filtro spaziale usare preferibilmente il
GeoJSON. La geometria opera su coordinate geografiche per la sola topologia;
le distanze e il raggio si calcolano sull'ellissoide WGS84.

Riferimenti tecnici: [pyproj Geod](https://pyproj4.github.io/pyproj/stable/api/geod.html)
e [operazioni di unione Shapely](https://shapely.readthedocs.io/en/stable/set_operations.html).

## Uso per costruire il dataset marino

La fascia è l'**area complessiva nel tempo** raggiunta dai dischi dei centri
osservati. Non interpola il moto fra osservazioni: due gruppi di punti molto
lontani possono produrre aree separate. Il bordo non rappresenta una misura
dell'effettiva intensità o dell'impatto fisico del medicane.

Per estrarre dati del mare, usare il GeoJSON come area di interesse, selezionare
l'intervallo temporale desiderato e applicare la maschera mare/terra del dataset.
La funzione non rimuove la terraferma e non scarica dati oceanografici.
I campioni restituiti sono **sul contorno**, non una griglia che riempie l'area.
Per associare dati al centro del medicane a ogni istante servirà invece un
filtro spazio-temporale per ciascun timestamp: questo output non assegna un
orario ai punti del contorno complessivo.

## Casi particolari e verifiche

- Traccia con un solo punto o completamente ferma: specificare `spacing_km`.
- Raggio supportato: maggiore di 0 e fino a 1.000 km; passo finito e positivo.
- Implementazione per tracce regionali: centri fra -80 e 80 gradi di latitudine,
  senza attraversamento dei poli o dell'antimeridiano. Questi casi non supportati
  vengono rifiutati esplicitamente.
- Un passo estremamente piccolo può produrre molti punti; è possibile fissare
  `--spacing-km` secondo la risoluzione del dataset marino.

I test verificano raggio e uniformità del campionamento, ordinamento temporale,
posizioni ripetute, aree separate, buchi, input non validi, antimeridiano e
copertura della traccia Ianos:

```console
python -m unittest discover -s final_notebooks/ianos_support -v
```

Verifica eseguita: **8 test superati**, con Python 3.9.12, pyproj 3.6.1 e Shapely 2.0.7.
