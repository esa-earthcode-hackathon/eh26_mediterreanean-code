# EarthCODE Hackathon Project eh26-Mediterranean-code

Template for starting ESA EarthCODE Hackathon project repositories. 

This repo is an example of how teams can structure their project repositories and format their project README.md file, but feel free to adapt as suits your needs.

## Using this template

1. Click on the <img height="35" alt="Use This Template" src="https://github.com/user-attachments/assets/ad4780eb-91f7-40f7-9ed8-8146972bad97" /> button in the top right of this page and choose "Create a New Repository".
2. On the next page, choose `esa-earthcode-hackathon` in the "Owner" dropdown menu.
3. Give the repository a name using the pattern `eh26_proj_[project-name]` (e.g., `eh26_proj_beautiful-ocean-data-cube`).
4. Keep visibility as Public, and click "Create repository"

## Folder Structure

* `contributor_folders` (optional) Each contributor can make a folder here and 
push their work here during the week. This will allow everyone to see each others work but prevent any merge conflicts. It is good if participants are new to collaborative coding.
* `final_notebooks` When the team develops shared final notebooks, they 
can be shared here. Make sure to communicate so that you limit merge conflicts.
* `scripts` Shared scripts or functions can be added here.
* `data` Shared dataset can be shared here. Note, do not put large datasets on GitHub. Speak to the organizers if you 
need to share large datasets. Each team member can have a version of the dataset locally in the same folder to 
preserve relative paths, but the dataset does not need to be added to git/GitHub (you can use `.gitignore`).

You can start with a simple structure and as you progress you can refine it to contain more components. [Here](https://cookiecutter-data-science.drivendata.org/#directory-structure) is an example of a more elaborate structure for a data science project.

## Air-sea interactions of extreme events in Mediterranean Sea
## One-line Description
Investigating how a Medicane affects the physical and biological structure of the Mediterranean upper ocean. 

## Collaborators

| Name                | Role                |
|---------------------|---------------------|
| Martin Cornille     | Lead of the project / Deep Ocean Dynamics|
| Daniele D'armiento  | Medicanes / Atmosphere |
| Chiara Vallortigara | Medicanes / Ocean Dynamics |
| Christian Marchese  | Phytoplankton Dynamics / Biophysical Interactions|
| Julius Pfingsten    | IT guy / Data Science|


## Planning

* Initial idea: How does a Medicane modify upper-ocean stratification and the vertical distribution of chlorophyll, and how well can 4DMED-Sea represent the observed response?
* Ideation Slide: https://docs.google.com/presentation/d/1YY_xgImTKLvuyaqI8rzRuZGNLsR4glvML9RRwLpvFmk/edit?slide=id.h5997efffa88e0c33_16_0#slide=id.h5997efffa88e0c33_16_0
* Slack channel: eh26_mediterranean-code
* Final presentation: https://docs.google.com/presentation/d/1TlZj_HaYxwzXV6lJ-JryrYf3rnilIaSuq1SILELojW8/edit?slide=id.h2889217834d62f2b_0_0#slide=id.h2889217834d62f2b_0_0

## Background



## Goals
The main objective is to visualize changes in the water column, to investigate how a Medicane affects the physical and biological structure of the Mediterranean upper ocean. By combining the storm trajectory with four-dimensional fields from 4DMED-Sea, we will follow the evolution of temperature, salinity, density and chlorophyll before, during and after the event.

## Datasets

## Workflow/Roadmap

1. Medicane selection and trajectory definition – Select a Medicane and define its spatiotemporal trajectory.
2. 4DMED-Sea data subsetting and integration – Select the required variables and integrate them into a single 4D datacube (longitude, latitude, depth, time) encompassing the Medicane trajectory.
3. Along-track data extraction and spatial averaging – Map the Medicane trajectory onto the 4DMED-Sea grid and extract spatially and temporally collocated surface values and vertical profiles using a configurable horizontal averaging strategy.
4. Data visualization and analysis – Reconstruct along-track vertical sections and investigate the physical and biogeochemical responses of the water column to the Medicane passage.

## Results/Findings

## Lessons Learned

## References

