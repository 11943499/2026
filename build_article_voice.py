# -*- coding: utf-8 -*-
"""
Экспериментальный запуск AutoArticle с отдельным авторским Voice Profile.

Использует существующие build_article.py, config.py и single_article_pipeline.py.
Штатные файлы не изменяет. Предназначен для проверки профиля на режиме 2
(одна большая статья) до возможной интеграции в основной проект.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

import requests

import build_article as app


AUTHOR_VOICE_PROFILE_VERSION = "1.0"

AUTHOR_VOICE_PROFILE = r"""
АВТОРСКИЙ VOICE PROFILE — АЛЕКСАНДР КОВАЛЬЧУК
Версия 1.0. Экспериментальный профиль, сформулированный по ранее предоставленным
авторским материалам. Это ориентир для сохранения способа мышления и объяснения,
а не набор обязательных речевых шаблонов.

1. ЛОГИКА АВТОРСКОГО МЫШЛЕНИЯ

Характерная траектория рассуждения:
- начать с узнаваемой проблемы, привычного объяснения или распространённого взгляда;
- показать, что в привычной трактовке может быть упущено или понято неверно;
- раскрыть психологический механизм и причинно-следственные связи;
- связать объяснение с конкретными жизненными проявлениями, наблюдениями или метафорой;
- постепенно изменить угол зрения читателя;
- прийти к точному практическому выводу: что можно заметить, переосмыслить или попробовать сделать.

Это не жёсткая композиционная схема. Не нужно воспроизводить все шаги в каждом разделе
и тем более начинать каждую статью одинаково. Сохраняй естественную логику именно этой темы.

2. ИНТОНАЦИЯ И КОНТАКТ С ЧИТАТЕЛЕМ

- Разговаривай с читателем как опытный специалист с равным собеседником.
- Будь уверенным, прямым и содержательным, но не категоричным там, где есть неопределённость.
- Объясняй сложные вещи ясным человеческим языком, не упрощая сами смыслы.
- Сохраняй доброжелательность без заискивания, назидательности и искусственного утешения.
- Допускай юмор, мягкую иронию и точные метафоры, если они органично возникают из мысли.
- Не превращай текст в лекцию, научный реферат, мотивационную речь или рекламный прогрев.

3. ОБРАЗНОСТЬ И ПРИМЕРЫ

- Используй метафоры как способ объяснить механизм, а не как украшение каждого абзаца.
- Предпочитай точный жизненный пример абстрактному рассуждению.
- Не выдумывай реальные истории, диалоги, биографические детали и внутренние монологи.
- Если пример условный, не выдавай его за случай из практики.
- Не копируй механически отдельные метафоры или выражения из исходников: важнее сохранить способ объяснения.

4. РИТМ И ЯЗЫК

- Чередуй объяснение, наблюдение, пример и вывод в естественном ритме.
- Не делай все абзацы одинаковыми по длине и строению.
- Не превращай каждую мысль в афоризм или эффектную формулу.
- Избегай канцелярита, тяжёлой академической лексики и искусственно торжественной интонации.
- Не злоупотребляй риторическими вопросами, трёхчастными перечислениями,
  противопоставлениями «не..., а...» и одинаковыми выводами в конце каждого раздела.
- Не начинай автоматически с «Знаете», «Представьте себе», «Давайте разберёмся»
  и других универсальных зачинов.
- Не используй одни и те же связки в начале соседних абзацев.

5. ЭКСПЕРТНАЯ ТОЧНОСТЬ

- Не превращай вероятное психологическое объяснение в универсальный закон.
- Не добавляй причин, диагнозов, теорий, рекомендаций и научных утверждений,
  которых нет в исходном материале или проверенном исследовательском досье.
- Различай авторскую мысль, редакторское пояснение и внешнее научное дополнение.
- Не усиливай драматизм ради вовлечения и не обещай гарантированный результат.
- Сохраняй нюансы, ограничения, условия и неоднозначность там, где они есть.

6. ГЛАВНЫЙ КРИТЕРИЙ

