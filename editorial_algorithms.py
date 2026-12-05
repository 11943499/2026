# -*- coding: utf-8 -*-
"""A/B/C editorial experiments over one shared, audited source map."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Callable

from single_article_pipeline import (
    UNIT_ID_RE,
    _coverage_plan_diagnostics,
    _extract_source_window,
    _format_research_dossier,
    _format_used_references,
    _map_lines_for_ids,
    _parse_json_object,
    _research_for_section,
    _clean_section_markdown,
)

STRATEGIES = {
    "A": {
        "name": "Смысловой крючок",
        "core": (
            "Найди в карте самую сильную и содержательную мысль автора. "
            "Именно она должна стать смысловым крючком заголовка и начала. "
            "Не придумывай конфликт, заблуждение читателя или обещание, которых нет в материале."
        ),
        "opening": (
            "Открой статью сильной мыслью, наблюдением или точным выводом, "
            "который действительно содержится в исходном материале. "
            "Сразу покажи, почему эта мысль важна."
        ),
    },
    "B": {
        "name": "Неожиданное открытие",
        "core": (
            "Найди в карте неочевидный психологический механизм, причинную связь "
            "или различие, которое действительно объясняет описанную проблему. "
            "Сделай его центром заголовка и композиции. Не выдумывай парадокс "
            "и не выдавай гипотезу за установленную причину."
        ),
        "opening": (
            "Начни с конкретного психологического механизма или причинной связи, "
            "которые раскрыты в карте. Объясняй их простым языком и постепенно "
            "показывай, как они проявляются в описанной проблеме."
        ),
    },
    "C": {
        "name": "Жизненное узнавание",
        "core": (
            "Найди в карте конкретную жизненную ситуацию, наблюдение, пример "
            "или типичное проявление проблемы, приведённое автором. Построй "
            "вход в статью через этот материал. Не сочиняй истории, диалоги "
            "и обстоятельства, которых нет в исходнике."
        ),
        "opening": (
            "Открой статью конкретной ситуацией или наблюдением из исходного "
            "материала. Не превращай её в выдуманную историю клиента; сохрани "
            "смысл и контекст авторского примера."
        ),
    },
}


def _save(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((content or "").rstrip() + "\n", encoding="utf-8")


def _call(
    ask_ollama: Callable[..., Any],
    out_dir: Path,
    stage: str,
    prompt: str,
    num_predict: int,
    temperature: float = 0.1,
):
    answer, stats = ask_ollama(
        prompt,
        keep_alive="2h",
        temperature=temperature,
        return_stats=True,
        num_predict=num_predict,
        think=False,
        stage_label=stage,
        partial_output_path=str(out_dir / f"_partial_{stage}.txt"),
        max_wall_seconds=1800,
    )
    if not answer or not answer.strip():
        raise RuntimeError(f"Модель вернула пустой ответ на этапе {stage}.")
    return answer.strip(), stats


def _load_json(path: Path, fallback):
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback


def _build_one_variant(
    *,
    code: str,
    source: str,
    final_map: str,
    research_dossier: str,
    research_evidence: list,
    research_sources: list,
    anon_block: str,
    tone_rule: str,
    consultation_url: str,
    source_title_hint: str,
    out_dir: Path,
    ask_ollama: Callable[..., Any],
) -> dict:
    strategy = STRATEGIES[code]
    out_dir.mkdir(parents=True, exist_ok=True)
    map_ids = sorted(set(UNIT_ID_RE.findall(final_map)))
    if not map_ids:
        raise RuntimeError("В общей смысловой карте не найдены ID смысловых единиц.")

    source_words = len(re.findall(
        r"\w+",
        re.sub(r"(?m)^\s*(?:\d{1,2}:)?\d{1,2}:\d{2}(?:\s+|$)", "", source),
    ))
    target_words = max(1800, min(3800, int(source_words * 0.33)))
    stats_by_stage = {}

    plan_prompt = f"""Ты — главный редактор психологического издания. Спроектируй одну цельную статью по проверенной карте.

РЕДАКЦИОННЫЙ АЛГОРИТМ: {strategy['name']}
{strategy['core']}

ЗАГОЛОВОК/ПОДСКАЗКА ИЗ ИСХОДНИКА:
{source_title_hint or "Нет отдельной подсказки. Выведи тему из карты."}

ПОЛНАЯ СМЫСЛОВАЯ КАРТА:
{final_map}

