"""
TSV File Generator for Copilot Evaluation Platform

Generates control_conversations.tsv, experiment_conversations.tsv, and scrape_query.tsv
from evaluation_consolidated.csv with context scraping from URLs.

Following Official Conversation File Data Schema.
"""

import pandas as pd
import json
import requests
import re
import os
import time
import uuid
from urllib.parse import urlparse

# Paths (relative to script location)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(SCRIPT_DIR, "data", "evaluation_consolidated.csv")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "generated_output")
UPLOAD_DIR = os.path.join(OUTPUT_DIR, "upload")
CONVERSATIONS_DIR = os.path.join(UPLOAD_DIR, "output")

MIN_RESPONSE_LENGTH = 200

DEFAULT_LOCATION = {
    "country": "United States",
    "countryConfidence": 10,
    "state": "Washington",
    "city": "Redmond",
    "cityConfidence": 10,
    "zipCode": "98073",
    "timeZoneOffset": -8,
    "dma": 819,
    "latitude": 47.6697,
    "longitude": -122.095
}

DEFAULT_TIME = "2023-07-31T07:08:59.1532379+00:00"


def sanitize_tsv_field(text):
    """Sanitize text for TSV fields. Replaces newlines and tabs with spaces."""
    if not text:
        return ""
    text = str(text)
    text = text.replace('\r\n', ' ').replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
    text = re.sub(r' +', ' ', text)
    return text.strip()


def extract_text_from_html(html):
    """Extract readable text from HTML content."""
    html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<head[^>]*>.*?</head>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<nav[^>]*>.*?</nav>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<footer[^>]*>.*?</footer>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<[^>]+>', ' ', html)
    html = html.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<')
    html = html.replace('&gt;', '>').replace('&quot;', '"').replace('&#39;', "'")
    html = re.sub(r'\s+', ' ', html)
    return html.strip()


def fetch_url_content(url, timeout=20):
    """Fetch content from a URL for context grounding."""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
        }

        response = requests.get(url, headers=headers, timeout=timeout, verify=True)

        if response.status_code == 200:
            content_type = response.headers.get('Content-Type', '')

            if 'application/pdf' in content_type or url.endswith('.pdf'):
                return f"[Reference Document: PDF available at {url}.]"

            if 'text/html' in content_type:
                text = extract_text_from_html(response.text)
                if len(text) > 10000:
                    text = text[:10000] + "... [Content truncated]"
                return text

            return f"[Document available at: {url}]"
        else:
            return f"[Unable to fetch: {url} (Status: {response.status_code})]"

    except requests.Timeout:
        return f"[Timeout fetching: {url}]"
    except Exception as e:
        return f"[Error fetching {url}: {str(e)[:80]}]"


def scrape_urls(urls_dict):
    """Scrape all URLs sequentially with progress."""
    print(f"\n  Scraping {len(urls_dict)} URLs for context...")
    scraped = {}

    for i, (prompt_id, url) in enumerate(urls_dict.items(), 1):
        print(f"   [{i}/{len(urls_dict)}] {prompt_id}: {url[:50]}...", end=" ")
        content = fetch_url_content(url)
        scraped[prompt_id] = content

        if any(x in content for x in ['[Error', '[Timeout', '[Unable']):
            print("warning")
        else:
            print(f"ok ({len(content)} chars)")

        time.sleep(0.5)

    return scraped


def build_query_metadata(row):
    """Build QueryMetadata JSON (Field 2 in TSV schema)."""
    metadata = {
        "segment": str(row.get('prompt_scenario', 'General-Query')),
        "dataset_type": 1
    }

    expected_criteria = row.get('expected_response_criteria', '')
    if expected_criteria and pd.notna(expected_criteria):
        try:
            if isinstance(expected_criteria, str):
                if expected_criteria.startswith('['):
                    rules = json.loads(expected_criteria)
                    if rules:
                        metadata['rules'] = rules
                elif expected_criteria.startswith('"['):
                    rules = json.loads(json.loads(expected_criteria))
                    if rules:
                        metadata['rules'] = rules
        except (json.JSONDecodeError, TypeError):
            pass

    variant_type = row.get('prompt_variant_type', '')
    if variant_type and pd.notna(variant_type):
        metadata['rule_scenario'] = str(variant_type)

    return json.dumps(metadata)


