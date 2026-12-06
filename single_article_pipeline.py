# -*- coding: utf-8 -*-
"""Loss-preserving pipeline for one long-form article from a long transcript.

The three-stage reader journey (ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ) is an internal
editorial structure of ONE article. Source analysis is performed in chunks,
then synthesized and audited against the complete original before drafting.
"""
from __future__ import annotations

import json
import math
import re
import html
import time
import hashlib
import requests
from datetime import datetime
from pathlib import Path
from typing import Callable, Any

from config import (
    RESEARCH_ENABLED,
    RESEARCH_MAX_QUERIES,
    RESEARCH_RESULTS_PER_PROVIDER,
    RESEARCH_MAX_CANDIDATES,
    RESEARCH_REQUEST_TIMEOUT,
)


def timestamp_seconds(line: str):
    match = re.match(r"\s*(\d{1,2}):(\d{2})", line)
    if not match:
        return None
    return int(match.group(1)) * 60 + int(match.group(2))


def fmt_time(seconds):
    if seconds is None:
        return "не определено"
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def _split_plain_text(source: str, target_chars: int):
    """Sentence/paragraph-aware fallback for sources without useful line breaks."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", source) if p.strip()]
    if len(paragraphs) <= 1:
        paragraphs = [x.strip() for x in re.split(r"(?<=[.!?…])\s+", source) if x.strip()]
    blocks, current = [], ""
    for part in paragraphs:
        if len(part) > target_chars:
            if current:
                blocks.append(current)
                current = ""
            # A single unusually long line is cut only at whitespace boundaries.
            words = part.split()
            piece = ""
            for word in words:
                candidate = word if not piece else piece + " " + word
                if len(candidate) > target_chars and piece:
                    blocks.append(piece)
                    piece = word
                else:
                    piece = candidate
            if piece:
                current = piece
        else:
            candidate = part if not current else current + "\n\n" + part
            if len(candidate) <= target_chars:
                current = candidate
            else:
                if current:
                    blocks.append(current)
                current = part
    if current:
        blocks.append(current)
    return blocks


def split_source_into_blocks(source: str, target_chars: int = 7500):
    """Split source into sequential, line-safe blocks; preserve every input line."""
    lines = source.splitlines()
    if len(lines) < 8:
        raw_blocks = _split_plain_text(source, target_chars)
        return [
            {
                "index": index,
                "line_start": None,
                "line_end": None,
                "start_time": None,
                "end_time": None,
                "text": block,
            }
            for index, block in enumerate(raw_blocks, start=1)
        ]

    block_count = max(4, min(16, math.ceil(len(source) / target_chars)))
    block_count = min(block_count, len(lines))
    blocks = []
    n_lines = len(lines)
    for index in range(block_count):
        start = round(index * n_lines / block_count)
        end = round((index + 1) * n_lines / block_count)
        part = lines[start:end]
        if not part:
            continue
        stamps = [timestamp_seconds(line) for line in part]
        stamps = [stamp for stamp in stamps if stamp is not None]
        blocks.append({
            "index": len(blocks) + 1,
            "line_start": start + 1,
            "line_end": end,
            "start_time": stamps[0] if stamps else None,
            "end_time": stamps[-1] if stamps else None,
            "text": "\n".join(part),
        })
    return blocks


def _save(path: Path, text: str):
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def _group_items(items, max_chars: int):
    groups, current, current_size = [], [], 0
    for item in items:
        size = len(item["text"]) + 120
        if current and current_size + size > max_chars:
            groups.append(current)
            current, current_size = [], 0
        current.append(item)
        current_size += size
    if current:
        groups.append(current)
    return groups



LONGFORM_EDITORIAL_STYLE_RULE = """
РЕДАКТОРСКИЙ ПРИНЦИП ДЛЯ РЕЖИМА ОДНОЙ БОЛЬШОЙ СТАТЬИ

Смысловая карта и план нужны для полноты и логики, но не должны звучать в готовом тексте.
Пиши для читателя, а не для демонстрации структуры анализа. Внутренние названия вроде
«объективизация ситуации», «гендерная асимметрия», «стратегия восстановления» переводи
в ясные, естественные заголовки, которые выражают живой вопрос или узнаваемую мысль.

Сохраняй голос компетентного психолога, который спокойно и увлечённо объясняет сложную
ситуацию человеку. Разрешены естественные обращения к читателю, уместные вопросы,
ирония, метафоры, бытовые примеры и небольшие авторские отступления — не по норме и
не ради украшения, а когда они помогают раскрыть именно эту мысль. Не выдумывай личный
опыт, реальные истории клиентов, реплики, исследования или факты. Условные примеры
обозначай как условные.

Не превращай каждый раздел в отдельное мини-эссе с тезисом, объяснением и выводом.
Статья должна развиваться как одно рассуждение: следующий раздел продолжает предыдущий,
а не начинает тему заново. У каждого раздела своя задача и свой смысловой участок.
Если идея уже подробно раскрыта, дальше можно опереться на неё короткой отсылкой, но
не объяснять второй раз другими словами. Не повторяй вывод раздела в следующем разделе.

Не используй аналитический жаргон там, где есть обычные точные слова. Не называй
обычное поведение «контейнированием», «объективацией», «невротическим циклом» и т. п.,
если это не термин, действительно необходимый для понимания и объяснённый читателю.
Не делай гендерных, психологических или причинных обобщений сильнее, чем позволяет
исходный материал и проверенные источники. Отделяй наблюдение, гипотезу и факт.

Не нужно специально избегать вопросов, прямого обращения, метафор или разговорных
переходов. Но и не вставляй их по расписанию. Не делай все абзацы одинаковыми, не
заканчивай каждый абзац мини-выводом, не строй текст из повторяющихся противопоставлений
и трёхчастных списков. Пусть форма меняется вслед за ходом мысли.

Объём набирай раскрытием содержания, аргументов и примеров, а не повторным изложением
одной идеи. Если два фрагмента говорят об одном и том же, объедини их; если различаются
условиями или смыслом, сохрани различие.
"""

UNIT_ID_RE = re.compile(r"\b[MERD]\d{3}\b")


def _time_value(value):
    if not isinstance(value, str):
        return None
    return timestamp_seconds(value)


def _extract_source_window(source: str, start_value: str, end_value: str, fallback_index=0, fallback_count=1):
    """Return transcript lines in a planned time window; use a proportional fallback if untimed."""
    start = _time_value(start_value)
    end = _time_value(end_value)
    lines = source.splitlines()
    timed = []
    for line in lines:
        stamp = timestamp_seconds(line)
        if stamp is not None:
            timed.append((stamp, line))
    if start is not None and end is not None and end >= start and timed:
        # A modest overlap keeps the transition into/out of a topic from being clipped.
        lo, hi = max(0, start - 45), end + 45
        selected = [line for stamp, line in timed if lo <= stamp <= hi]
        if selected:
            return "\n".join(selected)
    n = len(lines)
    if not n:
        return source
    count = max(1, int(fallback_count or 1))
    index = max(0, min(count - 1, int(fallback_index or 0)))
    a = round(index * n / count)
    b = round((index + 1) * n / count)
    return "\n".join(lines[a:b])


def _map_lines_for_ids(map_text: str, ids):
    wanted = set(ids or [])
    if not wanted:
        return ""
    kept = []
    for line in map_text.splitlines():
        if any(unit_id in line for unit_id in wanted):
            kept.append(line)
    return "\n".join(kept)


def _coverage_plan_diagnostics(plan, map_ids):
    """Return structural coverage errors without silently relocating omitted IDs."""
    sections = plan.get("sections") if isinstance(plan, dict) else None
    if not isinstance(sections, list) or not 5 <= len(sections) <= 8:
        return ["Количество разделов должно быть от 5 до 8."], {"missing": list(map_ids)}

    valid_ids = set(map_ids)
    appearances = {}
    for section in sections:
        if not isinstance(section, dict):
            continue
        ids = section.get("unit_ids", [])
        if not isinstance(ids, list):
            continue
        for unit_id in ids:
            if isinstance(unit_id, str):
                appearances.setdefault(unit_id, []).append(str(section.get("id") or section.get("heading") or "?"))

    omissions = plan.get("intentional_omissions", [])
    omitted = {}
    if isinstance(omissions, list):
        for item in omissions:
            if isinstance(item, dict) and isinstance(item.get("unit_id"), str):
                omitted[item["unit_id"]] = str(item.get("reason", "")).strip()

    assigned = set(appearances) & valid_ids
    missing = sorted(valid_ids - assigned - set(omitted))
    duplicates = sorted(x for x, places in appearances.items() if len(places) > 1)
    unknown = sorted(set(appearances) - valid_ids)
    assigned_and_omitted = sorted(assigned & set(omitted))
    unsafe_omissions = sorted(x for x in omitted if x.startswith(("M", "R", "D")) or not omitted[x])

    # Avoid another catch-all section: a very uneven allocation is a planning error.
    average = len(valid_ids) / max(1, len(sections))
    max_section_load = max(8, math.ceil(average * 1.5))
    overloaded = []
    for section in sections:
        if not isinstance(section, dict):
            continue
        ids = section.get("unit_ids", [])
        ids = [x for x in ids if isinstance(x, str) and x in valid_ids] if isinstance(ids, list) else []
        if len(ids) > max_section_load:
            overloaded.append({"section": section.get("id", "?"), "count": len(ids), "limit": max_section_load})

    issues = []
    if missing:
        issues.append("Не распределены ID карты: " + ", ".join(missing))
    if duplicates:
        issues.append("ID назначены более чем одному разделу: " + ", ".join(duplicates))
    if unknown:
        issues.append("В плане есть неизвестные ID: " + ", ".join(unknown))
    if assigned_and_omitted:
        issues.append("ID одновременно назначены и исключены: " + ", ".join(assigned_and_omitted))
    if unsafe_omissions:
        issues.append("Нельзя исключать основные тезисы/рекомендации/различия или примеры без причины: " + ", ".join(unsafe_omissions))
    if overloaded:
        issues.append("Перегружены разделы по числу смысловых единиц: " + "; ".join(f"{x['section']} ({x['count']} при ориентире {x['limit']})" for x in overloaded))

    return issues, {
        "missing": missing,
        "duplicates": duplicates,
        "unknown": unknown,
        "assigned_and_omitted": assigned_and_omitted,
        "unsafe_omissions": unsafe_omissions,
        "overloaded_sections": overloaded,
        "max_section_load": max_section_load,
        "assigned_count": len(assigned),
        "omitted_count": len(set(omitted) & valid_ids),
    }


def _parse_json_object(text: str):
    """Parse a JSON object returned with or without a Markdown fence/preamble."""
    if not text:
        raise ValueError("Пустой JSON-ответ модели.")
    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text.strip(), flags=re.I)
    first, last = cleaned.find("{"), cleaned.rfind("}")
    if first < 0 or last <= first:
        raise ValueError("В ответе модели не найден JSON-объект.")
    value = json.loads(cleaned[first:last + 1])
    if not isinstance(value, dict):
        raise ValueError("Корневое значение JSON должно быть объектом.")
    return value


def _clean_section_markdown(text: str, heading: str):
    text = (text or "").strip()
    text = re.sub(r"(?m)^#\s+.*$", "", text).strip()
    if not re.match(r"(?m)^##\s+", text):
        text = f"## {heading}\n\n{text}"
    return text

def _research_abstract_from_openalex(inverted_index):
    """Rebuild an abstract from OpenAlex's term -> token positions mapping."""
    if not isinstance(inverted_index, dict) or not inverted_index:
        return ""
    positioned = []
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for position in positions:
            if isinstance(position, int) and position >= 0:
                positioned.append((position, str(word)))
    if not positioned:
        return ""
    tokens = [""] * (max(pos for pos, _ in positioned) + 1)
    for position, word in positioned:
        tokens[position] = word
    return " ".join(token for token in tokens if token).strip()


