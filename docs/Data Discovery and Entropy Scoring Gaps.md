To bridge the gap between messy APIs (like MediaWiki/Fandom) and your entropy scorer, you should insert a **3-stage normalization pipeline** between data fetching and `score_dataset_fields`.

Your MediaWiki example actually highlights the three classic problems of web data discovery: **stringified JSON**, **HTML/citation pollution**, and **sparse/missing records** (like Baan Dar lacking an infobox).

---

### 1. Deterministic Pre-Unpacking (Before the Agent Sees It)

Don't waste agent tokens trying to parse escaped JSON or HTML footnotes. Run a lightweight, generic pre-processor over cached responses before handing samples to the LLM:

* **Auto-parse stringified JSON:** If a string starts with `{` or `[`, attempt `json.loads()` recursively. That immediately turns `pageprops.infoboxes` into traversable data.
* **HTML-to-Data cleaning:** Strip `<sup class="reference">...</sup>` (footnotes), convert `<br/>` into a list delimiter (so `"Merethic Era<br/>Second Era"` becomes `["Merethic Era", "Second Era"]`), and strip remaining `<a>` / `<span>` tags to plain text.
* **Collection normalization:** If the root payload is a dictionary keyed by ID (like `"2796": {...}`), convert it to a list of values.

### 2. "Code-as-Action" Normalization (Agent Writes the Mapper)

Even after unpacking, Fandom's infobox schema is UI-oriented (`type: "group"` -> `data.value` -> `label` / `value`), not key-value oriented. Rather than hardcoding parsers for every API you encounter:

1. Show your agent **2–3 unpacked sample entries** from the cache.
2. Have the agent write a small Python function `normalize(raw_entry) -> dict` (or a JMESPath expression) that extracts clean `label: value` pairs (e.g., pulling `item["data"]["label"]: item["data"]["value"]` out of `infoboxes`).
3. Execute that function across the entire cached dataset to produce a clean, flat cache.

This keeps the LLM out of the loop for the bulk data while still letting it adapt to arbitrary API structures.

### 3. Schema-First LLM Backfill (Handling Entries Like Baan Dar)

Entries without infoboxes shouldn't be discarded immediately, nor should you run an LLM over every entry from scratch.

1. **Discover the schema from the structured subset:** Run your entropy scorer on the entries that *do* have infoboxes (like Ithelia) to pick your final game columns (e.g., `Pantheon`, `Type of deity`, `Era(s) of worship`, `Affiliation`).
2. **Backfill the gaps:** For entries missing those fields (like Baan Dar), pass their `fandomdescription` (or full wiki intro) to a fast, cheap model using **Structured Outputs** constrained to *only* those chosen columns.
3. **Prune low-confidence rows:** If an entry still comes back mostly `null` after backfilling, drop it from the playable pool.

---

### One Upgrade to Your Entropy Scorer: Add `coverage`

On sparse wiki data, entropy alone can mislead your agent. If only 5 out of 500 pages have a `Physical form` field, `None` will dominate the distribution and tank the entropy—or conversely, if you ignore `None`, those 5 unique values will look like a `1.0` score.

Returning both **entropy (computed only on non-null values)** and **coverage (% of entries that have the field)** gives your agent a much clearer signal:

```python
{
  "infobox/Pantheon": {"entropy": 0.42, "coverage": 0.88},
  "infobox/Physical form": {"entropy": 0.91, "coverage": 0.04}
}

```

With that, your agent can easily enforce a rule like *"prefer columns with coverage > 0.6 and entropy between 0.25 and 0.75"*—and know exactly which remaining gaps are worth backfilling from text.