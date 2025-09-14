✅ Step 1: Create a Golden Set of Titles

Go to the original page, scroll to the bottom, and collect all titles.

Store this list as the reference dataset (Golden Set).

✅ Step 2: Crawl and Extract Titles + URLs

Run your crawler to fetch titles and their URLs.

Save them in a structured format (e.g., JSON, CSV).

✅ Step 3: Validate Titles Against Golden Set

Compare crawled titles with the golden set.

Checks:

No missing titles (coverage ≥ 95%).

No extra/unexpected titles (exact match required).

✅ Step 4: Validate URL Format

For each crawled title, check if its URL resembles the title.

Example: My Article Title → my-article-title in URL.

Implement a function to normalize the title (lowercase, replace spaces with -/_) and compare with the URL.

✅ Step 5: Random Sampling of URLs

Randomly select ~10–20% of the crawled URLs.

For each sampled URL:

Ensure it does not return 404.

Fetch the page and check if the page content matches the title.

✅ Step 6: Automate Tests (TDD Style)

Write automated tests for:

Title coverage vs golden set.

URL format vs title.

Random URL sampling (status check + title-content check).

Mark crawl successful only if all tests pass.