"""Measures how well an engine cuts words into their parts, against evals/words.json.

    python -m evals.run wiktionary                                  # the template reader, no key needed
    python -m evals.run gemini --model gemini-3.5-flash-lite        # GEMINI_API_KEY from the env or .env
    python -m evals.run gemini --model gemini-3.8-flash --thinking low
    python -m evals.run claude --model claude-opus-5-5              # ANTHROPIC_API_KEY or `ant auth login`; billed

Each word is sent alone, with the same Wiktionary excerpts the app would send.
The excerpts are saved in evals/cache/ on the first run, so later runs (and
other engines) read exactly the same sources; --refresh fetches them again.

Scores, per engine:
- right: the segments match one of the accepted breakdowns exactly;
- boundary F1: how many of the cut points match the closest accepted breakdown
  (partial credit for bio + degradable against bio + degrad + able);
- misspelt: segments that don't spell the word (the app drops those answers);
- failed: errors, or no answer for the word;
- seconds: median and slowest call.

Results go to evals/results/<engine>-<model>-<date>.json, one record per word.
"""

import argparse
import asyncio
import json
import statistics
import time
from dataclasses import asdict
from datetime import date
from pathlib import Path

import httpx

from app import gemini as gemini_module
from app.cache import TTLCache
from app.config import settings
from app.etymology import EtymologyError, WordAnalysis, WordRequest
from app.wiktionary import Entry, Lookup, Wiktionary

HERE = Path(__file__).parent
WORDS = HERE / "words.json"
CACHE = HERE / "cache" / "wiktionary.json"
RESULTS = HERE / "results"


# --- scoring -------------------------------------------------------------------

def cuts(segments: list[str]) -> set[int]:
    """The positions between segments: bio + degrad + able -> {3, 9}."""
    out, at = set(), 0
    for seg in segments[:-1]:
        at += len(seg)
        out.add(at)
    return out


def boundary_f1(got: list[str], accepted: list[list[str]]) -> float:
    """F1 of the cut points against the closest accepted breakdown (1.0 for an exact match)."""
    best = 0.0
    mine = cuts(got)
    for gold in accepted:
        theirs = cuts(gold)
        if not mine and not theirs:
            return 1.0
        hit = len(mine & theirs)
        if hit:
            p, r = hit / len(mine), hit / len(theirs)
            best = max(best, 2 * p * r / (p + r))
    return best


def score(word: str, accepted: list[list[str]], got: list[str] | None) -> dict:
    if got is None:
        return {"right": False, "f1": 0.0, "misspelt": False, "failed": True}
    norm = [s.lower() for s in got]
    if "".join(norm) != word.lower():
        return {"right": False, "f1": 0.0, "misspelt": True, "failed": False}
    right = any(norm == [s.lower() for s in gold] for gold in accepted)
    return {"right": right, "f1": boundary_f1(norm, [[s.lower() for s in g] for g in accepted]), "misspelt": False, "failed": False}


def summary(records: list[dict]) -> dict:
    n = len(records)
    if not n:
        return {"words": 0, "right": 0.0, "boundary_f1": 0.0, "misspelt": 0, "failed": 0,
                "median_seconds": None, "max_seconds": None}
    times = [r["seconds"] for r in records if r["seconds"] is not None]
    return {
        "words": n,
        "right": sum(r["right"] for r in records) / n,
        "boundary_f1": sum(r["f1"] for r in records) / n,
        "misspelt": sum(r["misspelt"] for r in records),
        "failed": sum(r["failed"] for r in records),
        "median_seconds": statistics.median(times) if times else None,
        "max_seconds": max(times) if times else None,
    }


# --- sources -------------------------------------------------------------------

async def lookups(words: list[dict], wiktionary: Wiktionary, refresh: bool) -> dict[str, Lookup]:
    """Each word's Wiktionary lookup, from evals/cache/ when it has them."""
    saved = {} if refresh or not CACHE.exists() else json.loads(CACHE.read_text(encoding="utf-8"))
    out: dict[str, Lookup] = {}
    for w in words:
        key = f"{w['lang']}:{w['word']}"
        if key in saved:
            data = saved[key]
            out[key] = Lookup(**{**data, "entries": [Entry(**e) for e in data["entries"]]})
            continue
        found = (await wiktionary.lookup_many([w["word"]], w["lang"], fallback=w["lang"]))[w["word"]]
        if not found.complete:
            raise SystemExit(f"Wiktionary failed for {w['word']}; try again later")
        out[key] = found
        saved[key] = asdict(found)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def keep_everything(answer, words):
    """The app drops answers whose segments don't spell the word; the eval counts them instead."""
    expected = {w.word for w in words}
    for analysis in answer.words:
        for part in analysis.parts:
            part.segment = part.segment.strip().strip("-‐‑")
    return {a.word: a for a in answer.words if a.word in expected}


# --- engines -------------------------------------------------------------------