def build_response_json(row, response_text, context_content="", variant="control"):
    """Build the Response JSON array (Field 7 in TSV schema)."""
    human_query = row.get('synthetic_prompt', '')
    if pd.isna(human_query) or not human_query:
        human_query = row.get('prompt_sent', '')

    conv_id = f"q{int(time.time() * 1000)}" if variant == "control" else str(uuid.uuid4())

    suggestions = [
        {"text": "", "messageType": "Suggestion", "contentOrigin": "SuggestionChipsFalconService"},
        {"text": "", "messageType": "Suggestion", "contentOrigin": "SuggestionChipsFalconService"}
    ]

    if pd.notna(response_text):
        response_text = str(response_text)
    else:
        response_text = ""

    conversation = [{
        "Time": DEFAULT_TIME,
        "Location": DEFAULT_LOCATION,
        "Human": str(human_query) if pd.notna(human_query) else "",
        "SydneySearches": [{}],
        "SydneyReply": [response_text],
        "SydneySuggestion": suggestions,
        "SydneyAdsQuery": [],
        "BotHiddentActions": [
            "InternalSearchQuery",
            "InternalSearchResult",
            "InternalActionMarker",
            "InternalLoaderMessage"
        ],
        "requestId": "",
        "filtered_search": [],
        "WebPageContext": str(context_content) if context_content else "",
        "ConversationId": conv_id
    }]

    return json.dumps(conversation, ensure_ascii=False)


def create_query_string(row):
    """Create the Query string (Field 1) with source file identifier suffix."""
    prompt = row.get('synthetic_prompt', '')
    prompt_id = row.get('synthetic_prompt_id', 'unknown')

    if pd.isna(prompt) or not prompt:
        prompt = str(row.get('prompt_sent', ''))[:150]

    prompt_text = str(prompt)
    if len(prompt_text) > 100:
        prompt_text = prompt_text[:100]

    prompt_text = sanitize_tsv_field(prompt_text)
    return f"{prompt_text}-{prompt_id}.json"


def generate_tsv_files(df, scraped_contexts):
    """Generate the 3 TSV files according to official schema."""
    os.makedirs(CONVERSATIONS_DIR, exist_ok=True)
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    control_rows = []
    experiment_rows = []
    scrape_query_rows = []

    print(f"\n  Building TSV data for {len(df)} rows...")

    for idx, row in df.iterrows():
        prompt_id = row.get('synthetic_prompt_id', '')

        context_content = ""
        if prompt_id in scraped_contexts:
            context_content = scraped_contexts[prompt_id]

        if not context_content or len(context_content) < 50:
            ctx_text = row.get('context_text', '')
            if pd.notna(ctx_text) and ctx_text:
                context_content = str(ctx_text)

        query_string = create_query_string(row)
        query_metadata = build_query_metadata(row)
        sydney_config = json.dumps({"url": "https://sdf.cortana.ai/turingBot"})
        human_config = json.dumps({})
        max_turn = 1

        control_response = build_response_json(row, row.get('response_copilot', ''), context_content, "control")
        experiment_response = build_response_json(row, row.get('response_chatgpt', ''), context_content, "experiment")

        control_rows.append([query_string, query_metadata, "sydney_control", sydney_config, human_config, max_turn, control_response])
        experiment_rows.append([query_string, query_metadata, "sydney_experiment", sydney_config, human_config, max_turn, experiment_response])

        segment = row.get('prompt_scenario', 'General-Query')
        scrape_query_rows.append([query_string, segment])

    print("\n  Writing TSV files...")

    control_path = os.path.join(CONVERSATIONS_DIR, "control_conversations.tsv")
    with open(control_path, 'w', encoding='utf-8', newline='') as f:
        for row in control_rows:
            f.write('\t'.join(str(cell) for cell in row) + '\n')
    print(f"   -> control_conversations.tsv ({len(control_rows)} rows)")

    experiment_path = os.path.join(CONVERSATIONS_DIR, "experiment_conversations.tsv")
    with open(experiment_path, 'w', encoding='utf-8', newline='') as f:
        for row in experiment_rows:
            f.write('\t'.join(str(cell) for cell in row) + '\n')
    print(f"   -> experiment_conversations.tsv ({len(experiment_rows)} rows)")

    scrape_query_path = os.path.join(UPLOAD_DIR, "scrape_query.tsv")
    with open(scrape_query_path, 'w', encoding='utf-8', newline='') as f:
        for row in scrape_query_rows:
            f.write('\t'.join(str(cell) for cell in row) + '\n')
    print(f"   -> scrape_query.tsv ({len(scrape_query_rows)} rows)")

    run_id = str(uuid.uuid4())
    run_id_path = os.path.join(OUTPUT_DIR, "run_id.txt")
    with open(run_id_path, 'w') as f:
        f.write(run_id)
    print(f"   -> run_id.txt ({run_id})")

    return len(control_rows)