def _clean_research_text(value):
    value = html.unescape(str(value or ""))
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _research_get_json(url, params, cache_dir, timeout_seconds=35):
    """GET JSON with per-session caching and conservative retry/backoff."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_key = hashlib.sha256(
        (url + "?" + json.dumps(params, ensure_ascii=False, sort_keys=True)).encode("utf-8")
    ).hexdigest()[:24]
    cache_path = cache_dir / f"{cache_key}.json"
    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8")), "cache"
        except (OSError, json.JSONDecodeError):
            pass

    headers = {
        "User-Agent": "AutoArticle/2.0 (scholarly literature retrieval; contact: not-configured)",
        "Accept": "application/json",
    }
    last_error = None
    for attempt in range(2):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=timeout_seconds)
            if response.status_code in (429, 500, 502, 503, 504) and attempt == 0:
                time.sleep(2)
                continue
            response.raise_for_status()
            payload = response.json()
            cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            return payload, "network"
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            if attempt == 0:
                time.sleep(1.5)
    raise RuntimeError(f"Ошибка обращения к научному API {url}: {last_error}") from last_error


def _search_scholarly_sources(research_queries, out_dir, per_provider=5, max_sources=24, timeout_seconds=35):
    """Retrieve scholarly records and abstracts from OpenAlex and Europe PMC.

    The function collects metadata and abstracts only. It never treats a search
    result title alone as evidence and never downloads full papers implicitly.
    """
    cache_dir = out_dir / "_research_cache"
    records = {}
    errors = []
    providers_used = set()

    def add_record(record):
        title = _clean_research_text(record.get("title"))
        abstract = _clean_research_text(record.get("abstract"))
        if not title or len(abstract) < 180:
            return
        doi = str(record.get("doi") or "").lower().replace("https://doi.org/", "").strip()
        key = "doi:" + doi if doi else "title:" + re.sub(r"\W+", "", title.lower())
        existing = records.get(key)
        if existing is None or len(abstract) > len(existing.get("abstract", "")):
            record["title"] = title
            record["abstract"] = abstract
            records[key] = record
        else:
            # Preserve the richer abstract while collecting provider provenance.
            providers = set(existing.get("providers", [])) | set(record.get("providers", []))
            existing["providers"] = sorted(providers)

    openalex_url = "https://api.openalex.org/works"
    europe_pmc_url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
    openalex_select = "id,doi,title,publication_year,type,authorships,primary_location,abstract_inverted_index,cited_by_count,open_access,is_retracted"

    for query_index, item in enumerate(research_queries, start=1):
        topic = _clean_research_text(item.get("topic") or f"Тема {query_index}")
        query = _clean_research_text(item.get("query_en") or item.get("query") or "")[:180]
        if len(query) < 8:
            continue

        try:
            payload, cache_state = _research_get_json(
                openalex_url,
                {"search": query, "per_page": per_provider, "select": openalex_select},
                cache_dir,
                timeout_seconds,
            )
            providers_used.add("OpenAlex")
            for entry in payload.get("results", []) if isinstance(payload, dict) else []:
                if entry.get("is_retracted") is True or str(entry.get("type") or "").lower() in {"preprint", "posted-content"}:
                    continue
                abstract = _research_abstract_from_openalex(entry.get("abstract_inverted_index"))
                location = entry.get("primary_location") or {}
                venue = (location.get("source") or {}).get("display_name") or ""
                authors = []
                for auth in entry.get("authorships", [])[:4]:
                    name = ((auth or {}).get("author") or {}).get("display_name")
                    if name:
                        authors.append(name)
                add_record({
                    "title": entry.get("title"),
                    "abstract": abstract,
                    "year": entry.get("publication_year"),
                    "doi": entry.get("doi"),
                    "url": entry.get("doi") or entry.get("id") or location.get("landing_page_url"),
                    "venue": venue,
                    "authors": authors,
                    "work_type": entry.get("type") or "",
                    "cited_by_count": entry.get("cited_by_count"),
                    "is_open_access": (entry.get("open_access") or {}).get("is_oa"),
                    "providers": ["OpenAlex"],
                    "matched_topic": topic,
                    "matched_query": query,
                    "abstract_scope": "abstract",
                })
        except Exception as exc:
            errors.append(f"OpenAlex / {topic}: {exc}")

        try:
            payload, cache_state = _research_get_json(
                europe_pmc_url,
                {"query": query, "format": "json", "pageSize": per_provider, "resultType": "core"},
                cache_dir,
                timeout_seconds,
            )
            providers_used.add("Europe PMC")
            results = ((payload.get("resultList") or {}).get("result") or []) if isinstance(payload, dict) else []
            for entry in results:
                abstract = _clean_research_text(entry.get("abstractText"))
                authors = _clean_research_text(entry.get("authorString"))
                doi = entry.get("doi") or ""
                pmid = entry.get("pmid") or ""
                url = (f"https://doi.org/{doi}" if doi else
                       f"https://europepmc.org/article/MED/{pmid}" if pmid else "")
                publication_types = entry.get("pubTypeList") or {}
                if isinstance(publication_types, dict):
                    publication_types = publication_types.get("pubType", [])
                if isinstance(publication_types, str):
                    publication_types = [publication_types]
                publication_type_text = " ".join(str(x) for x in publication_types).lower()
                if entry.get("isPreprint") is True or "preprint" in publication_type_text or "retraction" in publication_type_text:
                    continue
                journal_info = entry.get("journalInfo") or {}
                journal_meta = journal_info.get("journal") or {}
                add_record({
                    "title": entry.get("title"),
                    "abstract": abstract,
                    "year": entry.get("pubYear") or (str(entry.get("firstPublicationDate", ""))[:4] or None),
                    "doi": doi,
                    "url": url,
                    "venue": entry.get("journalTitle") or journal_meta.get("title", ""),
                    "authors": [authors] if authors else [],
                    "work_type": "; ".join(str(x) for x in publication_types),
                    "cited_by_count": entry.get("citedByCount"),
                    "is_open_access": str(entry.get("isOpenAccess", "")).lower() == "y",
                    "providers": ["Europe PMC"],
                    "matched_topic": topic,
                    "matched_query": query,
                    "pmid": pmid,
                    "pmcid": entry.get("pmcid"),
                    "abstract_scope": "abstract",
                })
        except Exception as exc:
            errors.append(f"Europe PMC / {topic}: {exc}")

    result = list(records.values())
    result.sort(
        key=lambda x: (
            int(x.get("year") or 0),
            int(x.get("cited_by_count") or 0),
            len(x.get("abstract") or ""),
        ),
        reverse=True,
    )
    result = result[:max_sources]
    for index, record in enumerate(result, start=1):
        record["source_id"] = f"R{index:02d}"
    return result, errors, sorted(providers_used)


def _normalized_quote_match(text):
    return re.sub(r"[^\w]+", " ", str(text or "").casefold(), flags=re.UNICODE).strip()


def _validate_research_evidence(raw_evidence, source_records):
    """Accept only source IDs and short excerpts that literally occur in abstracts."""
    source_by_id = {x["source_id"]: x for x in source_records}
    accepted = []
    seen = set()
    for item in raw_evidence if isinstance(raw_evidence, list) else []:
        if not isinstance(item, dict):
            continue
        source_id = str(item.get("source_id") or "").strip().upper()
        source = source_by_id.get(source_id)
        if source is None or source_id in seen:
            continue
        excerpt = _clean_research_text(item.get("abstract_excerpt"))
        excerpt_words = excerpt.split()
        if not 5 <= len(excerpt_words) <= 20:
            continue
        abstract_norm = _normalized_quote_match(source.get("abstract", ""))
        excerpt_norm = _normalized_quote_match(excerpt)
        if not excerpt_norm or excerpt_norm not in abstract_norm:
            continue
        support = str(item.get("support") or "").strip().lower()
        if support not in {"supports", "partly_supports", "contradicts"}:
            continue
        paraphrase = _clean_research_text(item.get("editorial_paraphrase"))
        if len(paraphrase) < 25:
            continue
        accepted.append({
            "source_id": source_id,
            "topic": _clean_research_text(item.get("topic") or source.get("matched_topic")),
            "claim_to_check": _clean_research_text(item.get("claim_to_check")),
            "support": support,
            "abstract_excerpt": excerpt,
            "editorial_paraphrase": paraphrase,
            "caveat": _clean_research_text(item.get("caveat")),
        })
        seen.add(source_id)
    return accepted


def _format_research_dossier(evidence, source_records):
    source_by_id = {x["source_id"]: x for x in source_records}
    if not evidence:
        return (
            "ВНЕШНЕЕ ИССЛЕДОВАНИЕ НЕ ДАЛО ПРОВЕРЕННЫХ ДОПОЛНЕНИЙ. "
            "Не добавляй научные/эмпирические утверждения из памяти модели. "
            "Можно дать ясное редакторское объяснение без новых фактических заявлений."
        )
    parts = [
        "ДОСЬЕ ВНЕШНИХ ИСТОЧНИКОВ. Использованы метаданные и аннотации публикаций, не полные тексты статей.",
        "Каждый фрагмент в кавычках проверен программно: он дословно встречается в аннотации соответствующей публикации.",
    ]
    for item in evidence:
        source = source_by_id[item["source_id"]]
        authors = ", ".join(source.get("authors", [])[:3]) or "Авторство в записи не указано"
        if len(source.get("authors", [])) > 3:
            authors += " и др."
        parts.append(
            f"\n### [{item['source_id']}] {source.get('title', 'Без названия')} ({source.get('year') or 'год не указан'})\n"
            f"Авторы: {authors}. Издание: {source.get('venue') or 'не указано'}. "
            f"Тип записи: {source.get('work_type') or 'не указан'}. "
            f"DOI/URL: {source.get('url') or 'не найден'}.\n"
            f"Тема: {item.get('topic') or source.get('matched_topic')}.\n"
            f"Что проверяли: {item.get('claim_to_check') or 'тематическая связь'}.\n"
            f"Оценка: {item.get('support')}.\n"
            f"Дословный фрагмент аннотации (не более 20 слов): «{item['abstract_excerpt']}».\n"
            f"Допустимое осторожное изложение: {item['editorial_paraphrase']}\n"
            f"Ограничения: {item.get('caveat') or 'Не обобщать результат за пределы изученной выборки и дизайна исследования.'}\n"
        )
    return "\n".join(parts)


def _research_for_section(evidence, section_context, max_items=5):
    if not evidence:
        return "Для этого раздела нет отобранных внешних источников. Не добавляй внешние фактические утверждения."
    words = set(re.findall(r"[а-яёa-z0-9]{3,}", section_context.lower()))
    ranked = []
    for item in evidence:
        topic_text = " ".join([
            item.get("topic", ""), item.get("claim_to_check", ""), item.get("editorial_paraphrase", "")
        ]).lower()
        topic_words = set(re.findall(r"[а-яёa-z0-9]{3,}", topic_text))
        score = len(words & topic_words) / max(1, len(topic_words) ** 0.5)
        ranked.append((score, item))
    ranked.sort(key=lambda x: x[0], reverse=True)
    selected = [item for score, item in ranked if score > 0][:max_items]
    if not selected:
        return "Для этого раздела нет достаточно близкого по теме внешнего источника. Не добавляй внешние фактические утверждения."
    return "\n\n".join(
        f"[{x['source_id']}] {x['editorial_paraphrase']} "
        f"Поддержка: {x['support']}. Аннотация: «{x['abstract_excerpt']}». "
        f"Ограничение: {x.get('caveat') or 'Не обобщать сверх аннотации.'}"
        for x in selected
    )


def _format_used_references(article, research_evidence, source_records):
    used_ids = sorted(set(re.findall(r"\[(R\d{2,3})\]", article)))
    if not used_ids:
        return "", []
    source_by_id = {x["source_id"]: x for x in source_records}
    evidence_ids = {x["source_id"] for x in research_evidence}
    lines = ["## Использованные исследования", ""]
    valid = []
    for source_id in used_ids:
        source = source_by_id.get(source_id)
        if source is None or source_id not in evidence_ids:
            continue
        authors = ", ".join(source.get("authors", [])[:3]) or "Авторство не указано"
        if len(source.get("authors", [])) > 3:
            authors += " и др."
        year = source.get("year") or "б. г."
        title = _clean_research_text(source.get("title"))
        venue = _clean_research_text(source.get("venue"))
        url = source.get("url") or ""
        line = f"- **[{source_id}]** {authors} ({year}). {title}."
        if venue:
            line += f" *{venue}*."
        if url:
            line += f" [Открыть публикацию]({url})."
        lines.append(line)
        valid.append(source_id)
    if not valid:
        return "", []
    return "\n".join(lines) + "\n", valid


def run_single_article_pipeline(
    source: str,
    anon_block: str,
    session_dir: str,
    ask_ollama: Callable[..., Any],
    save_text: Callable[[str, str], None],
    tone_rule: str,
    consultation_url: str,
    source_title_hint: str = "",
):
    """Build one audited long-form article. Returns (article_markdown, metrics)."""
    out_dir = Path(session_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = source.splitlines()
    blocks = split_source_into_blocks(source)
    if not blocks:
        raise ValueError("Не удалось разделить исходный текст на блоки для анализа.")

    stamps = [timestamp_seconds(line) for line in lines]
    stamps = [stamp for stamp in stamps if stamp is not None]
    first_time = stamps[0] if stamps else None
    last_time = stamps[-1] if stamps else None

    metrics = {
        "pipeline": "single_article_loss_preserving_v1",
        "source_chars": len(source),
        "source_words_whitespace_split": len(source.split()),
        "source_lines": len(lines),
        "block_count": len(blocks),
        "first_timestamp": fmt_time(first_time),
        "last_timestamp": fmt_time(last_time),
        "stages": {},
        "block_ledgers": [],
    }

    def call(stage: str, prompt: str, max_tokens: int, temperature: float = 0.0):
        safe_stage = re.sub(r"[^A-Za-z0-9_-]+", "_", stage).strip("_") or "stage"
        partial_path = out_dir / f"_partial_{safe_stage}.txt"
        stage_timeout = 900 if stage.startswith("coverage_plan") else 1800

        metrics["last_attempted_stage"] = stage
        _save(
            out_dir / "14_longform_metrics_partial.json",
            json.dumps(metrics, ensure_ascii=False, indent=2),
        )
        answer, stats = ask_ollama(
            prompt,
            keep_alive="2h",
            temperature=temperature,
            return_stats=True,
            num_predict=max_tokens,
            think=False,
            stage_label=stage,
            partial_output_path=str(partial_path),
            max_wall_seconds=stage_timeout,
        )
        metrics["stages"][stage] = stats
        metrics["last_completed_stage"] = stage
        _save(
            out_dir / "14_longform_metrics_partial.json",
            json.dumps(metrics, ensure_ascii=False, indent=2),
        )
        if not answer or not answer.strip():
            raise RuntimeError(f"Модель вернула пустой результат на этапе {stage}.")
        return answer.strip()

        # 1. Build a global frame from sequential source blocks.
    # Не отправляем всю расшифровку одним запросом: это вызывает
    # слишком долгую обработку входного контекста до первого токена.
    print(
        "\n[ЛОНГРИД 1/9] Анализирую фрагменты для глобальной рамки...",
        flush=True,
    )

    global_frame_parts = []

    for block in blocks:
        local_frame_prompt = f"""Ты — аналитик-редактор. Изучи один последовательный фрагмент длинного авторского выступления.