ПРОВЕРЕННОЕ ДОСЬЕ ИССЛЕДОВАНИЙ:
{research_dossier}

ОБЩИЕ ПРАВИЛА:
- Не моделируй предполагаемые убеждения, заблуждения, ожидания и чувства аудитории.
- Не утверждай, что читатели обычно думают или делают, если этого нет в исходном материале или проверенных данных.
- Не добавляй новые причины, теории, советы, примеры и научные факты из памяти модели.
- Заголовок должен быть привлекательным, конкретным и честным: он обещает только то, что статья действительно раскрывает.
- Статья должна читаться легко и увлекательно. Сложные психологические механизмы объясняй простыми словами, не упрощая смысл.
- Интерес поддерживай новыми мыслями, точными примерами и последовательным раскрытием темы, а не искусственной интригой.
- Не превращай статью в лекцию, научный обзор, рекламный текст или набор афоризмов.
- Сохраняй все существенные тезисы, аргументы, примеры, рекомендации, условия, возрастные рамки и различия.
- Внешние научные сведения разрешены только в пределах переданного досье, со ссылками [Rxx].
- Это одна статья с внутренним движением от проблемы к пониманию и практическому выводу; не нужно механически размечать три части.
- Создай 5–8 разделов в естественной последовательности.
- Каждой смысловой единице назначь одно основное место. Не допускай повторного полного объяснения одной мысли.
- Если пример действительно второстепенен, исключение должно быть явно обосновано.

Верни полный редакционный паспорт: заголовок, читательское обещание, центральная мысль, выбранный крючок и почему он подтверждён картой, 5–8 разделов с задачами, распределение ID, намеренные исключения и правила против повторов. Не пиши статью.
"""
    blueprint, stats = _call(ask_ollama, out_dir, "editorial_blueprint", plan_prompt, 6200, 0.15)
    stats_by_stage["editorial_blueprint"] = stats
    _save(out_dir / "05_editorial_blueprint.md", blueprint)

    plan_audit_prompt = f"""Проверь редакционный паспорт на соответствие исходной карте и алгоритму {strategy['name']}.

КАРТА:
{final_map}

ПАСПОРТ:
{blueprint}

Проверь:
- выбранный крючок действительно присутствует в карте и не выдуман;
- заголовок соответствует содержанию и не обещает лишнего;
- отсутствуют предположения о мыслях и убеждениях аудитории;
- композиция раскрывает авторский материал, а не подменяет его новой теорией;
- существенные ID распределены по подходящим разделам;
- нет искусственной интриги, повторов и лишних тем.

Если паспорт пригоден, выведи только [OK]. Иначе [FIX] и конкретные исправления. Не пиши статью.
"""
    audit, stats = _call(ask_ollama, out_dir, "blueprint_audit", plan_audit_prompt, 2600, 0.0)
    stats_by_stage["blueprint_audit"] = stats
    _save(out_dir / "06_blueprint_audit.md", audit)
    if re.search(r"(?m)^\s*\[FIX\]", audit):
        repair_prompt = f"""Исправь паспорт по аудиту. Не добавляй отсутствующие в карте мысли и не моделируй аудиторию.

КАРТА:
{final_map}

ПАСПОРТ:
{blueprint}

АУДИТ:
{audit}

Верни полный исправленный паспорт.
"""
        blueprint, stats = _call(ask_ollama, out_dir, "blueprint_revision", repair_prompt, 6200, 0.1)
        stats_by_stage["blueprint_revision"] = stats
    _save(out_dir / "07_editorial_blueprint_final.md", blueprint)

    research_ids = sorted({
        item.get("source_id")
        for item in research_evidence
        if isinstance(item, dict) and item.get("source_id")
    })
    coverage_prompt = f"""Ты — редактор-архитектор. Подготовь JSON-план покрытия для одной статьи.

АЛГОРИТМ: {strategy['name']}
ПАСПОРТ:
{blueprint}

ПОЛНАЯ КАРТА:
{final_map}

ДОСЬЕ:
{research_dossier}

ДОСТУПНЫЕ ID ИСХОДНИКА:
{", ".join(map_ids)}

ПОДТВЕРЖДЁННЫЕ ID ИССЛЕДОВАНИЙ:
{", ".join(research_ids) or "нет"}

ЦЕЛЕВОЙ ОБЪЁМ: около {target_words} слов.