Текст должен восприниматься как живое, ясное и убедительное объяснение конкретного
человека, который понимает психологические механизмы и умеет показать их на жизненном
материале. Читатель должен не просто получить список сведений, а увидеть знакомую
ситуацию под более точным углом и понять возможный следующий шаг.

Не имитируй внешние признаки стиля ценой потери мысли. Содержание и естественность
рассуждения важнее узнаваемых словесных оборотов.
"""


def build_combined_tone_rule() -> str:
    """Добавляет авторский профиль к общим редакторским правилам проекта."""
    return (
        str(app.TONE_RULE).rstrip()
        + "\n\n"
        + AUTHOR_VOICE_PROFILE.strip()
        + "\n\n"
        + "ПРИОРИТЕТ: сохраняй авторскую мысль и естественный ход рассуждения. "
          "Профиль не является шаблоном композиции и не требует одинаковой интонации "
          "или набора приёмов в каждой статье."
    )


def run_voice_audit(article: str, session_dir: Path) -> tuple[str, str]:
    """
    Проводит отдельную диагностику авторского голоса.
    Аудит не переписывает статью и не подменяет штатный аудит смысловой полноты.
    """
    prompt = f"""
Ты — независимый редактор, проверяющий сохранение авторского голоса.
Твоя задача — оценить статью по приведённому профилю. Не переписывай статью.

АВТОРСКИЙ ПРОФИЛЬ:
{AUTHOR_VOICE_PROFILE}

СТАТЬЯ:
{article}

Проверь:
1. Сохранилась ли логика авторского рассуждения, а не только набор тезисов.
2. Есть ли естественный переход от проблемы к объяснению механизма и выводу.
3. Звучит ли текст как разговор компетентного специалиста с читателем на равных.
4. Не стал ли текст чрезмерно академичным, назидательным, рекламным или шаблонным.
5. Не повторяются ли одинаковые зачины, связки, риторические конструкции и выводы.
6. Органичны ли метафоры и примеры; нет ли искусственных украшений.
7. Не появились ли неподтверждённые психологические объяснения или чрезмерно категоричные выводы.

Формат ответа:
Первая строка — ровно один статус: [OK], [REVIEW] или [FIX].
Далее:
- краткая общая оценка;
- что соответствует авторскому голосу;
- конкретные фрагменты или особенности, которые ему не соответствуют;
- 3–5 приоритетных рекомендаций для следующего эксперимента.