Это фрагмент {block['index']} из {len(blocks)}, строки {block['line_start']}–{block['line_end']}, таймкоды {fmt_time(block['start_time'])}–{fmt_time(block['end_time'])}.

Составь ЛОКАЛЬНУЮ РЕДАКЦИОННУЮ РАМКУ, а не статью и не краткое резюме.

Сохрани:
1. Тематические переходы внутри фрагмента.
2. Главные тезисы и ход аргументации.
3. Примеры, помогающие понять мысль.
4. Понятия и различия, которые проводит автор.
5. Причинно-следственные связи.
6. Повреждённые места распознавания.

Не делай выводов о выступлении целиком: это задача последующего синтеза.
Не добавляй знания извне, не усиливай категоричность автора,
не превращай частный пример в правило и не угадывай неразборчивые слова.

--- ФРАГМЕНТ ---
{block['text']}
--- КОНЕЦ ФРАГМЕНТА ---
"""

        stage = f"global_frame_block_{block['index']:02d}"

        print(
            f"   -> Глобальная рамка: фрагмент "
            f"{block['index']}/{len(blocks)}...",
            flush=True,
        )

        local_frame = call(stage, local_frame_prompt, 900, 0.0)

        _save(
            out_dir / f"00_global_frame_block_{block['index']:02d}.md",
            local_frame,
        )

        global_frame_parts.append(
            f"===== ФРАГМЕНТ {block['index']} | "
            f"{fmt_time(block['start_time'])}–{fmt_time(block['end_time'])} =====\n"
            f"{local_frame}"
        )

    global_synthesis_prompt = f"""Ты — главный аналитик-редактор.

Перед тобой последовательные локальные рамки ВСЕХ фрагментов одного выступления.
Восстанови общую редакционную картину в первоначальном порядке.

Определи:

1. Главный вопрос и центральную мысль всего материала.
2. Крупные тематические дуги и последовательность переходов между ними.
3. Какие ранние тезисы объясняют или подготавливают более поздние.
4. Какие принципы, понятия и различия проходят через разные фрагменты.
5. Какие примеры и аргументы связывают несколько тем.
6. Какие места требуют осторожности из-за повреждённого распознавания.
7. Какие темы самостоятельны, а какие являются частями общего замысла.

Не добавляй знания извне.
Не превращай частный пример в универсальное правило.
Различай прямые слова автора и осторожные редакторские выводы.
Не придумывай отсутствующие связи.
Если связь установить нельзя, отметь неопределённость.

--- ЛОКАЛЬНЫЕ РАМКИ ПО ПОРЯДКУ ---
{chr(10).join(global_frame_parts)}
--- КОНЕЦ РАМОК ---
"""

    global_frame = call(
        "global_frame_synthesis",
        global_synthesis_prompt,
        2600,
        0.0,
    )

    _save(out_dir / "00_global_frame.md", global_frame)

    # 2. Detailed evidence ledgers: no short summaries, preserve each unique item.
    ledgers = []
    for block in blocks:
        print(
            f"[ЛОНГРИД 2/9] Реестр фактуры: блок {block['index']}/{len(blocks)} "
            f"({len(block['text']):,} знаков)...",
            flush=True,
        )
        block_prompt = f"""Ты — внимательный редактор-аналитик. Извлеки фактуру из одного фрагмента длинного авторского выступления.
Это блок {block['index']} из {len(blocks)}, строки {block['line_start']}–{block['line_end']}, таймкоды {fmt_time(block['start_time'])}–{fmt_time(block['end_time'])}.

Это НЕ резюме. Составь подробный РЕЕСТР СМЫСЛОВЫХ ЕДИНИЦ. Сохраняй отдельные мысли, даже если они похожи.

Структура:
A. Тезисы автора — каждый отдельной единицей.
B. Аргументация — для каждого важного тезиса сохрани связи причина → следствие → вывод.
C. Примеры, истории, аналогии, метафоры — сохрани бытовые подробности и то, что именно иллюстрирует пример.
D. Практические рекомендации — конкретные действия, формулировки и последовательность.
E. Условия, ограничения и исключения — возраст, контекст, «если», «обычно», «может» и другие ограничители.
F. Различия, которые нельзя смешивать.
G. Неясности распознавания — таймкод и непонятный фрагмент, не реконструируй его.
H. Что нельзя заключать из данного фрагмента.

Правила: для каждого пункта укажи таймкод или ближайший диапазон; не усиливай категоричность; не заменяй термины более сильными психологическими/медицинскими терминами; не добавляй внешних фактов; анонимизируй имена и места по правилу ниже.
{anon_block}

