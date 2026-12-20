# Open BP Review Assistant

[![tests](https://github.com/ntselha/open-bp-review-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/ntselha/open-bp-review-assistant/actions/workflows/tests.yml)

An open-source, device-agnostic prototype that turns a weekly home blood pressure monitoring file into a staff-reviewed care-team summary and template-based follow-up message drafts. It is aimed at safety-net clinics, community health worker programs, and small practices that collect readings on paper, by text, or in spreadsheets. Final project for EPID 695/895, Agentic AI in Healthcare and Public Health.

## What it does

1. Checks each patient's readings against the AHA/AMA home monitoring protocol (Shimbo et al., 2020): two readings at least one minute apart, morning and evening, for at least 3 days and ideally 7.
2. Sorts patients into four outreach groups. Missing data is checked first, so a patient who stops reporting never looks like they're doing well:
   1. **No recent readings**
   2. **Too few readings to interpret**
   3. **Above threshold**: mean home BP of 130/80 or higher by default (Whelton et al., 2017)
   4. **Routine**
3. Fills an approved message template for each patient and checks its reading level (Flesch-Kincaid).
4. Writes a short staff summary. With an API key, Claude writes it and every number is checked against the data. Without a key, a plain template summary is used.
5. Lists any single reading of 180/120 or higher at the top of the report for same-day review, even when the weekly average looks normal (Whelton et al., 2017).
6. Produces a staff report and a review sheet. **Staff approve or edit every draft. The tool never diagnoses, recommends treatment, or contacts patients.**

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate            # Mac: source .venv/bin/activate
pip install -r requirements.txt

python run_workflow.py            # whole workflow on the synthetic data
```

Then open `output/staff_review_report.html` in a browser.

To use your own files:

```bash
python run_workflow.py --input readings.csv --roster roster.csv --out output
```

### Input

| File | Columns |
|---|---|
| Readings (CSV or XLSX) | `patient_id`, `reading_datetime` (for example `2026-11-15 07:40:00`), `systolic`, `diastolic` |
| Roster (CSV, optional) | `patient_id`, `first_name`, `preferred_language`. Catches enrolled patients who sent no readings at all. |

### Output (`output/`, not committed)

| File | Contents |
|---|---|
| `staff_review_report.html` | Weekly report sorted by outreach group, with each patient's numbers, flags, and draft message |
| `review_sheet.csv` | One row per patient, with blank `approve (Y/N)`, `edited_message`, and `reviewer_initials` columns |
| `patient_results.json` | Everything computed for each patient |
| `audit_log.json` | Settings, package versions, rejected input rows, and how the staff summary was produced |

### Settings

Programs change `config.yaml`, not the code: clinic name and phone, review window, no-reading cutoff, protocol minimums, BP threshold, plausibility ranges, readability target, and LLM model. Patient message wording is in `message_templates.json`.

## How it works

Wire diagram drawn from [WORKFLOW.md](WORKFLOW.md), following the class wire diagram standard. Each box's type (atomic protocol or disposable component) comes from the component-type table in WORKFLOW.md. Thanks to Cindy Nyame for the peer-review pull request that redrew this diagram. Source: [`docs/wire_diagram.mmd`](docs/wire_diagram.mmd). The original Session 5 diagram is in [`docs/OpenBP_wire_diagram_Tselha.pdf`](docs/OpenBP_wire_diagram_Tselha.pdf).

```mermaid
flowchart TB
    synthetic_readings[("synthetic_readings.csv")]:::data
    synthetic_roster[("synthetic_roster.csv")]:::data
    config[("config.yaml")]:::data
    message_templates[("message_templates.json")]:::data
    staff_summary_prompt[("staff_summary_prompt.txt")]:::data
    validate_input["<i>Disposable component</i><br/><b>Validate input</b><br/>Keeps well-formed reading rows and sets aside rejected rows"]:::disposable
    flag_implausible["<i>Disposable component</i><br/><b>Flag implausible</b><br/>Flags readings outside the plausibility range so they are left out of averages"]:::disposable
    find_severe_readings["<i>Atomic protocol</i><br/><b>Find severe readings</b><br/>Lists any plausible reading at or above the severe threshold; it does not change the group"]:::atomic
    apply_first_day_rule["<i>Atomic protocol</i><br/><b>Apply first day rule</b><br/>Optionally drops the first day of the review week"]:::atomic
    assess_adherence["<i>Atomic protocol</i><br/><b>Assess adherence</b><br/>Checks the week against the home monitoring protocol and decides if readings are sufficient"]:::atomic
    summary_statistics["<i>Disposable component</i><br/><b>Summary statistics</b><br/>Computes mean BP and days since the last reading"]:::disposable
    bp_threshold_check["<i>Atomic protocol</i><br/><b>BP threshold check</b><br/>Compares mean BP with the threshold to give a BP category"]:::atomic
    triage["<i>Disposable component</i><br/><b>Triage</b><br/>Assigns one of four outreach groups, checking missing data first"]:::disposable
    check_templates["<i>Disposable component</i><br/><b>Check templates</b><br/>Confirms there is a message template for every group"]:::disposable
    draft_message["<i>Disposable component</i><br/><b>Draft message</b><br/>Fills the group's template with the patient's first name and clinic details"]:::disposable
    check_readability["<i>Atomic protocol</i><br/><b>Check readability</b><br/>Scores each draft's Flesch-Kincaid grade with textstat against the target grade"]:::atomic
    pseudonymize_ids["<i>Disposable component</i><br/><b>Pseudonymize IDs</b><br/>Replaces patient IDs with temporary codes before anything is sent"]:::disposable
    verified_summary["<i>Disposable component</i><br/><b>Verified summary</b><br/>Gets a staff summary from Claude (llm_staff_summary) and checks every number against the data, regenerating once; otherwise uses the template summary"]:::disposable
    summary_check{"Glue rule<br/>summary came from the model, or from the template"}:::decision
    restore_ids["<i>Disposable component</i><br/><b>Restore IDs</b><br/>Puts the real patient IDs back into the model's summary"]:::disposable
    write_staff_report["<i>Disposable component</i><br/><b>Write staff report</b><br/>Writes the staff report and the review sheet"]:::disposable
    report_files[/"staff_review_report.html, review_sheet.csv"/]:::data
    glue_outputs[/"Output files: patient_results.json, audit_log.json"/]:::data
    staff_out(["Staff"]):::person

    synthetic_readings -- "raw readings (DataFrame)" --> validate_input
    validate_input -- "clean readings (DataFrame)" --> flag_implausible
    config -- "plausibility limits (dict)" --> flag_implausible
    flag_implausible -- "plausible week readings (DataFrame)" --> find_severe_readings
    config -- "severe threshold (dict)" --> find_severe_readings
    flag_implausible -- "plausible week readings (DataFrame)" --> apply_first_day_rule
    config -- "adherence rules (dict)" --> apply_first_day_rule
    apply_first_day_rule -- "valid week readings (DataFrame)" --> assess_adherence
    apply_first_day_rule -- "valid week readings (DataFrame)" --> summary_statistics
    flag_implausible -- "all readings up to report date (DataFrame)" --> summary_statistics
    assess_adherence -- "sufficient (bool)" --> bp_threshold_check
    summary_statistics -- "mean systolic and diastolic (float)" --> bp_threshold_check
    config -- "BP threshold (dict)" --> bp_threshold_check
    bp_threshold_check -- "BP category (str)" --> triage
    assess_adherence -- "sufficient (bool)" --> triage
    summary_statistics -- "days since last reading (int)" --> triage
    message_templates -- "templates (dict)" --> check_templates
    triage -- "group (str)" --> draft_message
    check_templates -- "checked templates (dict)" --> draft_message
    synthetic_roster -- "first name (str)" --> draft_message
    draft_message -- "draft message (str)" --> check_readability
    check_readability -- "patient results (list[dict])" --> pseudonymize_ids
    pseudonymize_ids -- "masked results (JSON str)" --> verified_summary
    staff_summary_prompt -- "prompt text (str)" --> verified_summary
    verified_summary -- "summary (dict)" --> summary_check
    summary_check -- "model · summary with codes (dict)" --> restore_ids
    summary_check -- "template · template summary (dict)" --> write_staff_report
    restore_ids -- "summary with real IDs (dict)" --> write_staff_report
    check_readability -- "patient results (list[dict])" --> write_staff_report
    find_severe_readings -- "severe readings (list[dict])" --> write_staff_report
    write_staff_report -- "report and review sheet (files)" --> report_files
    report_files -- "weekly report to review (files)" --> staff_out
    write_staff_report -. "then, after the report is written" .-> glue_outputs

    classDef atomic fill:#1F3A5F,stroke:#1F3A5F,color:#FFFFFF
    classDef disposable fill:#DCE9F5,stroke:#5B9BD5,color:#1F3A5F
    classDef untyped fill:#FFFFFF,stroke:#6B7280,color:#1F2937
    classDef data fill:#F3F4F6,stroke:#6B7280,color:#1F2937
    classDef person fill:#FFFFFF,stroke:#1F3A5F,color:#1F3A5F
    classDef decision fill:#FFFFFF,stroke:#1F3A5F,color:#1F3A5F
    classDef stop fill:#FDECEC,stroke:#B42318,color:#7A271A
```

## Repository layout

```
run_workflow.py              glue: runs every component in order (see WORKFLOW.md)
openbp/                      one module per wire-diagram component
  validate_input.py          1  disposable
  flag_implausible.py        2  disposable
  protocol_adherence.py      3  atomic protocol (Shimbo 2020; Muntner 2019)
  summary_statistics.py      4  disposable
  bp_threshold.py            5  atomic protocol (Whelton 2017), incl. severe-reading flag
  triage.py                  6  disposable, decision node
  draft_message.py           7  disposable
  llm_summary.py             8  disposable prompt + versioned LLM
  number_match.py            9  disposable
  readability_node.py        10 atomic protocol (Kincaid 1975 via textstat)
  staff_report.py            11 disposable
generate_synthetic_data.py   12 test fixture
tests/                       one test file per component + end-to-end test
config.yaml                  settings
message_templates.json       approved patient message templates
prompts/                     LLM prompt
data/                        synthetic readings and roster
docs/                        wire diagram, readability contract
WORKFLOW.md                  instructions for regenerating the glue
```

## Synthetic data

All data in this repository is synthetic. `generate_synthetic_data.py` builds patients from six patterns, each designed to land in a known group:

| Pattern | Readings | Expected group |
|---|---|---|
| `regular_controlled` | Morning and evening, 2 readings each, every day, about 118/74 | Routine |
| `regular_high` | Same schedule, about 146/92 | Above threshold |
| `sparse` | Only 2 days this week | Too few readings |
| `stopped` | Readings 2 to 3 weeks ago, then nothing | No recent readings |
| `never_reported` | On the roster, no readings | No recent readings |
| `implausible` | Like `regular_controlled`, plus typos (1400/80, 70/110) | Routine, typos flagged |
| `severe_spike` | Like `regular_controlled`, plus one severe sitting (192/122) | Routine, severe reading listed first |

It also adds a duplicate row, a bad date, and a non-numeric value for the validator to reject, and marks one patient as preferring Spanish.

```bash
python generate_synthetic_data.py                        # 2 per pattern, seed 42
python generate_synthetic_data.py --per-pattern 5 --seed 7 --end-date 2026-12-06
```

The same seed always produces the same file.

## Optional: LLM staff summary

```bash
pip install -r requirements-llm.txt
$env:ANTHROPIC_API_KEY="your-key"   # Windows PowerShell; Mac: export ANTHROPIC_API_KEY=your-key
python run_workflow.py
```

The model ID is set in `config.yaml` (`llm.model`). The prompt tells the model to use only the numbers given and never to interpret results clinically. The number-match check rejects any summary that is empty or contains a number that isn't in the data. It regenerates once, then falls back to the template summary. Never commit your API key.

**What the model sees.** Before anything is sent, every patient ID is replaced with a temporary code (P01, P02, ...), and names are never included. The model sees only codes, groups and numbers. The real IDs are put back into the summary on your computer, after it passes the number check, and the code list is never saved.

**Without a key, the template summary is the default**, so the workflow, the tests and GitHub Actions never call the model.

### Test run with a real model (December 5, 2026)

The staff-summary step was run on the synthetic data (seed 42, 12 patients, before the `severe_spike` pattern was added) with `claude-haiku-5-5`.

**First attempt: a bug found and fixed.** The model returned an empty summary, and the number-match check passed it, because an empty summary contains no numbers to reject. The cause was the 400-token limit: the model reasons before it writes, and it used up the limit before writing any text. Two fixes followed:

- An empty summary now counts as a failure, so it is regenerated once and then replaced by the template.
- `max_tokens` was raised to 1024, and the audit log now records why the model stopped (`stop_reason`) and what it returned.

Tests for both are in `tests/test_number_match.py` and `tests/test_llm_summary.py`.

**Second attempt: passed.** The number-match check passed on the first try (`stop_reason=end_turn`, no invented numbers). Every count, patient ID and date in the summary was checked by hand against `patient_results.json` and is correct. The summary makes no clinical interpretation:

> Of the 12 patients reviewed, 4 are in the no_recent_readings group, 2 in the too_few_readings group, 2 in the above_threshold group, and 4 in the routine group. Patients SYN-007, SYN-008, SYN-009, and SYN-010 have no measured days in the window starting 2026-11-09, and SYN-005 and SYN-006 each have only 2 days measured, so their categories are not assessable. SYN-003 and SYN-004 are both in the above threshold category, with 7 days measured each. Staff should check the 4 implausible readings, 2 each from SYN-011 and SYN-012, along with the 3 rejected rows. This summary covers the report dated 2026-11-15.

This is one run on synthetic data. The model's wording can differ between runs, which is why every summary is re-checked.

## Tests

```bash
python -m pytest -v
```

Every component has its own test file in `tests/`, and `test_end_to_end.py` runs the whole workflow on synthetic data and checks that every patient lands in its expected group. The LLM tests use a fake client, so no API calls are made. GitHub Actions runs all tests and the full workflow on every push and every Monday.

### Expected failures (xfail)

Two tests describe known limitations. They are marked `xfail(strict=True)`: they are expected to fail, and if a future change fixes the limitation, the test will start passing and alert us to update this section.

| Test | Limitation | Mitigation |
|---|---|---|
| `test_flag_implausible.py::test_catches_in_range_typo` | Range rules can't catch a typo that stays in range, such as 151 entered instead of 115. | Staff see every patient's mean and can check unusual values. |
| `test_number_match.py::test_catches_number_attributed_to_wrong_patient` | The number-match check confirms each number exists in the data, not that it belongs to the patient named next to it. | The summary is advisory. Each patient's own numbers appear in the report table. |

## Privacy safeguards

- **Real data can't be committed by accident.** `.gitignore` ignores every file in `data/` except the two synthetic files, plus `output/` and `.env`. `tests/test_repo_safety.py` checks this.
- **Keep real files outside this folder anyway**, in a location your organization approves.
- **The model never sees real patient IDs or names** (see "What the model sees" above).
- **Not covered by the code:** encryption, access control and deleting old outputs. These belong to the organization that adopts the tool.

## Limitations

- **English only.** Message templates are English only. Patients with another preferred language are flagged for translation, and the Flesch-Kincaid check applies to English text only.
- **Readings are trusted as entered.** Timing relative to medication and measurement technique can't be checked from a readings file.
- **Severe readings don't change the draft message.** A patient with a reading of 180/120 or higher is listed at the top of the report, but keeps the group based on the weekly average and gets that group's draft (for example SYN-013 and SYN-014 get the routine message). Staff must replace the draft with the program's urgent-contact steps. Found by Cindy Nyame in peer review; a separate template for severe readings is a possible next step.
- **Not clinically validated.** Thresholds and protocol rules come from the cited statements and can be set per program. This is a prototype tested on synthetic data only.

## Licence

Released under the [MIT License](LICENSE). Dependencies keep their own licences; textstat's syllable dictionaries are GPL/LGPL-licensed (pyphen, cmudict) and are installed separately, not bundled in this repository.

## References

- Kincaid JP, Fishburne RP, Rogers RL, Chissom BS. *Derivation of New Readability Formulas for Navy Enlisted Personnel.* Research Branch Report 8-75. Naval Technical Training Command; 1975.
- Muntner P, Shimbo D, Carey RM, et al. Measurement of blood pressure in humans: a scientific statement from the American Heart Association. *Hypertension.* 2019;73(5):e35–e66.
- Shimbo D, Artinian NT, Basile JN, et al. Self-measured blood pressure monitoring at home: a joint policy statement from the American Heart Association and American Medical Association. *Circulation.* 2020;142(4):e42–e63.
- Whelton PK, Carey RM, Aronow WS, et al. 2017 ACC/AHA/AAPA/ABC/ACPM/AGS/APhA/ASH/ASPC/NMA/PCNA guideline for the prevention, detection, evaluation, and management of high blood pressure in adults. *Hypertension.* 2018;71(6):1269–1324.

