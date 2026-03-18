# Evaluation Output Generator

Generates the required output files for the **Copilot Evaluation Platform** from a consolidated evaluation CSV dataset.

## Output Files

The pipeline generates the following files in `generated_output/`:

```
generated_output/
├── assertions.yml                    # LMChecklist assertion definitions
├── output_config_file.json           # Platform configuration (SBS Leo)
├── run_id.txt                        # Unique run identifier
└── upload/
    ├── scrape_query.tsv              # Query index file (18-column format)
    └── output/
        ├── control_conversations.tsv     # Control group (Copilot responses)
        └── experiment_conversations.tsv  # Experiment group (ChatGPT responses)
```

## Prerequisites

- Python 3.9+
- pip

## Installation

```bash
# Clone the repo
git clone https://github.com/peymanrah/eval-output-generator.git
cd eval-output-generator

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Input Data

Place your evaluation CSV file at:

```
data/evaluation_consolidated.csv
```

The CSV must contain these columns:

| Column | Description |
|--------|-------------|
| `synthetic_prompt_id` | Unique prompt identifier |
| `synthetic_prompt` | The synthetic prompt text |
| `prompt_sent` | Full prompt sent (may include context prefix) |
| `prompt_scenario` | Scenario/segment name |
| `prompt_variant_type` | Variant type for rule scenarios |
| `expected_response_criteria` | JSON array of assertion rules |
| `context_text` | Text context for grounding |
| `context_url` | URL to scrape for additional context |
| `response_copilot` | Copilot response (used as control) |
| `response_chatgpt` | ChatGPT response (used as experiment) |
| `response_gemini` | Gemini response (used for filtering) |

## Usage

### Full Pipeline (recommended)

```bash
python main.py
```

This runs the complete pipeline:
1. Generates `assertions.yml` from the CSV
2. Generates conversation TSV files with URL context scraping
3. Syncs all files to ensure exact alignment
4. Generates `output_config_file.json`

### Skip URL Scraping (faster)

```bash
python main.py --skip-scraping
```

Uses `context_text` from the CSV instead of scraping URLs. Faster but may have less context data.

### Run Individual Steps

```bash
# Generate only assertions.yml
python generate_assertions.py

# Generate only TSV files
python generate_tsv.py

# Sync files after manual edits
python regenerate_sync.py

# Generate only config file
python generate_config.py
```

## Pipeline Flow

```
evaluation_consolidated.csv
         │
         ├──► generate_assertions.py ──► assertions.yml
         │
         ├──► generate_tsv.py ──► control_conversations.tsv
         │                    ──► experiment_conversations.tsv
         │                    ──► scrape_query.tsv
         │                    ──► run_id.txt
         │
         ├──► regenerate_sync.py ──► Re-syncs assertions.yml
         │                       ──► Re-syncs scrape_query.tsv (18-col)
         │
         └──► generate_config.py ──► output_config_file.json
```

## File Schema Details

### assertions.yml
Follows the LMChecklist format (see `data/reference/O4_assertions.yml` for sample):
```yaml
- id: Segment_Name_SP_000001
  query: User query text
  segmentOne: Segment Name
  segmentTwo: variant_type
  assertions:
  - text: Response should be relevant
    level: important
  - text: Must be accurate
    level: critical
  timestamp: "2026-01-27T12:00:00.000Z"
```

### Conversation TSV Files
7 tab-separated fields per row (no header):
1. **Query** — Utterance with `.json` suffix identifier
2. **QueryMetadata** — JSON with segment, rules, rule_scenario
3. **ExperimentName** — `sydney_control` or `sydney_experiment`
4. **BotConfig** — JSON with Sydney URL
5. **HumanConfig** — JSON (empty object)
6. **MaxTurns** — Integer (1)
7. **Response** — JSON array with conversation data (SydneyReply, WebPageContext, etc.)

### scrape_query.tsv
18-column format with header row: `Utterance`, `Segment 1`, `Segment 2`, `Query Owner`, `Environment`, `Term`, `FRE or Sparkle Prompt`, `CIQ`, `Type`, `Grounding Data Source`, `Data source information`, `Sets`, `annotation`, `label`, `plugins`, `pluginoptions`, `timestamp`, `user_id`

## Reference Files

The `data/reference/` directory contains schema templates:
- `O4_assertions.yml` — Sample assertions.yml format
- `scrape_query_reference.tsv` — Sample scrape_query.tsv with all 18 columns
