# -*- coding: utf-8 -*-
"""Run the PR1 baseline, then A/B/C editorial variants over its shared map."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import requests

import build_article as app
from editorial_algorithms import run_editorial_variants


def main() -> None:
    print("=== AUTOARTICLE: СРАВНЕНИЕ РЕДАКЦИОННЫХ АЛГОРИТМОВ ===")
    print("Контроль: штатный PR1. Эксперименты: A / B / C.")
    print("Все варианты A/B/C используют одну карту и одно исследовательское досье.\n")

    input_path = Path(app.INPUT_TXT)
    if not input_path.exists():
        raise FileNotFoundError(
            f"Не найден исходник: {input_path}. Проверьте INPUT_TXT в config.py."
        )
    raw_text = input_path.read_text(encoding="utf-8").strip()
    if not raw_text:
        raise ValueError(f"Файл {input_path} пуст.")

    print("=== АНОНИМИЗАЦИЯ ИМЁН И МЕСТ ===")
    print("1 — Да, применить штатную анонимизацию (по умолчанию)")
    print("2 — Нет, оставить исходные имена и места")
    choice = input("Введите 1 или 2: ").strip()
    anon_block = app.ANON_RULE if choice != "2" else ""

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    session_dir = Path(app.OUTPUT_DIR) / f"{timestamp}_editorial_algorithms"
    session_dir.mkdir(parents=True, exist_ok=True)
    app.save_text(session_dir / "source_original.txt", raw_text)
    source_title_hint = app.extract_source_title_hint(raw_text)

    print(f"\n[1/2] Контрольная генерация PR1 ({app.OLLAMA_MODEL})...")
    baseline_article, baseline_metrics = app.run_single_article_pipeline(
        source=raw_text,
        anon_block=anon_block,
        session_dir=str(session_dir),
        ask_ollama=app.ask_ollama,
        save_text=app.save_text,
        tone_rule=app.TONE_RULE,
        consultation_url=app.CONSULTATION_URL,
        source_title_hint=source_title_hint,
    )

    print("\n[2/2] Генерация трёх редакционных вариантов по общей карте...")
    experiment_metrics = run_editorial_variants(
        source=raw_text,
        session_dir=str(session_dir),
        ask_ollama=app.ask_ollama,
        tone_rule=app.TONE_RULE,
        anon_block=anon_block,
        consultation_url=app.CONSULTATION_URL,
        source_title_hint=source_title_hint,
    )

    combined = {
        "experiment": "editorial_algorithms_A_B_C",
        "baseline": {
            "article_file": "12_article.md",
            "quality_gate_passed": baseline_metrics.get("quality_gate_passed"),
            "article_word_count": baseline_metrics.get("article_word_count"),
            "total_prompt_tokens": baseline_metrics.get("total_prompt_tokens"),
            "total_output_tokens": baseline_metrics.get("total_output_tokens"),
            "total_wall_time_seconds": baseline_metrics.get("total_wall_time_seconds"),
        },
        "variants": experiment_metrics,
        "session_dir": str(session_dir),
    }
    app.save_text(
        session_dir / "17_editorial_comparison.json",
        json.dumps(combined, ensure_ascii=False, indent=2),
    )
    app.unload_ollama_model(app.OLLAMA_MODEL)

    print("\nЭксперимент завершён.")
    print(f"Результаты: {session_dir}")
    print("Контрольная статья: 12_article.md")
    print("Варианты:")
    print("- experiment_A/12_article.md — Смысловой крючок")
    print("- experiment_B/12_article.md — Неожиданное открытие")
    print("- experiment_C/12_article.md — Жизненное узнавание")
    print("- 16_editorial_experiment_metrics.json — метрики A/B/C")
    print("- 17_editorial_comparison.json — сводка с контрольным вариантом")
    print("\nVoice Profile не используется. Генерация изображений не запускается.")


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
