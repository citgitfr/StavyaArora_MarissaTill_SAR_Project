# Data Sources and Software

## Software
- **OpenDrift** 1.14.12 (GPL v2.0): https://github.com/OpenDrift/opendrift
  - Paper: Dagestad et al. (2018), Geosci. Model Dev. 11, 1405–1420, https://doi.org/10.5194/gmd-11-1405-2018
  - Installed from `requirements.txt`. Source cloned only to read its examples: commit d3e6eb550a025ef7b9b9be7c41f51d464ca1ef57 (2026-10-14).
- **Python 3.12** managed with uv, in a project-local `.venv`.

## Data

### HF-radar surface currents (HFRNet total vectors), US West Coast, 2 km, hourly
- Source: NOAA IOOS HF Radar National Network (HFRNet), archived by NOAA NCEI, accession 0241437
  (Aug 2021): https://www.ncei.noaa.gov/archive/accession/0241437 ; collection DOI
  https://doi.org/10.25921/2rkz-8443
- Files: hourly `YYYYMMDDHH00_hfr_uswc_2km_rtv_uwls_SIO.nc` from
  https://www.ncei.noaa.gov/thredds-ocean/catalog/ioos/hfradar/rtv/2021/202108/USWC/catalog.html
  (NDBC copies and 25-hour averages were excluded).
- Used: 2021-08-10 00:00 to 2021-08-11 23:00 UTC (48 files); box lat 32.8 to 34.2, lon -120.0 to -117.5;
  variables u, v (m s-1). Fixture: fixtures/hfr_2km_slice.nc. Raw files stay local (data/hfr_raw/).
- Accessed: 2026-10-28, latest version shown on the landing page (v2.2, published 2026-03-08).
- Notes: velocities represent the upper ~0.3 to 2.5 m. NCEI states no warranty on accuracy.

### HYCOM ocean-model currents
- Source: HYCOM Consortium / NRL, GOFS 3.1 41-layer global 1/12 degree analysis, GLBy0.08 expt_93.0,
  3-hourly u/v (uv3z), 2021 dataset: https://tds.hycom.org/thredds/dodsC/GLBy0.08/expt_93.0/uv3z/2021
- Used: surface level (0 m), 2021-08-10 00:00 to 2021-08-12 00:00 UTC, same box; water_u and water_v
  (m/s) renamed u, v. Opened with drop_variables=["tau"] because its units ("hours since analysis")
  are not a date. Fixture: fixtures/hycom_uv_slice.nc.
- Accessed: 2026-10-28.
- Notes: file metadata says "Approved for public release. Distribution unlimited."

### Global Drifter Program hourly drifter tracks (ground truth)
- Source: NOAA AOML GDP, hourly QC dataset `drifter_hourly_qc` on https://erddap.aoml.noaa.gov/gdp/erddap
  (found by scripts/find_drifters.py; the server's search for "drifter hourly" listed only the 6-hour dataset, but the
  hourly dataset's info page and data responded).
- Used: drifter 300534061399950, 2021-10-18 00:00 to 2021-10-28 23:00 UTC, 264 hourly GPS positions, drogue lost
  (drogue_lost_date not set before this period). Scans: none in the original box on 2021-08-10..12; 4 drifters in
  that box in 2018-2024; 38 in 32-38.5 N, 124.5-117 W.
- Accessed: 2026-11-15. Raw CSV in data/drifters/ (not committed).

### Matching radar and model for the drifter window (2021-10-18..29)
- HF radar: same NCEI product as above, 264 hourly SIO files, box 33.8-35.8 N, 122-119.8 W -> data/hfr_20211018.nc.
- HYCOM: same GLBy0.08 expt_93.0 2021 dataset, surface, 3-hourly, box 33-36.5 N, 123-119 W (larger than the radar
  box) -> data/hycom_20211018.nc. Both accessed 2026-11-15, not committed (rebuild with the commands in docs/pipeline.md).

### ERA5 wind and Stokes drift for the drifter window (2021-10-18..29)
- Source: ECMWF ERA5 hourly data on single levels (`reanalysis-era5-single-levels`), Copernicus Climate Change
  Service (C3S) Climate Data Store: https://cds.climate.copernicus.eu . Hersbach et al. (2020), Q. J. R. Meteorol.
  Soc. 146, 1999–2049, https://doi.org/10.1002/qj.3803 . Licence: Licence to use Copernicus Products (accepted by
  the owners on the CDS).
