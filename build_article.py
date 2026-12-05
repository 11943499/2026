import gc
import json
import math
import os
import re
import sqlite3
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import requests
from PIL import Image
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["DIFFUSERS_VERBOSITY"] = "error"
warnings.filterwarnings("ignore")

# На Windows добавляем DLL-библиотеки NVIDIA до импорта PyTorch/Diffusers.
nvidia_dir = os.path.join(sys.prefix, "Lib", "site-packages", "nvidia")
if os.name == "nt" and os.path.exists(nvidia_dir) and hasattr(os, "add_dll_directory"):
    for sub in os.listdir(nvidia_dir):
        bin_path = os.path.join(nvidia_dir, sub, "bin")
        if os.path.exists(bin_path):
            os.add_dll_directory(bin_path)
            os.environ["PATH"] = bin_path + os.pathsep + os.environ["PATH"]

from config import (
    INPUT_TXT,
    OUTPUT_DIR,
    OLLAMA_URL,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
    OLLAMA_TIMEOUT_SECONDS,
    OLLAMA_TEMPERATURE,
    OLLAMA_REPEAT_PENALTY,
    OLLAMA_EMBED_URL,
    RAG_EMBEDDING_MODEL,
    RAG_EMBED_BATCH_SIZE,
    RAG_EMBED_KEEP_ALIVE,
    RAG_QUERY_INSTRUCTION,
    RAG_USE_LEXICAL_BOOST,
    TRILOGY_TITLE_HINT,
    TRILOGY_CHUNK_CHARS,
    TRILOGY_MAP_LIMIT_CHARS,
    TRILOGY_REDUCE_GROUP_CHARS,
    RAG_CHUNK_CHARS,
    RAG_CHUNK_OVERLAP_CHARS,
    RAG_TOP_K_PER_QUERY,
    RAG_MAX_EVIDENCE_CHUNKS,
    RAG_MIN_EVIDENCE_CHUNKS,
    RAG_MIN_EVIDENCE_CHARS,
    RAG_MIN_FRESH_CHUNKS_PER_ARTICLE,
    RAG_MAX_EVIDENCE_CHARS,
    RAG_MAX_QUERIES_PER_ARTICLE,
    RAG_DB_FILENAME,
    RAG_RERANKER_ENABLED,
    RAG_RERANKER_MODEL,
    RAG_RERANKER_DEVICE,
    RAG_RERANKER_MAX_LENGTH,
    RAG_RERANKER_BATCH_SIZE,
    RAG_RERANKER_CANDIDATES_PER_QUERY,
    RAG_RERANKER_INSTRUCTION,
    RAG_RERANKER_FALLBACK_ON_ERROR,
    CONSULTATION_URL,
    AUDIT_MAX_REVISIONS,
    TRILOGY_PLAN_AUDIT_ENABLED,
    TRILOGY_SET_AUDIT_ENABLED,
    RAG_DEDUP_EVIDENCE_ACROSS_ARTICLES,
    TRILOGY_ALLOW_INSUFFICIENT_PLAN,
    GT,
    STYLES,
    PROMPTS,
    TONE_RULE,
    ANON_RULE,
    EDITORIAL_ENRICHMENT_RULE,
)

from single_article_pipeline import run_single_article_pipeline

MODEL_ID = "RunDiffusion/Juggernaut-XL-v9"
NEG_PROMPT = (
    "text, watermark, signature, ugly, deformed, noisy, blurry, distorted, "
    "extra fingers, mutated hands, poorly drawn face, bad anatomy, low quality, "
    "worst quality, plastic skin, 3d render"
)
SITE_IMG_W = 800
SITE_IMG_H = 530


def format_prompt(prompt_key, **values):
    """Подставляет общие редакционные правила, URL и переменные конкретного промта."""
    values.setdefault("tone_rule", TONE_RULE)
    values.setdefault("consultation_url", CONSULTATION_URL)
    template = PROMPTS[prompt_key].replace("https://al-kov.ru/cons/", CONSULTATION_URL)
    if prompt_key in {"3_part1", "3_part2", "3_part3"}:
        template += "\n\n" + EDITORIAL_ENRICHMENT_RULE
    try:
        return template.format(**values)
    except KeyError as exc:
        raise RuntimeError(
            f"В промте '{prompt_key}' не передана обязательная переменная {exc}. "
            "Проверьте совместимость config.py и build_article.py."
        ) from exc


# ---------------------------------------------------------------------------
# Ollama: generation, embeddings and explicit model unloading
# ---------------------------------------------------------------------------

def ask_ollama(
    prompt_text,
    keep_alive="5m",
    temperature=None,
    return_stats=False,
    num_predict=None,
    think=None,
    stage_label=None,
    partial_output_path=None,
    max_wall_seconds=None,
):
    """Получает ответ Ollama потоком, показывает прогресс и сохраняет черновик.

    Поле thinking учитывается только для диагностики и никогда не попадает
    в текст статьи. Совместимо со старым вызовом ask_ollama(prompt, ...).
    """
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt_text,
        "stream": True,
        "keep_alive": keep_alive,
        "options": {
            "num_ctx": OLLAMA_NUM_CTX,
            "num_predict": OLLAMA_NUM_PREDICT if num_predict is None else num_predict,
            "temperature": OLLAMA_TEMPERATURE if temperature is None else temperature,
            "repeat_penalty": OLLAMA_REPEAT_PENALTY,
        },
    }
    if think is not None:
        payload["think"] = bool(think)

    label = str(stage_label or "generation")
    started = time.monotonic()
    last_progress = started
    last_save = started
    answer_parts = []
    answer_chars = 0
    thinking_chars = 0
    final_result = None

    def save_partial():
        if not partial_output_path or not answer_parts:
            return
        path = Path(partial_output_path)
        temp_path = path.with_suffix(path.suffix + ".tmp")
        try:
            temp_path.write_text("".join(answer_parts), encoding="utf-8")
            temp_path.replace(path)
        except OSError as save_error:
            print(
                f"\n[Ollama:{label}] Не удалось сохранить промежуточный ответ: {save_error}",
                flush=True,
            )
            try:
                if temp_path.exists():
                    temp_path.unlink()
            except OSError:
                pass

    print(f"\n[Ollama:{label}] Запрос отправлен; ожидаю потоковый ответ...", flush=True)

    try:
        with requests.post(
            OLLAMA_URL,
            json=payload,
            stream=True,
            timeout=(15, 300),
        ) as response:
            try:
                response.raise_for_status()
            except requests.RequestException as status_error:
                detail = ""
                try:
                    detail = response.text[:1500]
                except Exception:
                    pass
                raise RuntimeError(
                    f"Ollama вернула HTTP-ошибку на этапе {label}: "
                    f"{status_error}. {detail}"
                ) from status_error

            # chunk_size=1 не задерживает короткие JSONL-события во внутреннем буфере.
            for raw_line in response.iter_lines(chunk_size=1, decode_unicode=False):
                if not raw_line:
                    continue
                try:
                    if isinstance(raw_line, bytes):
                        raw_line = raw_line.decode("utf-8", errors="replace")
                    item = json.loads(raw_line)
                except (UnicodeDecodeError, json.JSONDecodeError) as parse_error:
                    save_partial()
                    raise RuntimeError(
                        f"Не удалось разобрать потоковый ответ Ollama на этапе {label}."
                    ) from parse_error

                if item.get("error"):
                    save_partial()
                    raise RuntimeError(
                        f"Ollama завершила этап {label} с ошибкой: {item['error']}"
                    )

                thinking_fragment = item.get("thinking", "")
                if thinking_fragment:
                    thinking_chars += len(thinking_fragment)

                fragment = item.get("response", "")
                if fragment:
                    answer_parts.append(fragment)
                    answer_chars += len(fragment)

                now = time.monotonic()
                elapsed = now - started

                if partial_output_path and answer_parts and now - last_save >= 30:
                    save_partial()
                    last_save = now

                if now - last_progress >= 10 and not item.get("done"):
                    print(
                        f"\r[Ollama:{label}] Текст: {answer_chars:,} символов; "
                        f"внутренний поток: {thinking_chars:,}; "
                        f"время {elapsed / 60:.1f} мин.",
                        end="",
                        flush=True,
                    )
                    last_progress = now

                if max_wall_seconds is not None and elapsed > max_wall_seconds:
                    save_partial()
                    raise TimeoutError(
                        f"Этап {label} превысил допустимое время "
                        f"{max_wall_seconds // 60} мин. Генерация остановлена. "
                        f"Частичный ответ: {partial_output_path or 'не сохранялся'}"
                    )

                if item.get("done"):
                    final_result = item
                    break

    except requests.Timeout as exc:
        save_partial()
        raise RuntimeError(
            f"Ollama не передавала новые данные 300 секунд на этапе {label}. "
            f"Получено текста {answer_chars:,} символов; внутреннего потока {thinking_chars:,}. "
            f"Частичный ответ: {partial_output_path or 'не сохранялся'}. Подробности: {exc}"
        ) from exc
    except requests.RequestException as exc:
        save_partial()
        raise RuntimeError(
            f"Потоковое соединение с Ollama прервалось на этапе {label}. "
            f"Получено текста {answer_chars:,} символов; внутреннего потока {thinking_chars:,}. "
            f"Частичный ответ: {partial_output_path or 'не сохранялся'}. Подробности: {exc}"
        ) from exc

    answer = "".join(answer_parts).strip()
    save_partial()
    elapsed = time.monotonic() - started

    if final_result is None:
        raise RuntimeError(
            f"Ollama закрыла поток без финального признака done на этапе {label}. "
            f"Получено текста {answer_chars:,} символов; внутреннего потока {thinking_chars:,}. "
            f"Частичный ответ: {partial_output_path or 'не сохранялся'}"
        )
    if not answer:
        raise RuntimeError(
            f"Ollama вернула пустой ответ на этапе {label}. "
            "Проверьте журнал Ollama и доступную память."
        )

    print(
        f"\r[Ollama:{label}] Ответ получен: {len(answer):,} символов за "
        f"{elapsed / 60:.1f} мин. (done_reason={final_result.get('done_reason', 'unknown')})",
        flush=True,
    )

    if return_stats:
        stats = {
            "prompt_eval_count": final_result.get("prompt_eval_count"),
            "eval_count": final_result.get("eval_count"),
            "done": final_result.get("done"),
            "done_reason": final_result.get("done_reason"),
            "total_duration_seconds": round((final_result.get("total_duration") or 0) / 1e9, 2),
            "load_duration_seconds": round((final_result.get("load_duration") or 0) / 1e9, 2),
            "prompt_eval_duration_seconds": round((final_result.get("prompt_eval_duration") or 0) / 1e9, 2),
            "eval_duration_seconds": round((final_result.get("eval_duration") or 0) / 1e9, 2),
            "wall_time_seconds": round(elapsed, 2),
            "response_chars": len(answer),
            "thinking_chars": thinking_chars,
        }
        return answer, stats
    return answer