--- ИСХОДНЫЙ ФРАГМЕНТ ---
{block['text']}
--- КОНЕЦ ФРАГМЕНТА ---
"""
        answer = call(f"ledger_block_{block['index']:02d}", block_prompt, 3200, 0.0)
        filename = f"01_ledger_block_{block['index']:02d}.md"
        _save(out_dir / filename, answer)
        ledgers.append({"block": block, "text": answer, "file": filename})
        metrics["block_ledgers"].append({
            "block": block["index"],
            "line_start": block["line_start"],
            "line_end": block["line_end"],
            "time_start": fmt_time(block["start_time"]),
            "time_end": fmt_time(block["end_time"]),
            **metrics["stages"][f"ledger_block_{block['index']:02d}"],
        })

    # 3. Synthesize all detailed ledgers. Very large sources are merged hierarchically.
    print("[ЛОНГРИД 3/9] Синтезирую подробную смысловую карту...", flush=True)
    current_items = [
        {"text": f"===== БЛОК {x['block']['index']} ({fmt_time(x['block']['start_time'])}–{fmt_time(x['block']['end_time'])}) =====\n{x['text']}"}
        for x in ledgers
    ]
    reduce_level = 0
    while sum(len(item["text"]) for item in current_items) > 100000:
        reduce_level += 1
        if reduce_level > 4:
            raise RuntimeError("Слишком большой массив реестров для безопасного синтеза; уменьшите размер блока или настройте контекст.")
        groups = _group_items(current_items, 70000)
        if len(groups) >= len(current_items):
            raise RuntimeError("Не удалось уменьшить объём реестров без потери границ блоков.")
        next_items = []
        for group_index, group in enumerate(groups, start=1):
            reduce_prompt = f"""Ты — редактор-синтезатор. Объедини реестры нескольких последовательных фрагментов одного выступления.
Сохрани ВСЕ уникальные тезисы, аргументы, примеры, рекомендации, условия, исключения и различия. Не делай краткое резюме. Удаляй только буквальные повторы, а не похожие, но содержательно разные пункты. Сохраняй таймкоды и границы блоков.
Не добавляй внешних знаний, не усиливай категоричность, не превращай частное наблюдение в универсальное правило.

--- РЕЕСТРЫ ---
{chr(10).join(item['text'] for item in group)}
--- КОНЕЦ ---
"""
            reduced = call(f"ledger_reduce_{reduce_level}_{group_index}", reduce_prompt, 5000, 0.0)
            next_items.append({"text": f"===== СИНТЕЗ УРОВЕНЬ {reduce_level}, ГРУППА {group_index} =====\n{reduced}"})
            _save(out_dir / f"02_intermediate_map_L{reduce_level}_G{group_index}.md", reduced)
        current_items = next_items

    ledger_text = "\n\n".join(item["text"] for item in current_items)
    synthesis_prompt = f"""Ты — главный редактор. Перед тобой глобальная рамка полного выступления и подробные реестры всех его фрагментов.
Составь РАСШИРЕННУЮ СМЫСЛОВУЮ КАРТУ — основной источник фактуры для ОДНОЙ большой статьи.

ГЛОБАЛЬНАЯ РАМКА:
{global_frame}

РЕЕСТРЫ ФРАГМЕНТОВ:
{ledger_text}

ПРАВИЛА:
1. Полнота и прослеживаемость важнее краткости.
2. Сохрани уникальные мысли, аргументы, примеры, истории, аналогии, рекомендации, условия и исключения.
3. Не удаляй пример только потому, что общий принцип уже сформулирован.
4. Объединяй дословные повторы, но сохраняй самостоятельные смыслы.
5. Не усиливай уверенность автора и не превращай отдельный случай в правило.
6. Различай прямые утверждения, осторожные интерпретации и поврежденные места расшифровки.
7. Указывай таймкоды рядом с содержательными единицами.
8. Присвой самостоятельным смысловым единицам последовательные ID вида M001, M002 и т. д. Сохраняй ID при дальнейших ссылках на единицу.

СТРУКТУРА:
1. Центральный замысел.
2. Подробная карта по тематическим блокам и хронологии.
3. Реестр уникальных тезисов и аргументов.
4. Реестр примеров, историй, сравнений и метафор.
5. Реестр рекомендаций с условиями.
6. Возрастные/ситуационные различия и исключения.
7. Сквозные связи между темами.
8. Неясности расшифровки.
9. Что нельзя заключать.
10. Контрольный список смыслов, которые нельзя потерять в статье.

Не оценивай научную истинность. Не пиши статью.
"""
    draft_map = call("map_synthesis", synthesis_prompt, 8500, 0.0)
    _save(out_dir / "02_expanded_map_draft.md", draft_map)

    # 4. Independent audit of the map against the whole transcript.
    print("[ЛОНГРИД 4/9] Проверяю карту по оригиналу...", flush=True)
    map_audit_prompt = f"""Ты — независимый редактор-аудитор. Сравни ПОЛНУЮ расшифровку с проектом расширенной смысловой карты.
Найди реальные потери и искажения, не пересказывай карту и не выдумывай замечания.

Проверь: пропущенные тезисы; аргументы и причинные связки; примеры и бытовые детали; рекомендации и последовательности; условия/возрастные ограничения/исключения; усиление категоричности и подмену терминов; неподтвержденные добавления; потерю хронологии и важных связей.
Для каждого замечания укажи таймкод и фрагмент/ID карты. Если проблема не найдена, прямо так и напиши.
Не добавляй внешних сведений.

--- ПОЛНЫЙ ИСХОДНИК ---
{source}
--- КОНЕЦ ИСХОДНИКА ---

--- ПРОЕКТ КАРТЫ ---
{draft_map}
--- КОНЕЦ КАРТЫ ---
"""
    map_audit = call("map_source_audit", map_audit_prompt, 5000, 0.0)
    _save(out_dir / "03_map_source_audit.md", map_audit)

    # 5. Revise map only on confirmed issues.
    print("[ЛОНГРИД 5/9] Исправляю карту по аудиту...", flush=True)
    map_revision_prompt = f"""Ты — редактор, готовящий окончательную расширенную карту.
Оригинальная расшифровка — единственный источник того, что автор действительно сказал. Исправь подтвержденные потери и искажения из аудита; верни пропущенные аргументы, примеры, рекомендации и оговорки; удали неподтвержденные добавления; сохрани нюансы и таймкоды. Не сокращай карту до резюме. Не пиши статью.

--- ИСХОДНИК ---
{source}
--- ЧЕРНОВИК КАРТЫ ---
{draft_map}
--- АУДИТ ---
{map_audit}

Выведи окончательную расширенную карту: центральная мысль; подробная хронология; тезисы и аргументы; реестр примеров; практические рекомендации; ограничения и различия; сквозные связи; неясности; что нельзя утверждать; контрольный список для статьи. Сохрани ID M001 и таймкоды для смысловых единиц.
"""
    final_map = call("map_final_revision", map_revision_prompt, 8500, 0.0)
    _save(out_dir / "04_final_expanded_map.md", final_map)

    # A revision is not accepted on faith: audit the revised map against the source again.
    print("[ЛОНГРИД 5b/9] Повторно сверяю исправленную карту со всем исходником...", flush=True)
    map_final_audit_prompt = f"""Ты — независимый аудитор смысловой полноты. Проверь ИМЕННО ИСПРАВЛЕННУЮ карту по ПОЛНОЙ расшифровке.

ИСХОДНИК:
{source}

ИСПРАВЛЕННАЯ КАРТА:
{final_map}

Проверь все содержательные отрезки выступления, а не только уже перечисленные в карте темы. Ищи пропущенные самостоятельные темы, важные ответы на вопросы, практические рекомендации, примеры, возрастные рамки, условия, исключения, причинно-следственные связки и авторские оговорки. Особое внимание удели участкам расшифровки, не представленным в хронологии карты.
Не предлагай внешние факты. Не называй отсутствием то, что действительно второстепенно; но каждое существенное упущение обозначь таймкодом и смыслом.

Если карта отражает весь существенный материал — выведи только [OK]. Если есть хотя бы одно важное упущение или искажение — [FIX] и точный список. Не пиши статью.
"""
    map_final_audit = call("map_final_audit", map_final_audit_prompt, 4500, 0.0)
    _save(out_dir / "04_final_map_audit.md", map_final_audit)
    if re.search(r"(?m)^\s*\[FIX\]", map_final_audit):
        map_second_repair_prompt = f"""Доработай окончательную смысловую карту по результатам повторной независимой сверки.

ИСТОЧНИК ИСТИНЫ:
{source}

ТЕКУЩАЯ КАРТА:
{final_map}

ПОВТОРНЫЙ АУДИТ:
{map_final_audit}

Добавь все подтверждённые упущенные темы, вопросы, детали, рекомендации и условия в соответствующие хронологические блоки. Не удаляй уже сохранённые уникальные смыслы. Сохрани существующие ID; новым единицам присвой новые последовательные ID в рамках соответствующих реестров. Не усиливай категоричность. Выведи полную обновлённую карту.
"""
        final_map = call("map_final_revision_2", map_second_repair_prompt, 9500, 0.0)
        _save(out_dir / "04_final_expanded_map.md", final_map)
        final_map_audit_2_prompt = f"""Повторно проверь полноту этой версии карты по полной расшифровке. Проверь конкретно пункты предыдущего аудита и все остальные существенные части материала.

ИСХОДНИК:
{source}

КАРТА:
{final_map}

ПРЕДЫДУЩИЕ ЗАМЕЧАНИЯ:
{map_final_audit}

Если все существенные пропуски устранены и других важных потерь нет — выведи только [OK]. Иначе [FIX] и оставшиеся пропуски с таймкодами. Никаких внешних фактов.
"""
        map_final_audit = call("map_final_audit_2", final_map_audit_2_prompt, 3500, 0.0)
        _save(out_dir / "04_final_map_audit.md", map_final_audit)

    # 5c. Evidence-led external enrichment. Search terms only (never the full transcript).
    research_sources = []
    research_evidence = []
    research_errors = []
    research_queries = []
    research_dossier = (
        "Внешнее исследование отключено. Не добавляй новые научные/эмпирические факты из памяти модели."
    )
    if RESEARCH_ENABLED:
        print("[ЛОНГРИД 5c/9] Ищу внешние научные источники по темам смысловой карты...", flush=True)
        research_query_prompt = f"""Ты — научный редактор. По смысловой карте предложи до {RESEARCH_MAX_QUERIES} точных поисковых запросов к научным базам.

Цель — не подтвердить автора любой ценой, а проверить и при необходимости уточнить важные психологические, педагогические, нейробиологические и социальные утверждения. Выбирай темы, где исследовательские данные реально способны добавить контекст, ограничить слишком широкое утверждение или показать альтернативные результаты.

Не ищи общие популярные статьи. Приоритет: систематические обзоры, метаанализы, качественные рецензируемые исследования, продольные исследования и профессиональные рекомендации. Не подбирай источники только под заранее желаемый вывод.

КАРТА:
{final_map}

Верни только JSON:
{{
  "queries": [
    {{
      "topic": "краткое название темы по-русски",
      "query_en": "specific scholarly search query in English",
      "claim_to_check": "какое конкретное положение автора или пробел объяснения проверяется",
      "purpose": "что может дать исследование читателю"
    }}
  ]
}}