- Pulled with `python src/data/pull_era5.py --stokes` (the owners ran it; the agent has no network).
- Used: 2021-10-18 00:00 to 2021-10-29 00:00 UTC (265 hours); box 32.5-37.0 N, 123.5-118.5 W (HYCOM box plus
  0.5 deg). Wind: 10 m u/v (u10, v10) on a 0.25 deg grid -> data/era5_wind_20211018.nc (x_wind, y_wind). Stokes
  drift: u/v Stokes drift (ust, vst) from the wave model, on a 0.5 deg grid, missing over land and near the coast
  (32% of grid values are NaN) -> data/era5_stokes_20211018.nc (x_stokes, y_stokes). Raw CDS files in
  data/era5_raw/. Not committed.
- Accessed: 2026-11-18.

### Four more drifter periods (Lab 4, no radar)
- Drifters: GDP hourly file data/drifters/gdp_hourly_2018-01-01_2025-01-01.csv (same ERDDAP dataset as above).
  2021-11-08..12-15: 300534061296900, 300534061299930, 300534061390270, 300534061390300, 300534061390370,
  300534061391260, 300534061399930, 300534061399950, 300534061650110. 2020-01-11..03-31: 300234068246260,
  300234068246270, 300234068246590, 300234068248230. 2022-04-15..05-15: 300534061390300, 300534061391930,
  300534061393260, 300534061393360, 300534061394990, 300534061395260. 2022-08-24..10-23: 300534061393360,
  300534061650870, 300534061650920, 300534061651010, 300534061651160, 300534061651520, 300534061651550.
- HYCOM: same GLBy0.08 expt_93.0 uv3z dataset (year of the start date), surface, 3-hourly ->
  data/hycom_20211108.nc, data/hycom_20200111.nc, data/hycom_20220415.nc, data/hycom_20220824.nc.
- ERA5: 10 m wind (u10, v10), same CDS dataset and licence as above -> data/era5_wind_<date>.nc.
- Boxes and exact commands: docs/pipeline.md, step L13. Accessed 2026-11-26. Not committed.
- HF radar: not available; the NCEI archive timed out on 2026-11-25, 2026-11-26 and 2026-11-29 (catalog for 2021-11, 120 s read timeout) and is offline through 2026-12-31 (notice seen 2026-12-02). Other sources: docs/data_survey.md.

### Second drifter, 2026 (forecasts only; docs/data_survey.md)
- HF radar: NOAA CoastWatch ERDDAP mirror https://upwell.pfeg.noaa.gov/erddap, dataset `ucsdHfrW6` (US West Coast,
  6 km, hourly; CoastWatch keeps about 3 months), 2026-10-17..12-02, box 31.5-33.6 N, 121-117.5 W ->
  data/hfr6_20261017.nc (src/data/pull_coastwatch_hfr.py). Coarse coverage checks: data/hfr_cov_2026.nc (2 km),
  data/hfr6_cov_2026.nc (6 km). coastwatch.pfeg.noaa.gov stopped listing ucsdHfrW2 on 2026-12-03; the mirror answered.
- Model: HYCOM ESPC-D-V02 archive, https://tds.hycom.org/thredds/dodsC/ESPC-D-V02/u3z/2026 and .../v3z/2026, surface,
  3-hourly, 2026-10-17..12-02 03:00, box 30.5-35 N, 123-115.5 W -> data/espc_20261017.nc (pull_fixtures.py --url-v).
  The FMRC "Best Time Series" answered HTTP 500.
- Drifter: NOAA OSMC ERDDAP `OSMC_flattened` (GTS near-real-time, not quality-checked), platform 7810689 ->
  data/drifters/osmc_20260901_20261202.csv (src/data/pull_osmc_drifters.py) -> hourly track
  data/drifters/drifter_7810689_2026.csv (src/drifters_2026.py). Type and drogue: not stated.
- Wind: ERA5 10 m wind, same CDS dataset, 2026-10-17..11-28 (ERA5 ended at 2026-11-28 03:00 when pulled) ->
  data/era5_wind_20261017.nc.
- Accessed 2026-12-02/03 by the owner. Not committed.

