# -*- coding: utf-8 -*-
"""Быстрый AutoArticle: одна генерация по полному исходному тексту."""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

try:
    import config as project_config
except Exception:
    project_config = None


def setting(name: str, default):
    return getattr(project_config, name, default) if project_config else default


DEFAULT_INPUT = str(setting("INPUT_TXT", "raw.txt"))
DEFAULT_OUTPUT_DIR = str(setting("OUTPUT_DIR", "Output_Articles"))
OLLAMA_URL = str(setting("OLLAMA_URL", "http://localhost:11434/api/generate"))
OLLAMA_MODEL = str(setting("OLLAMA_MODEL", "gemma4:26b"))
OLLAMA_NUM_CTX = int(setting("OLLAMA_NUM_CTX", 65536))
OLLAMA_NUM_PREDICT = int(setting("OLLAMA_NUM_PREDICT", -1))
OLLAMA_TIMEOUT_SECONDS = int(setting("OLLAMA_TIMEOUT_SECONDS", 3600))
OLLAMA_TEMPERATURE = float(setting("OLLAMA_TEMPERATURE", 0.78))
OLLAMA_REPEAT_PENALTY = float(setting("OLLAMA_REPEAT_PENALTY", 1.1))
CONSULTATION_URL = str(setting("CONSULTATION_URL", "https://al-kov.ru/cons/"))
ANON_RULE = str(setting(
    "ANON_RULE",
    "Анонимизируй имена клиентов и героев, а также конкретные места и организации. "
    "Подпись автора «Александр Ковальчук», если она есть в исходнике, сохрани."
))


def build_prompt(source: str, anonymize: bool = True) -> str:
    anonymity = (
        "ПРАВИЛО АНОНИМИЗАЦИИ:\n" + ANON_RULE + "\n"
        if anonymize else
        "Анонимизацию не выполняй. Остальные требования к точности сохраняются.\n"
    )

    return f"""Ты — опытный редактор психологических публикаций. Подготовь одну полноценную, увлекательную статью на основе предоставленного авторского материала.

ГЛАВНАЯ ЗАДАЧА
Создать статью, которую интересно читать: с сильным, честным заголовком, ясным входом в тему, последовательным раскрытием мысли и содержательными выводами. Не пересказывай исходник механически и не превращай его в лекцию. Найди в самом материале наиболее цепляющую мысль, наблюдение, противоречие, психологическую связь или жизненную ситуацию и построй вокруг неё естественное повествование.

СОХРАНЕНИЕ СМЫСЛА — ОБЯЗАТЕЛЬНОЕ УСЛОВИЕ
- Сохрани все существенные авторские тезисы, аргументы, объяснения, примеры, рекомендации, различия, условия и оговорки.
- Не выбрасывай важные детали ради краткости и не подменяй авторскую мысль более привычной или простой трактовкой.
- Сохраняй причинно-следственные связи и степень уверенности исходных утверждений. Вероятное не превращай в доказанный факт, частный случай — в универсальный закон.
- Не добавляй от себя исследования, статистику, диагнозы, теории, причины, жизненные истории, диалоги и примеры.
- Если в исходнике есть спорное, неоднозначное или недостаточно обоснованное утверждение, не усиливай его категоричность и не изображай научную доказанность.
- Исправляй ошибки распознавания, устные повторы и явные речевые сбои, но сохраняй содержательные повторы, если они выполняют разную функцию.
- Если отдельные части исходника противоречат друг другу или оставляют вопрос открытым, не придумывай согласование. Сохрани нюанс или аккуратно обозначь неоднозначность.

ПОДАЧА И ВОВЛЕЧЕНИЕ
- Пиши простым, лёгким, живым русским языком, как компетентный и доброжелательный психолог, который разговаривает со взрослым человеком на равных.
- Не упрощай сами идеи. Упрощай язык и объяснение.
- Веди читателя от узнаваемой ситуации или сильной мысли к новому пониманию и практическому выводу, если он действительно есть в исходнике.
- Каждый следующий фрагмент должен добавлять новую мысль, объяснение, деталь или перспективу. Не повторяй один вывод разными словами.
- Используй конкретные авторские примеры, метафоры и бытовые наблюдения из исходника. Новые иллюстрации не выдумывай.
- Уместны мягкая ирония, юмор и образность, если они естественно вытекают из темы. Не украшай текст ради украшения.
- Не моделируй предполагаемые убеждения, страхи и мысли массового читателя. Не приписывай аудитории то, чего нет в исходнике.
- Не создавай искусственную интригу, драматизацию, рекламные обещания и ложное ощущение сенсации.
- Не скрывай намеренно ответ ради продолжения чтения.

ЗАПРЕТ НА ШАБЛОННЫЙ ЯЗЫК
- Не начинай автоматически с «Знаете», «Представьте», «Давайте разберёмся», «Важно понимать» и подобных зачинов.
- Не используй канцелярит, лекционные связки и типовые нейросетевые обороты.
- Не строй каждый абзац одинаково, не превращай мысли в обязательные триады и не добавляй риторические вопросы ради эффекта.
- Не превращай каждую фразу в афоризм. Избегай искусственных противопоставлений «не это, а то», если они не нужны логике.
- Не добавляй формальные блоки «Главное», FAQ, списки или упражнения только ради структуры.

СТРУКТУРА И ОБЪЁМ
- Придумай привлекательный, конкретный и честный заголовок, который соответствует содержанию.
- Начни с наиболее сильного входа, который подсказывает сам исходный материал: наблюдения, противоречия, короткой ситуации, точного вопроса или важного вывода. Не используй один и тот же тип вступления по привычке.
- Раздели статью на смысловые части с умеренным количеством подзаголовков. Не дроби текст чрезмерно.
- Сохраняй естественный ход рассуждения. Не стремись к заранее заданному количеству слов или разделов.
- Не растягивай статью повторами, но и не сокращай её до поверхностного конспекта.
- Заверши статью полноценным выводом. Ненавязчивое приглашение к консультации добавляй только если оно органично связано с темой; не превращай финал в рекламу. Если добавляешь ссылку, используй {CONSULTATION_URL}.

{anonymity}
ВНУТРЕННЯЯ ПРОВЕРКА ПЕРЕД ОТВЕТОМ
До вывода готовой статьи самостоятельно проверь:
1. Не потерян ли какой-либо существенный тезис, пример, аргумент, рекомендация или оговорка исходника.
2. Не появились ли выдуманные факты, примеры, причины или научные утверждения.
3. Не изменились ли смысл, причинность и степень уверенности авторских выводов.
4. Нет ли повторов, шаблонных вступлений, искусственной драматизации и пустых абзацев.
5. Действительно ли заголовок и начало привлекают внимание, а текст легко читать.
Если обнаружишь проблему, исправь её до выдачи. Не показывай план, анализ, чек-лист или ход проверки — выведи только готовую статью в Markdown.

ИСХОДНЫЙ АВТОРСКИЙ МАТЕРИАЛ
================ НАЧАЛО ================
{source}
================= КОНЕЦ =================
"""