Верни только JSON:
{{
  "title": "заголовок",
  "reader_promise": "одно честное предложение",
  "hook": "конкретный крючок, подтверждённый картой",
  "sections": [
    {{
      "id": "S01",
      "heading": "заголовок раздела",
      "purpose": "задача раздела",
      "unit_ids": ["M001"],
      "must_include": ["обязательный нюанс"],
      "research_ids": [],
      "source_start": "00:00",
      "source_end": "05:00",
      "target_words": 400
    }}
  ],
  "intentional_omissions": [
    {{"unit_id": "E001", "reason": "почему пример второстепенен"}}
  ]
}}

Правила:
- 5–8 разделов, естественное развитие одной темы.
- Все ID карты должны быть распределены ровно по одному разделу либо явно исключены с обоснованием. Основные тезисы, рекомендации и различия исключать нельзя.
- Не добавляй новые ID и не выдумывай таймкоды.
- source_start/source_end должны охватывать назначенные фрагменты; если точного времени нет, используй ближайший диапазон из карты.
- Не назначай внешние исследования формально: только если они относятся к разделу.
- Не строй структуру на предположениях о том, что читатель думает или чувствует.
- Суммарный target_words должен быть близок к {target_words}.
"""
    coverage_raw, stats = _call(ask_ollama, out_dir, "coverage_plan", coverage_prompt, 3400, 0.0)
    stats_by_stage["coverage_plan"] = stats
    coverage = _parse_json_object(coverage_raw)

    diagnostics = {}
    for attempt in range(3):
        sections = coverage.get("sections")
        if not isinstance(sections, list) or not 5 <= len(sections) <= 8:
            raise RuntimeError(f"Алгоритм {code}: план должен содержать 5–8 разделов.")
        for section in sections:
            if isinstance(section, dict):
                raw_ids = section.get("unit_ids", [])
                section["unit_ids"] = list(dict.fromkeys(
                    x for x in raw_ids if isinstance(x, str)
                )) if isinstance(raw_ids, list) else []
        issues, diagnostics = _coverage_plan_diagnostics(coverage, map_ids)
        if not issues:
            break
        if attempt == 2:
            _save(out_dir / "08_coverage_plan_failed.json", json.dumps(coverage, ensure_ascii=False, indent=2))
            raise RuntimeError(
                f"Алгоритм {code}: план не прошёл проверку покрытия: " + "; ".join(issues)
            )
        repair_prompt = f"""Исправь JSON-план покрытия. Не меняй редакционную концепцию без необходимости.

КАРТА:
{final_map}

ПАСПОРТ:
{blueprint}

ТЕКУЩИЙ ПЛАН:
{json.dumps(coverage, ensure_ascii=False, indent=2)}

ОШИБКИ:
{chr(10).join('- ' + x for x in issues)}

Верни полный JSON с 5–8 разделами. Каждый ID должен быть назначен ровно одному разделу или обоснованно исключён; M/R/D исключать нельзя. Не складывай пропуски в последний раздел. Не добавляй новых ID и таймкодов.
"""
        coverage_raw, stats = _call(
            ask_ollama, out_dir, f"coverage_repair_{attempt + 1}", repair_prompt, 4000, 0.0
        )
        stats_by_stage[f"coverage_repair_{attempt + 1}"] = stats
        coverage = _parse_json_object(coverage_raw)
    else:
        raise RuntimeError(f"Алгоритм {code}: проверка плана не завершилась.")

    sections = coverage["sections"]
    valid_research = set(research_ids)
    for section in sections:
        section["unit_ids"] = list(dict.fromkeys(section.get("unit_ids", [])))
        raw_ids = section.get("research_ids", [])
        section["research_ids"] = [
            x for x in dict.fromkeys(raw_ids if isinstance(raw_ids, list) else [])
            if x in valid_research
        ]
    omissions = coverage.get("intentional_omissions", [])
    weights = [max(1, int(x.get("target_words", target_words / len(sections)))) for x in sections]
    total_weight = sum(weights) or 1
    allocated = [max(280, min(680, round(target_words * w / total_weight))) for w in weights]
    deficit = target_words - sum(allocated)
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
    for section, words in zip(sections, allocated):
        section["target_words"] = words

    coverage["intentional_omissions"] = omissions
    _save(out_dir / "08_coverage_plan.json", json.dumps(coverage, ensure_ascii=False, indent=2))
    coverage_manifest = "\n".join(
        f"- {s.get('id')} / {s.get('heading')}: {', '.join(s.get('unit_ids', []))}"
        for s in sections
    )
    article_parts = []
    section_metrics = []
    previous_tail = ""
    for index, section in enumerate(sections, start=1):
        heading = str(section.get("heading") or f"Раздел {index}").strip()
        ids = section.get("unit_ids", [])
        map_evidence = _map_lines_for_ids(final_map, ids)
        source_excerpt = _extract_source_window(
            source,
            str(section.get("source_start", "")),
            str(section.get("source_end", "")),
            fallback_index=index - 1,
            fallback_count=len(sections),
        )
        context = " ".join([heading, str(section.get("purpose", "")), map_evidence])
        selected_research = [
            x for x in research_evidence
            if x.get("source_id") in section.get("research_ids", [])
        ]
        research_text = (
            _format_research_dossier(selected_research, research_sources)
            if selected_research
            else _research_for_section(research_evidence, context, max_items=4)
        )
        if index == 1:
            opening = strategy["opening"]
        else:
            opening = "Продолжай единое повествование. Не начинай статью заново и не повторяй уже объяснённое."
        ending = (
            "Это заключительный раздел: заверши статью содержательным выводом и практическим ориентиром."
            if index == len(sections)
            else "Не делай общего заключения и не добавляй рекламный призыв; подготовь естественный переход дальше."
        )
        prompt = f"""Ты — автор психологического издания. Напиши раздел {index} единой статьи.