Запросы должны быть достаточно узкими, чтобы результаты относились к конкретному утверждению, а не ко всей психологии. Не включай персональные данные и подробности историй клиентов.
"""
        try:
            raw_query_plan = call("research_query_plan", research_query_prompt, 1800, 0.1)
            parsed_query_plan = _parse_json_object(raw_query_plan)
            raw_queries = parsed_query_plan.get("queries", [])
            seen_query_texts = set()
            for item in raw_queries if isinstance(raw_queries, list) else []:
                if not isinstance(item, dict):
                    continue
                query_text = _clean_research_text(item.get("query_en") or "")[:180]
                key = query_text.casefold()
                if len(query_text) >= 8 and key not in seen_query_texts:
                    research_queries.append({
                        "topic": _clean_research_text(item.get("topic") or "Тематическое исследование"),
                        "query_en": query_text,
                        "claim_to_check": _clean_research_text(item.get("claim_to_check") or ""),
                        "purpose": _clean_research_text(item.get("purpose") or ""),
                    })
                    seen_query_texts.add(key)
                if len(research_queries) >= RESEARCH_MAX_QUERIES:
                    break
            _save(out_dir / "15_research_queries.json", json.dumps(research_queries, ensure_ascii=False, indent=2))
        except Exception as exc:
            research_errors.append(f"Не удалось составить план исследования: {exc}")
            _save(out_dir / "15_research_query_plan_error.txt", str(exc))

        if research_queries:
            research_sources, fetch_errors, research_providers = _search_scholarly_sources(
                research_queries,
                out_dir,
                per_provider=RESEARCH_RESULTS_PER_PROVIDER,
                max_sources=RESEARCH_MAX_CANDIDATES,
                timeout_seconds=RESEARCH_REQUEST_TIMEOUT,
            )
            research_errors.extend(fetch_errors)
            _save(out_dir / "15_research_candidates.json", json.dumps(research_sources, ensure_ascii=False, indent=2))
            if research_sources:
                candidates_text = []
                for item in research_sources:
                    authors = ", ".join(item.get("authors", [])[:3])
                    candidates_text.append(
                        f"[{item['source_id']}] {item.get('title')} ({item.get('year') or 'год не указан'}). "
                        f"Авторы: {authors or 'не указаны'}. Издание: {item.get('venue') or 'не указано'}. "
                        f"Тип: {item.get('work_type') or 'не указан'}. Цитирования OpenAlex: {item.get('cited_by_count') or 'нет данных'}. "
                        f"DOI/URL: {item.get('url') or 'не найден'}. Тема поиска: {item.get('matched_topic')}. "
                        f"АННОТАЦИЯ: {item.get('abstract', '')[:2400]}"
                    )
                research_screen_prompt = f"""Ты — научный редактор, проверяющий релевантность публикаций для психологической статьи.

Смысловая карта:
{final_map}

Поисковые вопросы:
{json.dumps(research_queries, ensure_ascii=False, indent=2)}

КАНДИДАТЫ (метаданные и аннотации получены из OpenAlex / Europe PMC):
{chr(10).join(candidates_text)}

Отбери только публикации, аннотация которых действительно содержит сведения по проверяемой теме. Не считай совпадение ключевых слов подтверждением. Не называй публикацию метаанализом или систематическим обзором, если это не следует из названия/типа/аннотации. Отклоняй нерелевантные работы, материалы без достаточного описания метода/вывода, дубли и явные препринты как основную опору.

Для каждой выбранной публикации верни ровно ОДНО наиболее полезное свидетельство. Фрагмент abstract_excerpt должен быть дословно скопирован из аннотации, не более 20 слов; программа проверит его буквальное совпадение. Не пересказывай то, чего нет в этом фрагменте. Если абстракт не подтверждает тезис, укажи partly_supports или contradicts и передай ограничение.

Верни только JSON такого вида:
{{
  "evidence": [
    {{
      "source_id": "R01",
      "topic": "тема",
      "claim_to_check": "проверяемое положение",
      "support": "supports",
      "abstract_excerpt": "exact consecutive words copied from the abstract",
      "editorial_paraphrase": "аккуратное русское изложение только того, что следует из аннотации",
      "caveat": "ограничение выборки, дизайна или обобщения"
    }}
  ]
}}

support допускает только: supports, partly_supports, contradicts, background_only, not_relevant.
Если надёжных свидетельств нет, верни пустой массив. Не придумывай сведения о публикациях.
"""
                try:
                    raw_research_screen = call("research_evidence_screen", research_screen_prompt, 4200, 0.0)
                    parsed_research = _parse_json_object(raw_research_screen)
                    research_evidence = _validate_research_evidence(
                        parsed_research.get("evidence", []), research_sources
                    )
                    _save(
                        out_dir / "15_research_evidence_validation.json",
                        json.dumps({
                            "accepted": research_evidence,
                            "rejected_or_unverified_count": max(0, len(parsed_research.get("evidence", [])) - len(research_evidence)),
                        }, ensure_ascii=False, indent=2),
                    )
                except Exception as exc:
                    research_errors.append(f"Не удалось проверить релевантность источников: {exc}")
                    _save(out_dir / "15_research_screen_error.txt", str(exc))

                research_dossier = _format_research_dossier(research_evidence, research_sources)
            else:
                research_dossier = "Внешние базы не вернули публикаций с пригодными аннотациями. Не добавляй научные факты из памяти модели."
        else:
            research_dossier = "Не сформированы поисковые запросы. Не добавляй научные факты из памяти модели."

        _save(out_dir / "15_research_dossier.md", research_dossier)
        status = {
            "enabled": True,
            "query_count": len(research_queries),
            "candidate_count": len(research_sources),
            "validated_evidence_count": len(research_evidence),
            "providers": research_providers if research_queries and research_sources else [],
            "errors": research_errors,
            "scope": "bibliographic metadata and abstracts only; no full-text appraisal",
        }
        metrics["external_research"] = status
        _save(out_dir / "15_research_status.json", json.dumps(status, ensure_ascii=False, indent=2))
        print(
            f"   [ИССЛЕДОВАНИЕ] Запросов: {len(research_queries)}; кандидатов: {len(research_sources)}; "
            f"проверенных свидетельств: {len(research_evidence)}.",
            flush=True,
        )
    else:
        _save(out_dir / "15_research_dossier.md", research_dossier)

    # 6. Editorial blueprint: one piece, with the three-stage journey inside it.
    print("[ЛОНГРИД 6/9] Проектирую композицию одной статьи...", flush=True)
    title_hint = source_title_hint.strip() or "Явный заголовок не задан: сформулируй обещание по содержанию материала."
    plan_prompt = f"""Ты — главный редактор психологического проекта. Спроектируй ОДНУ большую цельную статью на основании окончательной карты.

ПОДСКАЗКА О ТЕМЕ/ЗАГОЛОВКЕ ИЗ ИСХОДНИКА:
{title_hint}

ОКОНЧАТЕЛЬНАЯ СМЫСЛОВАЯ КАРТА:
{final_map}

ПРОВЕРЕННОЕ ДОСЬЕ ВНЕШНИХ ИСТОЧНИКОВ:
{research_dossier}

АРХИТЕКТУРА «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ» — три этапа внутри ОДНОЙ статьи, а не три публикации.
ПРИШЁЛ: узнаваемая проблема и противоречие.
УВИДЕЛ: причины, механизмы, различия, аргументы.
ПОБЕДИЛ: действия, рекомендации и реалистичные способы применить понимание.

Требования:
- Сформулируй одну центральную тему и одно читательское обещание.
- Создай 6–8 разделов в естественной последовательности; не дроби материал искусственно.
- Каждой смысловой единице карты назначь одно основное место.
- Не выкидывай значимые тезисы, аргументы, примеры, рекомендации, условия и возрастные ограничения ради краткости.
- Для каждой темы укажи ID (M/E/R/D), примерный временной диапазон источника и то, что обязательно должно прозвучать.
- Если какой-то пример действительно второстепенен, его можно исключить только с объяснением.
- Не используй знания модели как замену источникам. Для внешних научных дополнений опирайся только на проверенное досье выше.
- Отметь, в каких разделах уместно добавить подтверждённый внешний контекст и какие ID [Rxx] подходят. Не вставляй исследование ради украшения.

Выведи редакционный паспорт: заголовок, обещание, 6–8 разделов, распределение ID, список намеренных исключений и правила против повторов. Не пиши статью.
"""
    blueprint = call("editorial_blueprint", plan_prompt, 6000, 0.15)
    _save(out_dir / "05_editorial_blueprint.md", blueprint)

    # 7. Independent blueprint audit; repair is retained as a separate, explicit artifact.
    print("[ЛОНГРИД 7/9] Проверяю редакционный план на повторы и полноту...", flush=True)
    blueprint_audit_prompt = f"""Ты — независимый редактор. Проверь редакционный паспорт одной статьи.

КАРТА ИСХОДНИКА:
{final_map}

РЕДАКЦИОННЫЙ ПАСПОРТ:
{blueprint}

ПРОВЕРЕННОЕ ДОСЬЕ ИСТОЧНИКОВ:
{research_dossier}

Проверь:
- это одна цельная статья, а не три склеенных текста;
- три функции «Пришёл — Увидел — Победил» различаются и последовательно ведут читателя;
- у каждого важного тезиса, аргумента, примера и рекомендации есть одно основное место;
- ничего существенного не выброшено ради лаконичности;
- не потеряны возрастные рамки, условия, исключения и причинно-следственные связи;
- нет неподтверждённых причин и обобщений;
- внешние научные дополнения опираются на досье и имеют корректные ID [Rxx];
- не предлагаются научные тезисы, для которых в досье нет опоры.

Если паспорт качественный, выведи только [OK]. Иначе [FIX] и конкретные правки. Не пиши статью.
"""
    blueprint_audit = call("blueprint_audit", blueprint_audit_prompt, 3000, 0.0)
    _save(out_dir / "06_blueprint_audit.md", blueprint_audit)
    if re.search(r"(?m)^\s*\[FIX\]", blueprint_audit):
        blueprint_repair_prompt = f"""Исправь редакционный паспорт ОДНОЙ статьи по замечаниям аудита.
Не делай три статьи. Верни недостающие важные темы и детали, разведи повторы, сохрани все условия и возрастные ограничения.

КАРТА:
{final_map}

ПАСПОРТ:
{blueprint}

АУДИТ:
{blueprint_audit}

Выведи полный исправленный паспорт.
"""
        blueprint = call("blueprint_revision", blueprint_repair_prompt, 6000, 0.1)
        _save(out_dir / "07_editorial_blueprint_final.md", blueprint)
    else:
        _save(out_dir / "07_editorial_blueprint_final.md", blueprint)

    # 8. Convert the editorial map into an explicit coverage plan, then draft section by section.
    # This prevents a single monolithic generation call from silently compressing a long source.
    map_ids = sorted(set(UNIT_ID_RE.findall(final_map)))
    source_words = len(re.findall(r"\w+", re.sub(r"(?m)^\s*\d{1,2}:\d{2}", "", source)))
    target_article_words = max(1800, min(3800, int(source_words * 0.33)))
    coverage_prompt = f"""Ты — продюсер редакционной структуры. Подготовь машинно-читаемый ПЛАН ПОКРЫТИЯ для одной статьи.