def unload_ollama_model(model_name):
    """Освобождает VRAM перед переключением между Gemma, embedding-моделью и SDXL."""
    try:
        response = requests.post(
            OLLAMA_URL,
            json={"model": model_name, "keep_alive": 0},
            timeout=60,
        )
        response.raise_for_status()
        print(f"   [VRAM] Запрошена выгрузка модели: {model_name}")
    except requests.RequestException as exc:
        print(f"   [ПРЕДУПРЕЖДЕНИЕ] Не удалось явно выгрузить {model_name}: {exc}")


def get_embeddings(texts, keep_alive=RAG_EMBED_KEEP_ALIVE):
    """Получает эмбеддинги через официальный Ollama endpoint /api/embed."""
    if isinstance(texts, str):
        texts = [texts]
    if not texts:
        return []

    response = requests.post(
        OLLAMA_EMBED_URL,
        json={
            "model": RAG_EMBEDDING_MODEL,
            "input": texts,
            "truncate": False,
            "keep_alive": keep_alive,
        },
        timeout=OLLAMA_TIMEOUT_SECONDS,
    )
    try:
        response.raise_for_status()
    except requests.RequestException as exc:
        detail = ""
        try:
            detail = response.text[:1000]
        except Exception:
            pass
        raise RuntimeError(
            f"Не удалось получить эмбеддинги от {RAG_EMBEDDING_MODEL}. "
            f"Установите модель командой: ollama pull {RAG_EMBEDDING_MODEL}. "
            f"Ответ Ollama: {detail or exc}"
        ) from exc

    result = response.json().get("embeddings")
    if not isinstance(result, list) or len(result) != len(texts):
        raise RuntimeError("Ollama вернула неожиданный ответ от /api/embed: нет ожидаемого массива embeddings.")
    return result


# ---------------------------------------------------------------------------
# Text splitting: separate analysis chunks and evidence chunks
# ---------------------------------------------------------------------------

def _split_oversized_block(block, max_chars):
    if len(block) <= max_chars:
        return [block]

    sentences = re.split(r"(?<=[.!?…])\s+", block)
    pieces = []
    current = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) > max_chars:
            if current:
                pieces.append(current)
                current = ""
            pos = 0
            while pos < len(sentence):
                end = min(pos + max_chars, len(sentence))
                if end < len(sentence):
                    space = sentence.rfind(" ", pos + int(max_chars * 0.7), end)
                    if space > pos:
                        end = space
                pieces.append(sentence[pos:end].strip())
                pos = end
            continue

        candidate = sentence if not current else current + " " + sentence
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                pieces.append(current)
            current = sentence
    if current:
        pieces.append(current)
    return pieces


def split_text_into_chunks(text, max_chars=TRILOGY_CHUNK_CHARS):
    """Делит текст для аналитического Map-Reduce, стараясь сохранять границы абзацев."""
    text = text.strip()
    if not text:
        return []

    paragraphs = [p.strip() for p in re.split(r"(?:\r?\n){2,}", text) if p.strip()]
    if not paragraphs:
        paragraphs = [text]

    units = []
    for paragraph in paragraphs:
        units.extend(_split_oversized_block(paragraph, max_chars))

    chunks = []
    current = ""
    for unit in units:
        candidate = unit if not current else current + "\n\n" + unit
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = unit
    if current:
        chunks.append(current)
    return chunks


def split_text_for_rag(text, max_chars=RAG_CHUNK_CHARS, overlap=RAG_CHUNK_OVERLAP_CHARS):
    """Создаёт небольшие перекрывающиеся фрагменты и сохраняет точные позиции в оригинале."""
    chunks = []
    text_len = len(text)
    start = 0

    while start < text_len:
        target_end = min(start + max_chars, text_len)
        end = target_end

        if target_end < text_len:
            search_from = start + int(max_chars * 0.62)
            candidates = [
                text.rfind("\n\n", search_from, target_end),
                text.rfind("\n", search_from, target_end),
                text.rfind(". ", search_from, target_end),
                text.rfind("? ", search_from, target_end),
                text.rfind("! ", search_from, target_end),
                text.rfind("; ", search_from, target_end),
                text.rfind(" ", search_from, target_end),
            ]
            boundary = max(candidates)
            if boundary > start:
                end = boundary + (2 if text[boundary:boundary + 2] in ("\n\n", ". ", "? ", "! ", "; ") else 1)

        raw = text[start:end]
        left_trim = len(raw) - len(raw.lstrip())
        right_trim = len(raw.rstrip())
        source_start = start + left_trim
        source_end = start + right_trim
        content = text[source_start:source_end]

        if content.strip():
            chunks.append({
                "chunk_id": f"R{len(chunks) + 1:04d}",
                "start_char": source_start,
                "end_char": source_end,
                "text": content,
            })

        if end >= text_len:
            break
        next_start = max(start + 1, end - overlap)
        if next_start <= start:
            next_start = end
        start = next_start

    return chunks