{tone_rule}

{anon_block}

РЕДАКЦИОННЫЙ АЛГОРИТМ: {strategy['name']}
ЗАГОЛОВОК: {coverage.get('title', '')}
ОБЕЩАНИЕ: {coverage.get('reader_promise', '')}
КРЮЧОК: {coverage.get('hook', '')}

РАЗДЕЛ: {heading}
ЗАДАЧА: {section.get('purpose', '')}
ОБЪЁМ: около {section['target_words']} слов.

ОБЯЗАТЕЛЬНЫЕ ID:
{', '.join(ids)}

ОБЯЗАТЕЛЬНЫЕ НЮАНСЫ:
{chr(10).join('- ' + str(x) for x in section.get('must_include', []))}

ФРАГМЕНТЫ ПРОВЕРЕННОЙ КАРТЫ:
{map_evidence}

СООТВЕТСТВУЮЩИЙ ФРАГМЕНТ ИСХОДНИКА:
{source_excerpt}

ПРОВЕРЕННОЕ ДОСЬЕ ИССЛЕДОВАНИЙ:
{research_text}

КОНТЕКСТ ПРЕДЫДУЩЕГО РАЗДЕЛА:
{previous_tail or "Это первый раздел."}

{opening}
{ending}

ПРАВИЛА:
- Пиши простым, лёгким, живым и увлекательным русским языком. Это содержательная психологическая публикация, не лекция и не научный реферат.
- Создавай интерес самим материалом: новыми мыслями, ясным объяснением механизмов, точными примерами и развитием темы.
- Не придумывай, что читатель обычно думает, во что верит, чего боится или чего ожидает.
- Не придумывай истории, диалоги, случаи из практики, факты, причины и рекомендации, которых нет в карте или подтверждённом досье.
- Сохраняй авторские тезисы, аргументы, примеры, причинные связи, условия, исключения и ограничения.
- Не усиливай категоричность. Не превращай частное наблюдение в универсальное правило.
- Научные дополнения разрешены только по досье; ставь [Rxx] в том же абзаце.
- Не повторяй содержание предыдущих разделов. Избегай шаблонных зачинов, механических связок, искусственных противопоставлений и одинаковых выводов.
- Не добавляй риторические вопросы, метафоры и трёхчастные списки по расписанию.
- Начни с заголовка уровня H2: ## {heading}. Верни только готовый раздел.
"""
        section_text, stats = _call(
            ask_ollama, out_dir, f"article_section_{index:02d}", prompt, 3200, 0.62
        )
        stats_by_stage[f"article_section_{index:02d}"] = stats
        section_text = _clean_section_markdown(section_text, heading)
        article_parts.append(section_text)
        previous_tail = section_text[-1400:]
        section_metrics.append({
            "section_id": section.get("id", f"S{index:02d}"),
            "heading": heading,
            "unit_ids": ids,
            "target_words": section["target_words"],
            "actual_words": len(section_text.split()),
            **stats,
        })
        _save(out_dir / f"08_section_{index:02d}.md", section_text)

    title = str(coverage.get("title") or source_title_hint or "Авторская статья").strip()
    article = (
        f"# {title}\n\n"
        + "\n\n".join(article_parts)
        + f"\n\n---\n\nЕсли после этой статьи вы яснее увидели собственную ситуацию, "
          f"но пока не понимаете, как действовать именно в вашем случае, "
          f"её можно разобрать на [индивидуальной консультации]({consultation_url}).\n\n"
          "Спасибо, что дочитали статью до конца. Берегите себя и своих близких.\n\n"
          "**Александр Ковальчук**"
    )
    _save(out_dir / "08_article_draft.md", article)

    audit_prompt = f"""Ты — независимый редактор и аудитор. Проверь готовую статью по исходнику и карте.

