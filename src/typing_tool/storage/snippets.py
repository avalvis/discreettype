import json
import random
from pathlib import Path
from typing import Dict, List, Optional, Set
from ..core.analysis import score_code_for_weak_spots
from .github_api import GitHubClient
from .models import Snippet


CATEGORY_LANGUAGES: Dict[str, Set[str]] = {
    "Python": {"python"},
    "Web Development (TS/JS)": {"typescript", "javascript"},
    "Systems (Rust / Go / C++)": {"rust", "go", "cpp"},
    "Database & SQL": {"sql"},
    "Shell & DevOps (Bash)": {"bash"},
}


class SnippetManager:
    def __init__(self, local_path: Path = Path("data/snippets/curated.json")):
        self.local_path = local_path
        self.gh_client = GitHubClient()

    def get_categories(self) -> List[str]:
        return [
            "Python",
            "Web Development (TS/JS)",
            "Systems (Rust / Go / C++)",
            "Database & SQL",
            "Shell & DevOps (Bash)",
            "Symbol & Pattern Drills",
            "GitHub Explorer",
            "Random Mix",
        ]

    def load_local_snippets(self) -> List[Snippet]:
        path = self.local_path
        if not path.exists():
            alt_path = Path(__file__).parent.parent.parent.parent / self.local_path
            if alt_path.exists():
                self.local_path = alt_path
                path = alt_path
            else:
                return []
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return [Snippet(**s) for s in data]

    def get_snippets_by_category(self, category: str) -> List[Snippet]:
        local_snippets = self.load_local_snippets()
        if not local_snippets:
            return []

        if category == "Random Mix":
            pool = [s for s in local_snippets if "drill" not in s.tags]
            pool = pool or local_snippets
            return random.sample(pool, min(len(pool), 12))

        if category == "Symbol & Pattern Drills":
            drills = [s for s in local_snippets if "drill" in s.tags]
            return drills if drills else local_snippets

        languages = CATEGORY_LANGUAGES.get(category)
        if languages:
            filtered = [
                s for s in local_snippets
                if s.language.lower() in languages and "drill" not in s.tags
            ]
            return filtered

        # Fallback: match by language name or tag directly
        cat_lower = category.lower()
        filtered = [
            s for s in local_snippets
            if s.language.lower() == cat_lower or any(t.lower() == cat_lower for t in s.tags)
        ]
        return filtered if filtered else local_snippets

    def get_weak_spot_snippets(
        self,
        weak_categories: List[str],
        exclude_id: Optional[str] = None,
        limit: int = 8,
    ) -> List[Snippet]:
        """Return snippets ranked by how heavily they exercise the user's weak spots."""
        snippets = self.load_local_snippets()
        if exclude_id:
            snippets = [s for s in snippets if s.id != exclude_id]
        if not snippets:
            return []
        if not weak_categories:
            return random.sample(snippets, min(len(snippets), limit))

        ranked = sorted(
            snippets,
            key=lambda s: score_code_for_weak_spots(s.code, weak_categories),
            reverse=True,
        )
        return ranked[:limit]

    def get_next_snippet(
        self,
        current_snippet: Snippet,
        category: Optional[str] = None,
    ) -> Optional[Snippet]:
        """Pick another snippet from the same category or language."""
        pool = (
            self.get_snippets_by_category(category)
            if category and category != "GitHub Explorer"
            else [
                s for s in self.load_local_snippets()
                if s.language.lower() == current_snippet.language.lower()
            ]
        )
        candidates = [s for s in pool if s.id != current_snippet.id]
        if not candidates:
            all_other = [s for s in self.load_local_snippets() if s.id != current_snippet.id]
            candidates = all_other
        return random.choice(candidates) if candidates else None

    def fetch_random_github_snippet(self, language: str) -> Optional[Snippet]:
        """
        Fetch a random snippet from GitHub. On failure, fall back to a local
        snippet that matches the requested language. Returns ``None`` only
        when nothing is available (offline AND no curated snippet exists for
        the language).
        """
        snippet = self.gh_client.fetch_random_snippet(language)
        if snippet:
            return snippet

        local_snippets = self.load_local_snippets()
        relevant = [s for s in local_snippets if s.language.lower() == language.lower()]
        if relevant:
            return random.choice(relevant)
        return None
