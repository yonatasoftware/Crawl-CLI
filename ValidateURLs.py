import re
import requests
from urllib.parse import urlparse

# Read your file
file_path = "daniel_tunkelang_urls.md"  # update path if needed
with open(file_path, "r") as f:
    content = f.read()

# Extract URLs using regex
url_pattern = re.compile(r'(https?://[^\s\)]+)')
urls = [u.strip('"\')') for u in url_pattern.findall(content)]

# Validate URL format
def is_valid_url(url):
    try:
        result = urlparse(url)
        return all([result.scheme in ["http", "https"], result.netloc])
    except:
        return False

valid_urls = [u for u in urls if is_valid_url(u)]

# Check reachability + extract title
results = []
for url in valid_urls:
    try:
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            title_match = re.search(r"<title>(.*?)</title>", r.text, re.IGNORECASE | re.DOTALL)
            title = title_match.group(1).strip() if title_match else "No Title Found"
            results.append((url, "OK", title))
        else:
            results.append((url, f"HTTP {r.status_code}", ""))
    except Exception as e:
        results.append((url, "Error", str(e)))

# Print summary
print(f"Total URLs: {len(urls)}")
print(f"Valid URLs: {len(valid_urls)}")
print(f"Checked: {len(results)}")

for url, status, title in results[:20]:  # show first 20 results
    print(f"{status} | {title} | {url}")
