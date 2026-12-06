# Alliance-conditioned deterrence: data and code

Data, codebook and scripts for the article

> **Alliance-conditioned deterrence: Europe's uneven response to grey-zone incursions on its eastern and south-eastern frontiers**
> Konstantinos Pappas and Zainab Ashkanani

The article is under review. Its full reference will be added here on publication.

## The study

The article asks under what conditions Europe recognises a grey-zone incursion as a collective European security threat, and when it treats comparable conduct as a bilateral dispute. It compares incursions in which the actor is a NATO ally with incursions in which the actor stands outside the alliance, matched on domain, legal clarity, severity, duration and escalation risk, and it measures how the European Union and NATO responded: the speed and level of statements, attribution, framing, Article 4 consultations, material measures, and the duration of institutional and media attention. A second part follows Turkish activity in the Greek record before and after February 2023, by instrument.

The study uses public documents only and involves no human participants.

## What is here

| Folder | Contents |
|---|---|
| `data/` | 68 tables (CSV, UTF-8 with a byte-order mark) and one JSON file |
| `analysis/` | 30 scripts, the codebook (`codebook.md`), the lists of terms with which the statements are coded (`coding_terms.csv`), and the list of source addresses (`web_sources.tsv`) |
| `paper/` | `make_figures_v2.py`, which draws the figures |
| `sources_web/` | `manifest.csv`, the address and reading time of every page saved for the study |

The main tables in `data/`:

| Files | What they hold |
|---|---|
| `incidents.csv`, `responses.csv` | The 31 matched incidents (14 with an allied actor, 17 with an actor outside the alliance) and the 85 responses to them. Every record carries the passage that documents it and the name of the saved source it was read from. These two tables are the study's record; no script derives them |
| `response_texts.csv`, `responses_coded.csv` | For each of the 73 statements about the act: the text that is searched (the passage and up to 1,000 characters of its source on each side), and the values coded from it, each with the terms that produced it |
| `coding_sensitivity*.csv` | The coding and every comparison that rests on it, repeated with less and with more text around the passage, on the responders' own documents alone, and with each term left out in turn |
| `conditions_*.csv` | Incidents as conditions and outcomes, and the contrasts reported in the article |
| `response_components*.csv`, `response_by_forum.csv`, `response_patterns.csv`, `response_speed.csv` | What the responses said, at what level and how fast (Table 2 of the article) |
| `events_*.csv`, `estonia_official_violation_notices.csv`, `err_airspace_reports.csv` | The 103 recorded Russian violations of allied airspace from 2014 to 2026, what followed each, and media attention to them. Includes data from Pleines (2026) |
| `geetha_*.csv`, `geetha_raw_tables.json` | The published tables of the Hellenic National Defence General Staff as read on 29 November 2026 (448 pages, Greek and English, each with its address; the key `__queue` lists the addresses), and the daily and monthly series derived from them |
| `sea_table_audit.csv`, `sea_table_changes.csv`, `pressure_by_period.csv`, `derived_*.csv`, `its_*.csv`, `model_*.csv` | The audit of the territorial-water tables, activity by period and instrument (Table 3), the regression of the break of February 2023, and the forecasting test |
| `nato_*.csv`, `systematic_search_nato.csv` | NATO's list of 947 official texts, the titles of 7,208 news items and transcripts, and the Article 4 consultations |
| `euco_*.csv` | The list of all 134 European Council texts from 2015 to June 2026 (`euco_texts_index.csv`), and every paragraph of them that names Turkey, Russia or Belarus, in full |
| `eeas_*.csv`, `eu_sanctions_frameworks.csv`, `severe_days_responses.csv`, `media_*.csv`, `parliament_*.csv`, `turkish_counts_of_greek_violations.csv` | Supporting records described in the supplementary material |

## How the statements were coded

Five features of the wording of each statement about the act are coded by `analysis/code_responses.py` from fixed lists of terms: whether the statement names the actor, whether it calls the act a violation or condemns it, and whether it frames the matter as a difference between two states, as a matter of law, or as a matter of security. `analysis/coding_terms.csv` holds the lists: 72 terms to search for and 11 phrases to leave out.

The script takes the passage with 1,000 characters of its source on each side and searches it. The same files always give the same values, and each value is stored with the terms that produced it (column `terms_found` of `data/responses_coded.csv`), so that it can be checked against the source. `analysis/codebook.md` defines every variable and says what lists of terms cannot do. `analysis/coding_sensitivity.py` reports how each result moves when the amount of text, the kind of source or the list of terms is changed.

## Reproducing the results

Python 3.12 with the packages of `requirements.txt`:

```
pip install -r requirements.txt
python reproduce.py
```

`reproduce.py` runs the steps below in order (a few minutes). With these package versions the tables in `data/` come out identical, byte for byte, to the ones stored here; this was tested on a clean copy on 6 December 2026. The figures are written to `paper/Figures_V2/`.