### Third drifter, New York Bight 2026 (forecasts and the search loop)
- HF radar: NOAA CoastWatch ERDDAP mirror https://upwell.pfeg.noaa.gov/erddap, dataset `ucsdHfrE6` (US East Coast,
  6 km, hourly), 2026-09-23..12-02, box 39.6-41.5 N, 74.3-68.0 W -> data/hfr6_ny.nc (51 MB). Also `ucsdHfrE2` (2 km)
  2026-11-16..12-02, 39.6-40.6 N, 74.3-73.0 W -> data/hfr2_ny.nc (11 MB; only the clean check used it), and a 2 km
  coverage file every 24 h -> data/hfr2_cov_ny.nc. 6 km East Coast coverage for the survey: data/hfr6_cov_east.nc.
- Model: HYCOM ESPC-D-V02 archive (u3z, v3z 2026), surface, 3-hourly, 2026-09-23..12-02 03:00, box 38.5-42.5 N,
  75.4-66.6 W -> data/espc_ny.nc (24 MB; pull_fixtures.py --url-v).
- Drifter: NOAA OSMC ERDDAP `OSMC_flattened`, platform 7810651 (East Coast pull, 2026-09-01..12-02) -> hourly track
  data/drifters/drifter_7810651_2026.csv (src/drifters_2026.py --buoy 7810651). Type and drogue: not stated.
- Wind: ERA5 10 m wind, 2026-09-23..11-28, 38.5-42.5 N, 75.5-66.5 W -> data/era5_wind_ny.nc (7.6 MB).
- Accessed 2026-12-03 by the owner. Not committed.

### Three more drifters, Delmarva and Mendocino 2026 (forecasts and the search loop)
- HF radar: NOAA NDBC THREDDS (OPeNDAP), https://dods.ndbc.noaa.gov/thredds/dodsC/hfradar_usegc_6km (East Coast) and
  .../hfradar_uswc_6km (West Coast), 6 km, hourly; the source CoastWatch's ucsdHfrE6/W6 are built from (both ERDDAP
  servers answered "Currently unknown datasetID" on 2026-12-03; checked identical on New York 2026-11-01..02).
  The window rolls (~3 months; it started 2026-09-02 15:00 that night). src/data/pull_ndbc_hfr.py:
  Delmarva 2026-09-02 15:00..09-25, 36.2-38.5 N, 76.2-74.0 W -> data/hfr6_delmarva.nc (3.4 MB);
  Mendocino 09-08..09-23, 38.6-40.6 N, 127-124 W -> data/hfr6_mendo_sep.nc (2.6 MB);
  Mendocino 11-15..12-03 09:00, 38.4-40.0 N, 127-124 W -> data/hfr6_mendo_nov.nc (pulled to 12-03 10:00, kept as
  data/hfr6_mendo_nov_full.nc; trimmed to the model's last time so the blend's model covers the radar).
- Model: HYCOM ESPC-D-V02 (u3z, v3z 2026), surface, 3-hourly (pull_fixtures.py --url-v): Delmarva 08-31..09-25 03:00,
  35.2-39.5 N, 77.2-73.0 W -> data/espc_delmarva.nc; Mendocino 09-07..09-24 03:00 and 11-14..12-03 09:00,
  37.4-41.6 / 37.4-41.0 N, 128.5-123.0 W -> data/espc_mendo_sep.nc, data/espc_mendo_nov.nc.
- Drifters: OSMC_flattened (East and Pacific Northwest pulls, 2026-09-01..12-02) -> hourly tracks
  data/drifters/drifter_7810640_2026.csv, drifter_7810648_2026.csv, drifter_7810647_2026.csv (src/drifters_2026.py).
  The feed has no positions 2026-09-10 22:00..09-11 00:00 for any buoy. Type and drogue: not stated.
- Wind: ERA5 10 m wind (pull_era5.py): data/era5_wind_delmarva.nc (08-31..09-25), era5_wind_mendo_sep.nc
  (09-07..09-24), era5_wind_mendo_nov.nc (11-14..11-28 12:00, the latest ERA5 hour then).
- Downloaded 2026-12-03 by Claude Code with the owners' one-time approval (radar requests logged in data/survey/requests.log).
  Not committed.

### Access problems found
- hfrnet-tds.ucsd.edu timed out from the WorkSpace (port 443), and NOAA's ERDDAP mirror returned
  403 (IP blacklisted); the NCEI archive worked. See LOG.md.