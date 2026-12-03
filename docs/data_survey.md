# Data survey, 2026-12-02: what radar, drifters and model currents exist beyond October 2021

Why: NOAA NCEI's HF-radar archive (our source) is offline through 2026-12-31 for a move to the cloud (owner saw the
notice on 2026-12-02), and hfrnet-tds.ucsd.edu did not answer either. The built-in browser blocks these data sites by
organization policy, so the owners ran `scripts/survey_data.py` (read-only: catalogs, dataset descriptions, one summary
row per platform; no data files). Raw answers: `data/survey/` (not in git; every request in `requests.log`).

Servers that answered: coastwatch.pfeg.noaa.gov, upwell.pfeg.noaa.gov, erddap.aoml.noaa.gov, osmc.noaa.gov,
erddap.cencoos.org, erddap.ioos.us, tds.hycom.org. erddap.sccoos.org returned HTTP 404 to every request.

## What exists

| Need | Dataset | Dates covered (dataset description) |
|---|---|---|
| HF radar, US West Coast, 2 km hourly (the same RTV product as our NCEI files) | CoastWatch `ucsdHfrW2` (also 1 km and 6 km) | **2026-09-01 to 2026-12-02** only: a rolling window, nothing older |
| Model currents | HYCOM GLBy0.08/expt_93.0 (what we use) | 2018-12-04 to 2024-09-04 |
| | ESPC-D-V02 (its successor, same server; `uv3z`, 3-hourly) | 2024-08-10 to present |
| Wind | ERA5 (CDS) | a few days behind present (not surveyed; known from Lab 4) |
| Drifters, quality-checked, hourly | GDP `drifter_hourly_qc` (what we use) | ends 2022-10-31 (no rows after 2023-01-01 off California) |
| Drifters, quality-checked, 6-hourly | GDP `drifter_6hour_qc` | ends 2025-06-18 |
| Drifters and other platforms, near real time (GTS) | OSMC `OSMC_flattened` | includes 2026 |

## Drifters off California (31-38.5 N, 125-117 W)

**2022-11-01 to 2025-06-18, GDP 6-hourly** (`drifters_drifter_6hour_qc_2022_11_01_2025_06_18.csv`): 105 drifters
(2022: 10, 2023: 52, 2024: 31, 2025: 12). 10 spent at least 5 days in the box after losing their drogue, about 394
days in all (two SVPBV drifters were undrogued for their whole stay: 124 and 74 days); about 6,600 drifter-days were
drogued. Day counts use each drifter's first and last time in the box, so a drifter that left and came back is
over-counted. No radar is reachable for these dates now (NCEI offline; CoastWatch keeps 3 months).

**2026-09-01 to 2026-12-02, OSMC near-real-time** (`drifters_OSMC_flattened_2026_09_01_2026_12_02.csv`): 29 platforms
typed "DRIFTING BUOYS"; 16 have at least 3 days in the box (about 719 days in all), most reporting about 24 times a
day. Eleven appear together for about 2 hours on 2026-10-29 only. The feed does not state drogue status or buoy
model; positions are not quality-checked. Other platforms in the box: ships, moored and weather buoys, gliders, Argo.

## What lines up

| Period | Radar | Model | Wind | Drifters | Usable for |
|---|---|---|---|---|---|
| 2021-10-18..28 (now) | NCEI (have it) | GLBy | ERA5 | 1 (hourly QC) | everything (current results) |
| 2020-2022, 4 periods | NCEI offline | GLBy (have it) | ERA5 (have it) | 26 (hourly QC) | wind, spread; radar only after NCEI is back |
| 2022-11..2025-06 | none reachable | GLBy / ESPC | ERA5 | 105 (6-hourly QC), 10 undrogued | wind (drogued vs undrogued), spread |
| **2026-09..12** | **CoastWatch, live** | **ESPC** | **ERA5** | **16 (near real time)** | **everything, if the tracks pass through radar coverage** |

**Checked 2026-12-02: no 2026 drifter passes through radar coverage**, so the 2026 row is "everything" only in
principle. Coverage file: `src/data/pull_coastwatch_hfr.py --server upwell` (every 12 h, every 3rd grid point,
30.5-34 N, 123-116.5 W). Radar there reaches only 32.3 N and 121.1 W; the closest track (7810689, Ensenada to San
Diego) comes within 9 km of a cell that ever had radar and 19 km of one covered a quarter of the time. Eleven IDs that
sit near the Scripps pier for 2 h on 2026-10-29 are not drift. North of 34 N only one buoy, far offshore (124.5-125 W).
**The 6 km product (`ucsdHfrW6`) reaches further offshore** (31.9 N; 122.8 W at 33.5 N) and drifter 7810689 is
inside its footprint for 303 h (2026-10-19..11-01) and 119 h (11-25..30), plus shorter stretches. That is one more
drifter with radar, on a coarser grid than the 2 km radar our tools and thresholds were set on.
Still not stated: buoy type and drogue (the OceanOPS metadata request returned 404); how clean the positions are.
