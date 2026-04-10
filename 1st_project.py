# task1_data_collection.py
# TrendPulse – Task 1: Fetch trending stories from HackerNews API
# Author: [Your Name]

import requests       # for making HTTP calls to the API
import json           # for saving data as a JSON file
import os             # for creating the data/ folder
import time           # for sleep between category loops
from datetime import datetime  # for the collected_at timestamp

# ──────────────────────────────────────────────
# CONFIGURATION
# ──────────────────────────────────────────────

# Base URL for all HackerNews API calls
BASE_URL = "https://hacker-news.firebaseio.com/v0"
# Custom header so the API knows who is calling
HEADERS = {"User-Agent": "TrendPulse/1.0"}
# Max stories per category (25 × 5 categories = 125 total)
MAX_PER_CATEGORY = 25
# How many top story IDs to pull from HackerNews
FETCH_TOP_N = 500
# Keywords for each category (all checked case-insensitively)
CATEGORY_KEYWORDS = {
    "technology":    ["ai", "software", "tech", "code", "computer", "data", "cloud", "api", "gpu", "llm"],
    "worldnews":     ["war", "government", "country", "president", "election", "climate", "attack", "global"],
    "sports":        ["nfl", "nba", "fifa", "sport", "game", "team", "player", "league", "championship"],
    "science":       ["research", "study", "space", "physics", "biology", "discovery", "nasa", "genome"],
    "entertainment": ["movie", "film", "music", "netflix", "game", "book", "show", "award", "streaming"],
}
# ──────────────────────────────────────────────
# STEP 1: FETCH THE TOP 500 STORY IDs
# ──────────────────────────────────────────────
def fetch_top_ids():
    """Calls the topstories endpoint and returns the first 500 IDs."""
    url = f"{BASE_URL}/topstories.json"
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()          # raises an error if status != 200
        all_ids = response.json()            # returns a big list of integers
        return all_ids[:FETCH_TOP_N]         # we only need the 
    except Exception as e:
        print(f"[ERROR] Could not fetch top story IDs: {e}")
        return []                            # return empty list so script doesn't crash
# ──────────────────────────────────────────────
# STEP 2: FETCH A SINGLE STORY'S DETAILS
# ──────────────────────────────────────────────
def fetch_story(story_id):
    """Fetches the detail object for one story ID. Returns None if it fails."""
    url = f"{BASE_URL}/item/{story_id}.json"
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        return response.json()               # returns a dict with title, score, etc.
    except Exception as e:
        print(f"[WARNING] Skipping story {story_id}: {e}")
        return None                          # don't crash; just skip this story
# ──────────────────────────────────────────────
# STEP 3: FIGURE OUT A STORY'S CATEGORY
# ──────────────────────────────────────────────
def assign_category(title):
    """
    Checks if any keyword from a category appears in the title.
    Returns the first matching category name, or None if no match.
    """
    if not title:
        return None                          # some stories have no title

    title_lower = title.lower()             # lowercase once for case-insensitive match

    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in title_lower:       # simple substring check
                return category             # return the first category that matches
    return None                             # no category matched
# ──────────────────────────────────────────────
# STEP 4: MAIN PIPELINE – COLLECT STORIES
# ──────────────────────────────────────────────
def collect_stories():
    """
    Main function:
    - Fetches 500 top story IDs
    - For each story, assigns a category based on keywords
    - Collects up to 25 stories per category
    - Returns a flat list of all collected story dicts
    """

    print("Fetching top story IDs from HackerNews...")
    story_ids = fetch_top_ids()

    if not story_ids:
        print("[ERROR] No story IDs fetched. Exiting.")
        return []

    print(f"Got {len(story_ids)} story IDs. Starting collection...\n")

    # This dict tracks how many stories we've saved per category
    # Once a category hits 25, we stop adding to it
    category_counts = {cat: 0 for cat in CATEGORY_KEYWORDS}

    # This is the final list we'll save to JSON
    collected = []

    # Current timestamp – same for all stories in this run
    collected_at = datetime.now().isoformat()

    # Track which category we last slept after (to avoid double-sleeping)
    last_slept_category = None

    for story_id in story_ids:

        # If all categories are full (25 each), stop early
        if all(count >= MAX_PER_CATEGORY for count in category_counts.values()):
            print("All categories are full. Stopping early.")
            break

        # Fetch story details from HackerNews
        story = fetch_story(story_id)

        # Skip if the request failed, or if the item isn't a story
        if not story or story.get("type") != "story":
            continue

        # Get title (some stories might not have one)
        title = story.get("title", "")

        # Assign a category based on keywords in the title
        category = assign_category(title)

        # Skip if title didn't match any category
        if not category:
            continue

        # Skip if this category already has 25 stories
        if category_counts[category] >= MAX_PER_CATEGORY:
            continue

        # ── Sleep once per category (not per story) ──────────────
        # We only sleep when we're about to add to a new category
        if category != last_slept_category:
            if last_slept_category is not None:   # don't sleep before very first story
                print(f"  Switching to category '{category}' – sleeping 2s...")
                time.sleep(2)
            last_slept_category = category
        # ─────────────────────────────────────────────────────────

        # Build the story record with the 7 required fields
        record = {
            "post_id":       story.get("id"),           # unique HackerNews ID
            "title":         title,                      # story headline
            "category":      category,                   # our assigned category
            "score":         story.get("score", 0),      # upvotes
            "num_comments":  story.get("descendants", 0),# comment count
            "author":        story.get("by", "unknown"), # username
            "collected_at":  collected_at,               # when we ran the script
        }
        collected.append(record)
        category_counts[category] += 1
        # Progress update every time a category bucket fills up
        print(f"  [{category}] {category_counts[category]}/{MAX_PER_CATEGORY} – \"{title[:60]}\"")
    return collected
# ──────────────────────────────────────────────
# STEP 5: SAVE TO JSON FILE
# ──────────────────────────────────────────────
def save_to_json(stories):
    """Creates the data/ folder if needed, then saves stories as a JSON file."""
    # Create the data/ directory if it doesn't exist yet
    os.makedirs("data", exist_ok=True)
    # Build filename like: data/trends_20240115.json
    date_str = datetime.now().strftime("%Y%m%d")
    filename = f"data/trends_{date_str}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(stories, f, indent=2, ensure_ascii=False)  # pretty-print, keep unicode
    print(f"\nCollected {len(stories)} stories. Saved to {filename}")
# ──────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────
if __name__ == "__main__":
    stories = collect_stories()
    if stories:
        save_to_json(stories)
    else:
        print("No stories collected. Nothing saved.")