def validate_output():
    """Validate the generated TSV files."""
    print("\n  Validating output files...")

    control_path = os.path.join(CONVERSATIONS_DIR, "control_conversations.tsv")
    with open(control_path, 'r', encoding='utf-8') as f:
        first_line = f.readline().strip()
        fields = first_line.split('\t')
        print(f"   Control: {len(fields)} fields per row")
        try:
            response = json.loads(fields[-1])
            if isinstance(response, list) and len(response) > 0:
                print(f"   Response JSON: valid array")
                if 'WebPageContext' in response[0]:
                    print(f"   WebPageContext: present ({len(response[0].get('WebPageContext', ''))} chars)")
                if isinstance(response[0].get('SydneyReply'), list):
                    print(f"   SydneyReply: valid list format")
        except Exception as e:
            print(f"   Response JSON: FAILED - {e}")

    experiment_path = os.path.join(CONVERSATIONS_DIR, "experiment_conversations.tsv")
    with open(experiment_path, 'r', encoding='utf-8') as f:
        first_line = f.readline().strip()
        fields = first_line.split('\t')
        print(f"   Experiment: {len(fields)} fields per row")
        if fields[2] == "sydney_experiment":
            print(f"   Experiment name: correct")


def run(skip_scraping=False):
    """Main entry point for TSV generation."""
    print("=" * 60)
    print("  TSV File Generator for Copilot Evaluation Platform")
    print("=" * 60)

    print(f"\n  Loading: {CSV_PATH}")
    df = pd.read_csv(CSV_PATH)
    print(f"  Total rows: {len(df)}")

    print(f"\n  Filtering rows with valid responses (>{MIN_RESPONSE_LENGTH} chars)...")

    def check_len(val):
        return not pd.isna(val) and len(str(val)) > MIN_RESPONSE_LENGTH

    valid_mask = (
        df['response_copilot'].apply(check_len) &
        df['response_chatgpt'].apply(check_len) &
        df['response_gemini'].apply(check_len)
    )
    df_valid = df[valid_mask].copy()
    print(f"  Valid rows: {len(df_valid)}")

    target_count = min(100, len(df_valid))
    df_valid = df_valid.head(target_count)
    print(f"  Using: {target_count} rows")

    scraped_contexts = {}
    if not skip_scraping:
        urls_to_scrape = {}
        for idx, row in df_valid.iterrows():
            prompt_id = row.get('synthetic_prompt_id', '')
            context_url = row.get('context_url', '')
            if pd.notna(context_url) and str(context_url).strip().startswith('http'):
                urls_to_scrape[prompt_id] = str(context_url).strip()

        print(f"\n  URLs requiring scraping: {len(urls_to_scrape)}")

        if urls_to_scrape:
            scraped_contexts = scrape_urls(urls_to_scrape)
            successful = sum(1 for c in scraped_contexts.values()
                           if not any(x in c for x in ['[Error', '[Timeout', '[Unable']))
            print(f"\n  Successfully scraped: {successful}/{len(urls_to_scrape)}")
    else:
        print("\n  Skipping URL scraping (using context_text from CSV)")

    row_count = generate_tsv_files(df_valid, scraped_contexts)
    validate_output()

    print(f"\n  TSV generation complete: {row_count} rows processed")
    return row_count


if __name__ == "__main__":
    run()