def safe_slug(value: str, limit: int = 72) -> str:
    value = value.lower().strip()
    value = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[\s_-]+", "-", value).strip("-")
    return (value[:limit].strip("-") or "article")


def extract_title(article: str) -> str:
    for line in article.splitlines():
        match = re.match(r"^\s{0,3}#\s+(.+?)\s*$", line)
        if match:
            return match.group(1).strip().strip("#").strip()
    for line in article.splitlines():
        line = line.strip()
        if line and len(line) < 180 and not line.startswith(("-", "*", ">")):
            return line.lstrip("#").strip()
    return "Статья AutoArticle"


def save_partial(path: Path, fragments: list[str]) -> None:
    if not fragments:
        return
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text("".join(fragments), encoding="utf-8")
    temp_path.replace(path)


def generate(prompt: str, partial_path: Path, model: str, timeout_seconds: int) -> tuple[str, dict]:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": True,
        "keep_alive": "5m",
        "options": {
            "num_ctx": OLLAMA_NUM_CTX,
            "num_predict": OLLAMA_NUM_PREDICT,
            "temperature": OLLAMA_TEMPERATURE,
            "repeat_penalty": OLLAMA_REPEAT_PENALTY,
        },
    }

    fragments: list[str] = []
    started = time.monotonic()
    last_save = started
    last_progress = started
    final_event = None

    print(f"Модель: {model}")
    print("Отправлен один запрос на создание статьи. Ожидаю ответ Ollama...")

    try:
        with requests.post(
            OLLAMA_URL,
            json=payload,
            stream=True,
            timeout=(15, max(300, timeout_seconds)),
        ) as response:
            response.raise_for_status()

            for raw_line in response.iter_lines(chunk_size=1, decode_unicode=False):
                if not raw_line:
                    continue

                try:
                    item = json.loads(raw_line.decode("utf-8", errors="replace"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    save_partial(partial_path, fragments)
                    raise RuntimeError(f"Не удалось разобрать поток Ollama: {exc}") from exc

                if item.get("error"):
                    save_partial(partial_path, fragments)
                    raise RuntimeError(f"Ollama сообщила об ошибке: {item['error']}")

                fragment = item.get("response", "")
                if fragment:
                    fragments.append(fragment)

                now = time.monotonic()
                if fragments and now - last_save >= 20:
                    save_partial(partial_path, fragments)
                    last_save = now

                if now - last_progress >= 10 and not item.get("done"):
                    chars = sum(map(len, fragments))
                    elapsed = (now - started) / 60
                    print(f"\rПолучено {chars:,} символов; прошло {elapsed:.1f} мин.", end="", flush=True)
                    last_progress = now

                if item.get("done"):
                    final_event = item
                    break

    except requests.RequestException as exc:
        save_partial(partial_path, fragments)
        raise RuntimeError(
            f"Не удалось получить полный ответ Ollama: {exc}. "
            f"Промежуточный текст, если он успел появиться, сохранён в {partial_path}"
        ) from exc

    article = "".join(fragments).strip()
    save_partial(partial_path, fragments)

    if final_event is None:
        raise RuntimeError(
            "Ollama закрыла поток без финального события. "
            f"Промежуточный текст сохранён: {partial_path}"
        )
    if len(article) < 500:
        raise RuntimeError(
            f"Ответ слишком короткий ({len(article)} символов); не считаю его готовой статьёй. "
            f"Проверьте промежуточный файл: {partial_path}"
        )

    stats = {
        "model": model,
        "wall_time_seconds": round(time.monotonic() - started, 2),
        "response_chars": len(article),
        "prompt_eval_count": final_event.get("prompt_eval_count"),
        "eval_count": final_event.get("eval_count"),
        "done_reason": final_event.get("done_reason"),
        "total_duration_seconds": round((final_event.get("total_duration") or 0) / 1e9, 2),
        "load_duration_seconds": round((final_event.get("load_duration") or 0) / 1e9, 2),
        "prompt_eval_duration_seconds": round((final_event.get("prompt_eval_duration") or 0) / 1e9, 2),
        "eval_duration_seconds": round((final_event.get("eval_duration") or 0) / 1e9, 2),
    }
    return article, stats


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Быстрая генерация одной психологической статьи одним запросом Ollama."
    )
    parser.add_argument("--input", default=DEFAULT_INPUT, help="Исходный текст (по умолчанию raw.txt).")
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR, help="Папка готовых статей.")
    parser.add_argument("--model", default=OLLAMA_MODEL, help="Имя модели Ollama.")
    parser.add_argument("--timeout", type=int, default=OLLAMA_TIMEOUT_SECONDS, help="Таймаут Ollama в секундах.")
    parser.add_argument("--no-anonymization", action="store_true", help="Отключить анонимизацию.")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.is_absolute():
        input_path = BASE_DIR / input_path

    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = BASE_DIR / output_dir

    if not input_path.exists():
        print(f"ОШИБКА: не найден исходный файл: {input_path}")
        return 1

    source_text = input_path.read_text(encoding="utf-8-sig").strip()
    if len(source_text) < 300:
        print("ОШИБКА: исходный файл пуст или слишком короткий.")
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    partial_path = output_dir / f"Fast_{stamp}.partial.md"

    print(f"Исходник: {input_path}")
    print(f"Объём исходника: {len(source_text):,} символов")
    print(f"Папка результата: {output_dir}")

    prompt = build_prompt(source_text, anonymize=not args.no_anonymization)

    try:
        article, stats = generate(prompt, partial_path, args.model, args.timeout)
    except Exception as exc:
        print(f"\nОШИБКА: {exc}")
        return 1

    title = extract_title(article)
    final_path = output_dir / f"Fast_{stamp}_{safe_slug(title)}.md"
    final_path.write_text(article.rstrip() + "\n", encoding="utf-8")
    if partial_path.exists():
        partial_path.unlink()

    report_path = final_path.with_suffix(".json")
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "input_file": str(input_path),
        "input_chars": len(source_text),
        "title": title,
        "output_file": str(final_path),
        "generation": stats,
        "pipeline": "single_request_fast",
        "separate_audit": False,
        "research": False,
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\nГОТОВО")
    print(f"Заголовок: {title}")
    print(f"Статья: {final_path}")
    print(f"Отчёт: {report_path}")
    print(f"Время генерации: {stats['wall_time_seconds'] / 60:.1f} мин.")
    print(f"Размер статьи: {len(article):,} символов")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
