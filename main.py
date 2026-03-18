"""
Evaluation Output Generator - Main Pipeline

Orchestrates the full pipeline to generate all required output files
for the Copilot evaluation platform:

  1. assertions.yml          - LMChecklist assertion definitions
  2. output_config_file.json - Platform configuration
  3. control_conversations.tsv    - Control group responses
  4. experiment_conversations.tsv - Experiment group responses
  5. scrape_query.tsv             - Query index file
  6. run_id.txt                   - Unique run identifier

Usage:
    python main.py                  # Full pipeline (with URL scraping)
    python main.py --skip-scraping  # Skip URL scraping (faster, uses CSV context)
"""

import argparse
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def main():
    parser = argparse.ArgumentParser(
        description="Generate evaluation output files for Copilot evaluation platform"
    )
    parser.add_argument(
        '--skip-scraping',
        action='store_true',
        help='Skip URL scraping for context (uses context_text from CSV instead)'
    )
    args = parser.parse_args()

    # Verify input data exists
    csv_path = os.path.join(SCRIPT_DIR, "data", "evaluation_consolidated.csv")
    if not os.path.exists(csv_path):
        print(f"ERROR: Input CSV not found: {csv_path}")
        print("Place your evaluation_consolidated.csv in the data/ directory.")
        sys.exit(1)

    print()
    print("=" * 60)
    print("  EVALUATION OUTPUT GENERATOR")
    print("  Full Pipeline")
    print("=" * 60)

    # Step 1: Generate assertions.yml from CSV
    print("\n" + "-" * 60)
    print("  STEP 1: Generate assertions.yml")
    print("-" * 60)
    import generate_assertions
    assertion_count = generate_assertions.run()

    # Step 2: Generate TSV files (conversations + scrape_query)
    print("\n" + "-" * 60)
    print("  STEP 2: Generate TSV files")
    print("-" * 60)
    import generate_tsv
    row_count = generate_tsv.run(skip_scraping=args.skip_scraping)

    # Step 3: Sync all files (regenerate assertions.yml and scrape_query.tsv from conversations)
    print("\n" + "-" * 60)
    print("  STEP 3: Sync all output files")
    print("-" * 60)
    import regenerate_sync
    success = regenerate_sync.run()

    if not success:
        print("\nERROR: Sync step failed. Output files may be inconsistent.")
        sys.exit(1)

    # Step 4: Generate config file
    print("\n" + "-" * 60)
    print("  STEP 4: Generate output_config_file.json")
    print("-" * 60)
    import generate_config
    generate_config.run()

    # Summary
    output_dir = os.path.join(SCRIPT_DIR, "generated_output")
    print("\n" + "=" * 60)
    print("  PIPELINE COMPLETE")
    print("=" * 60)
    print(f"\n  Output directory: {output_dir}")
    print(f"\n  Generated files:")
    print(f"    generated_output/")
    print(f"      assertions.yml            ({assertion_count} entries)")
    print(f"      output_config_file.json")
    print(f"      run_id.txt")
    print(f"      upload/")
    print(f"        scrape_query.tsv         ({row_count} rows)")
    print(f"        output/")
    print(f"          control_conversations.tsv    ({row_count} rows)")
    print(f"          experiment_conversations.tsv ({row_count} rows)")
    print()


if __name__ == "__main__":
    main()