КАРТА:
{final_map}

ИСПРАВЛЕННЫЙ РЕДАКЦИОННЫЙ ПАСПОРТ:
{blueprint}

ДОСЬЕ ВНЕШНИХ ИСТОЧНИКОВ:
{research_dossier}

ИДЕНТИФИКАТОРЫ ДОКАЗАТЕЛЬСТВ [Rxx], ДОСТУПНЫЕ ДЛЯ ЦИТИРОВАНИЯ:
{', '.join(x['source_id'] for x in research_evidence) or 'Нет подтверждённых источников'}

ИДЕНТИФИКАТОРЫ, КОТОРЫЕ НУЖНО РАСПРЕДЕЛИТЬ:
{', '.join(map_ids)}

ЦЕЛЕВОЙ ОБЪЁМ ОДНОЙ СТАТЬИ: около {target_article_words} слов. Не превращай текст в стенограмму: объём нужен для раскрытия уникальных смыслов.

Верни ТОЛЬКО корректный JSON без Markdown и комментариев строго такой формы:
{{
  "title": "заголовок статьи",
  "reader_promise": "одно предложение",
  "sections": [
    {{
      "id": "S01",
      "heading": "Название раздела",
      "stage": "ПРИШЁЛ",
      "purpose": "задача раздела",
      "unit_ids": ["M001", "E001"],
      "must_include": ["конкретный нюанс", "конкретный аргумент"],
      "research_ids": ["R01"],
      "source_start": "00:00",
      "source_end": "08:00",
      "target_words": 430
    }}
  ],
  "intentional_omissions": [
    {{"unit_id": "E003", "reason": "почему этот пример можно опустить"}}
  ]
}}

Правила:
- Должно быть 6–8 разделов, в общей последовательности «ПРИШЁЛ», «УВИДЕЛ», «ПОБЕДИЛ».
- Все ID из списка должны быть назначены одному разделу или явно указаны в intentional_omissions с причиной.
- Не исключай центральные тезисы M, рекомендации R и различия D. Примеры E можно опустить лишь при реальной второстепенности.
- Распределяй ID по одному основному месту, чтобы не повторять объяснения.
- source_start/source_end — таймкоды из карты; не выдумывай новые. Если точный диапазон неясен, используй ближайший указанный диапазон.
- Сумма target_words по разделам должна быть примерно {target_article_words}; допустимо отклонение 10 процентов.
- В каждом разделе должен быть конкретный материал, а не общий переход.
- research_ids содержит только те [Rxx], которые действительно относятся к этому разделу; не распределяй источники по формальному принципу.
- Если подтверждённых источников нет или они не относятся к разделу, оставь research_ids пустым.
"""
    print("[ЛОНГРИД 8/9] Формирую план покрытия смыслов...", flush=True)
    coverage_raw = call("coverage_plan", coverage_prompt, 2800, 0.0)
    try:
        coverage_plan = _parse_json_object(coverage_raw)
    except Exception as exc:
        retry_prompt = coverage_prompt + "\n\nПРЕДЫДУЩИЙ ОТВЕТ НЕ УДАЛОСЬ ПРОЧИТАТЬ КАК JSON. Верни заново только корректный JSON, без markdown."
        coverage_raw = call("coverage_plan_retry", retry_prompt, 2800, 0.0)
        coverage_plan = _parse_json_object(coverage_raw)
    # Validate that every map ID has one deliberate home. A previous fallback
    # silently appended every missing ID to the final section, creating a catch-all
    # section that could not realistically cover its assigned material.
    coverage_repair_attempts = 0
    for repair_idx in range(3):
        sections = coverage_plan.get("sections") if isinstance(coverage_plan, dict) else None
        if not isinstance(sections, list) or not 5 <= len(sections) <= 8:
            raise RuntimeError("План покрытия должен содержать от 5 до 8 разделов; проверьте файл 08_coverage_plan.json.")

        # Normalize harmless formatting issues before validating.
        for section in sections:
            if isinstance(section, dict):
                raw_ids = section.get("unit_ids", [])
                if not isinstance(raw_ids, list):
                    raw_ids = []
                section["unit_ids"] = list(dict.fromkeys(x for x in raw_ids if isinstance(x, str)))

        issues, coverage_diag = _coverage_plan_diagnostics(coverage_plan, map_ids)
        if not issues:
            break
        if repair_idx >= 2:
            _save(out_dir / "08_coverage_plan_failed.json", json.dumps(coverage_plan, ensure_ascii=False, indent=2))
            _save(out_dir / "08_coverage_plan_issues.txt", "\n".join(issues))
            raise RuntimeError(
                "Не удалось получить сбалансированный план покрытия после двух корректировок. "
                "Генерация статьи остановлена, чтобы не терять смыслы и не складывать их в последний раздел. "
                "Смотрите 08_coverage_plan_issues.txt."
            )

        coverage_repair_attempts += 1
        current_assignments = "\n".join(
            f"- {sec.get('id', '?')} | {sec.get('heading', '')} | {', '.join(sec.get('unit_ids', []))}"
            for sec in sections if isinstance(sec, dict)
        )
        problem_ids = sorted(set(coverage_diag.get("missing", [])) | set(coverage_diag.get("duplicates", [])) |
                             set(coverage_diag.get("unknown", [])) | set(coverage_diag.get("unsafe_omissions", [])))
        relevant_map = _map_lines_for_ids(final_map, problem_ids or map_ids)
        repair_prompt = f"""Ты — редактор-архитектор одной большой статьи. Исправь план покрытия так, чтобы он был СБАЛАНСИРОВАННЫМ И ПОЛНЫМ.

КАРТА СМЫСЛОВ (источник истины):
{final_map}

ТЕКУЩИЙ ПЛАН:
{json.dumps(coverage_plan, ensure_ascii=False, indent=2)}

НАЗНАЧЕНИЯ СЕЙЧАС:
{current_assignments}

ОБНАРУЖЕННЫЕ ПРОБЛЕМЫ:
{chr(10).join('- ' + x for x in issues)}

КЛЮЧЕВЫЕ ФРАГМЕНТЫ КАРТЫ ДЛЯ ПЕРЕРАСПРЕДЕЛЕНИЯ:
{relevant_map}

ПРАВИЛА ИСПРАВЛЕНИЯ:
- Верни полный JSON того же формата: title, reader_promise, sections, intentional_omissions.
- Сохрани одну статью и траекторию «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ». Допускается от 5 до 8 разделов.
- Каждый ID из полной карты должен быть назначен РОВНО ОДНОМУ тематически подходящему разделу либо быть явно исключённым только при реальной второстепенности. M, R и D исключать нельзя; E можно исключить только с конкретной причиной.
- Не отправляй все недостающие ID в заключительный раздел. Распредели их по смыслу и таймкодам; при необходимости создай дополнительный раздел или перестрой границы существующих.
- Не перегружай один раздел: стремись к сопоставимому числу и сложности смысловых единиц в разделах. Ни один раздел не должен быть свалкой несвязанных тезисов.
- Для каждого раздела укажи конкретные must_include, purpose и корректный временной диапазон, охватывающий назначенные смыслы.
- target_words распределяй пропорционально объёму материала; суммарная цель около {target_article_words} слов.
- Никаких новых смысловых ID и никаких ID вне карты.

Верни только корректный JSON, без Markdown и пояснений.
"""
        repair_raw = call(f"coverage_plan_repair_{repair_idx + 1}", repair_prompt, 3600, 0.0)
        coverage_plan = _parse_json_object(repair_raw)

    sections = coverage_plan["sections"]
    valid_research_ids = {item["source_id"] for item in research_evidence}
    for section in sections:
        section["unit_ids"] = list(dict.fromkeys(section.get("unit_ids", [])))
        raw_research_ids = section.get("research_ids", [])
        if not isinstance(raw_research_ids, list):
            raw_research_ids = []
        section["research_ids"] = [x for x in dict.fromkeys(raw_research_ids) if x in valid_research_ids]
    omissions = coverage_plan.get("intentional_omissions", [])
    metrics["coverage_plan_repair_attempts"] = coverage_repair_attempts
    metrics["coverage_plan_diagnostics"] = coverage_diag
    metrics["coverage_plan_validated"] = True

    # Keep section word budgets meaningful and ensure the whole article has sufficient room.
    weights = []
    for sec in sections:
        try:
            weight = max(1, int(sec.get("target_words", target_article_words / len(sections))))
        except Exception:
            weight = 1
        weights.append(weight)
    weight_sum = sum(weights) or 1
    allocated = []
    for sec, weight in zip(sections, weights):
        sec_words = int(round(target_article_words * weight / weight_sum))
        allocated.append(max(280, min(680, sec_words)))
    # If clamping reduced the total below target, distribute the deficit over sections with headroom.
    deficit = target_article_words - sum(allocated)
    while deficit > 0:
        changed = False
        for i in range(len(allocated)):
            if allocated[i] < 680 and deficit > 0:
                add = min(60, 680 - allocated[i], deficit)
                allocated[i] += add
                deficit -= add
                changed = True
        if not changed:
            break
    for sec, budget in zip(sections, allocated):
        sec["target_words"] = budget
    _save(out_dir / "08_coverage_plan.json", json.dumps(coverage_plan, ensure_ascii=False, indent=2))

    print("[ЛОНГРИД 8/9] Пишу статью частями, с отдельным контролем содержания каждого раздела...", flush=True)
    article_parts = []
    metrics["section_stats"] = []
    # Количество иллюстраций определяется смыслом и объёмом, без фиксированного лимита.
    previous_tail = ""
    for idx, section in enumerate(sections, start=1):
        heading = str(section.get("heading") or f"Раздел {idx}").strip()
        stage = str(section.get("stage") or "УВИДЕЛ").strip().upper()
        if stage not in {"ПРИШЁЛ", "УВИДЕЛ", "ПОБЕДИЛ"}:
            stage = "УВИДЕЛ"
        unit_ids = section.get("unit_ids", [])
        map_evidence = _map_lines_for_ids(final_map, unit_ids)
        source_excerpt = _extract_source_window(
            source,
            str(section.get("source_start", "")),
            str(section.get("source_end", "")),
            fallback_index=idx - 1,
            fallback_count=len(sections),
        )
        target_words = int(section.get("target_words", allocated[idx - 1]))
        must_include = section.get("must_include", [])
        research_context = " ".join([heading, str(section.get("purpose", "")), map_evidence, " ".join(str(x) for x in must_include if isinstance(must_include, list))])
        section_research_items = [x for x in research_evidence if x["source_id"] in section.get("research_ids", [])]
        if not section_research_items:
            section_research_text = _research_for_section(research_evidence, research_context, max_items=4)
        else:
            section_research_text = _format_research_dossier(section_research_items, research_sources)
        image_instruction = (
            "Самостоятельно оцени, нужна ли этому разделу отдельная иллюстрация. Добавляй её, "
            "если она помогает представить конкретную ситуацию, действие, образ или предмет и "
            "не дублирует уже созданные визуальные идеи. Количество иллюстраций определяется "
            "смыслом и объёмом всей статьи: не ограничивайся тремя и не добавляй изображения ради "
            "числа. Если иллюстрация уместна, в конце раздела добавь одну строку строго в формате "
            "IMAGE_PROMPT: <подробное описание сцены на английском> | ALT_RU: <короткое описание на русском>. "
            "Если визуализация не нужна или получится повтор, маркер не добавляй."
        )
        opening_instruction = "Это начало всей статьи: начни с конкретной жизненной ситуации или противоречия из источника, без общего вступления." if idx == 1 else "Не начинай заново всю статью; продолжай единое повествование."
        ending_instruction = "Это заключительный смысловой раздел: подведи содержательный итог всей статье, не повторяя вступление." if idx == len(sections) else "Не делай финального заключения и не добавляй призыв к консультации; оставь естественный переход дальше."
        section_prompt = f"""Ты — автор психологического издания. Напиши ОДИН раздел единой большой статьи, а не самостоятельную публикацию.

