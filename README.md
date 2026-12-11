# EarthCODE Hackathon Project eh26-Mediterranean-code

## Folder Structure

* `final_notebooks` When the team develops shared final notebooks, they can be shared here
* `figures` Figures created along the way and used for the presentation are stored here.
* `outputs` Folder where the final notebook is saving results and figures. 
* `data` Shared dataset can be shared here. Here we added low resolution (1h) and high resolution (5min) track points of Ianos as csv.  

*DISCLAIMER*: A good part of the code was made using AI tools which provided a python code that we checked for accuracy and scientific validity.

## Air-sea interactions of extreme events in Mediterranean Sea
## One-line Description
Investigating how the Medicane Ianos affects the physical and biological structure of the Mediterranean upper ocean. 

## Collaborators

| Name                | Role                | Affiliations                |
|---------------------|---------------------|-----------------------------|
| Martin Cornille     | Lead of the project / Deep Ocean Dynamics | ESA, Earth System Science Hub
| Daniele D'armiento  | Medicanes / Atmosphere | CNR-ISAC |
| Chiara Vallortigara | Medicanes / Ocean Dynamics | University of Trieste and Italian National Institute of Oceanography and Geophysics (OGS) |
| Christian Marchese  | Phytoplankton Dynamics / Biophysical Interactions| CNR-ISMAR |
| Julius Pfingsten    | IT / Data Science| Sapienza University of Rome |


## Context
The project aims to investigate the impact of Mediterranean tropical-like cyclones (Medicanes) on the physical and biological structure of the upper ocean using Python and datacubes developed within the ESA-funded 4DMED-Sea project. Medicane Ianos, which affected the central Mediterranean Sea, is selected as a case study.  
High-resolution cyclone trajectory data, including longitude, latitude, atmospheric pressure, and timestamps at 5-minute intervals, will be mapped onto the 4DMED-Sea spatial grid to extract spatially and temporally collocated surface values and vertical profiles.
By integrating the cyclone trajectory with four-dimensional oceanographic fields (longitude, latitude, depth, and time), the analysis will characterize the evolution of temperature, salinity, density, and chlorophyll-a concentration before, during, and after the Medicane passage. Particular emphasis will be placed on changes in mixed-layer depth, water-column stratification, and the vertical distribution of chlorophyll-a along the storm trajectory.

## Scientific Background
Tropical cyclones can substantially modify the vertical structure of the upper ocean through intense wind-driven mixing and upwelling, leading to mixed-layer deepening, reduced stratification, and the redistribution of heat, nutrients, and phytoplankton. Under certain conditions, nutrient entrainment into the euphotic layer can stimulate phytoplankton growth and enhance primary production. The magnitude and timing of this response depend on storm characteristics, pre-existing oceanographic conditions, and the interplay between nutrient availability and light limitation.

## Goals
The main goal is to visualize changes in the water column, to investigate how the Medicane Ianos can affect the physical and biological structure of the Mediterranean upper ocean. By combining the storm trajectory with four-dimensional fields from 4DMED-Sea, we will follow the evolution of temperature, salinity, density and chlorophyll before, during and after the event.

## Datasets
Ianos track every 5 minutes was obtained from the DeMeTra project  
Physical and biogeochemical variables were obtained from the ESA-funded project 4DMED-Sea, with datasets accessible through the following link: https://opensciencedata.esa.int/products/4dmed-t-s-geo-a-150/collection.

## Workflow/Roadmap

1. Medicane selection and trajectory definition – Select a Medicane and define its spatiotemporal trajectory.  
2. 4DMED-Sea data subsetting and integration – Select the required variables and integrate them into a single 4D datacube (longitude, latitude, depth, time) encompassing the Medicane trajectory.  
3. Along-track data extraction – Map the Medicane trajectory onto the 4DMED-Sea grid and extract spatially and temporally collocated surface values and vertical profiles.
4. Data visualization and analysis – Reconstruct along-track vertical sections and investigate the physical and biogeochemical responses of the water column to the Medicane passage.

## Results/Findings
- Our study shows a different way of analysing Medicane Ianos impact using 4DMED-Sea datacube
- Mediterranean sea surface temperature response that is observed agrees with what is generally observed during the occurrence of a severe storm: surface cooling and subsurface warming
- Biomass increases at the surface (indexed by chlorophyll-a) as a consequence of water column mixing and increase in nutrient availability  
- The use of AI tools helped obtain faster results but still needs some fine tuning and supervision to what concerns generating outputs (both code and visualization)
- The analysis of additional variables available in the datacube would provide a more comprehensive assessment of the interplay between Medicane occurrence and upper-ocean dynamics, enhancing our understanding of the physical and biogeochemical processes involved.

## Outlooks 
- Validation against in situ observations: comparing our results with available measurements to assess the accuracy and suitability of 4DMED-Sea for investigating ocean responses to extreme events.
- A reusable workflow: transforming our notebook into a Common Workflow Language (CWL) workflow, allowing others to reproduce the analysis using a different storm track and time window.
- An interactive dashboard: developing a tool to explore 4DMedSea fields along the storm track, with flexible selection of variables, dates and depths, including the evolution of vertical ocean sections.


## References
Cyclone track from:  
- Flaounas, E., Aragão, L., Bernini, L., Dafis, S., Doiteau, B., Flocas, H., Gray, S. L., Karwat, A., Kouroutzoglou, J., Lionello, P., Miglietta, M. M., Pantillon, F., Pasquero, C., Patlakas, P., Picornell, M. Á., Porcù, F., Priestley, M. D. K., Reale, M., Roberts, M. J., Saaroni, H., Sandler, D., Scoccimarro, E., Sprenger, M., and Ziv, B.: A composite approach to produce reference datasets for extratropical cyclone tracks: application to Mediterranean cyclones, Weather Clim. Dynam., 4, 639–661, https://doi.org/10.5194/wcd-4-639-2023, 2023  
- D’Armiento, D.; Sebastianelli, S.; D’Adderio, L.P.; Sanò, P.; Casella, D.; Panegrossi, G. Detection and Tracking of Medicanes Through DeMeTrA Self-Supervised Vision Transformer. Remote Sens. 2026, 18, 2659. https://doi.org/10.3390/rs18162659

Ocean‐atmosphere dynamics of Medicane Ianos:
- Brumer, S. E., Pantillon, F., Pianezze, J., Le Péru‐Morvan, Y., Ragu‐Fonta, M., Grand, L., et al. (2026). On the tropical nature of an intense Mediterranean cyclone in the ocean‐atmosphere system. Journal of Geophysical Research: Atmospheres, 131, e2025JD046105. https://doi.org/10.1029/2025JD046105

4DMED-Sea datacube:  
- Sammartino, M., and Buongiorno Nardelli, B., 2024: ESA 4DMED-Sea - Neural network reconstruction of 3D Mediterranean bio-physical fields from surface observations at 1/24 deg [Dataset], Istituto di Scienze Marine, Consiglio Nazionale delle Ricerche (ISMAR-CNR). https://doi.org/10.25423/cmcc/4dmedsea_biophys_rep_3d

Temperature response:  
- Zhang, H., He, H., Zhang, WZ. et al. Upper ocean response to tropical cyclones: a review. Geosci. Lett. 8, 1 (2021). https://doi.org/10.1186/s40562-020-00170-8