| Step | What it does |
|---|---|
| `analysis/build_daily.py` | Daily and monthly air and sea series from the captured tables of the General Staff |
| `analysis/audit.py` | Checks on those tables, and the monthly series used throughout (`derived_*.csv`) |
| `analysis/sea_table_audit.py` | Audit of the territorial-water tables: unit, layout and wording by year |
| `analysis/pressure_by_period.py` | Activity by instrument before and after February 2023 (Table 3) |
| `analysis/its_regression.py` | Interrupted time-series regression and the profile of the break date (Figure S2) |
| `analysis/model_air_series.py` | Forecasting test, change points and unusual days in the air record |
| `analysis/euco_text_model.py` | The same comparison with words chosen by the data (Figure S4) |
| `analysis/model_events.py` | What followed the recorded Russian violations, and which drew attention |
| `analysis/code_responses.py` | The wording of the statements, coded from the lists of terms (`responses_coded.csv`) |
| `analysis/conditions_analysis.py` | Conditions and collective responses in the matched incidents |
| `analysis/response_patterns.py` | Attribution, labelling, frames and speed of the responses |
| `analysis/response_components.py` | The components of the response, by actor and by forum (Table 2) |
| `analysis/coding_sensitivity.py` | The coding and its results with less and with more text, on own documents only, and with each term left out |
| `analysis/severe_days_check.py` | Days with ten or more overflights, checked against the NATO and EU records |
| `paper/make_figures_v2.py` | Figures 1 to 6 of the article and Figures S1, S3, S5 and S6 of the supplementary material |

Figures 5 and 6 are drawn by `analysis/make_fig1.py` and `analysis/make_fig2.py`, which `paper/make_figures_v2.py` calls. Table 1 of the article is a classification written by the authors and has no data file. `build_daily.py` also writes `data/geetha_air_monthly_new.csv`, a by-product that no later step reads.

Scripts that are here for the record and are not part of `reproduce.py`:

- **Collection scripts** (`build_nato_index.py`, `build_eeas_index.py`, `collect_euco.py`, `collect_estonia_events.py`, `collect_estonia_official.py`, `fetch_pages.py`, `fetch_pleines_dataset.py`, `media_attention.py`, `media_headlines.py`, `event_headlines.py`, `oireachtas_question.py`) read public sites again. Their results as read for the study are in `data/`.
- **Scripts that read the saved source texts** (`build_event_set.py`, `analyze_euco.py`) stop without those texts, which are not redistributed (see below). The tables they produce are in `data/`.
- **`make_paper_figures.py`** holds the drawing functions that `make_figures_v2.py` uses.

## What is not here

The saved full texts of web pages and press articles are not redistributed, because they belong to third parties. Their addresses and reading times are in `sources_web/manifest.csv` and `analysis/web_sources.tsv`, and every record carries the passage it rests on. The full texts are available from the authors on request for the purpose of verification.

For the statements that are coded, `data/response_texts.csv` holds the passage and up to 1,000 characters of the source on each side, so that the coding can be rerun and every value checked. For a short document that is most or all of its text. These texts are quoted for that purpose and remain the work of their authors and publishers. Two settings of the sensitivity check (1,500 and 2,000 characters on each side) reach beyond the stored text: without the full texts `coding_sensitivity.py` keeps the stored rows for those two settings and recomputes everything else.

The European Council texts are public documents of the Council; `collect_euco.py` fetches them again from the Council's register, and the paragraphs the analysis uses are stored in full in `data/euco_paragraphs_turkiye_russia.csv`.

The pages of the General Staff and the files of the Hellenic Parliament were read in a browser, because those sites refuse scripted requests. The helper scripts of that capture are tied to that browser set-up and are not included; everything they captured is.

## Reading the Greek record with care

- Counts follow the definitions of the Hellenic National Defence General Staff, which Turkey contests. Greece counts airspace violations to ten nautical miles; Turkey recognises six. The tables do not separate the two zones.
- The air tables lack December 2019: the pages for that month show the table of October 2019.
- The yearly table of territorial-water violations changed layout in 2017, from three columns to two, in the year its total rose from 414 to 1,998; from 2025 its remark names fishing vessels. The series is therefore not compared across 2016 and 2017 (`sea_table_audit.csv`).
- The last month in the tables was still open when they were read.

## Licence

- Data, codebook and documentation: Creative Commons Attribution 4.0 International (`LICENSE-DATA.txt`).
- Scripts: MIT License (`LICENSE-CODE.txt`).
- Third-party material is listed in `NOTICE.txt`. The event set includes data from Pleines (2026), used under the Open Data Commons Attribution License. Official documents and published statistics remain the work of the bodies that issued them, and quoted passages the work of their authors and publishers.

## How to cite

Pappas, K. & Ashkanani, Z. (2026). *Data and code for "Alliance-conditioned deterrence: Europe's uneven response to grey-zone incursions on its eastern and south-eastern frontiers"* (version 1.0.0) [Data set].

Please also cite the article once it is published, and, for the event set, Pleines, H. (2026). *Violations of non-combatant airspace during the Russo-Ukrainian war* (version 1) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.20284154

Questions and corrections: please open an issue in this repository.
