"""
Regenerate and Sync All Output Files

Reads the generated conversation TSV files and regenerates assertions.yml
and scrape_query.tsv to ensure EXACT MATCH between all output files.

Run this after generate_tsv.py and generate_assertions.py to ensure
all files are perfectly synchronized.
"""

import os
import json
import re

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
GENERATED_DIR = os.path.join(SCRIPT_DIR, "generated_output")
UPLOAD_DIR = os.path.join(GENERATED_DIR, "upload")
OUTPUT_DIR = os.path.join(UPLOAD_DIR, "output")

CONTROL_PATH = os.path.join(OUTPUT_DIR, "control_conversations.tsv")
ASSERTIONS_PATH = os.path.join(GENERATED_DIR, "assertions.yml")
SCRAPE_QUERY_PATH = os.path.join(UPLOAD_DIR, "scrape_query.tsv")

FIXED_TIMESTAMP = "2026-01-27T12:00:00.000Z"

SCRAPE_QUERY_HEADERS = [
    "Utterance", "Segment 1", "Segment 2", "Query Owner", "Environment",
    "Term", "FRE or Sparkle Prompt", "CIQ", "Type", "Grounding Data Source",
    "Data source information", "Sets", "annotation", "label", "plugins",
    "pluginoptions", "timestamp", "user_id"
]


def extract_unique_queries_from_conversations():
    """Extract unique queries from control_conversations.tsv."""
    with open(CONTROL_PATH, 'r', encoding='utf-8') as f:
        lines = f.read().strip().split('\n')

    queries = []
    seen = set()

    for line in lines:
        cols = line.split('\t')
        if len(cols) < 2:
            continue

        query = cols[0]
        if query in seen:
            continue
        seen.add(query)

        segment = 'General'
        rule_scenario = 'general'
        rules = []

        try:
            metadata = json.loads(cols[1])
            segment = metadata.get('segment', 'General')
            rule_scenario = metadata.get('rule_scenario', 'general')
            rules = metadata.get('rules', [])
        except (json.JSONDecodeError, TypeError):
            pass

        queries.append({
            'query': query,
            'segmentOne': segment,
            'segmentTwo': rule_scenario,
            'rules': rules
        })

    return queries


def create_assertion_id(segment, idx):
    """Create clean assertion ID."""
    clean_segment = re.sub(r'[^a-zA-Z0-9]', '_', str(segment))
    clean_segment = re.sub(r'_+', '_', clean_segment).strip('_')
    clean_segment = clean_segment[:30]
    return f"{clean_segment}_SP_{idx:06d}"


def generate_assertions_yml(queries):
    """Generate assertions.yml matching exact schema."""
    lines = []
    for idx, q in enumerate(queries):
        entry_id = create_assertion_id(q['segmentOne'], idx + 1)

        assertions = []
        if q['rules']:
            for rule in q['rules']:
                if isinstance(rule, str) and rule.strip():
                    level = 'critical' if any(k in rule.lower() for k in ['must', 'should', 'critical']) else 'important'
                    assertions.append({'text': rule.strip(), 'level': level})

        if not assertions:
            assertions = [
                {'text': 'Response should be relevant and helpful', 'level': 'important'},
                {'text': 'Response should be accurate', 'level': 'critical'}
            ]

        lines.append(f"- id: {entry_id}")
        lines.append(f"  query: {q['query']}")
        lines.append(f"  segmentOne: {q['segmentOne']}")
        lines.append(f"  segmentTwo: {q['segmentTwo']}")
        lines.append("  assertions:")
        for a in assertions:
            lines.append(f"  - text: {a['text']}")
            lines.append(f"    level: {a['level']}")
        lines.append(f"  timestamp: '{FIXED_TIMESTAMP}'")

    return '\n'.join(lines)


def generate_scrape_query_tsv(queries):
    """Generate scrape_query.tsv with proper 18-column header."""
    lines = ['\t'.join(SCRAPE_QUERY_HEADERS)]
    for q in queries:
        row = [
            q['query'],        # Utterance
            q['segmentOne'],   # Segment 1
            q['segmentTwo'],   # Segment 2
        ] + [''] * 13 + [      # Empty optional fields
            FIXED_TIMESTAMP,   # timestamp
            ''                 # user_id
        ]
        lines.append('\t'.join(row))
    return '\n'.join(lines)


def verify_alignment(queries, yml_content, tsv_content):
    """Verify perfect alignment between all files."""
    yml_queries = []
    current_query = None
    for line in yml_content.split('\n'):
        if line.startswith('  query:'):
            current_query = line.split(':', 1)[1].strip()
        elif line.startswith('  segmentOne:') and current_query:
            yml_queries.append({'query': current_query, 'segmentOne': line.split(':', 1)[1].strip()})

    tsv_lines = tsv_content.split('\n')
    tsv_queries = []
    for line in tsv_lines[1:]:  # Skip header
        cols = line.split('\t')
        if cols[0]:
            tsv_queries.append({'query': cols[0], 'segmentOne': cols[1] if len(cols) > 1 else ''})

    errors = []
    if len(queries) != len(yml_queries):
        errors.append(f"Count mismatch: queries={len(queries)}, yml={len(yml_queries)}")
    if len(queries) != len(tsv_queries):
        errors.append(f"Count mismatch: queries={len(queries)}, tsv={len(tsv_queries)}")

    for i, (orig, yml, tsv) in enumerate(zip(queries, yml_queries, tsv_queries)):
        if orig['query'] != yml.get('query', ''):
            errors.append(f"Row {i+1}: YML query mismatch")
        if orig['query'] != tsv.get('query', ''):
            errors.append(f"Row {i+1}: TSV query mismatch")
        if orig['segmentOne'] != yml.get('segmentOne', ''):
            errors.append(f"Row {i+1}: YML segmentOne mismatch")
        if orig['segmentOne'] != tsv.get('segmentOne', ''):
            errors.append(f"Row {i+1}: TSV Segment 1 mismatch")

    return errors


def run():
    """Main entry point for sync/regeneration."""
    print("=" * 60)
    print("  Sync & Regenerate All Output Files")
    print("=" * 60)

    print(f"\n  Reading queries from control_conversations.tsv...")
    queries = extract_unique_queries_from_conversations()
    print(f"  Found {len(queries)} unique queries")

    print("\n  Generating assertions.yml...")
    yml_content = generate_assertions_yml(queries)

    print("  Generating scrape_query.tsv (18-column format)...")
    tsv_content = generate_scrape_query_tsv(queries)

    errors = verify_alignment(queries, yml_content, tsv_content)
    if errors:
        print("\n  ALIGNMENT ERRORS:")
        for e in errors[:10]:
            print(f"   {e}")
        return False

    print("  All entries aligned perfectly!")

    print("\n  Writing files...")
    with open(ASSERTIONS_PATH, 'w', encoding='utf-8') as f:
        f.write(yml_content)
    print(f"   -> assertions.yml")

    with open(SCRAPE_QUERY_PATH, 'w', encoding='utf-8') as f:
        f.write(tsv_content)
    print(f"   -> scrape_query.tsv")

    print(f"\n  Sync complete: {len(queries)} entries across all files")
    return True


if __name__ == "__main__":
    run()