def save_text(path, content):
    Path(path).write_text(content.rstrip() + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Existing multi-stage content analysis (Map-Reduce) is retained.
# ---------------------------------------------------------------------------

def extract_chunk_maps(raw_text, anon_block, session_dir):
    chunks = split_text_into_chunks(raw_text)
    if not chunks:
        raise ValueError("Исходный файл не содержит текста для обработки.")

    print(
        f"\n[1/7] Анализ исходника: {len(raw_text):,} символов, "
        f"{len(chunks)} аналитических фрагментов."
    )
    maps = []
    map_path = os.path.join(session_dir, "content_maps_all_fragments.txt")

    for index, chunk in enumerate(chunks, start=1):
        chunk_id = f"F{index:02d}"
        print(f"   -> Анализ фрагмента {index}/{len(chunks)} ({len(chunk):,} символов)...")
        prompt = PROMPTS["3_extract"].format(
            chunk_id=chunk_id,
            text=chunk,
            anon_block=anon_block,
        )
        extracted = ask_ollama(prompt, keep_alive="5m")
        maps.append(f"===== {chunk_id} =====\n{extracted}")
        save_text(map_path, "\n\n".join(maps))

    print(f"   [OK] Карты исходных фрагментов сохранены: {map_path}")
    return maps


def group_maps_by_size(maps, max_group_chars):
    groups = []
    current = []
    current_len = 0
    for item in maps:
        extra = len(item) + (2 if current else 0)
        if current and current_len + extra > max_group_chars:
            groups.append(current)
            current = [item]
            current_len = len(item)
        else:
            current.append(item)
            current_len += extra
    if current:
        groups.append(current)
    return groups


def reduce_content_maps(maps, anon_block, session_dir):
    current_maps = maps
    level = 0

    while sum(len(x) for x in current_maps) > TRILOGY_MAP_LIMIT_CHARS:
        level += 1
        if level > 5:
            raise RuntimeError(
                "Не удалось безопасно сократить карты содержания. "
                "Сохраните подробные карты и уменьшите исходник либо пересмотрите лимиты."
            )
        groups = group_maps_by_size(current_maps, TRILOGY_REDUCE_GROUP_CHARS)
        if len(groups) >= len(current_maps):
            raise RuntimeError("Карты не удалось объединить: проверьте размер ответов модели.")

        print(f"[2/7] Объединение карт: уровень {level}, групп: {len(groups)}...")
        reduced = []
        for group_index, group in enumerate(groups, start=1):
            prompt = PROMPTS["3_reduce_maps"].format(
                map_text="\n\n".join(group),
                anon_block=anon_block,
            )
            response = ask_ollama(prompt, keep_alive="5m")
            reduced.append(
                f"===== СВОДНАЯ КАРТА УРОВНЯ {level}, ГРУППА {group_index:02d} =====\n{response}"
            )

        level_path = os.path.join(session_dir, f"content_maps_reduced_level_{level}.txt")
        save_text(level_path, "\n\n".join(reduced))
        current_maps = reduced
        print(f"   [OK] Промежуточная карта сохранена: {level_path}")

    final_map = "\n\n".join(current_maps)
    final_path = os.path.join(session_dir, "content_map_final.txt")
    save_text(final_path, final_map)
    print(f"   [OK] Итоговая карта: {final_path} ({len(final_map):,} символов)")
    return final_map



def extract_source_title_hint(raw_text):
    """Возвращает заданный в config.py заголовок или явный заголовок в начале raw.txt."""
    configured = str(TRILOGY_TITLE_HINT or "").strip()
    if configured:
        return configured

    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    if not lines:
        return "Явный заголовок не найден; выведи общий заголовок и обещание из содержания исходника."

    # First look for explicit title labels or Markdown headings in the opening lines.
    for line in lines[:12]:
        cleaned = re.sub(r"^#{1,3}\s*", "", line).strip()
        label_match = re.match(r"^(?:название|заголовок|тема\s+видео|тема)\s*[:—-]\s*(.+)$", cleaned, re.IGNORECASE)
        if label_match:
            candidate = label_match.group(1).strip(" \t\"'«»")
            if 8 <= len(candidate) <= 180:
                return candidate
        if line.startswith("#") and 8 <= len(cleaned) <= 180:
            return cleaned

    # A short, headline-like first line is useful as a hint, but never treated as a binding title.
    first = re.sub(r"^[-*]\s*", "", lines[0]).strip(" \t\"'«»")
    greeting_starts = ("здравствуйте", "добрый день", "добрый вечер", "всем привет", "приветствую")
    if (
        12 <= len(first) <= 160
        and len(first.split()) <= 22
        and not first.endswith((".", "!", "?", ",", ";", ":"))
        and not first.lower().startswith(greeting_starts)
    ):
        return first + " (предварительная подсказка по первой строке; проверь, действительно ли это заголовок)"

    return "Явный заголовок не найден; выведи общий заголовок и обещание из содержания исходника."

def _clean_plan_heading_line(line):
    """Removes common Markdown/list wrappers before recognizing a plan heading."""
    value = line.strip()
    value = re.sub(r"^\s*#{1,6}\s*", "", value)
    value = re.sub(r"^\s*(?:[-*•]\s*)", "", value)
    value = re.sub(r"^\s*\d+\s*[.)]\s*", "", value)
    value = value.strip().strip("*_` ")
    return re.sub(r"\s+", " ", value)


def _detect_plan_article_number(line):
    """Recognizes article headings produced in slightly different LLM formats."""
    value = _clean_plan_heading_line(line)
    normalized = value.upper().replace("Ё", "Е")

    patterns = [
        (1, r"^(?:СТАТЬЯ|ПУБЛИКАЦИЯ|МАТЕРИАЛ)\s*(?:№\s*)?1\b"),
        (2, r"^(?:СТАТЬЯ|ПУБЛИКАЦИЯ|МАТЕРИАЛ)\s*(?:№\s*)?2\b"),
        (3, r"^(?:СТАТЬЯ|ПУБЛИКАЦИЯ|МАТЕРИАЛ)\s*(?:№\s*)?3\b"),
        (1, r"^(?:ПЕРВАЯ|ПЕРВОЙ)\s+(?:СТАТЬЯ|ПУБЛИКАЦИЯ)\b"),
        (2, r"^(?:ВТОРАЯ|ВТОРОЙ)\s+(?:СТАТЬЯ|ПУБЛИКАЦИЯ)\b"),
        (3, r"^(?:ТРЕТЬЯ|ТРЕТЬЕЙ)\s+(?:СТАТЬЯ|ПУБЛИКАЦИЯ)\b"),
        (1, r"^(?:ЭТАП|ШАГ)\s*(?:№\s*)?1\b"),
        (2, r"^(?:ЭТАП|ШАГ)\s*(?:№\s*)?2\b"),
        (3, r"^(?:ЭТАП|ШАГ)\s*(?:№\s*)?3\b"),
        (1, r"^1\s*[.)—:-]\s*(?:ПРИШЕЛ|СТАТЬЯ|ПУБЛИКАЦИЯ)\b"),
        (2, r"^2\s*[.)—:-]\s*(?:УВИДЕЛ|СТАТЬЯ|ПУБЛИКАЦИЯ)\b"),
        (3, r"^3\s*[.)—:-]\s*(?:ПОБЕДИЛ|СТАТЬЯ|ПУБЛИКАЦИЯ)\b"),
        (1, r"^(?:ПРИШЕЛ)(?:\s*(?:—|–|-|:).*)?$"),
        (2, r"^(?:УВИДЕЛ)(?:\s*(?:—|–|-|:).*)?$"),
        (3, r"^(?:ПОБЕДИЛ)(?:\s*(?:—|–|-|:).*)?$"),
        (1, r"^СТАТЬЯ\s*(?:—|–|-|:)\s*ПРИШЕЛ\b"),
        (2, r"^СТАТЬЯ\s*(?:—|–|-|:)\s*УВИДЕЛ\b"),
        (3, r"^СТАТЬЯ\s*(?:—|–|-|:)\s*ПОБЕДИЛ\b"),
    ]
    for number, pattern in patterns:
        if re.search(pattern, normalized, flags=re.IGNORECASE):
            return number
    return None


def normalize_plan_headings(plan):
    """Canonicalizes headings to exact СТАТЬЯ 1/2/3 markers for downstream parsing."""
    lines = plan.splitlines()
    found = {}
    for index, line in enumerate(lines):
        number = _detect_plan_article_number(line)
        if number is not None and number not in found:
            found[number] = index

    missing = [number for number in (1, 2, 3) if number not in found]
    if missing:
        return plan.strip(), missing

    stage_names = {1: "ПРИШЁЛ", 2: "УВИДЕЛ", 3: "ПОБЕДИЛ"}
    for number, index in found.items():
        # Keep any short title suffix, but standardize the leading marker.
        original = _clean_plan_heading_line(lines[index])
        suffix = ""
        stage_word = {1: r"ПРИШЁЛ|ПРИШЕЛ", 2: r"УВИДЕЛ", 3: r"ПОБЕДИЛ"}[number]
        patterns = [
            rf"^(?:СТАТЬЯ|ПУБЛИКАЦИЯ|МАТЕРИАЛ)\s*(?:№\s*)?{number}\b\s*(?:[—–:-]\s*)?(.*)$",
            rf"^(?:ПЕРВАЯ|ВТОРАЯ|ТРЕТЬЯ)\s+(?:СТАТЬЯ|ПУБЛИКАЦИЯ)\b\s*(?:[—–:-]\s*)?(.*)$",
            rf"^(?:ЭТАП|ШАГ)\s*(?:№\s*)?{number}\b\s*(?:[—–:-]\s*)?(.*)$",
            rf"^(?:{stage_word})\s*(?:[—–:-]\s*)?(.*)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, original, flags=re.IGNORECASE)
            if match:
                candidate = match.group(1).strip(" .—–:-()")
                candidate = re.sub(
                    r"^(?:ПРИШЁЛ|ПРИШЕЛ|УВИДЕЛ|ПОБЕДИЛ)\b\s*(?:[—–:-]\s*)?",
                    "",
                    candidate,
                    flags=re.IGNORECASE,
                ).strip(" .—–:-()")
                if candidate and candidate.upper().replace("Ё", "Е") not in {
                    stage_names[number].upper().replace("Ё", "Е"),
                    "ПРИШЕЛ", "УВИДЕЛ", "ПОБЕДИЛ",
                }:
                    suffix = " — " + candidate[:140]
                break
        lines[index] = f"СТАТЬЯ {number} — {stage_names[number]}{suffix}"

    # The canonical order matters for article-section extraction.
    positions = [found[n] for n in (1, 2, 3)]
    if positions != sorted(positions):
        # Reorder whole sections without changing their internal content.
        preamble = lines[:min(positions)]
        ordered_sections = {}
        starts = sorted((idx, n) for n, idx in found.items())
        for pos, (idx, number) in enumerate(starts):
            stop = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
            ordered_sections[number] = lines[idx:stop]
        appendix = []
        for number in (1, 2, 3):
            section = ordered_sections.get(number, [])
            if section:
                # Move only section content; any pre-heading material remains in preamble.
                pass
        lines = preamble + sum((ordered_sections[n] for n in (1, 2, 3)), [])

    return "\n".join(lines).strip(), []


def _repair_plan_format(plan, content_map, source_title_hint, session_dir, feedback=""):
    print("   [PLAN REPAIR] Привожу план к обязательной структуре статей 1/2/3...")
    repair_prompt = format_prompt(
        "3_plan_repair",
        plan=plan,
        content_map=content_map,
        source_title_hint=source_title_hint or "Заголовок не задан; сохрани центральную тему исходного материала.",
        audit_feedback=feedback or "Форматирование и структурная проверка: убедись, что в ответе есть три явных раздела.",
    )
    repaired = ask_ollama(repair_prompt, keep_alive="5m", temperature=0.15)
    repaired, missing = normalize_plan_headings(repaired)
    save_text(os.path.join(session_dir, "trilogy_editorial_plan_format_repair.txt"), repaired)
    return repaired, missing


def prepare_trilogy_plan(content_map, anon_block, session_dir, source_title_hint=""):
    print("[3/7] Проектирование трёх разных, но связанных статей...")
    prompt = format_prompt(
        "3_plan",
        content_map=content_map,
        anon_block=anon_block,
        source_title_hint=source_title_hint or "Явный заголовок не найден; выведи общий заголовок и обещание из содержания исходника.",
    )
    plan = ask_ollama(prompt, keep_alive="5m", temperature=0.35)
    save_text(os.path.join(session_dir, "trilogy_editorial_plan_initial.txt"), plan)

    if plan.lstrip().startswith("[INSUFFICIENT]") and not TRILOGY_ALLOW_INSUFFICIENT_PLAN:
        save_text(os.path.join(session_dir, "trilogy_editorial_plan.txt"), plan)
        raise RuntimeError(
            "Исходный материал, по оценке редактора, не содержит трёх достаточно разных направлений. "
            "План сохранён в trilogy_editorial_plan.txt. Не запускаю генерацию повторяющихся статей. "
            "Проверьте план или разрешите это поведение через TRILOGY_ALLOW_INSUFFICIENT_PLAN в config.py."
        )

    plan, missing = normalize_plan_headings(plan)
    if missing:
        plan, missing = _repair_plan_format(
            plan, content_map, source_title_hint, session_dir,
            feedback=f"Не распознаны обязательные разделы: {', '.join(map(str, missing))}. Сохрани содержание, приведи заголовки к точному формату.",
        )
    if missing:
        raise RuntimeError(
            "Gemma не смогла выдать план в распознаваемой структуре даже после автоматического исправления. "
            "Проверьте trilogy_editorial_plan_initial.txt и trilogy_editorial_plan_format_repair.txt. "
            f"Не распознаны разделы: {', '.join(map(str, missing))}."
        )

    if TRILOGY_PLAN_AUDIT_ENABLED:
        print("   [PLAN AUDIT] Проверка смыслового различия, связи с исходной темой и допустимого обогащения...")
        audit_prompt = format_prompt("3_plan_audit", content_map=content_map, plan=plan)
        audit = ask_ollama(audit_prompt, keep_alive="5m", temperature=0.2)
        save_text(os.path.join(session_dir, "trilogy_plan_audit.txt"), audit)

        if audit.lstrip().startswith("[INSUFFICIENT]") and not TRILOGY_ALLOW_INSUFFICIENT_PLAN:
            save_text(os.path.join(session_dir, "trilogy_editorial_plan.txt"), audit)
            raise RuntimeError(
                "Проверка выявила недостаток материала для одной из ступеней. "
                "Отчёт сохранён в trilogy_plan_audit.txt. Проверьте вывод; автоматическое заполнение пробела выдумками не выполняется."
            )

        if audit.lstrip().startswith("[FIX]"):
            match = re.search(r"(?s)\[REVISED_PLAN\](.*?)\[/REVISED_PLAN\]", audit)
            candidate = match.group(1).strip() if match and match.group(1).strip() else ""
            if candidate:
                candidate, candidate_missing = normalize_plan_headings(candidate)
                if candidate_missing:
                    candidate, candidate_missing = _repair_plan_format(
                        candidate, content_map, source_title_hint, session_dir,
                        feedback="Аудитор предложил исправления. Сохрани его замечания и приведи полный план к обязательной структуре.",
                    )
            else:
                # Do not mistake the audit's comments for a revised plan.
                # Rebuild from the valid initial plan while passing the audit as feedback.
                candidate, candidate_missing = _repair_plan_format(
                    plan, content_map, source_title_hint, session_dir,
                    feedback=audit,
                )
            if not candidate_missing:
                plan = candidate
                save_text(os.path.join(session_dir, "trilogy_editorial_plan_revised.txt"), plan)
            else:
                print("   [PLAN AUDIT] Исправленный план не прошёл структурную проверку; сохраняю первоначальный валидный план.")

    plan, missing = normalize_plan_headings(plan)
    if missing:
        # Last structural safeguard: one deterministic repair call, no silent fallback to all-plan retrieval.
        plan, missing = _repair_plan_format(
            plan, content_map, source_title_hint, session_dir,
            feedback="План обязан содержать три раздела СТАТЬЯ 1, СТАТЬЯ 2, СТАТЬЯ 3 в этом порядке. Не сокращай сами разделы.",
        )
    if missing:
        raise RuntimeError(
            "Редакционный план не удалось привести к стандартной структуре. "
            "Исходный и исправленный планы сохранены в папке сеанса; генерация остановлена до RAG, чтобы не создавать статьи по неверному плану."
        )

    save_text(os.path.join(session_dir, "trilogy_editorial_plan.txt"), plan)
    return plan


def extract_article_plan_section(plan, article_number):
    """Extracts one canonical article section; tolerant of model-generated Markdown headings."""
    normalized, missing = normalize_plan_headings(plan)
    if missing:
        raise RuntimeError(
            f"Невозможно извлечь план статьи {article_number}: отсутствуют разделы {missing}."
        )
    lines = normalized.splitlines()
    starts = []
    for index, line in enumerate(lines):
        match = re.match(r"^СТАТЬЯ\s*([1-3])\s*[—–-]", line.strip(), flags=re.IGNORECASE)
        if match:
            starts.append((index, int(match.group(1))))
    for position, (start, number) in enumerate(starts):
        if number == article_number:
            end = starts[position + 1][0] if position + 1 < len(starts) else len(lines)
            return "\n".join(lines[start:end]).strip()
    raise RuntimeError(f"В редакционном плане отсутствует раздел статьи {article_number}.")

def prepare_retrieval_queries(plan, content_map, article_number, anon_block, session_dir):
    article_plan = extract_article_plan_section(plan, article_number)
    prompt = PROMPTS["3_retrieval_queries"].format(
        plan=plan,
        article_plan=article_plan,
        content_map=content_map,
    )
    response = ask_ollama(prompt, keep_alive="5m", temperature=0.25)

    queries = []
    for line in response.splitlines():
        cleaned = re.sub(r"^\s*(?:Q\s*\d+\s*[:.)-]\s*|[-*•]\s*)", "", line, flags=re.I).strip()
        if len(cleaned) >= 8:
            queries.append(cleaned)
    queries = queries[:RAG_MAX_QUERIES_PER_ARTICLE]

    if len(queries) < 3:
        # Резерв: используем заголовки и смысловые строки раздела плана.
        for line in article_plan.splitlines():
            cleaned = re.sub(r"^\s*[-*•\d.)]+\s*", "", line).strip()
            if len(cleaned) >= 12 and cleaned not in queries:
                queries.append(cleaned)
            if len(queries) >= 5:
                break
    if not queries:
        queries = [article_plan[:500] or f"Содержание статьи {article_number}"]

    query_path = os.path.join(session_dir, f"article{article_number}_retrieval_queries.txt")
    save_text(query_path, "\n".join(f"Q{i}: {q}" for i, q in enumerate(queries, start=1)))
    return article_plan, queries


# ---------------------------------------------------------------------------
# SQLite + Qwen3 Embedding: RAG index over the untouched original transcript.
# ---------------------------------------------------------------------------

def create_rag_database(raw_text, session_dir):
    db_path = os.path.join(session_dir, RAG_DB_FILENAME)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS source_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chunk_id TEXT NOT NULL UNIQUE,
            start_char INTEGER NOT NULL,
            end_char INTEGER NOT NULL,
            content TEXT NOT NULL,
            embedding_json TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    conn.execute("DELETE FROM source_chunks")
    conn.execute("DELETE FROM metadata")

    chunks = split_text_for_rag(raw_text)
    if not chunks:
        conn.close()
        raise ValueError("Не удалось создать фрагменты для RAG: исходник пуст.")

    print(f"[4/7] Создание RAG-индекса: {len(chunks)} исходных фрагментов.")
    for batch_start in range(0, len(chunks), RAG_EMBED_BATCH_SIZE):
        batch = chunks[batch_start:batch_start + RAG_EMBED_BATCH_SIZE]
        vectors = get_embeddings([item["text"] for item in batch], keep_alive=RAG_EMBED_KEEP_ALIVE)
        rows = []
        for item, vector in zip(batch, vectors):
            rows.append((
                item["chunk_id"],
                item["start_char"],
                item["end_char"],
                item["text"],
                json.dumps(vector, ensure_ascii=False),
            ))
        conn.executemany(
            "INSERT INTO source_chunks (chunk_id, start_char, end_char, content, embedding_json) VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()
        completed = min(batch_start + len(batch), len(chunks))
        print(f"   -> Индексировано {completed}/{len(chunks)} фрагментов.")

    metadata = {
        "embedding_model": RAG_EMBEDDING_MODEL,
        "source_chars": str(len(raw_text)),
        "chunk_count": str(len(chunks)),
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    conn.executemany("INSERT INTO metadata (key, value) VALUES (?, ?)", metadata.items())
    conn.commit()
    print(f"   [OK] SQLite RAG-индекс сохранён: {db_path}")
    return conn, chunks


def _word_set(text):
    return set(re.findall(r"[а-яёa-z0-9]{3,}", text.lower()))


def _cosine_similarity(left, right):
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = math.fsum(float(a) * float(b) for a, b in zip(left, right))
    left_norm = math.sqrt(math.fsum(float(x) * float(x) for x in left))
    right_norm = math.sqrt(math.fsum(float(x) * float(x) for x in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def _lexical_similarity(query, content):
    query_words = _word_set(query)
    if not query_words:
        return 0.0
    content_words = _word_set(content)
    return len(query_words & content_words) / math.sqrt(len(query_words) * max(1, len(content_words)))


def retrieve_article_candidates(conn, article_number, queries, session_dir):
    """Первичный hybrid-search: embedding + небольшой лексический бонус.

    На этом этапе Reranker ещё не загружается: сначала завершаем все запросы
    к Ollama Embedding, чтобы затем выгрузить её и освободить VRAM.
    """
    embedding_queries = [RAG_QUERY_INSTRUCTION + query for query in queries]
    query_vectors = get_embeddings(embedding_queries, keep_alive=RAG_EMBED_KEEP_ALIVE)

    rows = conn.execute(
        "SELECT chunk_id, start_char, end_char, content, embedding_json FROM source_chunks ORDER BY start_char"
    ).fetchall()
    if not rows:
        raise RuntimeError("В RAG-базе нет исходных фрагментов.")

    parsed_rows = []
    for chunk_id, start_char, end_char, content, embedding_json in rows:
        parsed_rows.append({
            "chunk_id": chunk_id,
            "start_char": start_char,
            "end_char": end_char,
            "content": content,
            "embedding": json.loads(embedding_json),
        })

    candidate_groups = []
    candidate_count = max(RAG_TOP_K_PER_QUERY, RAG_RERANKER_CANDIDATES_PER_QUERY)
    for query, query_vector in zip(queries, query_vectors):
        ranked = []
        for row in parsed_rows:
            semantic = _cosine_similarity(query_vector, row["embedding"])
            lexical = _lexical_similarity(query, row["content"])
            score = (0.86 * semantic + 0.14 * lexical) if RAG_USE_LEXICAL_BOOST else semantic
            ranked.append((score, row))
        ranked.sort(key=lambda item: item[0], reverse=True)
        candidate_groups.append({
            "query": query,
            "items": [
                {"base_score": float(score), "row": row}
                for score, row in ranked[:candidate_count]
            ],
        })

    candidate_path = os.path.join(session_dir, f"article{article_number}_retrieval_candidates.json")
    serializable = []
    for group in candidate_groups:
        serializable.append({
            "query": group["query"],
            "items": [
                {
                    "base_score": item["base_score"],
                    "chunk_id": item["row"]["chunk_id"],
                    "start_char": item["row"]["start_char"],
                    "end_char": item["row"]["end_char"],
                    "content": item["row"]["content"],
                }
                for item in group["items"]
            ],
        })
    save_text(candidate_path, json.dumps(serializable, ensure_ascii=False, indent=2))
    print(f"   [RAG] Статья {article_number}: подготовлено {sum(len(g['items']) for g in candidate_groups)} кандидатов для повторного ранжирования.")
    return candidate_groups
def load_reranker():
    """Загружает Qwen3-Reranker последовательно, после выгрузки Ollama Embedding."""
    if not RAG_RERANKER_ENABLED:
        print("   [RERANKER] Отключён в config.py; используется первичный гибридный поиск.")
        return None

    try:
        import torch
        from sentence_transformers import CrossEncoder
    except ImportError as exc:
        message = (
            "Qwen3-Reranker включён, но не установлена библиотека sentence-transformers. "
            "Установите зависимости из README_RAG.txt."
        )
        if not RAG_RERANKER_FALLBACK_ON_ERROR:
            raise RuntimeError(message) from exc
        print(f"   [ПРЕДУПРЕЖДЕНИЕ] {message} Продолжаю без Reranker.")
        return None

    device = RAG_RERANKER_DEVICE
    if device == "cuda" and not torch.cuda.is_available():
        print("   [RERANKER] CUDA недоступна; загружаю модель на CPU.")
        device = "cpu"

    def construct_cross_encoder(target_device):
        try:
            return CrossEncoder(
                RAG_RERANKER_MODEL,
                device=target_device,
                max_length=RAG_RERANKER_MAX_LENGTH,
                prompts={"psychology_source": RAG_RERANKER_INSTRUCTION},
                default_prompt_name="psychology_source",
            )
        except TypeError:
            # Совместимость со старыми версиями sentence-transformers.
            return CrossEncoder(
                RAG_RERANKER_MODEL,
                device=target_device,
                max_length=RAG_RERANKER_MAX_LENGTH,
            )

    print(f"   [RERANKER] Загрузка {RAG_RERANKER_MODEL} на {device}...")
    try:
        model = construct_cross_encoder(device)
        print("   [RERANKER] Модель загружена.")
        return model
    except Exception as exc:
        error_text = str(exc).lower()
        is_cuda_memory_error = device == "cuda" and (
            "out of memory" in error_text or "cuda" in error_text and "memory" in error_text
        )
        if is_cuda_memory_error:
            try:
                import torch
                torch.cuda.empty_cache()
            except Exception:
                pass
            print("   [RERANKER] Не хватило VRAM; пробую загрузить модель на CPU.")
            try:
                model = construct_cross_encoder("cpu")
                print("   [RERANKER] Модель загружена на CPU.")
                return model
            except Exception as cpu_exc:
                exc = cpu_exc

        message = f"Не удалось загрузить {RAG_RERANKER_MODEL}: {exc}"
        if not RAG_RERANKER_FALLBACK_ON_ERROR:
            raise RuntimeError(message) from exc
        print(f"   [ПРЕДУПРЕЖДЕНИЕ] {message}. Продолжаю с ранжированием Embedding.")
        return None


def unload_reranker(model):
    """Переносит CrossEncoder на CPU и освобождает VRAM перед загрузкой Gemma."""
    if model is None:
        return
    try:
        if hasattr(model, "model") and hasattr(model.model, "to"):
            model.model.to("cpu")
    except Exception:
        pass
    del model
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
    print("   [VRAM] Reranker выгружен перед запуском Gemma.")


def finalize_article_evidence(
    candidate_groups,
    article_number,
    session_dir,
    reranker=None,
    used_chunk_ids=None,
    all_source_chunks=None,
):
    """Выбирает доказательные фрагменты для статьи.

    Межстатейная дедупликация здесь мягкая: сначала предпочитаются ещё не
    использованные фрагменты, но если их недостаточно, разрешается повторно
    использовать наиболее релевантные фрагменты исходника. Это важно, когда
    исходник короткий или одна и та же ключевая мысль нужна на разных этапах
    трилогии. Полный запрет повторного использования мог оставить статью
    без источников.
    """
    reserved_ids = used_chunk_ids if used_chunk_ids is not None else set()
    reranker_failed = False
    candidate_pool = {}

    # Объединяем результаты разных запросов, чтобы один chunk не занимал
    # несколько мест только из-за попадания в несколько поисковых групп.
    for group in candidate_groups or []:
        items = group.get("items", [])
        query = group.get("query", "")
        if not items:
            continue

        ranked_items = []
        if reranker is not None and not reranker_failed:
            try:
                pairs = [(query, item["row"]["content"]) for item in items]
                scores = reranker.predict(
                    pairs,
                    batch_size=RAG_RERANKER_BATCH_SIZE,
                    show_progress_bar=False,
                )
                ranked_items = [
                    (float(score), item)
                    for score, item in zip(scores, items)
                ]
            except Exception as exc:
                print(
                    f"   [ПРЕДУПРЕЖДЕНИЕ] Ошибка ранжирования: {exc}. "
                    "Перехожу на первичный поиск Embedding."
                )
                reranker_failed = True

        if not ranked_items:
            ranked_items = [
                (float(item.get("base_score", 0.0)), item)
                for item in items
            ]

        for score, item in ranked_items:
            row = item["row"]
            chunk_id = row["chunk_id"]
            current = candidate_pool.get(chunk_id)
            if current is None or score > current["score"]:
                candidate_pool[chunk_id] = {
                    "score": score,
                    "row": row,
                    "queries": [query] if query else [],
                }
            elif query and query not in current["queries"]:
                current["queries"].append(query)

    # Резервный лексический отбор нужен только если первичный поиск почему-либо
    # не вернул ни одного кандидата. Исходные фрагменты при этом не теряются.
    if not candidate_pool and all_source_chunks:
        query_texts = [g.get("query", "") for g in (candidate_groups or []) if g.get("query")]
        pool = []
        for chunk in all_source_chunks:
            content = chunk.get("text", chunk.get("content", ""))
            score = max((_lexical_similarity(q, content) for q in query_texts), default=0.0)
            pool.append((score, {
                "chunk_id": chunk["chunk_id"],
                "start_char": chunk["start_char"],
                "end_char": chunk["end_char"],
                "content": content,
            }))
        pool.sort(key=lambda pair: pair[0], reverse=True)
        # Если даже лексическое совпадение отсутствует, берём начало исходника
        # как последний аварийный резерв и явно отражаем это в журнале.
        if pool and max(item[0] for item in pool) <= 0:
            print(
                f"   [ПРЕДУПРЕЖДЕНИЕ] Статья {article_number}: поисковые кандидаты отсутствуют; "
                "использую первые исходные фрагменты как аварийный резерв."
            )
        else:
            print(
                f"   [ПРЕДУПРЕЖДЕНИЕ] Статья {article_number}: использую лексический резервный поиск."
            )
        for score, row in pool:
            candidate_pool[row["chunk_id"]] = {
                "score": float(score), "row": row, "queries": ["аварийный резервный поиск"]
            }

    ranked_pool = sorted(
        candidate_pool.values(),
        key=lambda item: item["score"],
        reverse=True,
    )
    if RAG_DEDUP_EVIDENCE_ACROSS_ARTICLES:
        # Дедупликация — предпочтение, а не жёсткий запрет.
        fresh = [item for item in ranked_pool if item["row"]["chunk_id"] not in reserved_ids]
        reusable = [item for item in ranked_pool if item["row"]["chunk_id"] in reserved_ids]
    else:
        fresh = ranked_pool
        reusable = []

    selected = []
    selected_ids = set()
    total_chars = 0

    minimum_chunks = RAG_MIN_EVIDENCE_CHUNKS
    minimum_chars = RAG_MIN_EVIDENCE_CHARS

    def add_items(items, stop_when_min=False, limit=None):
        nonlocal total_chars
        added = 0
        for item in items:
            if stop_when_min and len(selected) >= minimum_chunks and total_chars >= minimum_chars:
                break
            if limit is not None and added >= limit:
                break
            row = item["row"]
            chunk_id = row["chunk_id"]
            if chunk_id in selected_ids:
                continue
            if len(selected) >= RAG_MAX_EVIDENCE_CHUNKS:
                break
            addition = len(row["content"])
            if selected and total_chars + addition > RAG_MAX_EVIDENCE_CHARS:
                continue
            selected.append((float(item["score"]), row, ", ".join(item.get("queries", []))))
            selected_ids.add(chunk_id)
            total_chars += addition
            added += 1
        return added

    # Распределяем уникальные фрагменты между тремя статьями. На коротком исходнике
    # это не позволяет первой статье забрать почти весь документ. Для больших
    # исходников лимит растёт пропорционально числу исходных chunks.
    source_chunk_count = len(all_source_chunks) if all_source_chunks else len(candidate_pool)
    dynamic_fresh_limit = min(
        RAG_MAX_EVIDENCE_CHUNKS,
        max(RAG_MIN_FRESH_CHUNKS_PER_ARTICLE, math.ceil(source_chunk_count / 3)),
    )

    # Сначала берём релевантные уникальные фрагменты, но оставляем часть материала
    # для следующих статей этой же трилогии.
    add_items(fresh, limit=dynamic_fresh_limit if RAG_DEDUP_EVIDENCE_ACROSS_ARTICLES else None)

    # Если после этого материала слишком мало, добавляем только необходимое
    # количество уже использованных фрагментов, а не копируем весь исходник.
    if len(selected) < minimum_chunks or total_chars < minimum_chars:
        reused_count = add_items(reusable, stop_when_min=True)
        if reused_count:
            print(
                f"   [RAG] Статья {article_number}: повторно использовано {reused_count} "
                "релевантных фрагментов, уже задействованных в других статьях."
            )

    # Если даже после мягкой дедупликации доказательного материала мало,
    # расширяем выборку по всему оригиналу лексическим сходством. Это защищает
    # от слишком узких/неудачных поисковых запросов для конкретной статьи.
    if (len(selected) < minimum_chunks or total_chars < minimum_chars) and all_source_chunks:
        query_texts = [g.get("query", "") for g in (candidate_groups or []) if g.get("query")]
        selected_ids_now = {row["chunk_id"] for _, row, _ in selected}
        supplemental = []
        for chunk in all_source_chunks:
            if chunk["chunk_id"] in selected_ids_now:
                continue
            content = chunk.get("text", chunk.get("content", ""))
            lexical_score = max(
                (_lexical_similarity(query, content) for query in query_texts),
                default=0.0,
            )
            supplemental.append((lexical_score, chunk))
        # Сначала добавляем неиспользованные ранее chunks, затем при необходимости — повторные.
        supplemental.sort(
            key=lambda pair: (
                pair[1]["chunk_id"] in reserved_ids,
                -pair[0],
                pair[1]["start_char"],
            )
        )
        added_supplemental = 0
        for lexical_score, chunk in supplemental:
            if len(selected) >= minimum_chunks and total_chars >= minimum_chars:
                break
            if len(selected) >= RAG_MAX_EVIDENCE_CHUNKS:
                break
            content = chunk.get("text", chunk.get("content", ""))
            if selected and total_chars + len(content) > RAG_MAX_EVIDENCE_CHARS:
                continue
            row = {
                "chunk_id": chunk["chunk_id"],
                "start_char": chunk["start_char"],
                "end_char": chunk["end_char"],
                "content": content,
            }
            selected.append((float(lexical_score), row, "резервное расширение по исходнику"))
            selected_ids.add(row["chunk_id"])
            total_chars += len(content)
            added_supplemental += 1
        if added_supplemental:
            print(
                f"   [RAG] Статья {article_number}: добавлено {added_supplemental} "
                "фрагментов резервным поиском по полному исходнику."
            )

    # Последняя защита: если кандидатный пул оказался пуст, не обрываем весь
    # процесс, пока есть исходные фрагменты. Это диагностируется в журнале.
    if not selected and all_source_chunks:
        print(
            f"   [ПРЕДУПРЕЖДЕНИЕ] Статья {article_number}: применяется аварийный "
            "отбор первых исходных фрагментов. Проверьте поисковые запросы."
        )
        for chunk in all_source_chunks[:RAG_MIN_EVIDENCE_CHUNKS]:
            content = chunk.get("text", chunk.get("content", ""))
            row = {
                "chunk_id": chunk["chunk_id"],
                "start_char": chunk["start_char"],
                "end_char": chunk["end_char"],
                "content": content,
            }
            selected.append((0.0, row, "аварийный резерв"))
            selected_ids.add(row["chunk_id"])
            total_chars += len(content)

    # Возвращаем исходный порядок, чтобы Gemma читала непрерывную аргументацию,
    # а не набор фрагментов в порядке поискового рейтинга.
    selected.sort(key=lambda item: item[1]["start_char"])

    evidence_parts = []
    for score, row, query in selected:
        evidence_parts.append(
            f"[ИСХОДНЫЙ ФРАГМЕНТ {row['chunk_id']} | Символы {row['start_char']}–{row['end_char']} | Оценка релевантности {score:.3f}]\n"
            f"{row['content']}"
        )
    evidence = "\n\n".join(evidence_parts)

    if not evidence:
        # Теперь падение возможно только при действительно пустом исходнике/индексе.
        raise RuntimeError(
            f"RAG не получил ни одного исходного фрагмента для статьи {article_number}. "
            "Проверьте source_chunks в SQLite и файл source_original.txt."
        )

    previously_reserved_ids = set(reserved_ids)
    if used_chunk_ids is not None:
        used_chunk_ids.update(selected_ids)

    evidence_path = os.path.join(session_dir, f"article{article_number}_source_evidence.txt")
    save_text(evidence_path, evidence)
    ranking_mode = "Reranker" if reranker is not None and not reranker_failed else "Embedding fallback"
    print(
        f"   [RAG] Статья {article_number}: {len(selected)} оригинальных фрагментов, "
        f"{total_chars:,} символов; уникальных для этой статьи: "
        f"{sum(1 for _, row, _ in selected if row['chunk_id'] not in previously_reserved_ids)}, "
        f"повторно использованных: {sum(1 for _, row, _ in selected if row['chunk_id'] in previously_reserved_ids)}; "
        f"лимит новых фрагментов: {dynamic_fresh_limit}; финальный отбор: {ranking_mode}."
    )
    return evidence



# ---------------------------------------------------------------------------
# Independent editorial audit and one controlled revision pass.
# ---------------------------------------------------------------------------

def audit_and_revise_article(article, article_number, article_plan, evidence, anon_block, session_dir, previous_openings="", editorial_plan=""):
    audit_prompt = format_prompt("3_audit",
        plan=editorial_plan or "Общий редакционный план не передан.",
        article_plan=article_plan,
        previous_openings=previous_openings or "Предыдущих статей нет.",
        source_evidence=evidence,
        article=article,
        anon_block=anon_block,
    )
    audit = ask_ollama(audit_prompt, keep_alive="5m", temperature=0.2)
    audit_path = os.path.join(session_dir, f"article{article_number}_audit.txt")
    save_text(audit_path, audit)

    if not re.search(r"(?m)^\s*\[FIX\]", audit):
        print(f"   [AUDIT] Статья {article_number}: существенных замечаний не выявлено.")
        return article

    if AUDIT_MAX_REVISIONS < 1:
        print(f"   [AUDIT] Статья {article_number}: замечания сохранены, исправления отключены.")
        return article

    print(f"   [AUDIT] Статья {article_number}: найдены замечания, выполняется одна целевая правка...")
    revision_prompt = format_prompt("3_revise",
        article_plan=article_plan,
        source_evidence=evidence,
        previous_openings=previous_openings or "Предыдущих статей нет.",
        audit_report=audit,
        article=article,
        anon_block=anon_block,
    )
    revised = ask_ollama(revision_prompt, keep_alive="5m", temperature=0.62)

    second_audit_prompt = format_prompt("3_audit",
        plan=editorial_plan or "Общий редакционный план не передан.",
        article_plan=article_plan,
        previous_openings=previous_openings or "Предыдущих статей нет.",
        source_evidence=evidence,
        article=revised,
        anon_block=anon_block,
    )
    second_audit = ask_ollama(second_audit_prompt, keep_alive="5m", temperature=0.2)
    save_text(os.path.join(session_dir, f"article{article_number}_audit_after_revision.txt"), second_audit)
    if re.search(r"(?m)^\s*\[FIX\]", second_audit):
        print(
            f"   [ПРЕДУПРЕЖДЕНИЕ] После одной правки у статьи {article_number} "
            "остались замечания. Они сохранены в audit_after_revision.txt для ручной проверки."
        )
    else:
        print(f"   [AUDIT] Статья {article_number}: повторная проверка пройдена.")
    return revised


def report_article_compliance(article, article_number):
    """Нефатальная проверка приветствия, консультации, прощания и иллюстраций."""
    issues = []
    lower = article.lower()
    if not ("александр ковальчук" in lower[:900]):
        issues.append("не найдено краткое представление автора в начале")
    if "https://al-kov.ru/cons/" not in lower:
        issues.append("не найдена ссылка на консультацию")
    if not any(token in lower[-1000:] for token in ("до встречи", "до новых встреч", "буду рад видеть", "рад буду видеть")):
        issues.append("не обнаружено естественное прощание")
    image_count = len(re.findall(r"(?im)^\s*IMAGE_PROMPT\s*:", article))
    if image_count != 3:
        issues.append(f"найдено маркеров IMAGE_PROMPT: {image_count}, ожидалось 3")
    if issues:
        print(f"   [ПРОВЕРКА ФОРМАТА] Статья {article_number}: " + "; ".join(issues))
    else:
        print(f"   [ПРОВЕРКА ФОРМАТА] Статья {article_number}: приветствие, CTA, прощание и 3 иллюстрации присутствуют.")


def extract_opening_excerpt(article, max_chars=650):
    """Извлекает первые абзацы предыдущей статьи для предотвращения одинаковых зачинов."""
    paragraphs = []
    current = []
    for line in article.splitlines():
        stripped = line.strip()
        if not stripped:
            if current:
                paragraphs.append(" ".join(current))
                current = []
            if len(" ".join(paragraphs)) >= max_chars:
                break
            continue
        if stripped.startswith("#") or stripped.upper().startswith("IMAGE_PROMPT:"):
            continue
        if stripped.startswith("## "):
            if current:
                paragraphs.append(" ".join(current))
                current = []
            break
        current.append(stripped)
        if len(" ".join(paragraphs + [" ".join(current)])) >= max_chars:
            break
    if current:
        paragraphs.append(" ".join(current))
    excerpt = "\n\n".join(paragraphs).strip()
    return excerpt[:max_chars]


# ---------------------------------------------------------------------------
# Word/SEO pipeline. SEO is generated BEFORE SDXL is loaded to avoid VRAM clash.
# ---------------------------------------------------------------------------

def add_hyperlink(paragraph, url, label):
    """Добавляет в DOCX настоящую кликабельную внешнюю ссылку."""
    relationship_id = paragraph.part.relate_to(
        url,
        RELATIONSHIP_TYPE.HYPERLINK,
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship_id)
    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    properties.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    properties.append(underline)
    run.append(properties)
    text_node = OxmlElement("w:t")
    text_node.text = label
    run.append(text_node)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_runs(paragraph, text, italic=False, color=None):
    inline_pattern = re.compile(r"(\*\*.*?\*\*|\[[^\]]+\]\(https?://[^)\s]+\))")
    for part in inline_pattern.split(text):
        if not part:
            continue
        link_match = re.fullmatch(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", part)
        if link_match:
            add_hyperlink(paragraph, link_match.group(2), link_match.group(1))
            continue
        is_bold = part.startswith("**") and part.endswith("**") and len(part) > 4
        clean = (part[2:-2] if is_bold else part).replace("*", "")
        run = paragraph.add_run(clean)
        run.bold = is_bold
        run.italic = italic
        if color:
            run.font.color.rgb = color


def generate_seo_file(md_text, session_dir, file_stem):
    clean_article = re.sub(r"IMAGE_PROMPT:.*", "", md_text, flags=re.IGNORECASE).strip()
    seo_text = ask_ollama(
        format_prompt("seo_meta", text=clean_article[:12000]),
        keep_alive="5m",
        temperature=0.25,
    )
    seo_path = os.path.join(session_dir, f"{file_stem}_seo.txt")
    save_text(
        seo_path,
        "\n".join([
            "=== ПОЛЯ ДЛЯ ВСТАВКИ В АДМИНКУ SITE.PRO (Вкладки «Общие» и «SEO») ===",
            "",
            seo_text.strip(),
            "",
        ]),
    )
    print(f"   [SEO] Файл подготовлен до загрузки SDXL: {seo_path}")
    return seo_path


def append_alt_to_seo(seo_path, alt_list):
    if not alt_list or not os.path.exists(seo_path):
        return
    with open(seo_path, "a", encoding="utf-8") as file:
        file.write("\n=== ALT-ТЕГИ ДЛЯ КАРТИНОК ===\n")
        file.write("\n".join(alt_list))
        file.write("\n")


def load_sdxl():
    try:
        import torch
        from diffusers import StableDiffusionXLPipeline, DPMSolverMultistepScheduler
    except ImportError as exc:
        raise RuntimeError(
            "Не найдены PyTorch/Diffusers. Установите их в том же Python-окружении, "
            "в котором работает ваш прежний генератор изображений."
        ) from exc

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA недоступна. SDXL требует рабочую CUDA-сборку PyTorch и NVIDIA GPU.")

    print(f"[7/7] Загрузка SDXL {MODEL_ID} на GPU (после завершения всех запросов Ollama)...")
    torch.cuda.empty_cache()
    pipe = StableDiffusionXLPipeline.from_pretrained(
        MODEL_ID,
        torch_dtype=torch.float16,
        variant="fp16",
        use_safetensors=True,
    ).to("cuda")
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(
        pipe.scheduler.config,
        use_karras_sigmas=True,
    )
    pipe.set_progress_bar_config(disable=True)
    if hasattr(pipe, "enable_vae_slicing"):
        pipe.enable_vae_slicing()
    if hasattr(pipe, "enable_vae_tiling"):
        pipe.enable_vae_tiling()
    return pipe


def build_docx(md_text, pipe, style, session_dir, file_stem):
    """Собирает Word и генерирует изображения. Не вызывает Ollama изнутри."""
    md_text = re.sub(
        r"\[SEO_META\].*?\[/SEO_META\]", "", md_text,
        flags=re.DOTALL | re.IGNORECASE,
    ).strip()

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(11.5)
    normal.paragraph_format.space_after = Pt(10)
    normal.paragraph_format.line_spacing = 1.3

    image_index = 1
    images_generated = 0
    used_prompts = []
    alt_list = []
    prompt_regex = re.compile(
        r"(?:IMAGE_PROMPT|ИЛЛЮСТРАЦИЯ|Промпт|Prompt)[\]\*\s]*:\s*([^\n]+)",
        re.IGNORECASE,
    )
    numbered_regex = re.compile(r"^(\d+)[\.)]\s+(.*)")
    output_path = os.path.join(session_dir, f"{file_stem}.docx")

    for line in md_text.splitlines():
        text = line.strip()
        if not text:
            continue

        if text.startswith("# "):
            doc.add_heading(text[2:].replace("*", "").strip(), level=0)
        elif text.startswith("## "):
            heading = doc.add_heading(text[3:].replace("*", "").strip(), level=1)
            heading.paragraph_format.space_before = Pt(18)
            heading.paragraph_format.space_after = Pt(8)
        elif text.startswith("### "):
            heading = doc.add_heading(text[4:].replace("*", "").strip(), level=2)
            heading.paragraph_format.space_before = Pt(12)
            heading.paragraph_format.space_after = Pt(6)
        elif "IMAGE_PROMPT" in text.upper() or "ИЛЛЮСТРАЦИЯ" in text.upper():
            match = prompt_regex.search(text)
            if not match:
                continue
            raw_line = match.group(1).strip("`* []" + GT)
            alt_match = re.search(r"\|\s*ALT_RU:\s*(.*)$", raw_line, re.IGNORECASE)
            if alt_match:
                raw_prompt = raw_line[:alt_match.start()].strip()
                alt_ru = alt_match.group(1).strip()
            else:
                raw_prompt = raw_line
                alt_ru = ""
            if not raw_prompt:
                continue

            image_name = f"{file_stem}_img_{image_index}.jpg"
            image_path = os.path.join(session_dir, image_name)
            info = f"Иллюстрация #{image_index} ({image_name}):\nПромпт: {raw_prompt}"
            if alt_ru:
                info += f"\nALT: {alt_ru}"
            used_prompts.append(info + "\n")

            if pipe is None:
                # Text/Word generation must remain usable when optional SDXL dependencies are absent.
                placeholder = alt_ru or "Место для иллюстрации"
                paragraph = doc.add_paragraph()
                paragraph.alignment = 1
                run = paragraph.add_run(f"[Место для иллюстрации: {placeholder}]")
                run.italic = True
                image_index += 1
                continue

            print(f"   -> Генерация {image_name}: {raw_prompt[:55]}...")
            generated = pipe(
                prompt=raw_prompt + style["suffix"],
                negative_prompt=NEG_PROMPT,
                num_inference_steps=25,
                guidance_scale=6.5,
                width=1024,
                height=680,
            ).images
            if not generated:
                placeholder = alt_ru or "Место для иллюстрации"
                paragraph = doc.add_paragraph()
                paragraph.alignment = 1
                run = paragraph.add_run(f"[Иллюстрация не создана: {placeholder}]")
                run.italic = True
                image_index += 1
                continue

            resampling = getattr(Image, "Resampling", Image)
            generated[0].resize((SITE_IMG_W, SITE_IMG_H), resampling.LANCZOS).save(
                image_path,
                format="JPEG",
                quality=85,
                optimize=True,
            )
            image_paragraph = doc.add_paragraph()
            image_paragraph.alignment = 1
            image_paragraph.paragraph_format.space_before = Pt(8)
            image_paragraph.paragraph_format.space_after = Pt(12)
            image_paragraph.add_run().add_picture(image_path, width=Inches(6.0))
            images_generated += 1
            image_index += 1
            if alt_ru:
                alt_list.append(f"{image_name}: {alt_ru}")
        elif text.startswith("- ") or text.startswith("• ") or (text.startswith("* ") and not text.startswith("**")):
            bullet = doc.add_paragraph(style="List Bullet")
            bullet.paragraph_format.space_after = Pt(6)
            add_runs(bullet, text[2:].strip())
        elif numbered_regex.match(text):
            match = numbered_regex.match(text)
            numbered = doc.add_paragraph(style="List Number")
            numbered.paragraph_format.space_after = Pt(6)
            add_runs(numbered, match.group(2).strip())
        else:
            add_runs(doc.add_paragraph(), text)

    if used_prompts:
        save_text(os.path.join(session_dir, f"{file_stem}_prompts.txt"), "\n".join(used_prompts))

    doc.save(output_path)
    print(f"   [OK] Word сохранён: {output_path} (создано иллюстраций: {images_generated}; мест для иллюстраций: {image_index - 1})")
    return alt_list


def cleanup_sdxl(pipe):
    # Объект pipe остаётся в области видимости вызывающей функции; переносим веса на CPU,
    # чтобы освободить VRAM даже до выхода из main().
    try:
        if pipe is not None and hasattr(pipe, "to"):
            pipe.to("cpu")
    except Exception:
        pass
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Main process
# ---------------------------------------------------------------------------


def _build_trilogy_bundle(generated_articles):
    parts = []
    for index, (article, file_stem) in enumerate(generated_articles, start=1):
        parts.append(f"========== СТАТЬЯ {index} ({file_stem}) ==========" + "\n" + article)
    return "\n\n".join(parts)


def audit_and_revise_trilogy(generated_articles, article_jobs, editorial_plan, session_dir):
    """Сравнивает все статьи по смыслу и при необходимости точечно разводит их содержание."""
    if not TRILOGY_SET_AUDIT_ENABLED:
        return generated_articles

    articles_by_number = {index: article for index, (article, _) in enumerate(generated_articles, start=1)}
    jobs_by_number = {job["number"]: job for job in article_jobs}

    def run_set_audit(label):
        prompt = format_prompt(
            "3_trilogy_audit",
            plan=editorial_plan,
            article1=articles_by_number[1],
            article2=articles_by_number[2],
            article3=articles_by_number[3],
        )
        report = ask_ollama(prompt, keep_alive="5m", temperature=0.15)
        save_text(os.path.join(session_dir, f"trilogy_comparative_audit{label}.txt"), report)
        return report

    print("   [TRILOGY AUDIT] Сравнение трёх статей: смысловая связь, различия и повторы...")
    report = run_set_audit("")
    if not re.search(r"(?m)^\s*\[FIX\]", report):
        print("   [TRILOGY AUDIT] Статьи образуют связанную и достаточно различающуюся трилогию.")
        return generated_articles

    revised_numbers = []
    for number in (1, 2, 3):
        block_match = re.search(
            rf"(?is)\[ARTICLE_{number}\](.*?)\[/ARTICLE_{number}\]", report
        )
        if not block_match:
            continue
        issue = block_match.group(1).strip()
        if not issue or "[NO_FIX]" in issue.upper():
            continue
        revised_numbers.append(number)

    if not revised_numbers:
        print("   [TRILOGY AUDIT] Есть общее замечание, но редактор не назначил точечные правки конкретным статьям. Отчёт сохранён.")
        return generated_articles

    for number in revised_numbers:
        job = jobs_by_number[number]
        other_articles = "\n\n".join(
            f"СТАТЬЯ {other_number}:\n{articles_by_number[other_number]}"
            for other_number in (1, 2, 3) if other_number != number
        )
        block_match = re.search(
            rf"(?is)\[ARTICLE_{number}\](.*?)\[/ARTICLE_{number}\]", report
        )
        issue = block_match.group(1).strip() if block_match else report
        print(f"   [TRILOGY AUDIT] Точечное разведение содержания статьи {number}...")
        revise_prompt = format_prompt(
            "3_trilogy_revise",
            plan=editorial_plan,
            article_plan=job["article_plan"],
            audit_report=issue,
            other_articles=other_articles,
            source_evidence=job["source_evidence"],
            article=articles_by_number[number],
        )
        revised = ask_ollama(revise_prompt, keep_alive="5m", temperature=0.55)
        if revised.strip():
            articles_by_number[number] = revised.strip()
            save_text(
                os.path.join(session_dir, f"article{number}_after_trilogy_revision.md"),
                revised.strip(),
            )

    updated = []
    for number, (_, file_stem) in enumerate(generated_articles, start=1):
        article = articles_by_number[number]
        save_text(os.path.join(session_dir, f"{file_stem}.md"), article)
        updated.append((article, file_stem))

    final_report = run_set_audit("_after_revision")
    if re.search(r"(?m)^\s*\[FIX\]", final_report):
        print("   [ПРЕДУПРЕЖДЕНИЕ] После разведения статей остались замечания. См. trilogy_comparative_audit_after_revision.txt.")
    else:
        print("   [TRILOGY AUDIT] После правок статьи образуют более цельную трилогию.")
    return updated


def run_trilogy(raw_text, anon_block, session_dir):
    # 1–3. Полный анализ исходника и план трёх разных, но связанных статей.
    source_title_hint = extract_source_title_hint(raw_text)
    save_text(os.path.join(session_dir, "source_title_hint.txt"), source_title_hint)
    if source_title_hint:
        print(f"   [ТЕМА ТРИЛОГИИ] Заголовок-подсказка: {source_title_hint}")
    maps = extract_chunk_maps(raw_text, anon_block, session_dir)
    content_map = reduce_content_maps(maps, anon_block, session_dir)
    editorial_plan = prepare_trilogy_plan(content_map, anon_block, session_dir, source_title_hint=source_title_hint)

    # 4. Поисковые запросы создаются отдельно для уникальной зоны каждой статьи.
    print("[4/7] Подготовка отдельных поисковых запросов для трёх смысловых направлений...")
    article_jobs = []
    for number, prompt_key, file_stem in (
        (1, "3_part1", "article1"),
        (2, "3_part2", "article2"),
        (3, "3_part3", "article3"),
    ):
        article_plan, queries = prepare_retrieval_queries(
            editorial_plan, content_map, number, anon_block, session_dir
        )
        article_jobs.append({
            "number": number,
            "prompt_key": prompt_key,
            "file_stem": file_stem,
            "article_plan": article_plan,
            "queries": queries,
        })

    # 5A. Индексируем оригинал и находим кандидатов через Qwen Embedding.
    unload_ollama_model(OLLAMA_MODEL)
    conn, source_chunks = create_rag_database(raw_text, session_dir)
    try:
        for job in article_jobs:
            job["candidate_groups"] = retrieve_article_candidates(
                conn, job["number"], job["queries"], session_dir
            )
    finally:
        conn.close()
        unload_ollama_model(RAG_EMBEDDING_MODEL)

    # 5B. Reranker отбирает лучшие фрагменты. Один и тот же chunk
    # по возможности закрепляется только за одной статьёй, чтобы не создавать повторы.
    reranker = load_reranker()
    allocated_chunk_ids = set()
    try:
        for job in article_jobs:
            job["source_evidence"] = finalize_article_evidence(
                job["candidate_groups"],
                job["number"],
                session_dir,
                reranker=reranker,
                used_chunk_ids=allocated_chunk_ids,
                all_source_chunks=source_chunks,
            )
    finally:
        unload_reranker(reranker)

    # 6. Пишем статьи, каждая строго следует своей уникальной части редакционного плана.
    print("[6/7] Генерация статей и индивидуальная проверка логики...")
    generated_articles = []
    previous_openings = []
    for job in article_jobs:
        number = job["number"]
        print(f"   -> Написание статьи {number}/3...")
        opening_context = "\n\n---\n\n".join(previous_openings) if previous_openings else "Предыдущих вступлений нет."
        prompt = format_prompt(
            job["prompt_key"],
            plan=editorial_plan,
            article_plan=job["article_plan"],
            content_map=content_map,
            source_evidence=job["source_evidence"],
            anon_block=anon_block,
            previous_openings=opening_context,
        )
        article = ask_ollama(prompt, keep_alive="5m", temperature=0.78)
        article = audit_and_revise_article(
            article, number, job["article_plan"], job["source_evidence"],
            anon_block, session_dir, previous_openings=opening_context,
            editorial_plan=editorial_plan,
        )
        report_article_compliance(article, number)
        save_text(os.path.join(session_dir, f"{job['file_stem']}.md"), article)
        print(f"   [OK] Текст сохранён: {job['file_stem']}.md")
        generated_articles.append((article, job["file_stem"]))
        previous_openings.append(extract_opening_excerpt(article))

    # 6B. Сравниваем всю трилогию целиком: общая линия, самостоятельность, отсутствие дублей.
    generated_articles = audit_and_revise_trilogy(
        generated_articles, article_jobs, editorial_plan, session_dir
    )

    # SEO генерируется после всех правок и до загрузки SDXL.
    print("   [SEO] Подготовка SEO-файлов для всех окончательно отредактированных статей...")
    seo_paths = {}
    for article, file_stem in generated_articles:
        seo_paths[file_stem] = generate_seo_file(article, session_dir, file_stem)

    unload_ollama_model(OLLAMA_MODEL)
    return generated_articles, seo_paths


def main():
    print("=== ВЫБОР РЕЖИМА СТАТЬИ ===")
    print("1 - Близко к оригиналу (чистка, короткие абзацы, списки и цитаты)")
    print("2 - Одна большая статья: подробная карта + аудит + ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ внутри одного текста")
    print("3 - Старая схема: три отдельные статьи (legacy, по необходимости)")
    choice = input("Введите 1, 2 или 3 и нажмите Enter [по умолчанию 2]: ").strip()
    choice = choice if choice in ("1", "2", "3") else "2"

    print("\n=== АНОНИМИЗАЦИЯ ИМЁН И МЕСТ ===")
    print("1 - Да, заменить реальные имена и места на вымышленные")
    print("2 - Нет, оставить как в исходном тексте")
    anonymize_choice = input("Введите 1 или 2 (по умолчанию 1): ").strip()
    anon_block = ANON_RULE if anonymize_choice != "2" else ""

    print("\n=== ВЫБОР СТИЛЯ ИЛЛЮСТРАЦИЙ ===")
    for key, value in STYLES.items():
        print(f"{key} - {value['desc']}")
    style_choice = input("Введите номер стиля (1-6): ").strip()
    style = STYLES[style_choice if style_choice in STYLES else "4"]

    if not os.path.exists(INPUT_TXT):
        raise FileNotFoundError(f"Файл {INPUT_TXT} не найден в текущей папке программы.")
    with open(INPUT_TXT, "r", encoding="utf-8") as source_file:
        raw_text = source_file.read().strip()
    if not raw_text:
        raise ValueError(f"Файл {INPUT_TXT} пуст.")

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    session_dir = os.path.join(OUTPUT_DIR, f"{timestamp}_mode{choice}_{style['name']}")
    os.makedirs(session_dir, exist_ok=True)
    save_text(os.path.join(session_dir, "source_original.txt"), raw_text)

    if choice == "3":
        articles, seo_paths = run_trilogy(raw_text, anon_block, session_dir)
        pipe = load_sdxl()
        try:
            print("   [Word] Сборка трёх документов и генерация иллюстраций...")
            for article, file_stem in articles:
                alt_list = build_docx(article, pipe, style, session_dir, file_stem)
                append_alt_to_seo(seo_paths[file_stem], alt_list)
        finally:
            cleanup_sdxl(pipe)
    elif choice == "2":
        source_title_hint = extract_source_title_hint(raw_text)
        article, _longform_metrics = run_single_article_pipeline(
            source=raw_text,
            anon_block=anon_block,
            session_dir=session_dir,
            ask_ollama=ask_ollama,
            save_text=save_text,
            tone_rule=TONE_RULE,
            consultation_url=CONSULTATION_URL,
            source_title_hint=source_title_hint,
        )
        print("[SEO] Подготовка SEO; далее необязательная сборка Word и иллюстраций...")
        seo_path = generate_seo_file(article, session_dir, "article")
        unload_ollama_model(OLLAMA_MODEL)
        pipe = None
        try:
            pipe = load_sdxl()
        except RuntimeError as exc:
            print(f"[SDXL пропущен] {exc}")
            print("   Продолжаю без генерации изображений: Word и текстовые материалы всё равно будут сохранены.")
        try:
            alt_list = build_docx(article, pipe, style, session_dir, "article")
            append_alt_to_seo(seo_path, alt_list)
        finally:
            if pipe is not None:
                cleanup_sdxl(pipe)
    else:
        print(f"\n[1/3] Литературная обработка исходника в Ollama ({OLLAMA_MODEL})...")
        article = ask_ollama(
            format_prompt("1", text=raw_text, anon_block=anon_block),
            keep_alive="5m",
        )
        save_text(os.path.join(session_dir, "article.md"), article)
        print("[2/3] Подготовка SEO до загрузки SDXL...")
        seo_path = generate_seo_file(article, session_dir, "article")
        unload_ollama_model(OLLAMA_MODEL)
        pipe = load_sdxl()
        try:
            alt_list = build_docx(article, pipe, style, session_dir, "article")
            append_alt_to_seo(seo_path, alt_list)
        finally:
            cleanup_sdxl(pipe)

    print(f"\nГотово! Все материалы сохранены в: {session_dir}")
    if choice == "2":
        print("Режим 2 создал одну статью, карту источника, редакционный паспорт и отчёты проверки.")
    elif choice == "3":
        print("Режим 3 — прежняя схема трёх отдельных статей с картой, RAG и сравнительным аудитом.")


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as exc:
        print(f"\nОШИБКА СЕТЕВОГО ЗАПРОСА: {exc}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nОперация прервана пользователем.")
        sys.exit(130)
    except Exception as exc:
        print(f"\nОШИБКА: {exc}")
        raise
