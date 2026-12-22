✦ 1. Why Summaries Are Truncated (Ending in ...) or Missing

  The truncation is not caused by your local Python code. It is an artifact of how Fandom’s MediaWiki Action API
  operates:

  The Underlying Cause
  In src/agents/gameAgents/dataDiscoveryAgents.py:

   1 params = {
   2     ...
   3     "prop": "extracts|pageprops|info",
   4     "explaintext": "1",
   5     ...
   6 }
  And in _normalize_wiki_page:

   1 raw_summary = page.get("extract") or pageprops.get("fandomdescription", "")

   1. prop=extracts Is Disabled on Fandom: Fandom wikis do not have MediaWiki's TextExtracts extension active. When
      querying prop=extracts, the API silently ignores it—page.get("extract") returns None 100% of the time.
   2. Fallback to fandomdescription: Because extract is None, your code falls back to
      pageprops.get("fandomdescription").
   3. fandomdescription Is an SEO Snippet: This is Fandom’s auto-generated OpenGraph/meta-description snippet for
      Google search previews. Fandom intentionally hard-caps it at ~500–530 characters and appends ....
   4. Why Maiden in Black Had summary: "": Older wikis or certain page setups (like Demon's Souls Fandom) do not
      generate fandomdescription in pageprops at all. Since extract was also absent, raw_summary defaulted to "".

  How to Fetch the Full, Untruncated Lead Section
  To get the actual introductory text from MediaWiki/Fandom without ellipses, use the lead section query:
   * Option A (Raw Wikitext of Section 0): Query prop=revisions&rvprop=content&rvsection=0. This returns the
     un-truncated opening text (e.g. Maiden in Black returns the full lead paragraph).
   * Option B (Parsed HTML of Section 0): Query action=parse&page=<title>&prop=text&section=0 and pass it through
     your existing agentUtil.clean_html() utility to strip HTML tags.

  ---

  2. Solving Token Usage & Ranking (Concern 1)

  If you add an AI-augmentation step, running it during raw data discovery on every record before knowing what
  columns you need will quickly exhaust tokens. Here is how to keep token usage low and predictable:

  A. Schema-First Targeted Backfill (Do Not Enrich Blindly)
  Instead of asking an LLM to "extract all attributes" during discovery:
   1. Let the game-type agent decide on 5–8 target columns first (e.g., Origin Game, Role, Species/Lineage,
      Affiliation).
   2. Run the AI augmentation only on records that are missing those target columns.
   3. Use Structured Outputs (JSON Schema) constrained strictly to the missing keys. This keeps prompt input and
      output minimal.

  B. Ranking & Culling Candidates Before LLM Call
  Trivia/dle games only need 20 to 50 solid, recognizable entries. You can rank records before passing them to the
  model using free signals from the MediaWiki API:
   1. Backlink Count (prop=linkshere): Major characters (Malenia, Priscilla, Maiden in Black) have hundreds of
      incoming wiki links; minor stubs have only 1 or 2.
   2. Page Length (prop=info&inprop=url): The length byte count tells you immediately if an article is a fleshed-out
      character profile or a 2-line stub.
   3. Page Views (prop=pageviews or list=mostviewed): Sort by view count to capture the most iconic entities.
   4. Cap the Pool: Filter to the top 30–40 ranked records before any LLM step.

  C. Batching Records
  Instead of 1 turn per character:
   * Batch 10 character summaries per LLM request.
   * 10 summaries (~150 words each) is ~1,500 words (~2,000 tokens). Enriching an entire 30-character game dataset
     takes only 3 fast API calls (~6,000–8,000 input tokens total), which is negligible.

  ---

  3. Recommended Steps for Cross-Source Synthesis

  Using fromsoft_barefoot_characters as the blueprint, here are the concrete steps to enable the agent suite to
  handle multi-source data:

    1 [Fetch from Multiple Sources]
    2         │
    3         ▼
    4 [1. Inject Source-Level Metadata (Game, URL domain, Category)]
    5         │
    6         ▼
    7 [2. Fix Lead Text Extraction (revisions rvsection=0)]
    8         │
    9         ▼
   10 [3. Rank & Cull Candidates (Top 30-40 by page length/backlinks)]
   11         │
   12         ▼
   13 [4. Schema Definition (Pick Canonical, Cross-Domain Columns)]
   14         │
   15         ▼
   16 [5. Targeted AI Backfill (Batch-fill missing columns from lead text)]
   17         │
   18         ▼
   19 [6. Soft Tolerance in save_attribute_game_metadata]

  Step 1: Inject Source Metadata Automatically
  When scraping across different wikis, the source domain itself is valuable data. At ingestion time, attach:
   * source_game: Derived from the wiki domain (e.g., eldenring.fandom.com → "Elden Ring", darksouls.fandom.com →
     "Dark Souls III").
  This gives you an immediate column with 100% coverage and great entropy without using any LLM tokens.

  Step 2: Fix Lead Section Ingestion
  Update discover_and_fetch_mediawiki to retrieve rvsection=0 (or parse section=0) so the summary field contains the
  actual opening 1–2 paragraphs rather than the 500-character truncated SEO blurb.

  Step 3: Establish Canonical Columns
  When data comes from multiple sources, raw infobox keys will never align (e.g., Elden Ring uses Lineage / Parents,
  while Dark Souls uses Appears in / Drops).
   * Have the game agent select or map to canonical concepts that apply across games (e.g., Game, Role/Occupation,
     Species/Lineage, Gender, Location/Region).

  Step 4: Add the AI-Enrichment Agent
  Create a single-turn enrichment_agent:
   * Input: Target schema keys + batches of 5–10 character names with their unabridged lead summaries.
   * Output: JSON list matching the target schema.
   * Fallback: If an attribute cannot be found in the text, set it to null (or "Unknown").

  Step 5: Adjust column_tolerance in save_attribute_game_metadata
  The current hardcoded column_tolerance = 1 in save_attribute_game_metadata is overly strict for diverse datasets:
   * If a game has 6 columns, requiring 5 to be non-null prunes almost anything with slight schema gaps.
   * Change this to either a percentage threshold (e.g., must have at least 50–60% of columns) or allow the frontend
     to gracefully display "-" or "N/A" for missing attributes.