{tone_rule}

{anon_block}

ЗАГОЛОВОК ВСЕЙ СТАТЬИ: {coverage_plan.get('title', title_hint)}
ОБЕЩАНИЕ ЧИТАТЕЛЮ: {coverage_plan.get('reader_promise', '')}

ЭТАП ПУТИ: {stage}
ЗАГОЛОВОК ЭТОГО РАЗДЕЛА: {heading}
ЗАДАЧА РАЗДЕЛА: {section.get('purpose', '')}
ОБЪЁМ: около {target_words} слов (допустимый диапазон {int(target_words * 0.85)}–{int(target_words * 1.15)} слов). Не заменяй раскрытие смыслов кратким перечнем.

ОБЯЗАТЕЛЬНЫЕ СМЫСЛЫ И ID:
{', '.join(unit_ids)}

ОБЯЗАТЕЛЬНЫЕ НЮАНСЫ:
{chr(10).join('- ' + str(x) for x in must_include) if isinstance(must_include, list) else str(must_include)}

ФРАГМЕНТЫ ПРОВЕРЕННОЙ КАРТЫ ДЛЯ ЭТОГО РАЗДЕЛА:
{map_evidence}

СООТВЕТСТВУЮЩИЙ ФРАГМЕНТ ОРИГИНАЛА:
{source_excerpt}

ВНЕШНИЕ ИССЛЕДОВАТЕЛЬСКИЕ ДАННЫЕ ДЛЯ ЭТОГО РАЗДЕЛА:
{section_research_text}

КОНТЕКСТ НЕПОСРЕДСТВЕННО ПЕРЕД ЭТИМ РАЗДЕЛОМ (не повторяй его):
{previous_tail or 'Это первый раздел.'}

{opening_instruction}
{ending_instruction}
{image_instruction}

{LONGFORM_EDITORIAL_STYLE_RULE}

ПРАВИЛА:
- Сохраняй все назначенные существенные тезисы, аргументы, примеры, рекомендации, условия, возрастные ограничения и различия.
- Не используй память модели как источник научных/эмпирических фактов. Внешние фактические дополнения разрешены только в пределах переданного досье; указывай [Rxx] в том же абзаце, где используешь соответствующее положение.
- Не придумывай авторов, названия публикаций, цифры, результаты, цитаты или ID источников. Не цитируй источник, если его содержание не поддерживает утверждение.
- Уточняй ограничения исследований: аннотация не заменяет чтение полного текста; корреляция не доказывает причинность; результат отдельной выборки не является универсальным законом.
- Не усиливай категоричность и не превращай авторские наблюдения в универсальные законы.
- Не повторяй объяснения из предыдущего раздела; краткая отсылка допустима.
- Пиши естественным русским языком по приложенным правилам авторского голоса. Не создавай текст, который выглядит как набор одинаково отформатированных нейросетевых абзацев.
- Не повторяй знакомые нейросетевые связки и клише; не начинай абзацы однотипными словами; избегай механических противопоставлений «не X, а Y», трёхчастных перечислений ради ритма и выводов после каждого абзаца.
- Чередуй длину и синтаксис естественно; пусть аргумент развивается, иногда делает уточнение или отступление, а не движется по одинаковой схеме в каждом разделе.
- Не вставляй риторические вопросы, прямые обращения и метафоры по расписанию. Не используй слова-маркеры только потому, что они придают тексту видимость глубины.
- Не добавляй разговорные оговорки и личные истории от имени автора, которых нет в исходнике.
- Начинай с заголовка уровня H2: ## {heading}. Не добавляй H1, рекламный призыв, подпись автора или благодарность.
- Верни только готовый раздел.
"""
        section_text, section_stats = ask_ollama(
            section_prompt,
            keep_alive="2h",
            temperature=0.62,
            return_stats=True,
            num_predict=3200,
            think=False,
            stage_label=f"article_section_{idx:02d}",
            partial_output_path=str(out_dir / f"_partial_article_section_{idx:02d}.md"),
            max_wall_seconds=1800,
        )
        if not section_text or not section_text.strip():
            raise RuntimeError(f"Модель вернула пустой текст раздела {idx}: {heading}")
        section_text = _clean_section_markdown(section_text, heading)
        section_words = len(section_text.split())
        article_parts.append(section_text)
        previous_tail = section_text[-1400:]
        metrics["stages"][f"article_section_{idx:02d}"] = section_stats
        metrics["last_completed_stage"] = f"article_section_{idx:02d}"
        metrics["section_stats"].append({
            "section_id": section.get("id", f"S{idx:02d}"),
            "heading": heading,
            "stage": stage,
            "unit_ids": unit_ids,
            "target_words": target_words,
            "actual_words": section_words,
            **section_stats,
        })
        _save(out_dir / f"08_section_{idx:02d}.md", section_text)
        _save(
            out_dir / "14_longform_metrics_partial.json",
            json.dumps(metrics, ensure_ascii=False, indent=2),
        )
        print(f"   [Раздел {idx}/{len(sections)}] {heading}: {section_words} слов (цель ~{target_words})", flush=True)

    article_title = str(coverage_plan.get("title") or title_hint or "Авторская статья").strip()
    article = "# " + article_title + "\n\n" + "\n\n".join(article_parts)
    article += f"\n\n---\n\nЕсли вы хотите глубже разобраться в своей ситуации и понять, какие шаги действительно помогут, её можно обсудить на [индивидуальной консультации]({consultation_url}).\n\nСпасибо, что прочитали статью. Берегите себя.\n\n**Александр Ковальчук**"
    _save(out_dir / "08_article_draft.md", article)

    # 8b. One editorial pass turns separately drafted sections into one coherent authorial article.
    print("[ЛОНГРИД 8b/9] Редактирую статью как единое повествование...", flush=True)
    editorial_unification_prompt = f"""Ты — главный литературный редактор психологического издания.
Отредактируй черновик ОДНОЙ большой статьи, сохранив полноту и точность,
но убрав ощущение, что текст собран из отдельных тематических блоков.

{LONGFORM_EDITORIAL_STYLE_RULE}

ГЛАВНЫЙ ЗАГОЛОВОК:
{article_title}

ЕДИНАЯ РЕДАКЦИОННАЯ ЛОГИКА:
{blueprint}

ПРОВЕРЕННАЯ СМЫСЛОВАЯ КАРТА:
{final_map}

ПЛАН РАСПРЕДЕЛЕНИЯ СМЫСЛОВ:
{json.dumps(coverage_plan, ensure_ascii=False, indent=2)}

ДОСЬЕ ИССЛЕДОВАНИЙ:
{research_dossier}

ЧЕРНОВИК СТАТЬИ:
{article}

ЧТО НУЖНО СДЕЛАТЬ:
1. Сохрани все существенные мысли, аргументы, примеры, практические рекомендации, условия,
   оговорки и различия. Не сокращай статью ради краткости.
2. Удали содержательные повторы. Если одна мысль уже объяснена, не пересказывай её в
   следующем разделе; выстрой переход к следующей мысли.
3. Сделай заголовки H2 читательскими и естественными. Они должны выражать понятную мысль,
   а не называть аналитическую операцию или термин из редакционного плана.
4. Свяжи разделы в одно непрерывное рассуждение. Убери повторные вступления, искусственные
   мини-выводы и резкие переходы. Не начинай каждый раздел заново.
5. Верни естественный авторский голос: ясное объяснение, конкретность, живые примеры,
   уместные вопросы, прямое обращение, мягкую иронию и метафоры там, где они органичны.
   Не добавляй их механически и не сочиняй личные истории от имени автора.
6. Замени ненужный профессиональный жаргон простыми точными словами. Термин оставляй,
   только если он действительно нужен читателю и объяснён.
7. Сохрани осторожность формулировок. Не превращай гипотезы в факты, отдельные наблюдения
   в универсальные правила, корреляции в причины. Гендерные различия описывай только
   настолько уверенно, насколько позволяет материал.
8. Не добавляй новых исследований, статистики, цитат, ссылок или фактов. Все ссылки [Rxx]
   должны оставаться при тех утверждениях, которые они подтверждают.
9. Сохрани все существующие маркеры IMAGE_PROMPT с ALT_RU без изменения и не вводи фиксированное количество; сохрани консультационную ссылку, благодарность
   и подпись Александра Ковальчука. Не добавляй служебные комментарии.

Верни ПОЛНУЮ отредактированную статью в Markdown: один H1, естественные H2 и связный текст.
Не показывай план редактирования и не объясняй свои решения.
"""
    article = call("article_editorial_unification", editorial_unification_prompt, 14000, 0.32)
    _save(out_dir / "08_article_editorial.md", article)

    # 9. Audit against the full source, final map and explicit ID coverage; a REVIEW is not a pass.
    print("[ЛОНГРИД 9/9] Проверяю статью по исходнику и реестру смыслов...", flush=True)
    omitted_report = "\n".join(
        f"- {x.get('unit_id')}: {x.get('reason', 'без указанной причины')}"
        for x in (omissions if isinstance(omissions, list) else []) if isinstance(x, dict)
    ) or "Нет намеренно исключённых единиц."
    coverage_manifest = "\n".join(
        f"- {sec.get('id', '')} / {sec.get('heading', '')}: {', '.join(sec.get('unit_ids', []))}"
        for sec in sections
    )
    article_audit_prompt = f"""Ты — независимый главный редактор и аудитор. Проверь ОДНУ ГОТОВУЮ СТАТЬЮ.

