import hashlib
import json
import math
import os
import random
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import requests
from .models import Snippet, normalize_snippet_code


GITHUB_EXT_MAP: Dict[str, Tuple[str, ...]] = {
    "python": (".py",),
    "typescript": (".ts", ".tsx"),
    "javascript": (".js", ".jsx"),
    "sql": (".sql",),
    "bash": (".sh",),
    "rust": (".rs",),
    "go": (".go",),
    "cpp": (".cpp", ".cc", ".hpp"),
}

GITHUB_QUERY_LANG: Dict[str, str] = {
    "cpp": "C++",
    "bash": "Shell",
}

COMMENT_PREFIXES = ("#", "//", "/*", "*", "--", '"""', "'''")


def _is_comment_or_blank(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    return stripped.startswith(COMMENT_PREFIXES)


def extract_clean_snippet_window(
    lines: List[str],
    min_lines: int = 10,
    max_lines: int = 24,
    max_line_length: int = 140,
) -> Optional[Tuple[int, str]]:
    """Select a realistic, code-dense window from a source file.

    Prefers slices without license headers, comment-only blocks, or minified
    lines, and gracefully falls back to a reasonable non-empty slice if the
    file has occasional longer lines.
    """
    if len(lines) < min_lines:
        return None

    window = min(random.randint(min(14, len(lines)), min(max_lines, len(lines))), len(lines))
    max_start = max(0, len(lines) - window)

    candidates = [random.randint(0, max_start) for _ in range(14)]
    fallback: Optional[Tuple[int, str]] = None

    for start_line in candidates:
        slice_lines = lines[start_line : start_line + window]
        # Hard-reject truly minified files (e.g. single 400+ char lines)
        if any(len(line.expandtabs(4)) > 240 for line in slice_lines):
            continue
        code_lines = [line for line in slice_lines if not _is_comment_or_blank(line)]
        if len(code_lines) < max(4, len(slice_lines) // 3):
            continue
        normalized = normalize_snippet_code("\n".join(slice_lines))
        if len(normalized) < 60:
            continue
        lower_sample = normalized.lower()
        if "apache license" in lower_sample or "mit license" in lower_sample or "all rights reserved" in lower_sample:
            continue

        if all(len(line.expandtabs(4)) <= max_line_length for line in slice_lines):
            return (start_line, normalized)
        if fallback is None:
            fallback = (start_line, normalized)

    return fallback


class GitHubClient:
    def __init__(self, cache_dir: Path = Path.home() / ".typing_tool" / "cache"):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / "github_snippets.json"
        self.base_url = "https://api.github.com"
        self.headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "discreet-code-typing-practice",
        }
        token = os.getenv("GITHUB_TOKEN")
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        self._recent_choices: Dict[str, List[str]] = {}

    @staticmethod
    def _normalize_lang(language: str) -> str:
        lang = language.strip().lower()
        if lang == "c++":
            return "cpp"
        return lang

    def _remember_choice(self, language: str, key: str) -> None:
        lang = self._normalize_lang(language)
        recent = self._recent_choices.setdefault(lang, [])
        recent.append(key)
        if len(recent) > 12:
            recent.pop(0)

    def _choose_with_recent(self, language: str, options: List[str], key_prefix: str) -> Optional[str]:
        if not options:
            return None
        lang = self._normalize_lang(language)
        recent = set(self._recent_choices.get(lang, []))
        candidates = [option for option in options if f"{key_prefix}:{option}" not in recent]
        chosen = random.choice(candidates if candidates else options)
        self._remember_choice(lang, f"{key_prefix}:{chosen}")
        return chosen

    def _get_cache(self) -> Dict[str, List[dict]]:
        if not self.cache_file.exists():
            return {}
        try:
            raw = json.loads(self.cache_file.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return {}
            # Normalize legacy mixed-case keys seamlessly
            normalized: Dict[str, List[dict]] = {}
            for k, v in raw.items():
                if isinstance(v, list):
                    normalized.setdefault(self._normalize_lang(k), []).extend(v)
            return normalized
        except Exception:
            return {}

    def _save_to_cache(self, language: str, snippet_data: dict) -> None:
        lang = self._normalize_lang(language)
        cache = self._get_cache()
        bucket = cache.setdefault(lang, [])

        # Deduplicate by id and keep only the last 50 snippets per language
        bucket = [item for item in bucket if item.get("id") != snippet_data.get("id")]
        bucket.append(snippet_data)
        if len(bucket) > 50:
            bucket = bucket[-50:]
        cache[lang] = bucket

        self.cache_file.write_text(json.dumps(cache, indent=4), encoding="utf-8")

    def fetch_random_snippet(self, language: str) -> Optional[Snippet]:
        """Main entry point to get a random snippet from GitHub."""
        lang = self._normalize_lang(language)

        # 1. Try to fetch fresh from GitHub
        snippet = self._fetch_from_github(lang)
        if snippet:
            return snippet

        # 2. Fallback to cache if GitHub fails (rate limit, offline)
        cache = self._get_cache()
        if lang in cache and cache[lang]:
            options = [json.dumps(item, sort_keys=True) for item in cache[lang]]
            selected = self._choose_with_recent(lang, options, "cache")
            if selected is None:
                return None
            data = json.loads(selected)
            data["language"] = lang
            return Snippet(**data)

        return None

    def _fetch_from_github(self, language: str) -> Optional[Snippet]:
        lang = self._normalize_lang(language)
        try:
            per_page = 30
            stars_floor = {
                "sql": 10,
                "bash": 50,
                "python": 100,
                "javascript": 100,
                "typescript": 100,
                "rust": 100,
                "go": 100,
                "cpp": 100,
            }.get(lang, 100)
            query_lang = GITHUB_QUERY_LANG.get(lang, lang)
            search_query = f"stars:>{stars_floor} language:{query_lang}"
            first_page_url = (
                f"{self.base_url}/search/repositories?q={search_query}"
                f"&sort=updated&order=desc&per_page={per_page}&page=1"
            )
            first_resp = requests.get(first_page_url, headers=self.headers, timeout=5)
            if first_resp.status_code != 200:
                return None

            first_payload = first_resp.json()
            total_count = min(first_payload.get("total_count", 0), 1000)
            if total_count <= 0:
                return None

            max_pages = max(1, math.ceil(total_count / per_page))
            page = random.randint(1, min(max_pages, 10))
            if page == 1:
                repos = first_payload.get("items", [])
            else:
                search_url = (
                    f"{self.base_url}/search/repositories?q={search_query}"
                    f"&sort=updated&order=desc&per_page={per_page}&page={page}"
                )
                resp = requests.get(search_url, headers=self.headers, timeout=5)
                if resp.status_code != 200:
                    return None
                repos = resp.json().get("items", [])
            if not repos:
                return None

            repo_options = [f"{r['owner']['login']}/{r['name']}" for r in repos]
            selected_repo = self._choose_with_recent(lang, repo_options, "repo")
            if selected_repo is None:
                return None
            owner, name = selected_repo.split("/", 1)
            repo = next((r for r in repos if r["owner"]["login"] == owner and r["name"] == name), None)
            if repo is None:
                return None
            owner = repo["owner"]["login"]
            name = repo["name"]

            tree_url = f"{self.base_url}/repos/{owner}/{name}/git/trees/{repo['default_branch']}?recursive=1"
            tree_resp = requests.get(tree_url, headers=self.headers, timeout=5)
            if tree_resp.status_code != 200:
                return None

            exts = GITHUB_EXT_MAP.get(lang, (".py",))
            excluded = ("test", "spec", "setup", "__init__", "license", "node_modules", ".min.", "vendor/", "dist/", "build/")
            files = [
                item["path"]
                for item in tree_resp.json().get("tree", [])
                if item.get("type") == "blob"
                and item.get("path", "").endswith(exts)
                and not any(x in item["path"].lower() for x in excluded)
            ]

            if not files:
                return None

            # Try up to 3 files from the repo in case one is comment-only or minified
            for _ in range(min(3, len(files))):
                file_path = self._choose_with_recent(lang, files, f"file:{owner}/{name}")
                if file_path is None:
                    break

                raw_url = f"https://raw.githubusercontent.com/{owner}/{name}/{repo['default_branch']}/{file_path}"
                content_resp = requests.get(raw_url, timeout=5)
                if content_resp.status_code != 200:
                    continue

                extracted = extract_clean_snippet_window(content_resp.text.splitlines())
                if not extracted:
                    continue

                start_line, code = extracted
                snippet_uid = hashlib.sha1(
                    f"{owner}/{name}:{file_path}:{start_line}:{len(code)}".encode("utf-8")
                ).hexdigest()[:12]

                snippet_data = {
                    "id": f"gh-{owner}-{name}-{snippet_uid}",
                    "language": lang,
                    "title": f"{name}: {file_path.split('/')[-1]}",
                    "code": code,
                    "difficulty": "hard",
                    "tags": ["github", "real-world", lang],
                }

                self._save_to_cache(lang, snippet_data)
                return Snippet(**snippet_data)

            return None

        except Exception:
            return None
