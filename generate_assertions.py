"""
Assertions Generator (LMChecklist Format)

Generates assertions.yml from evaluation_consolidated.csv,
matching the exact schema from O4_assertions.yml template.
"""

import json
import re
import os
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(SCRIPT_DIR, "data", "evaluation_consolidated.csv")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "generated_output")
ASSERTIONS_OUTPUT = os.path.join(OUTPUT_DIR, "assertions.yml")

FIXED_TIMESTAMP = "2026-01-27T12:00:00.000Z"

MIN_RESPONSE_LENGTH = 200


def sanitize_yaml_field(text):
    """Sanitize text for YAML fields. Replaces newlines and tabs with spaces."""
    if not text:
        return ""
    text = str(text)
    text = text.replace('\r\n', ' ').replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
    text = re.sub(r' +', ' ', text)
    return text.strip()


def extract_clean_query(prompt_sent):
    """Extract just the user query without context prefix."""
    if pd.isna(prompt_sent):
        return ""
    text = str(prompt_sent)
    if '\n---\n' in text:
        parts = text.split('\n---\n', 1)
        if len(parts) > 1:
            return parts[1].strip()
    return text.strip()


def determine_level(rule_text):
    """Determine assertion level based on rule keywords."""
    rule_lower = rule_text.lower()
    if any(kw in rule_lower for kw in ['must', 'critical', 'required', 'concise', 'should not', 'never']):
        return 'critical'
    return 'important'


def create_assertion_id(segment, prompt_id):
    """Create clean assertion ID."""
    clean_segment = re.sub(r'[^a-zA-Z0-9]', '_', str(segment))
    clean_segment = re.sub(r'_+', '_', clean_segment).strip('_')
    clean_segment = clean_segment[:30]
    return f"{clean_segment}_{prompt_id}"


def run():
    """Main entry point for assertions generation."""
    print("=" * 60)
    print("  Assertions Generator (LMChecklist Format)")
    print("=" * 60)

    print(f"\n  Loading: {CSV_PATH}")
    df = pd.read_csv(CSV_PATH)

    df = df[df['response_copilot'].str.len() > MIN_RESPONSE_LENGTH].reset_index(drop=True)
    print(f"  Valid rows: {len(df)}")

    assertions_list = []

    for idx, row in df.iterrows():
        prompt_id = row.get('synthetic_prompt_id', f'SP_{idx:06d}')

        clean_query = sanitize_yaml_field(extract_clean_query(row.get('prompt_sent', '')))
        segment = row.get('prompt_scenario', 'General')
        rule_scenario = row.get('prompt_variant_type', 'general')

        # Parse rules from expected_response_criteria
        rules = []
        rules_col = row.get('expected_response_criteria', '')
        if pd.notna(rules_col):
            rules_str = str(rules_col).strip()
            if rules_str.startswith('['):
                try:
                    rules = json.loads(rules_str)
                except (json.JSONDecodeError, TypeError):
                    pass
            elif rules_str:
                rules = [r.strip() for r in rules_str.split(';') if r.strip()]

        # Build assertions array
        assertions = []
        if rules:
            for rule in rules:
                if isinstance(rule, str) and rule.strip():
                    assertions.append({
                        'text': rule.strip(),
                        'level': determine_level(rule)
                    })

        if not assertions:
            assertions = [
                {'text': 'Response should be relevant and helpful', 'level': 'important'},
                {'text': 'Response should be accurate', 'level': 'critical'}
            ]

        if not any(a['level'] == 'critical' for a in assertions):
            assertions.append({
                'text': 'Should be concise while covering all critical points',
                'level': 'critical'
            })

        entry = {
            'id': create_assertion_id(segment, prompt_id),
            'query': clean_query,
            'segmentOne': segment,
            'segmentTwo': rule_scenario if rule_scenario else 'general',
            'assertions': assertions,
            'timestamp': FIXED_TIMESTAMP
        }
        assertions_list.append(entry)

    # Write YAML manually to match exact format of LMChecklist schema
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"\n  Writing {ASSERTIONS_OUTPUT}...")

    with open(ASSERTIONS_OUTPUT, 'w', encoding='utf-8') as f:
        for entry in assertions_list:
            f.write(f"- id: {entry['id']}\n")
            f.write(f"  query: {entry['query']}\n")
            f.write(f"  segmentOne: {entry['segmentOne']}\n")
            f.write(f"  segmentTwo: {entry['segmentTwo']}\n")
            f.write(f"  assertions:\n")
            for assertion in entry['assertions']:
                f.write(f"  - text: {assertion['text']}\n")
                f.write(f"    level: {assertion['level']}\n")
            f.write(f'  timestamp: "{entry["timestamp"]}"\n')

    print(f"  Created assertions.yml with {len(assertions_list)} entries")
    return len(assertions_list)


if __name__ == "__main__":
    run()
