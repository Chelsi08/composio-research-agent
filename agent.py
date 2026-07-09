from google import genai
from google.genai import types
import json
import time
import os
from dotenv import load_dotenv
from apps import APPS

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

def research_app(app):
    prompt = f"""Research this app for Composio. Return ONLY valid JSON, no markdown.

App: {app['name']}
Website: {app['url']}  
Category: {app['category']}

Return ONLY this JSON:
{{
  "name": "{app['name']}",
  "category": "{app['category']}",
  "what_it_does": "one line",
  "auth_methods": ["OAuth2 or API Key or Basic or Token"],
  "self_serve": "yes or no or partial",
  "self_serve_notes": "brief note",
  "api_surface": "REST or GraphQL or Both or None",
  "api_breadth": "broad or medium or narrow",
  "has_mcp": "yes or no or unknown",
  "buildability": "ready or partial or blocked",
  "main_blocker": "none or gated access or no public API or partnership required",
  "docs_url": "docs URL",
  "easy_win": "yes or no"
}}"""

    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt
        )
        text = response.text.strip()
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text.strip())
    except Exception as e:
        print(f"  Error on {app['name']}: {e}")
        return {
            "name": app["name"],
            "category": app["category"],
            "what_it_does": "Research failed",
            "auth_methods": ["unknown"],
            "self_serve": "unknown",
            "self_serve_notes": "error",
            "api_surface": "unknown",
            "api_breadth": "unknown",
            "has_mcp": "unknown",
            "buildability": "unknown",
            "main_blocker": "research failed",
            "docs_url": app["url"],
            "easy_win": "no"
        }
def run_agent():
    results = []
    total = len(APPS)
    
    print(f"Starting research on {total} apps...\n")
    
    for i, app in enumerate(APPS):
        print(f"[{i+1}/{total}] Researching {app['name']}...")
        result = research_app(app)
        results.append(result)
        
        # Save progress every 10 apps
        if (i + 1) % 10 == 0:
            with open("results_partial.json", "w") as f:
                json.dump(results, f, indent=2)
            print(f"  Progress saved ({i+1}/{total})")
        
        # Rate limiting - Gemini free tier
        time.sleep(1)
    
    # Save final results
    with open("results.json", "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"\n✅ Done! Results saved to results.json")
    return results

def analyze_patterns(results):
    """Analyze patterns across all 100 apps"""
    
    # Auth distribution
    auth_counts = {}
    for r in results:
        for auth in r.get("auth_methods", []):
            auth_counts[auth] = auth_counts.get(auth, 0) + 1
    
    # Self-serve distribution
    self_serve_counts = {"yes": 0, "no": 0, "partial": 0, "unknown": 0}
    for r in results:
        sv = r.get("self_serve", "unknown")
        self_serve_counts[sv] = self_serve_counts.get(sv, 0) + 1
    
    # Buildability
    build_counts = {"ready": 0, "partial": 0, "blocked": 0, "unknown": 0}
    for r in results:
        b = r.get("buildability", "unknown")
        build_counts[b] = build_counts.get(b, 0) + 1
    
    # Easy wins
    easy_wins = [r["name"] for r in results if r.get("easy_win") == "yes"]
    
    # Category breakdown
    category_stats = {}
    for r in results:
        cat = r.get("category", "Unknown")
        if cat not in category_stats:
            category_stats[cat] = {"ready": 0, "partial": 0, "blocked": 0}
        build = r.get("buildability", "unknown")
        if build in category_stats[cat]:
            category_stats[cat][build] += 1
    
    # Common blockers
    blocker_counts = {}
    for r in results:
        blocker = r.get("main_blocker", "none")
        if blocker and blocker != "none":
            blocker_counts[blocker] = blocker_counts.get(blocker, 0) + 1
    
    patterns = {
        "auth_distribution": auth_counts,
        "self_serve_distribution": self_serve_counts,
        "buildability_distribution": build_counts,
        "easy_wins": easy_wins,
        "easy_win_count": len(easy_wins),
        "category_stats": category_stats,
        "top_blockers": sorted(blocker_counts.items(), key=lambda x: x[1], reverse=True)
    }
    
    with open("patterns.json", "w") as f:
        json.dump(patterns, f, indent=2)
    
    print("\n📊 KEY PATTERNS:")
    print(f"Auth distribution: {auth_counts}")
    print(f"Self-serve: {self_serve_counts}")
    print(f"Buildability: {build_counts}")
    print(f"Easy wins ({len(easy_wins)}): {easy_wins[:10]}...")
    print(f"Top blockers: {patterns['top_blockers'][:5]}")
    
    return patterns

def verify_sample(results, sample_size=10):
    """Verify accuracy on a random sample"""
    import random
    sample = random.sample(results, sample_size)
    
    print(f"\n🔍 VERIFICATION — Checking {sample_size} apps against known facts...")
    
    verification_results = []
    for app in sample:
        # Re-query with a more specific verification prompt
        verify_prompt = f"""
        Verify these facts about {app['name']}:
        - Auth: {app['auth_methods']}
        - Self-serve: {app['self_serve']}
        - API surface: {app['api_surface']}
        
        Return ONLY JSON:
        {{
          "name": "{app['name']}",
          "auth_correct": true/false,
          "self_serve_correct": true/false,
          "api_correct": true/false,
          "corrections": "any corrections needed or none"
        }}
        """
        try:
            response = model.generate_content(verify_prompt)
            text = response.text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            verification = json.loads(text.strip())
            verification_results.append(verification)
            print(f"  ✓ {app['name']}: auth={verification.get('auth_correct')}, self_serve={verification.get('self_serve_correct')}")
            time.sleep(1)
        except Exception as e:
            print(f"  ✗ {app['name']}: verification failed — {e}")
    
    # Calculate accuracy
    if verification_results:
        auth_accuracy = sum(1 for v in verification_results if v.get('auth_correct')) / len(verification_results)
        serve_accuracy = sum(1 for v in verification_results if v.get('self_serve_correct')) / len(verification_results)
        api_accuracy = sum(1 for v in verification_results if v.get('api_correct')) / len(verification_results)
        overall = (auth_accuracy + serve_accuracy + api_accuracy) / 3
        
        print(f"\n📈 ACCURACY:")
        print(f"  Auth: {auth_accuracy:.0%}")
        print(f"  Self-serve: {serve_accuracy:.0%}")
        print(f"  API surface: {api_accuracy:.0%}")
        print(f"  Overall: {overall:.0%}")
        
        accuracy = {
            "sample_size": sample_size,
            "auth_accuracy": auth_accuracy,
            "self_serve_accuracy": serve_accuracy,
            "api_accuracy": api_accuracy,
            "overall_accuracy": overall,
            "details": verification_results
        }
        
        with open("verification.json", "w") as f:
            json.dump(accuracy, f, indent=2)
        
        return accuracy
    return {}

if __name__ == "__main__":
    # Step 1: Run research agent
    results = run_agent()
    
    # Step 2: Analyze patterns
    patterns = analyze_patterns(results)
    
    # Step 3: Verify sample
    accuracy = verify_sample(results, sample_size=10)
    
    print("\n✅ All done! Now run: python build_html.py")