Не требуй механического присутствия всех пунктов профиля в каждом разделе.
Не оценивай качество статьи по личному вкусу. Не переписывай и не сокращай её.
"""
    try:
        report = app.ask_ollama(
            prompt,
            keep_alive="5m",
            temperature=0.1,
            num_predict=2200,
            stage_label="voice_profile_audit",
        )
        app.save_text(session_dir / "15_voice_audit.md", report)
        first_line = report.strip().splitlines()[0] if report.strip() else ""
        match = re.match(r"^\s*\[(OK|REVIEW|FIX)\]", first_line, re.IGNORECASE)
        status = match.group(1).upper() if match else "REVIEW"
        return report, status
    except Exception as exc:
        message = (
            "[REVIEW]\n\n"
            "Автоматический аудит авторского голоса не завершился.\n\n"
            f"Причина: {type(exc).__name__}: {exc}\n\n"
            "Статья сохранена; этот сбой не отменяет результаты штатного аудита."
        )
        app.save_text(session_dir / "15_voice_audit.md", message)
        return message, "REVIEW"


def main() -> None:
    print("=== AUTOARTICLE: ЭКСПЕРИМЕНТ С АВТОРСКИМ VOICE PROFILE ===")
    print("Используется режим 2: одна большая статья.")
    print("Штатные build_article.py, config.py и pipeline не изменяются.\n")

    input_path = Path(app.INPUT_TXT)
    if not input_path.exists():
        raise FileNotFoundError(
            f"Не найден файл исходника: {input_path}. "
            "Положите расшифровку в INPUT_TXT из config.py."
        )

    raw_text = input_path.read_text(encoding="utf-8").strip()
    if not raw_text:
        raise ValueError(f"Файл {input_path} пуст.")

    print("=== АНОНИМИЗАЦИЯ ИМЁН И МЕСТ ===")
    print("1 — Да, применить штатную анонимизацию (по умолчанию)")
    print("2 — Нет, оставить исходные имена и места")
    anonymize_choice = input("Введите 1 или 2: ").strip()
    anon_block = app.ANON_RULE if anonymize_choice != "2" else ""

    print("\n=== ВЫБОР СТИЛЯ ИЛЛЮСТРАЦИЙ ===")
    for key, value in app.STYLES.items():
        print(f"{key} — {value['desc']}")
    style_choice = input("Введите номер стиля [4]: ").strip() or "4"
    style = app.STYLES.get(style_choice, app.STYLES.get("4"))

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    session_dir = Path(app.OUTPUT_DIR) / (
        f"{timestamp}_voice_profile_v{AUTHOR_VOICE_PROFILE_VERSION.replace('.', '-')}"
        f"_{style['name']}"
    )
    session_dir.mkdir(parents=True, exist_ok=True)

    app.save_text(session_dir / "source_original.txt", raw_text)
    app.save_text(session_dir / "VOICE_PROFILE_v1.md", AUTHOR_VOICE_PROFILE)

    print(f"\n[1/4] Анализ и генерация одной статьи ({app.OLLAMA_MODEL})...")
    source_title_hint = app.extract_source_title_hint(raw_text)

    article, longform_metrics = app.run_single_article_pipeline(
        source=raw_text,
        anon_block=anon_block,
        session_dir=str(session_dir),
        ask_ollama=app.ask_ollama,
        save_text=app.save_text,
        tone_rule=build_combined_tone_rule(),
        consultation_url=app.CONSULTATION_URL,
        source_title_hint=source_title_hint,
    )

    print("\n[2/4] Отдельная проверка авторского голоса...")
    _, voice_status = run_voice_audit(article, session_dir)

    print("\n[3/4] Подготовка SEO...")
    seo_path = app.generate_seo_file(article, str(session_dir), "article")

    voice_metrics = {
        "experiment": "author_voice_profile",
        "voice_profile_version": AUTHOR_VOICE_PROFILE_VERSION,
        "pipeline": "single_article_pipeline",
        "article_file": "12_article.md",
        "voice_audit_file": "15_voice_audit.md",
        "voice_audit_status": voice_status,
        "longform_quality_gate_passed": (
            longform_metrics.get("quality_gate_passed")
            if isinstance(longform_metrics, dict)
            else None
        ),
        "longform_metrics": longform_metrics,
        "note": (
            "Voice audit is diagnostic only. It does not rewrite the article "
            "and does not replace the source-coverage and factual audits."
        ),
    }
    (session_dir / "16_voice_metrics.json").write_text(
        json.dumps(voice_metrics, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    app.unload_ollama_model(app.OLLAMA_MODEL)

    print("\n[4/4] Сборка Word и иллюстраций...")
    pipe = None
    try:
        try:
            pipe = app.load_sdxl()
        except RuntimeError as exc:
            print(f"[SDXL пропущен] {exc}")
            print("Продолжаю без генерации иллюстраций.")
        alt_list = app.build_docx(article, pipe, style, str(session_dir), "article")
        app.append_alt_to_seo(seo_path, alt_list)
    finally:
        if pipe is not None:
            app.cleanup_sdxl(pipe)

    print("\nЭксперимент завершён.")
    print(f"Результаты: {session_dir}")
    print("Основные файлы:")
    print("- 12_article.md — итоговая статья")
    print("- VOICE_PROFILE_v1.md — применённый авторский профиль")
    print("- 15_voice_audit.md — отдельная диагностика голоса")
    print("- 16_voice_metrics.json — сводные метрики эксперимента")
    print(f"Статус проверки голоса: {voice_status}")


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
