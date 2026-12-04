"""Build the portable narrative notebook using only Python's standard library."""
from pathlib import Path
import json
import xml.etree.ElementTree as ET
import zipfile

BASE=Path(__file__).resolve().parent


def build():
    # Keep the authored DOCX byte-for-byte; add searchable Markdown alongside it.
    ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(BASE/"Procedura_stima_raggio_utile.docx") as doc:
        tree=ET.fromstring(doc.read("word/document.xml"))
    paragraphs=[]
    def text_of(node):
        return "".join(child.text or "" for child in node.findall(".//w:t",ns))
    for node in tree.find("w:body",ns):
        if node.tag.endswith("}p"):
            text=text_of(node)
            if text.strip():paragraphs.append(text)
        elif node.tag.endswith("}tbl"):
            rows=[[text_of(cell).replace("|","\\|") for cell in row.findall("w:tc",ns)]
                  for row in node.findall("w:tr",ns)]
            if rows:
                lines=["| "+" | ".join(rows[0])+" |", "| "+" | ".join(["---"]*len(rows[0]))+" |"]
                lines.extend("| "+" | ".join(row)+" |" for row in rows[1:])
                paragraphs.append("\n".join(lines))
    method="\n\n".join(paragraphs)
    method=method.replace("contributor_folders/daniele","final_notebooks/ianos_support").replace("daniele/ianos.csv","ianos.csv")
    method="# Nota metodologica: stima del raggio utile\n\nTrascrizione testuale del documento DOCX conservato accanto a questo file.\n\n"+method+"\n"
    (BASE/"Procedura_stima_raggio_utile.md").write_text(method,encoding="utf-8")

    cells=[]
    def md(text):cells.append({"cell_type":"markdown","metadata":{},"source":text.strip().splitlines(True)})
    def code(text):cells.append({"cell_type":"code","metadata":{},"source":text.strip().splitlines(True),"execution_count":None,"outputs":[]})

    md("""
# Ianos: tracce, fascia oceanica, RMW e anomalie di temperatura 4DMED

**ESA EarthCODE hackathon — contributo di Daniele, consolidato il 4 dicembre 2026.**

Questo notebook riunisce il lavoro conservato in `ianos_support/`: funzioni, dati
essenziali, analisi esplorative, documentazione e risultati. La cartella di lavoro
originaria può essere rimossa senza interrompere gli import. Il notebook va
distribuito **insieme alla cartella `ianos_support`**.

In modalità consultazione mostra i risultati già salvati senza scaricare il mare.
Impostando `REBUILD = True` rigenera le analisi e i prodotti delle sezioni seguenti;
`REBUILD_LEGACY` include le versioni storiche dei video. L'intero flusso è disponibile
anche da terminale: `python final_notebooks/ianos_support/reproduce.py --all`.

1. Ambiente e integrità degli input conservati.
2. Traccia Demetra e CL7, fascia di 200 km, RMW osservati e diradamento.
3. Download 4DMED, temperatura e stima del calore, profili verticali.
4. Risoluzione, singola giornata, aggregazione 12/20 km e supporto temporale.
5. Video storici, video finali di Ianos e controllo nel mese precedente, GIF.
6. Documenti, inventario della migrazione e verifiche.
""")
    md("""
## Ambiente

Python **3.12+**; FFmpeg e ffprobe sul `PATH`. Le versioni effettivamente usate sono
registrate in `ianos_support/ocean_examples/reproduction_environment.json`.
Installare nel kernel selezionato, se necessario:

```python
%pip install numpy pandas xarray zarr "dask[array]" fsspec aiohttp requests h5netcdf h5py matplotlib cartopy shapely pyproj scipy pillow pyarrow ipykernel
```

Non sono richiesti file requirements né l'ambiente locale originale. Il primo
download 4DMED richiede rete e circa 1–2 GB di RAM: i chunk sorgente comprendono
sette giorni e l'intero dominio, anche se si conservano soltanto i ritagli richiesti.
Cartopy scarica automaticamente i dati Natural Earth. Le cache NetCDF, gli ambienti,
i log e le immagini dei singoli frame restano esclusi da Git.
""")
    code("""
from pathlib import Path
import sys, json, hashlib
from IPython.display import display, Markdown, HTML, Image

# Funziona dalla radice del repo, da final_notebooks e dalle sue sottocartelle.
SUPPORT = next(q.resolve() for p in (Path.cwd(), *Path.cwd().parents)
               for q in (p / "ianos_support", p / "final_notebooks" / "ianos_support", p)
               if (q / "migration_manifest.json").exists() and (q / "reproduce.py").exists())
sys.path.insert(0, str(SUPPORT))
import reproduce

REBUILD = False        # True: scarica gli input marini mancanti e rigenera i prodotti.
REBUILD_LEGACY = True  # Include i video intermedi e i layout precedenti.

def rebuild(stage, legacy=False):
    if REBUILD and (not legacy or REBUILD_LEGACY):
        reproduce.run(stage)
    else:
        print(f"{stage}: consultazione dei risultati conservati")

def figure(name, width=1000):
    display(Image(filename=str(SUPPORT / name), width=width))

def table(name, **kwargs):
    import pandas as pd
    result = pd.read_csv(SUPPORT / name, **kwargs)
    display(result)
    return result

def movie(stem):
    # URL relativo alla posizione del notebook, indipendente dal cwd del kernel.
    path = f"ianos_support/ocean_examples/{stem}.mp4"
    display(HTML(f'<video width="960" controls loop preload="none" src="{path}"></video>'))
    display(Markdown(f"[Apri/scarica il video]({path})"))

def gif(stem):
    path = f"ianos_support/ocean_examples/{stem}.gif"
    display(HTML(f'<img width="960" src="{path}" alt="Animated temperature anomaly"/>'))
    display(Markdown(f"[Apri/scarica la GIF]({path})"))

display(reproduce.preflight())
""")
    md("""
## Input e provenienza

Sono conservati esattamente **`ianos.csv`**, **`ianos_CL7_full_track.csv`** e
**`sebastianelli2026_rmw.csv`**, con hash nell'inventario. I primi due sono gli input
effettivamente usati per i video. La CL7 è preservata anche se esiste un download
pubblico, per non perdere la selezione geografica e le colonne originali.

Demetra contiene 1.103 osservazioni consecutive ogni cinque minuti. CL7 contiene
189 punti sulle ore intere, dal 12 al 20 settembre. Il [parquet pubblico Ifremer](https://data-cersat.ifremer.fr/data/storms/medicanes/tracks/climatology/medicanes_cl7.parquet)
ha invece 206 punti orari continui per `track00001702`: il filtro latitudine ≥30°N
spiega i 17 punti esclusi e i due salti di 6 e 13 ore. I video preservano la copia
approvata; non si inventano posizioni nei salti.

I 44 RMW di dieci eventi sono la trascrizione di Sebastianelli et al., Tabella 2;
non vengono dedotti dalla pressione. Il PDF pubblicato è reperibile via
[DOI](https://doi.org/10.1016/j.atmosres.2025.108734) e non serve al calcolo.
""")
    code("""
import pandas as pd
main = pd.read_csv(SUPPORT / "ianos.csv", parse_dates=["datetime_utc"])
cl7 = pd.read_csv(SUPPORT / "ianos_CL7_full_track.csv", parse_dates=["time"])
assert len(main) == 1103 and len(cl7) == 189
assert main.datetime_utc.diff().dropna().eq(pd.Timedelta(minutes=5)).all()
assert cl7.time.dt.minute.eq(0).all() and cl7.time.dt.second.eq(0).all()
display(main.head())
display(cl7.head())
display(json.loads((SUPPORT / "ocean_examples/track_timing_audit.json").read_text()))
""")
    md("""
## Fascia geodetica di 200 km

`track_buffer.py` unisce i dischi di raggio 200 km intorno ai centri della traccia.
Campiona il contorno a un passo vicino alla distanza geodetica media fra osservazioni
consecutive: circa 2,892 km in questo caso. Produce CSV, GeoJSON e statistiche;
`plot_ianos_buffer.py` aggiunge il contesto geografico con terraferma visibile.
La fascia è un'area di selezione, non una misura osservata dell'impatto del ciclone.

[Formato e API](ianos_support/README_buffer.md).
""")
    code("""
rebuild("buffer")
figure("ianos_buffer_200km.png")
display(json.loads((SUPPORT / "ianos_buffer_200km.metadata.json").read_text()))
# API riutilizzabile per altri CSV con datetime_utc, longitude, latitude:
from track_buffer import generate_buffer_points
help(generate_buffer_points)
""")
    md("""
## RMW osservato e raggio utile per il progetto

Si usa `R(t) = k × RMW(t)`, con `k=3` modificabile e scenari 2–5 RMW.
Il codice scientifico interpola soltanto fra osservazioni adiacenti entro 36 ore,
senza estrapolare; i punti non supportati restano mancanti. Il diradamento limita
la sovrapposizione al 30% fra dischi della stessa giornata, conservando l'esposizione
nei giorni successivi. Non dimostra indipendenza statistica.

Le vecchie **fasce grafiche** 1/2/3 RMW usavano invece l'estensione costante del valore
osservato più vicino, scelta esplicitamente autorizzata per la visualizzazione.
Questa estensione non modifica la politica del matchup. I video finali non hanno
fasce RMW. Un RMW di circa 75 km non è automaticamente il raggio dell'occhio.

[Metodo e API](ianos_support/README_rmw.md), [notebook originale adattato](ianos_support/start.ipynb).
""")
    code("""
rebuild("rmw")
from medicane_rmw import load_sebastianelli_rmw, attach_sebastianelli_rmw, medicane_radius
observations = load_sebastianelli_rmw("Ianos")
display(observations)
figure("rmw_estimates/ianos_rmw_radius.png")
daily = table("rmw_estimates/ianos_daily.csv")
""")
    md("""
## 4DMED: download e primi esempi

Si usa esclusivamente il [Zarr fisico 4DMED dell'hackathon](https://s3.waw4-1.cloudferro.com/EarthCODE/OSCAssets/ocean_datasets/tsgeo150.zarr/),
variabile `to`, temperatura in °C, un campo al giorno con timestamp nominale alle
12 UTC, griglia circa 1/24° e 20 livelli nativi da 1 a 153 m. I metadati descrittivi
della sorgente presentano discrepanze già annotate nel README: le coordinate
effettive prevalgono sulla descrizione generica. Il timestamp nominale non dimostra
l'ora o la durata di acquisizione.

Lo stadio `download` ottiene i quattro ritagli necessari, inclusi quelli storici.
La CL7 conservata viene usata senza rete; `fetch_video_inputs.py --refresh-cl7`
permette un confronto esplicito con la sorgente Ifremer. Nessun NetCDF viene versionato.
""")
    code("""
rebuild("download")
rebuild("static")
figure("ocean_examples/temperature_maps.png")
figure("ocean_examples/temperature_profiles.png")
figure("ocean_examples/heat_content.png")
summary = table("ocean_examples/regional_summary.csv")
""")
    md("""
Il calore è una **stima derivata**, non una variabile nativa: integrazione verticale
di `ρ cp (T − 0 °C)`, con ρ=1025 kg/m³ e cp=3990 J/(kg K), negli strati 1–50 e
50–150 m. Le differenze sono in MJ/m², non flussi in W/m². Maschera comune e pesi
cos(latitudine) rendono confrontabili le medie dei primi esempi statici.
Queste medie non sono usate nei video finali, che mantengono le singole celle e profondità.

[Notebook esplorativo adattato](ianos_support/ocean_examples/explore_4dmed.ipynb),
[provenienza e dettagli](ianos_support/ocean_examples/README.md).
""")
    md("""
## Limite giornaliero e struttura verticale

La risoluzione temporale marina rimane giornaliera anche quando la traccia è a
cinque minuti. Si confrontano spostamento del ciclone in 24 ore, distribuzioni
spaziali dei profili e differenze alle profondità native. Un'interpolazione temporale
può rendere continua la visualizzazione ma non recupera osservazioni subgiornaliere.
La precedente verifica esplorativa di HYCOM è conservata nella documentazione;
non viene scaricata né usata dal flusso attuale, limitato a 4DMED.
""")
    code("""
rebuild("resolution")
figure("ocean_examples/vertical_spatial_diagnostics.png")
resolution = json.loads((SUPPORT / "ocean_examples/resolution_diagnostics.json").read_text())
display(resolution["track"])
""")
    md("""
## Prova su una singola giornata

Il confronto usa il 17 settembre, i campi giornalieri adiacenti e tempi intermedi
fra gli aggiornamenti. Tiene distinte la variazione temporale di una **colonna fissa**
e il campionamento di colonne diverse lungo la traiettoria. La prova non media
l'intera durata del medicane e non pretende di determinare l'evoluzione subgiornaliera.
""")
    code("""
rebuild("single-day")
figure("ocean_examples/single_day_4dmed_2020-09-17.png")
""")
    md("""
## Quanta informazione si perde aggregando nello spazio?

Si confrontano celle native e tasselli in proiezione equivalente locale, con lati
8–100 km e quattro origini della griglia. Celle marine scollegate dalla terra
restano componenti separate. Il **lato del tassello non è un raggio**. La scelta
20 km oppure 12 km dipende dalle tolleranze di RMSE e dalla frazione di variabilità
preservata in questo solo caso di 24 ore; non è una scala universale del medicane.
Si conserva anche la struttura verticale, senza assumere che la superficie basti.
""")
    code("""
rebuild("aggregation")
figure("ocean_examples/spatial_aggregation_comparison.png")
figure("ocean_examples/spatial_aggregation_comparison_12km.png")
for name in ["spatial_aggregation_results.json", "spatial_aggregation_results_12km.json"]:
    result = json.loads((SUPPORT / "ocean_examples" / name).read_text())
    display({k: result[k] for k in ["selected_side_km", "tolerances", "day_net_displacement_km", "selection_passed"]})
""")
    md("""
## Campionare lungo la traccia e gestire il supporto temporale ignoto

Campionare la cella in cui si trova il centro in ciascun istante è diverso dal fare
la media spaziale di posizioni successive. L'interpolazione fra due campi alla
stessa posizione non costituisce un nuovo dato; l'aggregazione 12/20 km è un'operazione
separata. Le finestre di 24 ore traslate di −12/0/+12 ore sono scenari di supporto
temporale ignoto, non intervalli di confidenza. Anche la posizione media del ciclone
descrive un'estensione spaziale che deve essere valutata.
Questa analisi resta esplorativa e non viene applicata ai video finali.
""")
    code("""
rebuild("along-track")
rebuild("time-support")
figure("ocean_examples/along_track_12km_20km.png")
figure("ocean_examples/daily_track_support.png")
""")
    md("""
## Controllo geometrico del RMW

Un disco istantaneo di circa 75 km è molto più piccolo dell'unione dei dischi
lungo l'intera traiettoria. Il confronto quantifica questa differenza e conserva
le tre fasce complessive geodetiche, le osservazioni e l'interpolazione usata
soltanto per le vecchie sovrapposizioni grafiche.
""")
    code("""
rebuild("geometry")
figure("ocean_examples/rmw_geometry_check.png")
""")
    md("""
## Video intermedi: fascia di 200 km, livelli nativi e ΔT

Sono preservati e rigenerabili: il primo video T/calore, i primi quattro livelli
1/3/5/7 m, sei livelli consecutivi e sei livelli con stride 2. Le due formule sono
`T(t) − T(t−24 h)` e `T(t) − T(iniziale)`. I campi di questi video storici sono
limitati alla fascia di 200 km; la durata è 12 s a 24 fps. Le versioni finali sotto
usano invece l'intero crop e 18 s. I relativi manifest conservano le differenze.
""")
    code("""
rebuild("legacy-videos", legacy=True)
legacy_stems = ["ianos_4dmed_evolution", "ianos_4dmed_evolution_first_four_depths",
                "ianos_4dmed_evolution_delta_daily_six_depths", "ianos_4dmed_evolution_delta_initial_six_depths",
                "ianos_4dmed_evolution_delta_daily_six_depths_stride2_en", "ianos_4dmed_evolution_delta_initial_six_depths_stride2_en"]
display(Markdown("\\n".join(f"- [{name}](ianos_support/ocean_examples/{name}.mp4)" for name in legacy_stems)))
""")
    md("""
## Versioni storiche con fasce 1/2/3 RMW

Questi due video avevano la CL7 nera anche nel periodo Demetra e nessun orologio.
Il codice storico era stato modificato durante lo sviluppo: un riproduttore dedicato
ricostruisce ora questi layout dai manifest e dalle tabelle dei frame conservati in
`provenance/`, usando gli stessi campi 4DMED e le geometrie RMW. Non cambia la
configurazione dei video finali. I byte di codifica possono variare con FFmpeg e
Matplotlib; non si promette identità binaria dei filmati ricostruiti.
""")
    code("""
rebuild("rmw-videos", legacy=True)
for mode in ["daily", "initial"]:
    movie(f"ianos_cl7_delta_{mode}_rmw_stride2_en")
""")
    md("""
## Video finali Ianos: Temperature anomaly

Sei livelli **1, 5, 10, 16, 22, 37 m**, senza media verticale o spaziale. Crop
11,8–25,8°E e 30,1–41,3°N; tutti i valori marini disponibili sono colorati.
Nessuna fascia RMW. Scala fissa **±3,5 °C** in entrambi i video, con saturazione
soltanto grafica dei valori esterni. “Anomaly” indica qui una differenza dal campo
precedente o iniziale, non un'anomalia climatologica.

CL7 nera prima e dopo Demetra, rossa nel periodo Demetra. Il dot e l'orologio
coincidono con una reale osservazione attiva: ore intere per CL7 e multipli di cinque
minuti per Demetra. Il campo marino è l'ultimo nominale non successivo a quell'istante.
Per il riferimento iniziale si mantiene **14 settembre 2020, 12 UTC**, anche
estendendo il video ai giorni CL7 precedenti e successivi.

**18 s, 24 fps, 432 frame, 1920×1080**. GIF: **18 s, 216 frame, 1280×720,
12 fps medi**, ritardi 80/90 ms, loop infinito. Le GIF sono copie visive per
presentazioni; gli hash dei video sorgente sono nei manifest.
""")
    code("""
rebuild("ianos-videos")
movie("ianos_cl7_temperature_anomaly_daily_stride2_en")
movie("ianos_cl7_temperature_anomaly_initial_stride2_en")
""")
    md("""
## Mese precedente: controllo temporale

Il mese va dal **12 agosto 2020 alle 05 UTC al 12 settembre alle 05 UTC escluso**.
Stesso crop, profondità e scala ΔT; nessuna traccia o marcatore. La versione giornaliera
usa il titolo e l'orologio aggiornati. Non esiste una traccia in questo controllo:
l'orologio mostra quindi il timestamp nominale del campo marino, sempre alle 12 UTC.
Il campo iniziale visibile precede l'inizio della finestra secondo la convenzione
dell'ultimo campo disponibile. Il mese è un riferimento descrittivo; non è stata
verificata l'assenza di altri fenomeni meteorologici.

Si conserva anche il video storico a riferimento iniziale del mese, col suo layout
precedente senza orologio. Entrambi durano 18 secondi.
""")
    code("""
rebuild("reference-video")
rebuild("reference-initial", legacy=True)
movie("reference_month_pre_ianos_delta_daily_stride2_en")
display(Markdown("[Controllo storico a riferimento iniziale](ianos_support/ocean_examples/reference_month_pre_ianos_delta_initial_stride2_en.mp4)"))
""")
    code("""
rebuild("gifs")
for stem in ["ianos_cl7_temperature_anomaly_daily_stride2_en", "ianos_cl7_temperature_anomaly_initial_stride2_en", "reference_month_pre_ianos_delta_daily_stride2_en"]:
    gif(stem)
""")
    md("""
## Inventario dei prodotti multimediali

Le tabelle dei frame sono metadati CSV, non le immagini dei singoli frame.
Le immagini temporanee non sono versionate. Questa tabella legge i prodotti
presenti nella copia autonoma.
""")
    code("""
media = pd.DataFrame([{"file": p.name, "MB": round(p.stat().st_size/1e6, 3)}
                      for p in sorted((SUPPORT / "ocean_examples").iterdir())
                      if p.suffix in {".mp4", ".gif"}])
display(media)
""")
    md("""
## Verifiche e integrità

I test scientifici originali sono copiati con gli script. Si possono eseguire
indipendentemente dalle celle di consultazione, anche senza scaricare 4DMED:
`reproduce.run("tests")`. La rigenerazione completa li esegue alla fine.
Gli hash degli input sono controllati prima e dopo ogni stadio; gli script di
aggiornamento delle colonne derivate sono conservati ma non applicati automaticamente
alla copia delle tracce, per preservare gli input effettivi dei video.
""")
    code("""
rebuild("timing-audit")
rebuild("tests")
display(reproduce.verify_inputs())
migration = json.loads((SUPPORT / "migration_manifest.json").read_text())
display(migration["exclusions"])
display(pd.DataFrame([{k: row[k] for k in ["path", "role", "reproduction_stage"]}
                      for row in migration["files"] if row["role"] == "output_or_provenance"]))
if (SUPPORT / "validation_report.json").exists():
    display(json.loads((SUPPORT / "validation_report.json").read_text()))
""")
    md("""
## Documenti e codice conservati

- [README del pacchetto e istruzioni di riproduzione](ianos_support/README.md).
- [Funzione fascia 200 km](ianos_support/README_buffer.md).
- [RMW e matchup sulle griglie](ianos_support/README_rmw.md).
- [Analisi 4DMED e cronologia dei video](ianos_support/ocean_examples/README.md).
- [Nota metodologica originale Word](ianos_support/Procedura_stima_raggio_utile.docx)
  e [copia testuale Markdown](ianos_support/Procedura_stima_raggio_utile.md).
- [Notebook RMW adattato](ianos_support/start.ipynb) e
  [notebook esplorativo 4DMED adattato](ianos_support/ocean_examples/explore_4dmed.ipynb).
- [Inventario e hash della migrazione](ianos_support/migration_manifest.json).
- [Esito delle verifiche di riproduzione](ianos_support/validation_report.json).

Le copie locali di `hurricane_track_matchup.py` e `hurricane_profile_plots.py`
sono incluse: il pacchetto non importa file dalle cartelle di altri contributor.
La migrazione non cancella la cartella originaria né modifica i loro file.

La nota metodologica originale è riportata anche sotto, per non perdere il contesto
del raggio utile. Descrive lo studio RMW; le scelte dei video finali sono quelle
specificate nelle sezioni precedenti.
""")
    md(method)
    nb={"cells":cells,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},
                                   "language_info":{"name":"python","version":"3.12.12"}},"nbformat":4,"nbformat_minor":5}
    for i,cell in enumerate(cells):cell["id"]=f"ianos-{i:02d}"
    path=BASE.parent/"ianos_workflow.ipynb"
    path.write_text(json.dumps(nb,ensure_ascii=False,indent=1)+"\n",encoding="utf-8")
    print(f"Created {path.name}: {len(cells)} cells")


if __name__=="__main__":
    build()