async def engine(name: str, args, wiktionary: Wiktionary, http: httpx.AsyncClient):
    if name == "wiktionary":
        from app.wiktionary_analysis import WiktionaryAnalyst

        return WiktionaryAnalyst(wiktionary), "templates"
    if name == "gemini":
        key = settings.gemini_api_key
        if not key:
            raise SystemExit("Set GEMINI_API_KEY in the environment or in .env")
        gemini_module.collect = keep_everything
        model = args.model or settings.gemini_model
        return gemini_module.GeminiEtymologist(
            http, key.get_secret_value(), model, thinking_level=args.thinking, max_tokens=settings.gemini_max_tokens
        ), model
    if name == "claude":
        import anthropic

        from app import etymology

        etymology.collect = keep_everything
        model = args.model or settings.claude_model
        key = settings.anthropic_api_key  # .env is read into settings, not into the environment the SDK reads
        client = anthropic.AsyncAnthropic(api_key=key.get_secret_value()) if key else anthropic.AsyncAnthropic()
        return etymology.Etymologist(
            client, model=model, effort=settings.claude_effort,
            max_tokens=settings.claude_max_tokens, fallbacks=settings.claude_fallbacks,
        ), model
    raise SystemExit(f"Unknown engine {name}")


class QuotaReached(Exception):
    """The provider asks to wait hours: the daily free-tier quota is spent."""


async def ask(analyst, item: WordRequest, ui: str, retries: int = 3) -> tuple[WordAnalysis | None, str | None, float]:
    """One word, retried when the provider says to wait (free-tier per-minute limits)
    and once after a 503 (overloaded)."""
    for attempt in range(retries + 1):
        start = time.monotonic()
        try:
            found = await analyst.analyze([item], ui)
            return found.get(item.word), None, time.monotonic() - start
        except EtymologyError as exc:
            if exc.code == "busy" and (exc.retry_after or 0) > 600:
                # the daily free-tier quota: every word after this one would fail too
                raise QuotaReached(str(exc)) from exc
            if exc.code == "busy" and attempt < retries:
                await asyncio.sleep(min(exc.retry_after or 20, 70))
                continue
            if exc.code == "unavailable" and attempt == 0:
                await asyncio.sleep(15)  # Gemini's 503 "high demand" passes; a bad key fails again
                continue
            return None, exc.code, time.monotonic() - start
    return None, "busy", 0.0


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("engine", choices=["wiktionary", "gemini", "claude"])
    parser.add_argument("--model")
    parser.add_argument("--thinking", default=settings.gemini_thinking_level, help="Gemini thinking level")
    parser.add_argument("--pause", type=float, default=None, help="seconds between calls (default 4 for models, 0 for wiktionary)")
    parser.add_argument("--only", nargs="*", help="words to run (default: all)")
    parser.add_argument("--refresh", action="store_true", help="fetch the Wiktionary excerpts again")
    args = parser.parse_args()

    words = json.loads(WORDS.read_text(encoding="utf-8"))["words"]
    if args.only:
        words = [w for w in words if w["word"] in args.only]
    pause = args.pause if args.pause is not None else (0 if args.engine == "wiktionary" else 4)

    async with httpx.AsyncClient(headers={"User-Agent": settings.wiktionary_user_agent}, timeout=30) as wiki_http, \
            httpx.AsyncClient(timeout=settings.gemini_timeout_seconds) as http:
        wiktionary = Wiktionary(wiki_http, TTLCache(10_000, 86_400), settings.source_max_chars)
        sources = await lookups(words, wiktionary, args.refresh)
        analyst, model = await engine(args.engine, args, wiktionary, http)
        records = []
        stopped = None
        for i, w in enumerate(words):
            found = sources[f"{w['lang']}:{w['word']}"]
            item = WordRequest(word=w["word"], lang=found.lang, lemma=found.lemma, entries=found.entries)
            try:
                analysis, error, seconds = await ask(analyst, item, w["lang"])
            except QuotaReached as exc:
                stopped = f"{exc} Stopped at {w['word']} ({i}/{len(words)} done); run it again when the quota resets."
                break
            got = [p.segment for p in analysis.parts] if analysis and analysis.parts else None
            result = score(w["word"], w["accept"], got)
            records.append({"word": w["word"], "lang": w["lang"], "tags": w["tags"], "got": got, "error": error,
                            "seconds": round(seconds, 2), **result})
            mark = "✓" if result["right"] else ("✗ misspelt" if result["misspelt"] else ("✗ failed" if result["failed"] else "✗"))
            print(f"{i + 1:3}/{len(words)} {w['word']:20} {' + '.join(got) if got else error or '-':40} {mark} {seconds:.1f}s")
            if pause and i + 1 < len(words):
                await asyncio.sleep(pause)

    totals = summary(records)
    label = f"{args.engine}-{model}" + (f"-{args.thinking}" if args.engine == "gemini" else "")
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"{label}-{date.today()}{'-partial' if stopped else ''}{'-subset' if args.only else ''}.json"
    out.write_text(json.dumps({"engine": args.engine, "model": model, "partial": bool(stopped), "summary": totals, "records": records},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{label}: right {totals['right']:.0%}, boundary F1 {totals['boundary_f1']:.2f}, "
          f"misspelt {totals['misspelt']}, failed {totals['failed']}, "
          f"median {totals['median_seconds'] or 0:.1f}s, slowest {totals['max_seconds'] or 0:.1f}s  ->  {out.relative_to(HERE.parent)}")
    if stopped:
        raise SystemExit(stopped)


if __name__ == "__main__":
    asyncio.run(main())