АЛГОРИТМ: {strategy['name']}
ИСХОДНИК:
{source}

ПОЛНАЯ КАРТА:
{final_map}

ПЛАН ПОКРЫТИЯ:
{coverage_manifest}

НАМЕРЕННЫЕ ИСКЛЮЧЕНИЯ:
{json.dumps(omissions, ensure_ascii=False)}

ДОСЬЕ ИССЛЕДОВАНИЙ:
{research_dossier}

СТАТЬЯ:
{article}

Проверь содержательное раскрытие каждого ID, сохранение аргументов, примеров, условий, ограничений и рекомендаций; отсутствие неподтверждённых фактов и причин; правильность ссылок [Rxx]; отсутствие придуманных убеждений аудитории; соответствие заголовка реальному содержанию; лёгкость, ясность, увлекательность, отсутствие повторов и искусственной интриги.
Если всё существенное сохранено и серьёзных фактических проблем нет — выведи только [OK]. Иначе [FIX] и конкретные замечания с ID. Не переписывай статью.
"""
    audit, stats = _call(ask_ollama, out_dir, "09_article_audit", audit_prompt, 5200, 0.0)
    stats_by_stage["article_audit"] = stats
    _save(out_dir / "09_article_audit.md", audit)
    final_audit = audit
    if re.search(r"(?m)^\s*\[FIX\]", audit):
        revision_prompt = f"""Исправь статью только по конкретным замечаниям аудита.

{tone_rule}

КАРТА:
{final_map}

ДОСЬЕ:
{research_dossier}

АУДИТ:
{audit}

ТЕКУЩАЯ СТАТЬЯ:
{article}

Сохрани все разделы, не сокращай материал и не добавляй новых фактов, причин, теорий, историй или предположений об аудитории. Исправь пропуски, искажения, неверные ссылки и повторы. Сохрани консультационную ссылку и подпись. Верни полную статью в Markdown.
"""
        article, stats = _call(
            ask_ollama, out_dir, "10_article_revision", revision_prompt, 14000, 0.3
        )
        stats_by_stage["article_revision"] = stats
        _save(out_dir / "10_article_revised.md", article)
        final_prompt = f"""Кратко проверь исправленную статью по исходнику и карте: нет ли существенных пропусков, искажений, неподтверждённых фактов и неверных ссылок.

КАРТА:
{final_map}

ИСХОДНИК:
{source}

СТАТЬЯ:
{article}

