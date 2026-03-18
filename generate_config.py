"""
Generate output_config_file.json for the evaluation platform.

Creates the configuration file that specifies evaluation settings,
experiment configurations, and parser options.
"""

import json
import os
import uuid

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "generated_output")
CONFIG_OUTPUT = os.path.join(OUTPUT_DIR, "output_config_file.json")


def run(input_folder=None):
    """Generate the output config file."""
    print("=" * 60)
    print("  Config File Generator")
    print("=" * 60)

    if input_folder is None:
        input_folder = str(uuid.uuid4())

    config = {
        "use_parallel_scraping": False,
        "configs_in_json": {
            "pileo": False,
            "contextleo": False,
            "stewieleo": False,
            "opgsummleo": False,
            "scleo": False,
            "sbsleo": True,
            "sbsleov2": False,
            "sbsleov3": False,
            "groundleo_claimbreak": False,
            "teamsgroundleo": False,
            "lmchecklist": False,
            "ruleleo": False,
            "options": ["skip_scraping"],
            "scenario": "bizchat",
            "conversations": {
                "input_folder": input_folder,
                "input_file": "scrape_query.tsv",
                "lmchecklist_input_file": "lmchecklist/perahmat-assertions.yml",
                "has_header": True,
                "output_folder": "output",
                "language": "auto",
                "exp_configs": [
                    {
                        "exp_name": "control",
                        "is_baseline": True,
                        "sydney": {
                            "url": "https://substrate.office.com/m365Copilot",
                            "option_sets": "enterprise_flux_web,enterprise_flux_work,enterprise_toolbox_with_skdsstore,disable_action_confirmation"
                        }
                    },
                    {
                        "exp_name": "experiment",
                        "sydney": {
                            "url": "https://substrate.office.com/m365Copilot",
                            "option_sets": "enterprise_flux_web,enterprise_flux_work,enterprise_toolbox_with_skdsstore,disable_action_confirmation"
                        }
                    }
                ]
            },
            "parsers": "SearchRelevanceParser"
        },
        "use_comet": True
    }

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(CONFIG_OUTPUT, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2)

    print(f"\n  Written: output_config_file.json")
    print(f"  Input folder: {input_folder}")
    print(f"  SBS Leo: enabled")
    print(f"  Options: skip_scraping")
    return config


if __name__ == "__main__":
    run()
