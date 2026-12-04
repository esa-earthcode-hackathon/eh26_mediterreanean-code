# Nota metodologica: stima del raggio utile

Trascrizione testuale del documento DOCX conservato accanto a questo file.

Stima del raggio utile per il progetto

Nota metodologica — 3 dicembre 2026

Scopo e significato del raggio

La procedura fornisce una stima operativa del raggio utile R da usare nel progetto eh26 Mediterranean-code per delimitare l’area di analisi del mare attorno alla traiettoria di un ciclone. Il disco così definito permette di campionare temperatura, salinità, clorofilla e altre variabili oceaniche in modo riproducibile, prima e dopo il passaggio del sistema.

R è una scala di lavoro per il progetto. Non rappresenta un confine osservato dell’effetto del ciclone, né garantisce che tutto il mare interno al disco abbia subito una perturbazione. La risposta reale dovrà essere valutata confrontando le anomalie oceaniche e la sensibilità alla dimensione dell’area selezionata.

RMW osservato e scelta del fattore

Il raggio dei venti massimi (RMW) è preso da Sebastianelli et al. (2026), Tabella 2, pagina 6: 44 passaggi satellitari per 10 cicloni. Il metodo ASCAT/MeRCAD ricava il RMW dalle distanze fra il centro di rotazione e l’area dei venti massimi. Si usano i valori del singolo evento e dei relativi orari UTC, senza ricavarli dalla pressione centrale.

Un riferimento per l’esplorazione di più scale radiali è Aksoy et al. (2017), sezioni 5.2–5.4. Lo studio analizza perturbazioni di temperatura superficiale e profondità dello strato rimescolato fino a 5 RMW, distinguendo le fasce 0–2 e 2–5 RMW. Si tratta di simulazioni idealizzate di uragani; il lavoro non fornisce un coefficiente universale di impatto per i medicanes.

La stima adottata è:

R(t) = k × RMW(t)

Tutte le distanze sono in chilometri. Per il progetto si usa inizialmente k = 3 e si considerano k = 2, 3, 4 e 5 nell’analisi di sensibilità. Il fattore 3 è una scelta operativa, non un parametro calibrato dai paper. L’intervallo 2–5 descrive scenari di campionamento e non un intervallo di confidenza statistico.

Procedura di calcolo e campionamento

Preparare la traccia. Usare gli orari UTC e le coordinate del centro disponibili per l’evento. Nel caso Ianos si conserva la traccia a 5 minuti in ianos.csv. La pressione può restare come metadato, ma non determina il RMW o R. Il centro del disco è quello della traccia: non viene sostituito dalle coordinate del centro MeRCAD, non riportate nella Tabella 2.

Associare i dati del paper. Selezionare le osservazioni dell’evento in sebastianelli2026_rmw.csv. Si può usare tutta la sequenza oppure filtrare le marcature di circolazione quasi simmetrica, fase matura o TLC. Queste categorie sono distinte; una marcatura assente non dimostra l’assenza fisica della caratteristica. Nella fase di sviluppo, il RMW ha più propriamente il significato di distanza dall’area dei venti massimi.

Interpolare nel tempo. Se un punto coincide con un passaggio ASCAT si usa il valore osservato. Negli altri casi si interpola linearmente fra le due osservazioni adiacenti: RMW(t) = RMW₁ + (RMW₂ − RMW₁) × (t − t₁)/(t₂ − t₁). L’interpolazione è ammessa solo se l’intervallo non supera 36 ore, soglia configurabile della procedura. Una riga esclusa dal filtro di fase interrompe l’interpolazione. Non si estrapola prima o dopo la copertura disponibile.

Calcolare e tracciare il risultato. Moltiplicare il RMW per k e conservare anche gli scenari a 2 e 5 RMW. Scrivere il metodo (observed, interpolated o missing), la fonte e gli orari delle osservazioni usate. I punti senza una stima supportata restano nel CSV con campi numerici vuoti; non sono trattati come raggio nullo.

Campionare le griglie oceaniche. Selezionare i pixel con distanza sferica dal centro minore o uguale a R. Per le griglie regolari in latitudine e longitudine, pesare le medie per cos(latitudine), escludendo i valori non finiti. La terra deve essere già mascherata nel dataset. Associare una mappa per giorno UTC e gli eventuali giorni precedenti e successivi al passaggio.

Il diradamento opzionale limita al 30% la sovrapposizione rispetto all’area del cerchio minore, confrontando di default solo i punti della stessa giornata UTC. Questo conserva l’esposizione ripetuta nei giorni successivi. La riduzione della sovrapposizione non dimostra l’indipendenza statistica dei campioni.

Per confrontare i fattori 2, 3, 4 e 5 si mantengono gli stessi centri e gli stessi tempi, evitando un nuovo diradamento per ogni fattore. Una media su un disco 0–5 RMW non equivale alla media nell’anello 2–5 RMW.

Applicazione alla traccia di Ianos

I tre passaggi satellitari di Ianos riportati da Sebastianelli et al. (2026, Tabella 2) determinano i seguenti raggi. Le cifre indicano i valori tabulati e i loro multipli, non la precisione fisica della stima.

| Data e ora UTC | RMW(km) | 2 RMW(km) | R = 3 RMW(km) | 5 RMW(km) |
| --- | --- | --- | --- | --- |
| 16/09/2020 08:13 | 78,07 | 156,14 | 234,21 | 390,35 |
| 16/09/2020 20:20 | 74,50 | 149,00 | 223,50 | 372,50 |
| 17/09/2020 19:12 | 56,16 | 112,32 | 168,48 | 280,80 |

La traccia a 5 minuti conserva i 1103 punti originali del 14–18 settembre 2020. Sono valorizzati 420 punti (1 osservato e 419 interpolati), dal 16 settembre alle 08:15 al 17 settembre alle 19:10 UTC; 683 sono marcati missing. Orari e coordinate restano invariati.

Nel CSV, rmw_km e R_km contengono RMW e raggio utile; rmw_factor registra k. R_2rmw_km e R_5rmw_km riportano gli scenari. Le altre colonne documentano fonte, metodo, orari di riferimento e impostazioni. Nel matchup, R_km corrisponde a radius_km.

Verifiche e uso nel progetto

I 44 RMW e gli orari sono stati confrontati con il PDF, e le marcature di fase controllate visivamente. Dodici test verificano calcolo, lacune, UTC, conservazione del CSV, diradamento e selezione dei pixel. Il notebook è stato eseguito. Questi controlli verificano l’implementazione, non il raggio fisico della risposta oceanica.

Prima di interpretare i risultati, confrontare le anomalie ottenute con più fattori k e valutare durata della forzante, velocità del ciclone, stratificazione e influenza della costa. La forma circolare e il centro della traccia sono approssimazioni. Per il progetto, descrivere quindi R come “raggio utile stimato per il campionamento oceanico”.

I file sono in final_notebooks/ianos_support. README_rmw.md documenta le opzioni; start.ipynb mostra il caso Ianos; update_ianos_radii.py --factor 3 rigenera le colonne del CSV. Il CSV delle osservazioni rende il calcolo riproducibile senza accedere al PDF.

Riferimenti

Sebastianelli, S., D’Adderio, L. P., Sanò, P., Casella, D. e Panegrossi, G. (2026). Near-surface wind field characterization of medicanes using satellite observations. Atmospheric Research, 334, 108734.

Aksoy, A., Zhang, J. A., Klotz, B. W., Uhlhorn, E. W. e Cione, J. J. (2017). Axisymmetric initialization of the atmosphere and ocean for idealized coupled hurricane simulations. JAMES, 9, 2672–2695.