Если проблем нет — выведи [OK]. Иначе [REVIEW] и короткий список.
"""
        final_audit, stats = _call(
            ask_ollama, out_dir, "11_article_final_audit", final_prompt, 2200, 0.0
        )
        stats_by_stage["article_final_audit"] = stats
    else:
        _save(out_dir / "10_article_revised.md", article)
        final_audit = "[OK] Первичный аудит не выявил существенных проблем; повторное редактирование не потребовалось."
    _save(out_dir / "11_article_final_audit.md", final_audit)

    bibliography, used_ids = _format_used_references(article, research_evidence, research_sources)
    if bibliography:
        marker = article.rfind("\n---\n")
        if marker >= 0:
            article = article[:marker].rstrip() + "\n\n" + bibliography + article[marker:]
        else:
            article += "\n\n" + bibliography
        _save(out_dir / "15_research_bibliography.md", bibliography)
    _save(out_dir / "12_article.md", article)

    total_prompt = sum(int(x.get("prompt_eval_count") or 0) for x in stats_by_stage.values())
    total_output = sum(int(x.get("eval_count") or 0) for x in stats_by_stage.values())
    total_time = round(sum(float(x.get("wall_time_seconds") or 0) for x in stats_by_stage.values()), 2)
    word_count = len(article.split())
    article_metrics = {
        "algorithm": code,
        "algorithm_name": strategy["name"],
        "shared_map_sha256": hashlib.sha256(final_map.encode("utf-8")).hexdigest(),
        "shared_map_id_count": len(map_ids),
        "shared_research_dossier_sha256": hashlib.sha256(research_dossier.encode("utf-8")).hexdigest(),
        "coverage_plan_validated": True,
        "coverage_plan_diagnostics": diagnostics,
        "section_stats": section_metrics,
        "article_word_count": word_count,
        "target_article_words": target_words,
        "length_gate_passed": word_count >= int(target_words * 0.8),
        "article_audit_status": "FIX" if re.search(r"(?m)^\s*\[FIX\]", audit) else (
            "OK" if re.search(r"(?m)^\s*\[OK\]", audit) else "REVIEW"
        ),
        "final_audit_status": "OK" if re.search(r"(?m)^\s*\[OK\]", final_audit) else "REVIEW",
        "quality_gate_passed": (
            diagnostics.get("missing") == []
            and diagnostics.get("duplicates") == []
            and diagnostics.get("unknown") == []
            and word_count >= int(target_words * 0.8)
            and re.search(r"(?m)^\s*\[OK\]", final_audit) is not None
        ),
        "external_research_used_ids": used_ids,
        "stages": stats_by_stage,
        "total_prompt_tokens": total_prompt,
        "total_output_tokens": total_output,
        "total_wall_time_seconds": total_time,
    }
    _save(out_dir / "14_editorial_metrics.json", json.dumps(article_metrics, ensure_ascii=False, indent=2))
    return article_metrics


def run_editorial_variants(
    *,
    source: str,
    session_dir: str,
    ask_ollama: Callable[..., Any],
    tone_rule: str,
    anon_block: str,
    consultation_url: str,
    source_title_hint: str = "",
) -> dict:
    """Run A/B/C against the exact final map and research dossier from the baseline run."""
    root = Path(session_dir)
    map_path = root / "04_final_expanded_map.md"
    dossier_path = root / "15_research_dossier.md"
    if not map_path.exists() or not dossier_path.exists():
        raise FileNotFoundError(
            "Не найдены 04_final_expanded_map.md и/или 15_research_dossier.md. "
            "Сначала должен завершиться контрольный запуск PR №1."
        )
    final_map = map_path.read_text(encoding="utf-8")
    research_dossier = dossier_path.read_text(encoding="utf-8")
    candidates = _load_json(root / "15_research_candidates.json", [])
    validation = _load_json(root / "15_research_evidence_validation.json", {})
    evidence = validation.get("accepted", []) if isinstance(validation, dict) else []
    if not isinstance(candidates, list):
        candidates = []
    if not isinstance(evidence, list):
        evidence = []

    results = {}
    for code in ("A", "B", "C"):
        print(f"\n[ЭКСПЕРИМЕНТ {code}] {STRATEGIES[code]['name']}...", flush=True)
        variant_dir = root / f"experiment_{code}"
        results[code] = _build_one_variant(
            code=code,
            source=source,
            final_map=final_map,
            research_dossier=research_dossier,
            research_evidence=evidence,
            research_sources=candidates,
            anon_block=anon_block,
            tone_rule=tone_rule,
            consultation_url=consultation_url,
            source_title_hint=source_title_hint,
            out_dir=variant_dir,
            ask_ollama=ask_ollama,
        )

    summary = {
        "experiment": "editorial_algorithms_A_B_C",
        "baseline": "PR1 штатная генерация, 12_article.md",
        "shared_map_sha256": hashlib.sha256(final_map.encode("utf-8")).hexdigest(),
        "shared_map_id_count": len(set(UNIT_ID_RE.findall(final_map))),
        "shared_research_dossier_sha256": hashlib.sha256(research_dossier.encode("utf-8")).hexdigest(),
        "variants": results,
        "comparison_note": (
            "A/B/C используют одну окончательную смысловую карту и одно исследовательское досье, "
            "созданные контрольным запуском PR1. Для каждого варианта отдельно строятся паспорт, "
            "план покрытия и статья. Модель, настройки и исходный текст остаются теми же."
        ),
    }
    _save(root / "16_editorial_experiment_metrics.json", json.dumps(summary, ensure_ascii=False, indent=2))
    return summary