ПОЛНЫЙ ИСХОДНИК:
{source}

ПРОВЕРЕННАЯ СМЫСЛОВАЯ КАРТА:
{final_map}

ПРОВЕРЕННОЕ ДОСЬЕ ВНЕШНИХ ИСТОЧНИКОВ:
{research_dossier}

ПЛАН ПОКРЫТИЯ ID:
{coverage_manifest}

НАМЕРЕННЫЕ ИСКЛЮЧЕНИЯ:
{omitted_report}

СТАТЬЯ:
{article}

Проверь каждую назначенную смысловую единицу: присутствует ли она содержательно, не просто упомянута. Особое внимание — аргументам, примерам, возрастным рамкам, условиям, исключениям, рекомендациям и причинно-следственным связям.
Также проверь точность, повторы и единую траекторию «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ». Внешние научные/эмпирические утверждения разрешены только при опоре на досье и корректную ссылку [Rxx]; выявляй неподтверждённые добавления, неверные ссылки и чрезмерные обобщения. Проверь естественность авторского голоса: повторы одинаковых зачинов, механические связки, однотипные абзацы, избыток противопоставлений «не..., а...», риторических вопросов, трёхчастных списков и искусственных выводов после каждого раздела. Не требуй полного отсутствия этих конструкций, но отмечай систематические повторы. Проверь корректность всех маркеров иллюстраций и наличие ALT_RU у каждого; не требуй фиксированного количества. Проверь консультационную ссылку и авторскую подпись. Структурный ориентир — {target_article_words} слов; если текст короче {int(target_article_words * 0.8)} слов, поставь [FIX], если только источник объективно не содержит меньшего объёма уникальной фактуры.
Не считай намеренно исключённый материал пропуском, если причина исключения обоснована. Не пропускай важные единицы из-за того, что они отсутствуют в кратком плане.

Если всё существенное сохранено — выведи только [OK]. Иначе [FIX] и список конкретных пропусков/искажений с ID и тем, что необходимо добавить или исправить. Не переписывай статью.
"""
    article_audit = call("article_audit", article_audit_prompt, 5000, 0.0)
    _save(out_dir / "09_article_audit.md", article_audit)

    if re.search(r"(?m)^\s*\[FIX\]", article_audit):
        revise_prompt = f"""Ты — опытный литературный редактор психологического издания. Исправь статью по замечаниям аудита, сохранив авторскую индивидуальность.

{tone_rule}

{LONGFORM_EDITORIAL_STYLE_RULE}

Не сокращай текст. Сохрани связность статьи и не возвращай аналитические заголовки или повторы. Сохрани все существующие разделы и их порядок; верни пропущенные ID/смыслы и точные нюансы; исправь подтверждённые искажения. Внешние научные факты разрешены только в пределах досье и должны иметь ссылки [Rxx]. Не добавляй сведения из памяти модели как факты.

ДОСЬЕ ИССЛЕДОВАНИЙ:
{research_dossier}

КАРТА:
{final_map}

ПЛАН ПОКРЫТИЯ:
{coverage_manifest}

АУДИТ:
{article_audit}

ТЕКУЩАЯ СТАТЬЯ:
{article}

Требуемый итоговый объём — не менее {int(target_article_words * 0.85)} слов без заголовка и служебных маркеров. Не удаляй разделы, примеры и рекомендации ради лаконичности. Сохрани все существующие маркеры IMAGE_PROMPT с ALT_RU, CTA, подпись и благодарность; не вводи фиксированное количество иллюстраций.
Выведи полную исправленную статью в Markdown.
"""
        article = call("article_revision", revise_prompt, 14000, 0.35)
        _save(out_dir / "10_article_revised.md", article)
        final_audit_prompt = f"""Коротко проверь исправленную статью по полному оригиналу, карте и плану покрытия.
Назначенные ID: {coverage_manifest}
Намеренные исключения: {omitted_report}

ИСХОДНИК:
{source}

КАРТА:
{final_map}

ИСПРАВЛЕННАЯ СТАТЬЯ:
{article}

ПРОВЕРЕННОЕ ДОСЬЕ ИСТОЧНИКОВ:
{research_dossier}

Проверь, что все существенные ID раскрыты, нет потерь возрастных условий/ограничений и причинно-следственных связей, фактических добавлений и повторов; структура остаётся одной статьёй.
Если существенных проблем нет — выведи [OK]. Иначе [ОСТАЛОСЬ] и краткий список. Не переписывай.
"""
        final_audit = call("article_final_audit", final_audit_prompt, 2200, 0.0)
        _save(out_dir / "11_article_final_audit.md", final_audit)
    elif re.search(r"(?m)^\s*\[OK\]", article_audit):
        _save(out_dir / "10_article_revised.md", article)
        final_audit = "[OK] Первичный аудит не выявил существенных проблем; повторное редактирование не потребовалось."
        _save(out_dir / "11_article_final_audit.md", final_audit)
    else:
        _save(out_dir / "10_article_revised.md", article)
        final_audit = "[REVIEW] Первичный аудит не вернул однозначный статус [OK] или [FIX]. Требуется ручная проверка ответа 09_article_audit.md."
        _save(out_dir / "11_article_final_audit.md", final_audit)

    _save(out_dir / "12_article.md", article)
    if omissions:
        _save(out_dir / "13_excluded_or_secondary_topics.txt", omitted_report)

    bibliography, used_research_ids = _format_used_references(article, research_evidence, research_sources)
    if bibliography:
        cta_position = article.rfind("Если вы чувствуете, что зашли в тупик")
        divider_position = article.rfind("\n---\n", 0, cta_position) if cta_position >= 0 else -1
        if divider_position >= 0:
            article = article[:divider_position].rstrip() + "\n\n" + bibliography + article[divider_position:]
        else:
            article = article.rstrip() + "\n\n" + bibliography
        _save(out_dir / "15_research_bibliography.md", bibliography)
    metrics["external_research_used_ids"] = used_research_ids
    _save(out_dir / "12_article.md", article)
    excluded = re.search(r"(?is)(?:ВТОРОСТЕПЕННЫЕ ТЕМЫ|ИСКЛЮЧЕННЫЙ МАТЕРИАЛ).*?(?=\n#{1,4}\s|\Z)", blueprint)
    if excluded:
        _save(out_dir / "13_excluded_or_secondary_topics.txt", excluded.group(0))

    stage_stats = [value for key, value in metrics["stages"].items() if not key.startswith("ledger_block_")]
    all_stats = stage_stats + metrics["block_ledgers"]
    metrics["total_prompt_tokens"] = sum(int(x.get("prompt_eval_count") or 0) for x in all_stats)
    metrics["total_output_tokens"] = sum(int(x.get("eval_count") or 0) for x in all_stats)
    metrics["total_wall_time_seconds"] = round(sum(float(x.get("wall_time_seconds") or 0) for x in all_stats), 2)
    metrics["article_word_count"] = len(article.split())
    metrics["target_article_words"] = target_article_words
    metrics["length_gate_passed"] = metrics["article_word_count"] >= int(target_article_words * 0.8)
    metrics["coverage_unit_ids"] = map_ids
    metrics["intentional_omission_count"] = len(omissions) if isinstance(omissions, list) else 0
    metrics["map_final_audit_status"] = "OK" if re.search(r"(?m)^\s*\[OK\]", map_final_audit) else "REVIEW"
    metrics["article_audit_status"] = "FIX" if re.search(r"(?m)^\s*\[FIX\]", article_audit) else "OK"
    metrics["final_audit_status"] = "OK" if re.search(r"(?m)^\s*\[OK\]", final_audit) else "REVIEW"
    metrics["quality_gate_passed"] = (
        metrics.get("coverage_plan_validated", False)
        and metrics["map_final_audit_status"] == "OK"
        and metrics["final_audit_status"] == "OK"
        and metrics["length_gate_passed"]
    )
    metrics_path = out_dir / "14_longform_metrics.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    readme = f"""# Одна большая статья — результаты генерации

Исходник: source_original.txt
Размер: {len(source):,} знаков; {len(source.split()):,} слов; {len(lines):,} строк.
Блоков анализа: {len(blocks)}.
Таймкоды: {fmt_time(first_time)} — {fmt_time(last_time)}.

## Главный результат
`12_article.md` — готовая статья. Траектория «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ» используется внутри одного текста, а не как три отдельные публикации.

## Материалы контроля качества
- `00_global_frame.md` — общая рамка по полной расшифровке.
- `01_ledger_block_XX.md` — подробные реестры отдельных блоков.
- `02_expanded_map_draft.md` — проект расширенной смысловой карты.
- `03_map_source_audit.md` — аудит карты по оригиналу.
- `04_final_expanded_map.md` — исправленная подробная карта.
- `04_final_map_audit.md` — повторная проверка исправленной карты по полной расшифровке.
- `05_editorial_blueprint.md` — исходный редакционный паспорт.
- `06_blueprint_audit.md` — проверка плана на повторы и потери.
- `07_editorial_blueprint_final.md` — паспорт после исправлений.
- `08_coverage_plan.json` — распределение всех ID карты по разделам и список намеренных исключений.
- `08_section_XX.md` — каждый отдельно написанный раздел.
- `08_article_draft.md` — собранный черновик одной статьи.
- `09_article_audit.md` — аудит полноты и точности.
- `10_article_revised.md` — версия после правок, если они потребовались.
- `11_article_final_audit.md` — финальная проверка.
- `14_longform_metrics.json` — токены, время, длина и прохождение контрольного шлюза.
- `15_research_queries.json` — поисковые запросы к научным базам (только тематические запросы, не расшифровка).
- `15_research_candidates.json` — найденные публикации и их аннотации.
- `15_research_dossier.md` — отобранные положения с проверенными короткими фрагментами аннотаций и ограничениями.
- `15_research_bibliography.md` — только источники, реально процитированные в статье.
- `15_research_status.json` — состояние исследования и возможные ошибки доступа к базам.

Статья создаётся по разделам на основе назначенных ID и соответствующих фрагментов исходника. Если финальная проверка не пройдена, результат помечается как требующий редакторского просмотра, а не как готовый.

Все файлы создаются в папке текущей сессии. `raw.txt` не изменяется.
"""
    _save(out_dir / "README_longform.txt", readme)

    gate_label = "КАЧЕСТВО ПРОШЛО ПРОВЕРКУ" if metrics["quality_gate_passed"] else "ТРЕБУЕТСЯ РЕДАКТОРСКИЙ ПРОСМОТР"
    print(
        f"\n[ЛОНГРИД: {gate_label}] {metrics['article_word_count']:,} слов "
        f"(ориентир {target_article_words:,}); входных токенов {metrics['total_prompt_tokens']:,}; "
        f"время запросов {metrics['total_wall_time_seconds'] / 60:.1f} мин.",
        flush=True,
    )
    return article, metrics