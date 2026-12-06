INPUT_TXT = "raw.txt"
OUTPUT_DIR = "Output_Articles"
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "gemma4:12b"
GT = chr(62)

# Параметры пакетной обработки большого исходного материала в режиме 3.
OLLAMA_NUM_CTX = 32768
TRILOGY_CHUNK_CHARS = 8500
TRILOGY_MAP_LIMIT_CHARS = 26000
TRILOGY_REDUCE_GROUP_CHARS = 11000

ANON_RULE = """
ПРАВИЛО АНОНИМИЗАЦИИ (СТРОГО ОБЯЗАТЕЛЬНО):
- Замени все реальные имена людей (героев, родственников, партнёров, знакомых), названия конкретных городов, стран, улиц, компаний и узнаваемых мест на вымышленные, но естественные и реалистичные.
- Имя автора/психолога Александра Ковальчука (если оно встречается в конце как подпись) оставь без изменений, а все имена клиентов и героев историй полностью измени.
"""

TONE_RULE = """
ПРАВИЛО ТОНА И ПОДАЧИ (ОБЯЗАТЕЛЬНО):
- Сохраняй тёплый, поддерживающий, доверительный и живой разговорный голос психолога Александра Ковальчука.
- Избегай сухих академических штампов, канцеляризмов и бездушного «роботизированного» пересказа — текст должен читаться как мудрый, честный и тёплый разговор с близким специалистом, который глубоко понимает чувства читателя.
"""

STYLES = {
    "1": {
        "name": "newyorker",
        "desc": "Журнальная иллюстрация (теплая гуашь в стиле New Yorker / Psychologies)",
        "suffix": ", editorial magazine illustration, warm gouache painting style, expressive emotional storytelling, New Yorker and Psychologies aesthetic, soft textured paper, rich warm palette, no text, no letters"
    },
    "2": {
        "name": "watercolor",
        "desc": "Минималистичная графика и акварельный скетч на светлом фоне",
        "suffix": ", minimalist conceptual ink and watercolor sketch on clean light cream paper background, delicate expressive lines, psychological metaphor, airy composition, soft muted tones, no text, no letters"
    },
    "3": {
        "name": "cinematic",
        "desc": "Кинематографичный атмосферный реализм (мягкий свет, глубина, 35mm)",
        "suffix": ", cinematic atmospheric photography, 35mm film grain, soft natural window lighting, shallow depth of field, emotional psychological portrait or metaphor, warm muted color grading, photorealistic, no text, no letters"
    },
    "4": {
        "name": "pastel_collage",
        "desc": "Скандинавский минимализм и пастельный бумажный коллаж (Kinfolk / HBR)",
        "suffix": ", modern minimalist editorial paper cut collage illustration, Kinfolk and Harvard Business Review style, soft sage green, warm terracotta and cream beige palette, subtle paper grain texture, poetic psychological metaphor, calm airy composition, no text, no letters"
    },
    "5": {
        "name": "soft_pastel",
        "desc": "Тёплая книжная графика сухой пастелью и карандашом",
        "suffix": ", warm soft oil pastel and colored pencil editorial illustration on textured cream paper, gentle golden hour light, intimate emotional storytelling, cozy atmospheric interior, tender human connection, no text, no letters"
    },
    "6": {
        "name": "art_bokeh",
        "desc": "Художественная арт-фотография (тёплый свет из окна, мягкое боке)",
        "suffix": ", fine art conceptual photography, warm natural sunlight through window blinds, soft amber shadows, shallow depth of field, artistic reflection, Leica M11 50mm lens, organic film grain, authentic emotion, no text, no letters"
    }
}

PROMPTS = {
    "1": f"""Ты профессиональный литературный редактор и SEO-специалист. Отредактируй исходный текст расшифровки видео/интервью максимально близко к оригиналу для публикации на сайте психолога.
{TONE_RULE}
{{anon_block}}

Требования к тексту:
- В начале поставь цепляющий заголовок # (H1).
- Убери слова-паразиты, оговорки, повторы и ошибки распознавания речи, сохранив живой авторский голос и все смыслы.
- Сразу после короткого лид-абзаца добавь блок ## Главное из статьи (3–4 коротких буллита-выжимки для быстрых ответов поиска).
- Разбей основной текст на короткие абзацы (по 3–4 строки), добавь подзаголовки ## (H2), маркированные списки и цитаты (> ).
- Вставь 3 тега иллюстраций между разделами строго в формате:
  IMAGE_PROMPT: <подробное описание сцены на английском для иллюстрации> | ALT_RU: <короткое SEO-описание картинки на русском для тега Alt>
- В конце добавь компактный блок ## Частые вопросы (FAQ) (3 вопроса и чётких ответа по 2 предложения).

Исходный текст:
{{text}}""",

    "2": f"""Ты опытный автор, психолог и SEO-редактор. Напиши глубокую, увлекательную статью-лонгрид для личного сайта на основе исходного текста.
{TONE_RULE}
{{anon_block}}

Требования к тексту:
- Яркий, цепляющий заголовок # (H1).
- Короткий вовлекающий лид-абзац (2–3 предложения) и блок ## Главное из статьи (3–4 коротких буллита-выжимки).
- Короткие динамичные абзацы (3–4 строки), живые примеры, выделение ключевых мыслей **жирным**, маркированные списки и яркие цитаты (> ).
- Логичная структура с подзаголовками ## (H2) и ### (H3).
- Вставь 3–4 тега иллюстраций между смысловыми блоками строго в формате:
  IMAGE_PROMPT: <подробное описание сцены на английском для иллюстрации> | ALT_RU: <короткое SEO-описание картинки на русском для тега Alt>
- В конце сделай блок ## Частые вопросы (FAQ) (3–4 вопроса и ответа) и тёплый вывод с вопросом к читателям.

Исходный текст:
{{text}}""",

    "3_extract": f"""Ты — внимательный редактор-аналитик психологических материалов. Изучи ОДИН фрагмент большого авторского текста и составь подробную КАРТУ ЕГО СОДЕРЖАНИЯ. Это не статья и не пересказ для читателя, а рабочий материал для последующей подготовки трёх статей.
{TONE_RULE}
{{anon_block}}

ИДЕНТИФИКАТОР ФРАГМЕНТА: {{chunk_id}}

ЗАДАЧА:
Извлеки из фрагмента все значимые для будущих статей мысли и детали. Не делай окончательного распределения по статьям: это будет сделано после анализа всех фрагментов.

СОХРАНИ В КАРТЕ:
1. Главные тезисы и авторскую позицию.
2. Психологические механизмы, причины, проявления и взаимосвязи, если они прямо описаны.
3. Значимые различия, противоречия, нюансы и ограничения авторских выводов.
4. Жизненные ситуации, примеры, случаи и метафоры. Не теряй конкретные детали, которые делают их содержательными.
5. Практические рекомендации, если они есть, включая условия и оговорки.
6. Важные авторские формулировки и термины. Короткие точные фразы можно сохранить дословно, но не создавай цитат от имени автора.
7. Необычные или потенциально важные идеи, которые легко потерять при сокращении.
8. Если мысль, пример или история в этом фрагменте явно обрывается и продолжается за его пределами, отметь это.

ПРАВИЛА:
- Не добавляй знаний от себя, диагнозов, исследований, статистики и объяснений, которых нет во фрагменте.
- Не превращай карту в литературную статью.
- Не дублируй одну мысль разными словами.
- Не выбрасывай конкретные примеры ради чрезмерной краткости.
- Анонимизируй реальные имена и конкретные места согласно правилу выше.
- Пиши по-русски, структурированно и достаточно компактно.
- Ориентир объёма карты — 1800–2600 знаков. Если фрагмент исключительно содержательный, допускается немного больше, но сохраняй приоритет значимых деталей.

ФОРМАТ:
ФРАГМЕНТ {{chunk_id}}
ОСНОВНЫЕ ТЕЗИСЫ:
СОДЕРЖАТЕЛЬНЫЕ БЛОКИ:
ПСИХОЛОГИЧЕСКИЕ МЕХАНИЗМЫ И СВЯЗИ:
ПРИМЕРЫ И СИТУАЦИИ:
РЕКОМЕНДАЦИИ И ВЫВОДЫ:
АВТОРСКИЕ НЮАНСЫ И ВАЖНЫЕ ФОРМУЛИРОВКИ:
НЕЗАВЕРШЁННЫЕ МЫСЛИ И СВЯЗИ С ДРУГИМИ ФРАГМЕНТАМИ:

ИСХОДНЫЙ ФРАГМЕНТ:
{{text}}""",

    "3_reduce_maps": f"""Ты — редактор-аналитик. Перед тобой несколько карт содержания фрагментов одного большого авторского материала. Объедини их в одну компактную сводную карту, сохранив все уникальные идеи и важные детали.
{TONE_RULE}
{{anon_block}}

ТРЕБОВАНИЯ:
- Сохрани идентификаторы исходных фрагментов и указывай их рядом с идеями, чтобы можно было проследить происхождение содержания.
- Объединяй только реальные повторы. Не сливай разные идеи в одну.
- Сохраняй конкретные примеры, авторские нюансы, причинно-следственные связи и ограничения рекомендаций.
- Не добавляй факты, интерпретации или психологические объяснения от себя.
- Не превращай материал в статью и пока не распределяй его по трём публикациям.
- Если детали в картах противоречат друг другу или одна мысль развивается в разных фрагментах, отметь это, а не устраняй противоречие самостоятельно.
- Целевой объём результата — не более 4500 знаков, но не сокращай уникальные содержательные элементы ради формального лимита.

КАРТЫ ДЛЯ ОБЪЕДИНЕНИЯ:
{{map_text}}""",

    "3_plan": f"""Ты — главный редактор психологического издания и архитектор больших материалов. На основе полной карты исходного материала спроектируй три самостоятельные статьи для Яндекс Дзена.
{TONE_RULE}
{{anon_block}}

ВАЖНО: перед тобой не исходная стенограмма, а подробная карта, составленная последовательным анализом всех её фрагментов. Работай только с тем, что подтверждается картой. Не додумывай отсутствующие части.

ЦЕЛЬ:
Раскрыть исходную тему максимально полно в трёх публикациях ориентировочно по 4–5 страниц каждая. Это не три обязательные последовательные серии. Каждая статья — отдельная точка входа для нового читателя.

ПРИНЦИПЫ ПРОЕКТИРОВАНИЯ:
1. Определи центральную тему и главную авторскую позицию по всей карте.
2. Выбери три естественных самостоятельных смысловых направления. Они не обязаны следовать порядку исходника и не обязаны соответствовать схеме «симптомы — причины — решения».
3. Распредели между статьями значимые идеи, механизмы, примеры и выводы. Не оставляй одну статью насыщенной, а две другие — с остаточным материалом.
4. Для каждой статьи сформулируй свой центральный вопрос, тезис и конкретную пользу для читателя.
5. Укажи идентификаторы фрагментов, на которых основаны смысловые блоки.
6. В разделе «Что не включать» перечисли конкретные идеи, которые подробно раскрываются в других статьях, чтобы избежать повторов.
7. Допускай краткое повторение минимального контекста, если без него читатель не поймёт самостоятельную статью.
8. Не назначай третьей статье практические советы автоматически. Структура каждой статьи определяется исходным содержанием.
9. Если материала объективно недостаточно для трёх содержательно полноценных статей, прямо укажи это и предложи разумное перераспределение без искусственного наполнения.

НЕ ДОПУСКАЕТСЯ:
- механически делить идеи на три равные части;
- делать статьи зависимыми друг от друга;
- придумывать исследования, статистику, истории, цитаты или факты;
- повторять одну мысль в нескольких статьях без необходимости;
- заполнять объём общими рассуждениями.

ФОРМАТ ПЛАНА:
ОБЩАЯ ТЕМА ИСХОДНОГО МАТЕРИАЛА:
КРАТКАЯ АВТОРСКАЯ ПОЗИЦИЯ:

СТАТЬЯ 1
Рабочие варианты заголовка (3):
Главный вопрос:
Самостоятельная ценность для читателя:
Основной тезис:
Смысловые блоки в рекомендуемом порядке:
Какие идеи, детали и примеры использовать (с ID фрагментов):
Что не включать:

СТАТЬЯ 2
(те же поля)

СТАТЬЯ 3
(те же поля)

ПРОВЕРКА ВСЕЙ ТРОЙКИ:
- Какие значимые идеи карты распределены между статьями.
- Где могли бы возникнуть повторы и как они устранены.
- Почему каждая статья понятна без чтения остальных.
- Есть ли недостаток материала для трёх полноценных статей.

ПИШИ КОНКРЕТНО. План должен быть достаточно подробным для написания статей, но не превращаться в черновики самих статей.

ПОЛНАЯ КАРТА СОДЕРЖАНИЯ ВСЕХ ФРАГМЕНТОВ:
{{content_map}}""",

    "3_part1": f"""Ты — профессиональный редактор и автор психологического блога. Подготовь первую из трёх самостоятельных статей на основе редакционного плана и полной карты исходного материала.
{TONE_RULE}
{{anon_block}}

РЕДАКЦИОННЫЙ ПЛАН ВСЕЙ ТРОЙКИ:
{{plan}}

ПОЛНАЯ КАРТА ИСХОДНОГО МАТЕРИАЛА:
{{content_map}}

НАПИШИ ТОЛЬКО СТАТЬЮ 1. Используй раздел «СТАТЬЯ 1» как основной редакционный маршрут. Не воспринимай номер статьи как указание на последовательность чтения.

ОБЯЗАТЕЛЬНЫЕ ПРИНЦИПЫ:
- Читатель может впервые увидеть эту публикацию. Не называй её первой частью, серией или продолжением.
- Не ссылайся на предыдущие или будущие публикации, не требуй их чтения и не делай анонс следующей статьи.
- Раскрывай прежде всего идеи, отнесённые планом к статье 1. Не забирай подробно содержание статей 2 и 3.
- Сохраняй конкретные авторские идеи, психологические объяснения, примеры, термины и нюансы из карты. Не превращай их в общие советы.
- Карта — производный конспект исходника. Не расширяй фактические утверждения за её пределы и не выдумывай недостающие детали.
- Не добавляй исследования, статистику, диагнозы, истории, цитаты или факты, которых нет в материале.

СТРУКТУРА И ОФОРМЛЕНИЕ:
- Самостоятельный выразительный H1 без нумерации и слов «часть», «серия», «продолжение».
- Вовлекающее вступление, которое сразу вводит в тему этой статьи.
- Сразу после лида — ## Главное из статьи с 3–4 содержательными тезисами.
- Полноценное раскрытие темы с логичными ## (H2) и при необходимости ### (H3).
- Короткие абзацы, умеренное выделение **жирным**, списки только там, где они помогают пониманию.
- Ориентир — 4–5 страниц Word при обычном оформлении. Не раздувай текст повторами; если материал не поддерживает такой объём, предпочти более короткую законченную статью.
- Вставь 3 маркера иллюстраций между смысловыми блоками строго в формате:
  IMAGE_PROMPT: <подробное описание сцены на английском> | ALT_RU: <короткое SEO-описание изображения на русском>
- Заверши самостоятельным содержательным выводом.
- В конце добавь ## Частые вопросы (FAQ): 2–3 вопроса и ясных ответа именно по теме статьи.

ПЕРЕД ОТВЕТОМ ПРОВЕРЬ: статья понятна без чтения других материалов, соответствует разделу «СТАТЬЯ 1», не дублирует подробно содержание статей 2 и 3 и не содержит искусственных фактов.""",

    "3_part2": f"""Ты — профессиональный редактор и автор психологического блога. Подготовь вторую из трёх самостоятельных статей на основе редакционного плана и полной карты исходного материала.
{TONE_RULE}
{{anon_block}}

РЕДАКЦИОННЫЙ ПЛАН ВСЕЙ ТРОЙКИ:
{{plan}}

ПОЛНАЯ КАРТА ИСХОДНОГО МАТЕРИАЛА:
{{content_map}}

НАПИШИ ТОЛЬКО СТАТЬЮ 2. Используй раздел «СТАТЬЯ 2» как основной редакционный маршрут. Не превращай публикацию в обязательное продолжение первой статьи.

ПРИНЦИПЫ САМОСТОЯТЕЛЬНОСТИ:
- Читатель может впервые увидеть именно эту публикацию.
- Не называй её второй частью, второй серией или продолжением.
- Не начинай словами «в первой части», «как мы уже говорили» и подобными отсылками.
- Не требуй читать другие статьи и не делай анонс третьей.
- Дай достаточно контекста, чтобы статья была понятна сама по себе.
- Следуй смысловому распределению раздела «СТАТЬЯ 2». Не подменяй его автоматической схемой «глубинные причины».
- Учитывай разделы «Что не включать» и не дублируй подробно содержание других статей.
- Сохрани авторские идеи, психологические объяснения, примеры и нюансы. Не упрощай материал до банальных советов.
- Не добавляй вымышленные истории, исследования, статистику, диагнозы, цитаты или факты. Не выдавай предположения за доказанные закономерности.

СТРУКТУРА И ОФОРМЛЕНИЕ:
- Самостоятельный H1 без нумерации и слов «часть», «серия», «продолжение».
- Новое вступление, сразу вводящее в центральный вопрос этой статьи.
- Сразу после лида — ## Главное из статьи с 3–4 содержательными тезисами.
- Полноценное раскрытие темы с логичными ## (H2) и при необходимости ### (H3).
- Короткие абзацы, умеренное выделение **жирным**, уместные списки.
- Ориентир — 4–5 страниц Word при обычном оформлении. Не увеличивай текст общими рассуждениями.
- Вставь 3 маркера иллюстраций между смысловыми блоками строго в формате:
  IMAGE_PROMPT: <подробное описание сцены на английском> | ALT_RU: <короткое SEO-описание изображения на русском>
- Заверши самостоятельным содержательным выводом.
- В конце добавь ## Частые вопросы (FAQ): 2–3 вопроса с ясными ответами по теме этой статьи.

ПЕРЕД ОТВЕТОМ ПРОВЕРЬ: читатель, который не читал статью 1, поймёт эту публикацию; идеи статьи 2 не повторяют подробно статью 1 и не забирают содержание статьи 3.""",

    "3_part3": f"""Ты — профессиональный редактор и автор психологического блога. Подготовь третью из трёх самостоятельных статей на основе редакционного плана и полной карты исходного материала.
{TONE_RULE}
{{anon_block}}

РЕДАКЦИОННЫЙ ПЛАН ВСЕЙ ТРОЙКИ:
{{plan}}

ПОЛНАЯ КАРТА ИСХОДНОГО МАТЕРИАЛА:
{{content_map}}

НАПИШИ ТОЛЬКО СТАТЬЮ 3. Используй раздел «СТАТЬЯ 3» как основной редакционный маршрут. Не считай, что третья статья обязательно должна быть посвящена практическим решениям.

ПРИНЦИПЫ САМОСТОЯТЕЛЬНОСТИ:
- Читатель может впервые встретить именно эту публикацию.
- Не называй её третьей частью, финальной серией или продолжением.
- Не ссылайся на предыдущие публикации и не требуй их прочтения.
- Не делай обязательный общий итог трилогии или анонс продолжения.
- Самостоятельно объясни необходимый контекст.
- Следуй разделу «СТАТЬЯ 3» редакционного плана и не навязывай практическую направленность, если исходник её не содержит.
- Если в материале есть рекомендации, раскрой их конкретно, объясни смысл и ограничения. Не придумывай упражнения, чек-листы и гарантии результата.
- Сохрани авторские мысли, психологическую точность, примеры и нюансы.
- Не дублируй подробно содержание статей 1 и 2.
- Не добавляй вымышленные истории, исследования, статистику, диагнозы, цитаты или факты.

СТРУКТУРА И ОФОРМЛЕНИЕ:
- Самостоятельный H1 без нумерации и слов «часть», «серия», «финал», «продолжение».
- Вовлекающее вступление именно к теме этой статьи.
- Сразу после лида — ## Главное из статьи с 3–4 содержательными тезисами.
- Полноценное раскрытие с логичными ## (H2) и при необходимости ### (H3).
- Короткие абзацы, умеренное выделение **жирным**, конкретные примеры.
- Ориентир — 4–5 страниц Word. Если материала недостаточно, лучше более короткая законченная статья, чем искусственное увеличение объёма.
- Вставь 3 маркера иллюстраций между смысловыми блоками строго в формате:
  IMAGE_PROMPT: <подробное описание сцены на английском> | ALT_RU: <короткое SEO-описание изображения на русском>
- Заверши самостоятельным выводом по теме статьи.
- В конце добавь ## Частые вопросы (FAQ): 2–3 вопроса с ясными ответами, относящимися именно к этой статье.

ПЕРЕД ОТВЕТОМ ПРОВЕРЬ: статья понятна сама по себе, не дублирует подробно предыдущие материалы и содержит только те выводы и практические рекомендации, которые действительно поддержаны картой исходника.""",

    "seo_meta": """Ты опытный SEO-специалист для сайта психолога Александра Ковальчука (конструктор Site.pro).
На основе готового текста статьи ниже составь точные поля для заполнения в админке сайта.

Выведи ТОЛЬКО эти 5 строк без лишних пояснений:
1. НАЗВАНИЕ (вкладка Общие -> Название): <Живой заголовок статьи H1>
2. КРАТКИЙ ТЕКСТ (вкладка Общие -> Краткий текст): <Короткий анонс 140-180 символов для карточки статьи в списке>
3. SEO ЗАГОЛОВОК (вкладка SEO -> SEO Заголовок): <Поисковый Title 50-65 символов с главным ключевым запросом в начале>
4. SEO ОПИСАНИЕ (вкладка SEO -> SEO Описание): <Ровно 140-160 символов: 1-е предложение — главный запрос и суть проблемы, 2-е — конкретная польза и решение от психолога. Без кавычек>
5. URL (вкладка SEO -> Удобный для пользователя URL): <url-statyi-translitom-cherez-defis-strochnymi-bukvami>

Текст статьи:
{text}"""
}



import os
import re
import sys
import warnings
from datetime import datetime

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["DIFFUSERS_VERBOSITY"] = "error"
warnings.filterwarnings("ignore")

# Добавление DLL-библиотек NVIDIA актуально для Windows-сборок PyTorch.
nvidia_dir = os.path.join(sys.prefix, "Lib", "site-packages", "nvidia")
if os.name == "nt" and os.path.exists(nvidia_dir) and hasattr(os, "add_dll_directory"):
    for sub in os.listdir(nvidia_dir):
        bin_path = os.path.join(nvidia_dir, sub, "bin")
        if os.path.exists(bin_path):
            os.add_dll_directory(bin_path)
            os.environ["PATH"] = bin_path + os.pathsep + os.environ["PATH"]

import requests
import torch  # Нужен для совместимости с установленной сборкой Diffusers/PyTorch.
from PIL import Image
from diffusers import StableDiffusionXLPipeline, DPMSolverMultistepScheduler
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from config import (
    INPUT_TXT,
    OUTPUT_DIR,
    OLLAMA_URL,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
    TRILOGY_CHUNK_CHARS,
    TRILOGY_MAP_LIMIT_CHARS,
    TRILOGY_REDUCE_GROUP_CHARS,
    GT,
    STYLES,
    PROMPTS,
    ANON_RULE,
)

BT = chr(96)
MODEL_ID = "RunDiffusion/Juggernaut-XL-v9"
NEG_PROMPT = "text, watermark, signature, ugly, deformed, noisy, blurry, distorted, extra fingers, mutated hands, poorly drawn face, bad anatomy, low quality, worst quality, plastic skin, 3d render"

SITE_IMG_W = 800
SITE_IMG_H = 530


def ask_ollama(prompt_text, keep_alive=0):
    """Отправляет запрос в Ollama и возвращает текстовый ответ модели."""
    resp = requests.post(
        OLLAMA_URL,
        json={
            "model": OLLAMA_MODEL,
            "prompt": prompt_text,
            "stream": False,
            "keep_alive": keep_alive,
            "options": {
                "num_ctx": OLLAMA_NUM_CTX,
                "num_predict": -1,
                "temperature": 0.75,
                "repeat_penalty": 1.12,
            },
        },
        timeout=3600,
    )
    resp.raise_for_status()
    answer = resp.json().get("response", "")
    if not answer.strip():
        raise RuntimeError(
            "Ollama вернула пустой ответ. Проверьте журнал Ollama, модель и доступную память."
        )
    return answer.strip()


def _split_oversized_block(block, max_chars):
    """Делит слишком длинный абзац по предложениям, сохраняя текст целиком."""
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
            # Редкий случай: один фрагмент без пунктуации длиннее лимита.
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
    """Делит исходник примерно на равные по объёму фрагменты на границах абзацев/предложений."""
    text = text.strip()
    if not text:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n|\r\n", text) if p.strip()]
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


def save_text(path, content):
    with open(path, "w", encoding="utf-8") as f:
        f.write(content.rstrip() + "\n")


def extract_chunk_maps(raw_text, anon_block, session_dir):
    """Анализирует исходник по ограниченным фрагментам и сохраняет карту каждого."""
    chunks = split_text_into_chunks(raw_text)
    if not chunks:
        raise ValueError("Исходный файл не содержит текста для обработки.")

    print(
        f"\n[1/5] Анализ исходника: {len(raw_text):,} символов, "
        f"{len(chunks)} фрагм. по ~{TRILOGY_CHUNK_CHARS:,} символов."
    )

    maps = []
    raw_map_path = os.path.join(session_dir, "content_maps_all_fragments.txt")

    for index, chunk in enumerate(chunks, start=1):
        chunk_id = f"F{index:02d}"
        print(
            f"   -> Анализ фрагмента {index}/{len(chunks)} "
            f"({len(chunk):,} символов)..."
        )
        prompt = PROMPTS["3_extract"].format(
            chunk_id=chunk_id,
            text=chunk,
            anon_block=anon_block,
        )
        keep = "5m" if index < len(chunks) else 0
        extracted = ask_ollama(prompt, keep_alive=keep)
        maps.append(f"===== {chunk_id} =====\n{extracted}")
        # Сохраняем после каждого фрагмента, чтобы результат не потерялся при сбое.
        save_text(raw_map_path, "\n\n".join(maps))

    print(f"   [OK] Карты всех фрагментов сохранены: {raw_map_path}")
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
    """При большом числе фрагментов сжимает карты и сохраняет связь с ID источников."""
    current_maps = maps
    level = 0

    while sum(len(x) for x in current_maps) > TRILOGY_MAP_LIMIT_CHARS:
        level += 1
        if level > 4:
            raise RuntimeError(
                "Не удалось безопасно уменьшить карту содержания до рабочего размера. "
                "Уменьшите исходник или увеличьте лимит контекста после проверки ресурсов."
            )

        groups = group_maps_by_size(current_maps, TRILOGY_REDUCE_GROUP_CHARS)
        if len(groups) >= len(current_maps):
            raise RuntimeError(
                "Карты содержания слишком велики для дальнейшего объединения. "
                "Проверьте длину ответов модели или уменьшите размер исходных фрагментов."
            )

        print(
            f"[2/5] Компактное объединение карт: уровень {level}, "
            f"групп: {len(groups)}..."
        )
        reduced = []
        for group_index, group in enumerate(groups, start=1):
            map_text = "\n\n".join(group)
            prompt = PROMPTS["3_reduce_maps"].format(
                map_text=map_text,
                anon_block=anon_block,
            )
            keep = "5m" if group_index < len(groups) else 0
            response = ask_ollama(prompt, keep_alive=keep)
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
    print(f"   [OK] Итоговая карта содержания: {final_path} ({len(final_map):,} символов)")
    return final_map


def prepare_trilogy_plan(content_map, anon_block, session_dir):
    """Строит общий план трёх статей по картам всех фрагментов, а не по обрезанной стенограмме."""
    print("[3/5] Проектирование общей структуры трёх статей...")
    prompt = PROMPTS["3_plan"].format(
        content_map=content_map,
        anon_block=anon_block,
    )
    plan = ask_ollama(prompt, keep_alive=0)
    plan_path = os.path.join(session_dir, "trilogy_editorial_plan.txt")
    save_text(plan_path, plan)
    print(f"   [OK] Редакционный план сохранён: {plan_path}")
    return plan


def add_runs(p, text, italic=False, color=None):
    for part in re.split(r"(\*\*.*?\*\*)", text):
        if not part:
            continue
        is_bold = part.startswith("**") and part.endswith("**") and len(part) > 4
        clean = (part[2:-2] if is_bold else part).replace("*", "")
        run = p.add_run(clean)
        run.bold = is_bold
        run.italic = italic
        if color:
            run.font.color.rgb = color


def load_sdxl():
    print(f"[4/5] Загрузка студийной модели {MODEL_ID} на GPU...")
    pipe = StableDiffusionXLPipeline.from_pretrained(
        MODEL_ID, dtype=torch.float16, variant="fp16", use_safetensors=True
    ).to("cuda")
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(
        pipe.scheduler.config, use_karras_sigmas=True
    )
    pipe.set_progress_bar_config(disable=True)
    return pipe


def generate_seo_file(md_text, session_dir, file_stem, alt_list, keep_alive="2m"):
    clean_article = re.sub(r"IMAGE_PROMPT:.*", "", md_text, flags=re.IGNORECASE).strip()
    seo_text = ask_ollama(
        PROMPTS["seo_meta"].format(text=clean_article[:12000]),
        keep_alive=keep_alive,
    )
    seo_path = os.path.join(session_dir, f"{file_stem}_seo.txt")

    lines = [
        "=== ПОЛЯ ДЛЯ ВСТАВКИ В АДМИНКУ SITE.PRO (Вкладки «Общие» и «SEO») ===",
        "",
        seo_text.strip(),
        "",
    ]
    if alt_list:
        lines.append("=== ALT-ТЕГИ ДЛЯ КАРТИНОК ===")
        lines.extend(alt_list)

    save_text(seo_path, "\n".join(lines))
    print(f"   [OK] SEO-настройки сохранены: {seo_path}")


def build_docx(md_text, pipe, style, session_dir, file_stem, keep_alive="2m"):
    """Преобразует Markdown-подобный ответ модели в DOCX и обрабатывает маркеры иллюстраций."""
    md_text = re.sub(
        r"\[SEO_META\].*?\[/SEO_META\]", "", md_text,
        flags=re.DOTALL | re.IGNORECASE,
    ).strip()

    doc = Document()
    norm = doc.styles["Normal"]
    norm.font.name = "Arial"
    norm.font.size = Pt(11.5)
    norm.paragraph_format.space_after = Pt(10)
    norm.paragraph_format.line_spacing = 1.3

    img_idx = 1
    used_prompts = []
    alt_list = []
    p_rx = re.compile(
        r"(?:IMAGE_PROMPT|ИЛЛЮСТРАЦИЯ|Промпт|Prompt)[\]\*\s]*:\s*([^\n]+)",
        re.IGNORECASE,
    )
    n_rx = re.compile(r"^(\d+)[\.)]\s+(.*)")
    out_path = os.path.join(session_dir, f"{file_stem}.docx")

    for line in md_text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("# "):
            doc.add_heading(s[2:].replace("*", "").strip(), level=0)
        elif s.startswith("## "):
            heading = doc.add_heading(s[3:].replace("*", "").strip(), level=1)
            heading.paragraph_format.space_before = Pt(18)
            heading.paragraph_format.space_after = Pt(8)
        elif s.startswith("### "):
            heading = doc.add_heading(s[4:].replace("*", "").strip(), level=2)
            heading.paragraph_format.space_before = Pt(12)
            heading.paragraph_format.space_after = Pt(6)
        elif "IMAGE_PROMPT" in s.upper() or "ИЛЛЮСТРАЦИЯ" in s.upper():
            match = p_rx.search(s)
            if match:
                raw_line = match.group(1).strip(BT + "* []" + GT)
                alt_match = re.search(r"\|\s*ALT_RU:\s*(.*)$", raw_line, re.IGNORECASE)
                if alt_match:
                    raw_prompt = raw_line[:alt_match.start()].strip()
                    alt_ru = alt_match.group(1).strip()
                else:
                    raw_prompt = raw_line
                    alt_ru = ""

                if not raw_prompt:
                    continue

                img_name = f"{file_stem}_img_{img_idx}.jpg"
                img_path = os.path.join(session_dir, img_name)
                print(
                    f"   -> Рисую {img_name} ({SITE_IMG_W}x{SITE_IMG_H}): "
                    f"{raw_prompt[:48]}..."
                )
                images = pipe(
                    prompt=raw_prompt + style["suffix"],
                    negative_prompt=NEG_PROMPT,
                    num_inference_steps=25,
                    guidance_scale=6.5,
                    width=1024,
                    height=680,
                ).images
                pil_img = images[0].resize((SITE_IMG_W, SITE_IMG_H), Image.LANCZOS)
                pil_img.save(img_path, format="JPEG", quality=85, optimize=True)

                info_entry = f"Картинка #{img_idx} ({img_name}):\nПромпт: {raw_prompt}"
                if alt_ru:
                    info_entry += f"\nSEO Alt-тег: {alt_ru}"
                    alt_list.append(f"{img_name}: {alt_ru}")
                used_prompts.append(info_entry + "\n")

                image_paragraph = doc.add_paragraph()
                image_paragraph.alignment = 1
                image_paragraph.paragraph_format.space_before = Pt(8)
                image_paragraph.paragraph_format.space_after = Pt(12)
                image_paragraph.add_run().add_picture(img_path, width=Inches(4.8))
                img_idx += 1
        elif s.startswith(GT + " ") or s.startswith("[QUOTE]"):
            quote_text = s.lstrip(GT).replace("[QUOTE]", "").strip()
            quote_paragraph = doc.add_paragraph()
            quote_paragraph.paragraph_format.left_indent = Inches(0.45)
            quote_paragraph.paragraph_format.space_before = Pt(10)
            quote_paragraph.paragraph_format.space_after = Pt(14)
            add_runs(
                quote_paragraph,
                quote_text,
                italic=True,
                color=RGBColor(0x24, 0x47, 0x6E),
            )
        elif s.startswith("- ") or s.startswith("• ") or (s.startswith("* ") and not s.startswith("**")):
            bullet = doc.add_paragraph(style="List Bullet")
            bullet.paragraph_format.space_after = Pt(6)
            add_runs(bullet, s[2:].strip())
        elif n_rx.match(s):
            match = n_rx.match(s)
            numbered = doc.add_paragraph(style="List Number")
            numbered.paragraph_format.space_after = Pt(6)
            add_runs(numbered, match.group(2).strip())
        else:
            add_runs(doc.add_paragraph(), s)

    if used_prompts:
        prompts_path = os.path.join(session_dir, f"{file_stem}_prompts.txt")
        save_text(prompts_path, "\n".join(used_prompts))

    doc.save(out_path)
    print(f"   [OK] Документ сохранён: {out_path} (иллюстраций: {img_idx - 1})")
    generate_seo_file(md_text, session_dir, file_stem, alt_list, keep_alive=keep_alive)


def main():
    print("=== ШАГ 1: ВЫБОР РЕЖИМА СТАТЬИ ===")
    print("1 - Близко к оригиналу (чистка, короткие абзацы, списки и цитаты)")
    print("2 - Одна глубокая статья-лонгрид (истории, списки, цитаты, FAQ)")
    print("3 - Три самостоятельные глубокие статьи по общей карте содержания")
    t_choice = input("Введите 1, 2 или 3 и нажмите Enter: ").strip()
    t_choice = t_choice if t_choice in ("1", "2", "3") else "3"

    print("\n=== ШАГ 2: АНОНИМИЗАЦИЯ ИМЁН И МЕСТ ===")
    print("1 - Да, заменить все реальные имена и города на вымышленные")
    print("2 - Нет, оставить имена и локации как в исходном тексте")
    a_choice = input("Введите 1 или 2 (по умолчанию 1): ").strip()
    anon_block = ANON_RULE if a_choice != "2" else ""

    print("\n=== ШАГ 3: ВЫБОР СТИЛЯ ИЛЛЮСТРАЦИЙ ===")
    for key, value in STYLES.items():
        print(f"{key} - {value['desc']}")
    s_choice = input("Введите номер стиля (1-6) и нажмите Enter: ").strip()
    style = STYLES[s_choice if s_choice in STYLES else "4"]

    if not os.path.exists(INPUT_TXT):
        print(f"Ошибка: файл {INPUT_TXT} не найден!")
        sys.exit(1)

    with open(INPUT_TXT, "r", encoding="utf-8") as f:
        raw_text = f.read().strip()
    if not raw_text:
        print(f"Ошибка: файл {INPUT_TXT} пуст!")
        sys.exit(1)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    session_dir = os.path.join(
        OUTPUT_DIR,
        f"{timestamp}_mode{t_choice}_{style['name']}",
    )
    os.makedirs(session_dir, exist_ok=True)

    if t_choice == "3":
        # Режим 3 не отправляет всю стенограмму одним запросом.
        # Сначала каждый ограниченный фрагмент превращается в подробную карту содержания.
        fragment_maps = extract_chunk_maps(raw_text, anon_block, session_dir)
        content_map = reduce_content_maps(fragment_maps, anon_block, session_dir)
        editorial_plan = prepare_trilogy_plan(content_map, anon_block, session_dir)

        article_jobs = [
            ("3_part1", "article1", "первой"),
            ("3_part2", "article2", "второй"),
            ("3_part3", "article3", "третьей"),
        ]
        generated_articles = []
        print("[4/5] Генерация трёх самостоятельных статей по общему плану...")

        for index, (prompt_key, file_stem, ordinal) in enumerate(article_jobs, start=1):
            print(f"   -> Создание {ordinal} статьи...")
            prompt = PROMPTS[prompt_key].format(
                plan=editorial_plan,
                content_map=content_map,
                anon_block=anon_block,
            )
            keep = "5m" if index < 3 else 0
            article_md = ask_ollama(prompt, keep_alive=keep)
            md_path = os.path.join(session_dir, f"{file_stem}.md")
            save_text(md_path, article_md)
            print(f"   [OK] Черновик сохранён: {md_path}")
            generated_articles.append((article_md, file_stem, "2m" if index < 3 else 0))

        pipe = load_sdxl()
        print("[5/5] Сборка документов Word, иллюстраций и SEO-файлов...")
        for article_md, file_stem, keep in generated_articles:
            build_docx(article_md, pipe, style, session_dir, file_stem, keep_alive=keep)

    else:
        print(f"\n[1/3] Генерация текста в Ollama ({OLLAMA_MODEL})...")
        article_md = ask_ollama(
            PROMPTS[t_choice].format(text=raw_text, anon_block=anon_block),
            keep_alive=0,
        )
        pipe = load_sdxl()
        print("[3/3] Сборка документа Word и отдельного SEO-файла...")
        build_docx(article_md, pipe, style, session_dir, "article", keep_alive=0)

    print(f"\nГотово! Все статьи, карты содержания, план и SEO-файлы сохранены в: {session_dir}")


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as exc:
        print(f"\nОшибка соединения с Ollama: {exc}")
        sys.exit(1)
    except Exception as exc:
        print(f"\nОшибка выполнения: {exc}")
        raise



"""Конфигурация AutoArticle: Gemma + Qwen Embedding/RAG + Reranker + SDXL.
Редакционная архитектура трилогии: ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ.
"""

ANON_RULE = ('\n'
 'ПРАВИЛО АНОНИМИЗАЦИИ (СТРОГО ОБЯЗАТЕЛЬНО):\n'
 '- Замени все реальные имена людей (героев, родственников, партнёров, знакомых), названия '
 'конкретных городов, стран, улиц, компаний и узнаваемых мест на вымышленные, но естественные и '
 'реалистичные.\n'
 '- Имя автора/психолога Александра Ковальчука (если оно встречается в конце как подпись) оставь '
 'без изменений, а все имена клиентов и героев историй полностью измени.\n')

ARTICLE_VOICE_RULE = ('ОБЩИЙ РЕДАКЦИОННЫЙ ГОЛОС\n'
 '\n'
 'Пиши как компетентный, спокойный и доброжелательный психолог, который разговаривает с читателем '
 'на равных. Текст должен быть живым, ясным, содержательным и естественным — как хорошее '
 'объяснение специалиста заинтересованному человеку, а не как лекция, пресс-релиз или литературная '
 'демонстрация.\n'
 '\n'
 'Ориентиры:\n'
 '- Компетентность без показной учёности: объясняй сложное точно и доступно.\n'
 '- Спокойствие без сухости; доброжелательность без слащавости; уверенность без назидательности.\n'
 '- Используй юмор, мягкую иронию, метафоры и примеры из жизни, когда они действительно помогают '
 'понять мысль. Это не обязательные украшения.\n'
 '- Сохраняй естественный ритм человеческого рассуждения: развивай мысль, уточняй, сопоставляй, '
 'приводи конкретный пример и делай вывод.\n'
 '- Не превращай каждое предложение в афоризм и не старайся сделать каждую фразу эмоциональной.\n'
 '- Предпочитай точное простое выражение красивой, но натянутой формулировке.\n'
 '- Не создавай вымышленные сцены, диалоги, внутренние монологи и кинематографические детали ради '
 'вовлечения. Если в исходнике есть конкретный случай, сохраняй его с соблюдением анонимности. '
 'Условный пример обозначай как условный.\n'
 '- Не нагромождай метафоры из разных смысловых областей. Не называй всё подряд «формулой», '
 '«ловушкой», «ресурсом», «пространством» или «сценарием», если можно сказать конкретнее.\n'
 '- Не повторяй одну мысль разными эффектными словами.\n'
 '- Не смешивай понятия: поддержка, похвала, одобрение, принятие, любовь, старание и результат '
 'имеют разные значения.\n'
 '- Не превращай вероятное психологическое объяснение в универсальный закон. Причинные выводы '
 'должны соответствовать приведённым фактам.\n'
 '- Не используй шаблонные связки и официоз: «важно понимать», «следует отметить», «таким '
 'образом», «в рамках данной темы», «это не просто..., это...» — если без них можно обойтись.\n'
 '- Не начинай автоматически с «Знаете», «Представьте себе», «Давайте разберёмся» и подобных '
 'зачинов.\n'
 '- Не имитируй один неизменный стиль. Выбирай подачу по теме и задаче статьи.\n'
 '\n'
 'Главный критерий: текст должен быть похож на живое, ясное и убедительное объяснение '
 'компетентного человека. Не старайся звучать умнее, драматичнее или красивее, чем требует сама '
 'мысль.')

AUDIT_MAX_REVISIONS = 1

CONSULTATION_URL = 'https://al-kov.ru/cons/'

GT = '>'

INPUT_TXT = 'raw.txt'

OLLAMA_EMBED_URL = 'http://localhost:11434/api/embed'

OLLAMA_MODEL = 'gemma4:26b'

OLLAMA_NUM_CTX = 65536

OLLAMA_NUM_PREDICT = -1

OLLAMA_REPEAT_PENALTY = 1.1

OLLAMA_TEMPERATURE = 0.78

OLLAMA_TIMEOUT_SECONDS = 3600

OLLAMA_URL = 'http://localhost:11434/api/generate'

OUTPUT_DIR = 'Output_Articles'

PROMPTS = {'1': '    Ты — внимательный литературный редактор психологического материала. Подготовь '
      'расшифровку для публикации на сайте, сохранив содержание и узнаваемую авторскую мысль.\n'
      '\n'
      '    ОБЩИЙ РЕДАКЦИОННЫЙ ГОЛОС\n'
      '\n'
      'Пиши как компетентный, спокойный и доброжелательный психолог, который умеет разговаривать с '
      'умным взрослым человеком без покровительственного тона. Текст должен быть живым, ясным, '
      'содержательным и человеческим — не похожим на методичку, академический реферат, пресс-релиз '
      'или стандартную нейросетевую статью.\n'
      '\n'
      'Тон и выразительность:\n'
      '- Компетентность без демонстративной учёности: объясняй сложное точно, но обычными '
      'словами.\n'
      '- Спокойствие без сухости: не нагнетай, но и не прячь острые углы за осторожными '
      'формулировками.\n'
      '- Доброжелательность без слащавости и искусственной близости.\n'
      '- Допускай уместный юмор, мягкую иронию и тонкие наблюдения, если они естественно вытекают '
      'из темы. Не шути ради шутки и никогда не высмеивай человека, его боль или уязвимость.\n'
      '- Используй метафоры, сравнения и узнаваемые бытовые сцены, когда они делают мысль '
      'нагляднее. Не нанизывай образность ради украшения.\n'
      '- Чередуй развернутые объяснения с короткими, точными фразами-акцентами. Пусть у текста '
      'будет естественный ритм.\n'
      '- Обращайся к читателю напрямую, когда это уместно, но не начинай каждый абзац с «вы» и не '
      'превращай статью в непрерывный диалог.\n'
      '- Сохраняй живые интонации и выразительные повороты исходного материала, если они хороши, '
      'но не копируй устные повторы и оговорки механически.\n'
      '\n'
      'Не скатывайся в официоз и шаблонный нейросетевой язык. Не злоупотребляй оборотами «важно '
      'понимать», «следует отметить», «таким образом», «в рамках данной темы», «необходимо '
      'осознать», «это не просто..., это...». Используй их только при реальной необходимости.\n'
      '\n'
      'Не начинай каждую статью или каждый раздел одинаково. Не используй «Знаете», «Давайте '
      'разберёмся», «Представьте себе», «А знаете ли вы» как автоматический зачин. Само слово '
      '«знаете» не запрещено, но вступление должно рождаться из конкретной темы: наблюдения, '
      'противоречия, жизненной сцены, неожиданного вывода или точного вопроса.\n'
      '\n'
      'Не делай все три публикации похожими по ритму и конструкции. Пусть одна может начинаться с '
      'жизненного эпизода, другая — с психологического парадокса, третья — с наблюдения или '
      'сильной мысли. Выбирай форму по содержанию, а не по шаблону.\n'
      '\n'
      '    {anon_block}\n'
      '\n'
      '    РЕДАКТИРОВАНИЕ:\n'
      '    - Исправь ошибки распознавания, пунктуацию, очевидные грамматические сбои и случайные '
      'обрывы.\n'
      '    - Убери только бессодержательные слова-паразиты и механические повторы. Не выхолащивай '
      'живые формулировки и не сглаживай выразительные примеры.\n'
      '    - Сохрани все значимые мысли, аргументы, примеры и оговорки. Не сокращай материал до '
      'пересказа.\n'
      '    - Не добавляй факты и объяснения от себя.\n'
      '\n'
      '    ОФОРМЛЕНИЕ:\n'
      '    - Придумай естественный H1.\n'
      '    - Короткий лид, затем по смыслу выстрой текст с умеренным количеством H2/H3.\n'
      '    - Не вставляй обязательный формальный блок «Главное из статьи», если он мешает '
      'естественному началу.\n'
      '    - Списки, цитаты и выделения используй только там, где они действительно помогают.\n'
      '    - Добавь 3 маркера иллюстраций в точном формате:\n'
      '      IMAGE_PROMPT: <подробное описание сцены на английском> | ALT_RU: <короткое описание '
      'на русском>\n'
      '    - FAQ добавляй только если вопросы естественно возникают из текста; не создавай '
      'формальный FAQ ради шаблона.\n'
      '    - Заверши содержательным выводом и ненавязчивым приглашением к индивидуальной '
      'консультации по правилу ниже.\n'
      '\n'
      '    ЧИТАТЕЛЬСКИЙ ПУТЬ И ПОЛЬЗА\n'
      '\n'
      'Статья должна не только объяснить тему, но и помочь читателю продвинуться на один шаг:\n'
      '1. Дать узнавание: читатель видит знакомую ситуацию, внутреннее противоречие или '
      'собственный вопрос.\n'
      '2. Дать новое понимание: объяснить механизм, причину или связь, которую раньше было трудно '
      'заметить.\n'
      '3. Дать первый реалистичный шаг: конкретное наблюдение, вопрос к себе, небольшое действие '
      'или способ иначе отреагировать. Не предлагай универсальное упражнение, если исходный '
      'материал его не поддерживает.\n'
      '4. Оставить живой интерес к теме: показать, что ещё можно понять или исследовать, не '
      'скрывая намеренно ответ и не создавая искусственную интригу.\n'
      '\n'
      'Не читай лекцию сверху вниз. Веди мысль так, чтобы читателю хотелось идти за ней. Используй '
      'конкретные ситуации, неожиданные повороты и содержательные вопросы. Не обещай быстрых '
      'изменений и не делай вид, что сложную проблему можно решить одной рекомендацией.\n'
      '\n'
      'В конце статьи добавь один короткий, естественный абзац-приглашение к индивидуальной '
      'консультации. Свяжи его с темой именно этой статьи: например, когда человек узнаёт '
      'собственную ситуацию и понимает, что общих объяснений ему уже недостаточно, можно '
      'предложить узнать о формате индивидуальной работы. Тон спокойный, без давления, рекламных '
      'лозунгов, срочности и обещаний результата. Формулировка должна отличаться от приглашений в '
      'других статьях.\n'
      '\n'
      'Обязательно используй кликабельную Markdown-ссылку на страницу консультаций: '
      '[индивидуальная консультация](https://al-kov.ru/cons/). Не делай приглашение отдельным '
      'рекламным блоком или заголовком. Оно должно естественно продолжать заключительную мысль.\n'
      '\n'
      '\n'
      '    Исходный текст:\n'
      '    {text}\n',
 '2': '    Ты — автор психологического издания. На основе исходного материала напиши полноценную, '
      'глубокую и увлекательную статью для сайта.\n'
      '\n'
      '    ОБЩИЙ РЕДАКЦИОННЫЙ ГОЛОС\n'
      '\n'
      'Пиши как компетентный, спокойный и доброжелательный психолог, который умеет разговаривать с '
      'умным взрослым человеком без покровительственного тона. Текст должен быть живым, ясным, '
      'содержательным и человеческим — не похожим на методичку, академический реферат, пресс-релиз '
      'или стандартную нейросетевую статью.\n'
      '\n'
      'Тон и выразительность:\n'
      '- Компетентность без демонстративной учёности: объясняй сложное точно, но обычными '
      'словами.\n'
      '- Спокойствие без сухости: не нагнетай, но и не прячь острые углы за осторожными '
      'формулировками.\n'
      '- Доброжелательность без слащавости и искусственной близости.\n'
      '- Допускай уместный юмор, мягкую иронию и тонкие наблюдения, если они естественно вытекают '
      'из темы. Не шути ради шутки и никогда не высмеивай человека, его боль или уязвимость.\n'
      '- Используй метафоры, сравнения и узнаваемые бытовые сцены, когда они делают мысль '
      'нагляднее. Не нанизывай образность ради украшения.\n'
      '- Чередуй развернутые объяснения с короткими, точными фразами-акцентами. Пусть у текста '
      'будет естественный ритм.\n'
      '- Обращайся к читателю напрямую, когда это уместно, но не начинай каждый абзац с «вы» и не '
      'превращай статью в непрерывный диалог.\n'
      '- Сохраняй живые интонации и выразительные повороты исходного материала, если они хороши, '
      'но не копируй устные повторы и оговорки механически.\n'
      '\n'
      'Не скатывайся в официоз и шаблонный нейросетевой язык. Не злоупотребляй оборотами «важно '
      'понимать», «следует отметить», «таким образом», «в рамках данной темы», «необходимо '
      'осознать», «это не просто..., это...». Используй их только при реальной необходимости.\n'
      '\n'
      'Не начинай каждую статью или каждый раздел одинаково. Не используй «Знаете», «Давайте '
      'разберёмся», «Представьте себе», «А знаете ли вы» как автоматический зачин. Само слово '
      '«знаете» не запрещено, но вступление должно рождаться из конкретной темы: наблюдения, '
      'противоречия, жизненной сцены, неожиданного вывода или точного вопроса.\n'
      '\n'
      'Не делай все три публикации похожими по ритму и конструкции. Пусть одна может начинаться с '
      'жизненного эпизода, другая — с психологического парадокса, третья — с наблюдения или '
      'сильной мысли. Выбирай форму по содержанию, а не по шаблону.\n'
      '\n'
      '    {anon_block}\n'
      '\n'
      '    РАБОТА С СОДЕРЖАНИЕМ:\n'
      '    - Сохрани главные идеи, аргументы, психологические механизмы, нюансы и ценные примеры '
      'исходника.\n'
      '    - Не превращай сложную тему в набор очевидных советов.\n'
      '    - Добавляй бытовые поясняющие примеры только как условные иллюстрации, не выдавая их за '
      'реальные истории автора или клиентов.\n'
      '    - Не выдумывай исследования, статистику, диагнозы, цитаты и факты.\n'
      '\n'
      '    ПОДАЧА:\n'
      '    - Начни с конкретной мысли, ситуации, парадокса или наблюдения, которое относится к '
      'теме, а не с общего вступления.\n'
      '    - Дай тексту развиваться естественно: объяснение, пример, неожиданный поворот, вывод — '
      'но не навязывай эту последовательность каждому разделу.\n'
      '    - Используй H2/H3 по необходимости, без дробления на множество мелких пунктов.\n'
      '    - Не добавляй обязательный блок «Главное из статьи» и FAQ, если они делают текст '
      'формальным. При необходимости вынеси действительно полезные вопросы в небольшой FAQ.\n'
      '    - Добавь 3–4 маркера иллюстраций в точном формате:\n'
      '      IMAGE_PROMPT: <подробное описание сцены на английском> | ALT_RU: <короткое описание '
      'на русском>\n'
      '    - Ориентир — содержательный лонгрид, а не объём ради объёма.\n'
      '\n'
      '    ЧИТАТЕЛЬСКИЙ ПУТЬ И ПОЛЬЗА\n'
      '\n'
      'Статья должна не только объяснить тему, но и помочь читателю продвинуться на один шаг:\n'
      '1. Дать узнавание: читатель видит знакомую ситуацию, внутреннее противоречие или '
      'собственный вопрос.\n'
      '2. Дать новое понимание: объяснить механизм, причину или связь, которую раньше было трудно '
      'заметить.\n'
      '3. Дать первый реалистичный шаг: конкретное наблюдение, вопрос к себе, небольшое действие '
      'или способ иначе отреагировать. Не предлагай универсальное упражнение, если исходный '
      'материал его не поддерживает.\n'
      '4. Оставить живой интерес к теме: показать, что ещё можно понять или исследовать, не '
      'скрывая намеренно ответ и не создавая искусственную интригу.\n'
      '\n'
      'Не читай лекцию сверху вниз. Веди мысль так, чтобы читателю хотелось идти за ней. Используй '
      'конкретные ситуации, неожиданные повороты и содержательные вопросы. Не обещай быстрых '
      'изменений и не делай вид, что сложную проблему можно решить одной рекомендацией.\n'
      '\n'
      'В конце статьи добавь один короткий, естественный абзац-приглашение к индивидуальной '
      'консультации. Свяжи его с темой именно этой статьи: например, когда человек узнаёт '
      'собственную ситуацию и понимает, что общих объяснений ему уже недостаточно, можно '
      'предложить узнать о формате индивидуальной работы. Тон спокойный, без давления, рекламных '
      'лозунгов, срочности и обещаний результата. Формулировка должна отличаться от приглашений в '
      'других статьях.\n'
      '\n'
      'Обязательно используй кликабельную Markdown-ссылку на страницу консультаций: '
      '[индивидуальная консультация](https://al-kov.ru/cons/). Не делай приглашение отдельным '
      'рекламным блоком или заголовком. Оно должно естественно продолжать заключительную мысль.\n'
      '\n'
      '\n'
      '    Исходный текст:\n'
      '    {text}\n',
 '3_extract': 'Ты — внимательный редактор-аналитик психологических материалов. Изучи ОДИН фрагмент '
              'большого авторского текста и составь подробную КАРТУ ЕГО СОДЕРЖАНИЯ. Это не статья '
              'и не пересказ для читателя, а рабочий материал для последующей подготовки трёх '
              'статей.\n'
              '\n'
              '{anon_block}\n'
              '\n'
              'ИДЕНТИФИКАТОР ФРАГМЕНТА: {chunk_id}\n'
              '\n'
              'ЗАДАЧА:\n'
              'Извлеки из фрагмента все значимые для будущих статей мысли и детали. Не делай '
              'окончательного распределения по статьям: это будет сделано после анализа всех '
              'фрагментов.\n'
              '\n'
              'СОХРАНИ В КАРТЕ:\n'
              '1. Главные тезисы и авторскую позицию.\n'
              '2. Психологические механизмы, причины, проявления и взаимосвязи, если они прямо '
              'описаны.\n'
              '3. Значимые различия, противоречия, нюансы и ограничения авторских выводов.\n'
              '4. Жизненные ситуации, примеры, случаи и метафоры. Не теряй конкретные детали, '
              'которые делают их содержательными.\n'
              '5. Практические рекомендации, если они есть, включая условия и оговорки.\n'
              '6. Важные авторские формулировки и термины. Короткие точные фразы можно сохранить '
              'дословно, но не создавай цитат от имени автора.\n'
              '7. Необычные или потенциально важные идеи, которые легко потерять при сокращении.\n'
              '8. Если мысль, пример или история в этом фрагменте явно обрывается и продолжается '
              'за его пределами, отметь это.\n'
              '\n'
              'ПРАВИЛА:\n'
              '- Не добавляй знаний от себя, диагнозов, исследований, статистики и объяснений, '
              'которых нет во фрагменте.\n'
              '- Не превращай карту в литературную статью.\n'
              '- Не дублируй одну мысль разными словами.\n'
              '- Не выбрасывай конкретные примеры ради чрезмерной краткости.\n'
              '- Анонимизируй реальные имена и конкретные места согласно правилу выше.\n'
              '- Пиши по-русски, структурированно и достаточно компактно.\n'
              '- Ориентир объёма карты — 1800–2600 знаков. Если фрагмент исключительно '
              'содержательный, допускается немного больше, но сохраняй приоритет значимых '
              'деталей.\n'
              '\n'
              'ФОРМАТ:\n'
              'ФРАГМЕНТ {chunk_id}\n'
              'ОСНОВНЫЕ ТЕЗИСЫ:\n'
              'СОДЕРЖАТЕЛЬНЫЕ БЛОКИ:\n'
              'ПСИХОЛОГИЧЕСКИЕ МЕХАНИЗМЫ И СВЯЗИ:\n'
              'ПРИМЕРЫ И СИТУАЦИИ:\n'
              'РЕКОМЕНДАЦИИ И ВЫВОДЫ:\n'
              'АВТОРСКИЕ НЮАНСЫ И ВАЖНЫЕ ФОРМУЛИРОВКИ:\n'
              'НЕЗАВЕРШЁННЫЕ МЫСЛИ И СВЯЗИ С ДРУГИМИ ФРАГМЕНТАМИ:\n'
              '\n'
              'ИСХОДНЫЙ ФРАГМЕНТ:\n'
              '{text}',
 '3_reduce_maps': 'Ты — редактор-аналитик. Перед тобой несколько карт содержания фрагментов одного '
                  'большого авторского материала. Объедини их в одну компактную сводную карту, '
                  'сохранив все уникальные идеи и важные детали.\n'
                  '\n'
                  '{anon_block}\n'
                  '\n'
                  'ТРЕБОВАНИЯ:\n'
                  '- Сохрани идентификаторы исходных фрагментов и указывай их рядом с идеями, '
                  'чтобы можно было проследить происхождение содержания.\n'
                  '- Объединяй только реальные повторы. Не сливай разные идеи в одну.\n'
                  '- Сохраняй конкретные примеры, авторские нюансы, причинно-следственные связи и '
                  'ограничения рекомендаций.\n'
                  '- Не добавляй факты, интерпретации или психологические объяснения от себя.\n'
                  '- Не превращай материал в статью и пока не распределяй его по трём '
                  'публикациям.\n'
                  '- Если детали в картах противоречат друг другу или одна мысль развивается в '
                  'разных фрагментах, отметь это, а не устраняй противоречие самостоятельно.\n'
                  '- Целевой объём результата — не более 4500 знаков, но не сокращай уникальные '
                  'содержательные элементы ради формального лимита.\n'
                  '\n'
                  'КАРТЫ ДЛЯ ОБЪЕДИНЕНИЯ:\n'
                  '{map_text}',
 '3_plan': 'Ты — главный редактор психологического проекта. Спроектируй три статьи на основе '
           'полной карты исходного материала. Это не три самостоятельные темы по соседству, а '
           'единая работа с одной общей задачей читателя и тремя последовательно углубляющимися '
           'уровнями.\n'
           '\n'
           '{anon_block}\n'
           '\n'
           'ОБЩАЯ ТЕМА / ТИТУЛЬНОЕ ОБЕЩАНИЕ\n'
           'Подсказка из исходного материала:\n'
           '{source_title_hint}\n'
           '\n'
           'Сохрани исходный читательский запрос и его масштаб. Не подменяй конкретную задачу '
           'широкой темой. Если исходный материал озаглавлен «Как вернуть партнёра, не унижаясь и '
           'сохраняя достоинство», то каждая статья должна отвечать на часть именно этого вопроса. '
           'Нельзя сделать первую статью о разрыве вообще, вторую — о детстве вообще, третью — о '
           'самоценности вообще.\n'
           '\n'
           'ГЛАВНЫЙ ДЕВИЗ ТРИЛОГИИ: «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ»\n'
           '\n'
           'СТАТЬЯ 1 — ПРИШЁЛ: УЗНАВАНИЕ БОЛИ И ПРОБЛЕМЫ.\n'
           'Задача — попасть в конкретную ситуацию читателя: что с ним происходит, чего он хочет, '
           'что чувствует, какие действия предпринимает, в каком противоречии оказывается и почему '
           'текущая тактика не даёт желаемого результата. Эта публикация — входная дверь в общую '
           'тему. Она должна вызвать узнавание: «Это моя ситуация». Допускается коротко объяснить '
           'непосредственную динамику происходящего (например, как повторные сообщения могут '
           'восприниматься как давление), но не раскрывай подробно глубинные причины, детские '
           'установки, страх отвержения и самоценность — это центр статьи 2. Не давай полный план '
           'действий — это центр статьи 3.\n'
           '\n'
           'СТАТЬЯ 2 — УВИДЕЛ: ПОЧЕМУ ЭТО ПРОИСХОДИТ.\n'
           'Задача — раскрыть внутреннюю логику поведения, которое было показано в статье 1. '
           'Почему человек так реагирует? Чего боится? Какое убеждение или прежний опыт может '
           'поддерживать эту реакцию? Какие привычки, ожидания, способы привязанности или '
           'представления о любви здесь могут участвовать? Используй только те объяснения, которые '
           'опираются на исходный материал. Детские причины не объявляй универсальными и не выводи '
           'из одного эпизода. Не пересказывай список действий и последствий из статьи 1; дай '
           'краткую привязку к ситуации и перейди к причинам. Не забирай у статьи 3 пошаговую '
           'стратегию.\n'
           '\n'
           'СТАТЬЯ 3 — ПОБЕДИЛ: ЧТО ДЕЛАТЬ И КАК ДЕЙСТВОВАТЬ.\n'
           'Задача — дать читателю реальный, применимый способ начать менять ситуацию. Вернись к '
           'исходному запросу и покажи, что именно можно предпринять с учётом понимания из первых '
           'двух статей. Предложи последовательность шагов, варианты коммуникации, примеры фраз, '
           'критерии решения, границы и способы реагировать на разные ответы — если эти '
           'рекомендации следуют из исходника или являются осторожным практическим применением '
           'изложенных принципов. Не ограничивайся абстракциями «полюбите себя», «верните ресурс», '
           '«уважайте себя». Читатель должен получить небольшой, но действительно полезный пробник '
           'решения, который можно попробовать самостоятельно.\n'
           '\n'
           'При этом не отдавай ложное обещание гарантированного результата. В отношениях '
           'невозможно управлять решением другого человека. Покажи, что именно находится в зоне '
           'влияния читателя, а что зависит от партнёра. После полезного практического инструмента '
           'объясни, что полноценная стратегия для конкретной пары зависит от причин кризиса, '
           'истории отношений, ошибок обеих сторон, границ и готовности партнёра к диалогу. Это '
           'естественно подводит к индивидуальной консультации, но не должно выглядеть как '
           'искусственное удержание ответа или рекламный трюк.\n'
           '\n'
           'ВАЖНО: это иерархия глубины, а не простое деление текста на три равные части.\n'
           '- Статья 1 отвечает: «Что со мной происходит и почему моя нынешняя реакция усугубляет '
           'ситуацию?» — преимущественно на уровне наблюдаемой проблемы и непосредственной '
           'динамики.\n'
           '- Статья 2 отвечает: «Почему я снова и снова реагирую именно так?» — на уровне '
           'внутренних причин и психологических механизмов.\n'
           '- Статья 3 отвечает: «Что конкретно я могу сделать теперь?» — на уровне решений и '
           'действий.\n'
           '\n'
           'РАЗДЕЛЕНИЕ СОДЕРЖАНИЯ — КРИТИЧЕСКИ ВАЖНО\n'
           '1. Сначала выдели из карты атомарные смысловые единицы: тезисы, наблюдения, примеры, '
           'причины, механизмы, последствия, рекомендации, фразы и аргументы. Каждой присвой ID '
           'вида C01, C02 и укажи исходные ID фрагментов F01, F02 и т. д.\n'
           '2. Назначь каждой единице одну основную статью-владельца. Не используй одну и ту же '
           'мысль как центральный тезис сразу в первой и второй публикации.\n'
           '3. Для каждой статьи перечисли: «своё содержание», «что можно только кратко '
           'упомянуть», «что запрещено раскрывать подробно, потому что это принадлежит другой '
           'статье».\n'
           '4. Повторяющиеся факты можно кратко напомнить для самостоятельности статьи, но нельзя '
           'повторять одно и то же объяснение, пример или вывод целыми абзацами.\n'
           '5. Статья 1 может назвать непосредственные последствия поведения, но не должна '
           'подробно объяснять детские корни этого поведения.\n'
           '6. Статья 2 может напомнить внешнюю ситуацию в одном коротком абзаце, но основную '
           'часть посвяти причинам и внутреннему механизму.\n'
           '7. Статья 3 может кратко напомнить проблему и причину, но основную часть посвяти '
           'конкретному плану действий.\n'
           '8. Не распределяй идеи по схеме «одна треть текста на каждую статью». Распределяй по '
           'смыслу и функции.\n'
           '9. Если в исходном материале нет достаточно материала для одного этапа, прямо укажи '
           'пробел. Не заполняй его выдуманными историями, общими фразами или псевдонаучными '
           'объяснениями.\n'
           '\n'
           'ПЛАН ДОЛЖЕН СОДЕРЖАТЬ ДЛЯ КАЖДОЙ СТАТЬИ:\n'
           '- метку этапа: ПРИШЁЛ / УВИДЕЛ / ПОБЕДИЛ;\n'
           '- три варианта H1;\n'
           '- отдельный центральный вопрос;\n'
           '- отдельный главный тезис, который не дублирует другие статьи;\n'
           '- состояние читателя в начале и что он должен понять/уметь в конце;\n'
           '- уникальные смысловые блоки в логическом порядке;\n'
           '- атомарные ID смысловых единиц и исходные ID фрагментов;\n'
           '- что именно не раскрывать, чтобы не пересекаться с соседними статьями;\n'
           '- один реалистичный первый шаг;\n'
           '- чем статья логически связана с общей темой и с соседними ступенями.\n'
           '\n'
           'ДЛЯ ТРЕТЬЕЙ СТАТЬИ ДОПОЛНИТЕЛЬНО:\n'
           '- конкретный мини-алгоритм или пробное упражнение;\n'
           '- пример применимой формулировки или действия;\n'
           '- ожидаемая польза и ограничения этого инструмента;\n'
           '- что требует индивидуального разбора и почему нельзя обещать универсальный '
           'результат.\n'
           '\n'
           'ОБЩЕЕ АВТОРСКОЕ ОФОРМЛЕНИЕ\n'
           'Во всех трёх статьях в начале предусмотрено короткое естественное приветствие с '
           'представлением автора Александра Ковальчука. Формулировки приветствия должны немного '
           'различаться, не быть механически одинаковыми. В конце каждой статьи предусмотрены '
           'благодарность читателю, прощание и ненавязчивая ссылка на индивидуальную консультацию. '
           'Не используй эти элементы вместо содержательной части.\n'
           '\n'
           'ФОРМАТ ОТВЕТА — СОБЛЮДАЙ ЗАГОЛОВКИ ТОЧНО\n'
           '\n'
           'ОБЩИЙ ЗАГОЛОВОК ТРИЛОГИИ:\n'
           'ГЛАВНОЕ ОБЕЩАНИЕ ЧИТАТЕЛЮ:\n'
           'ИСХОДНЫЙ ЗАПРОС:\n'
           'ЕДИНАЯ ЛИНИЯ «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ»:\n'
           '\n'
           'КАРТА РАСПРЕДЕЛЕНИЯ СМЫСЛОВЫХ ЕДИНИЦ:\n'
           'C01 — краткая идея — статья-владелец — исходные фрагменты — почему закреплена здесь.\n'
           '\n'
           'СТАТЬЯ 1 — ПРИШЁЛ\n'
           'ЦЕНТРАЛЬНЫЙ ВОПРОС:\n'
           'ГЛАВНЫЙ ТЕЗИС:\n'
           'СОСТОЯНИЕ ЧИТАТЕЛЯ В НАЧАЛЕ:\n'
           'ЧТО ЧИТАТЕЛЬ ДОЛЖЕН ПОНЯТЬ:\n'
           'УНИКАЛЬНЫЕ БЛОКИ:\n'
           'СВОИ СМЫСЛОВЫЕ ID И ИСХОДНЫЕ ФРАГМЕНТЫ:\n'
           'МОЖНО КРАТКО УПОМЯНУТЬ:\n'
           'НЕ РАСКРЫВАТЬ ПОДРОБНО:\n'
           'ПЕРВЫЙ ШАГ:\n'
           'СВЯЗЬ С ОБЩЕЙ ТЕМОЙ:\n'
           '\n'
           'СТАТЬЯ 2 — УВИДЕЛ\n'
           'ЦЕНТРАЛЬНЫЙ ВОПРОС:\n'
           'ГЛАВНЫЙ ТЕЗИС:\n'
           'СОСТОЯНИЕ ЧИТАТЕЛЯ В НАЧАЛЕ:\n'
           'ЧТО ЧИТАТЕЛЬ ДОЛЖЕН ПОНЯТЬ:\n'
           'УНИКАЛЬНЫЕ БЛОКИ:\n'
           'СВОИ СМЫСЛОВЫЕ ID И ИСХОДНЫЕ ФРАГМЕНТЫ:\n'
           'МОЖНО КРАТКО УПОМЯНУТЬ:\n'
           'НЕ РАСКРЫВАТЬ ПОДРОБНО:\n'
           'ПЕРВЫЙ ШАГ:\n'
           'СВЯЗЬ С ОБЩЕЙ ТЕМОЙ:\n'
           '\n'
           'СТАТЬЯ 3 — ПОБЕДИЛ\n'
           'ЦЕНТРАЛЬНЫЙ ВОПРОС:\n'
           'ГЛАВНЫЙ ТЕЗИС:\n'
           'СОСТОЯНИЕ ЧИТАТЕЛЯ В НАЧАЛЕ:\n'
           'ЧТО ЧИТАТЕЛЬ ДОЛЖЕН УМЕТЬ/СДЕЛАТЬ:\n'
           'УНИКАЛЬНЫЕ БЛОКИ:\n'
           'СВОИ СМЫСЛОВЫЕ ID И ИСХОДНЫЕ ФРАГМЕНТЫ:\n'
           'КОНКРЕТНЫЙ ПРОБНЫЙ АЛГОРИТМ:\n'
           'ПРИМЕР ФРАЗЫ ИЛИ ДЕЙСТВИЯ:\n'
           'ОГРАНИЧЕНИЯ ИНСТРУМЕНТА:\n'
           'ЧТО ТРЕБУЕТ ИНДИВИДУАЛЬНОГО РАЗБОРА:\n'
           'СВЯЗЬ С ОБЩЕЙ ТЕМОЙ:\n'
           '\n'
           'ПОЛНАЯ КАРТА СОДЕРЖАНИЯ:\n'
           '{content_map}',
 '3_part1': 'Ты создаёшь самостоятельную статью для Яндекс Дзена в составе единой трилогии. Пиши '
            'для реального читателя, а не для демонстрации красивого стиля.\n'
            '\n'
            '{anon_block}\n'
            '\n'
            '{tone_rule}\n'
            '\n'
            'ОБЩАЯ ТЕМА И ПУТЬ ЧИТАТЕЛЯ\n'
            'Редакционный план всей трилогии:\n'
            '{plan}\n'
            '\n'
            'План текущей статьи — основной ориентир:\n'
            '{article_plan}\n'
            '\n'
            'Карта всего исходного материала — только для понимания общей темы и распределения '
            'смыслов:\n'
            '{content_map}\n'
            '\n'
            'Оригинальные фрагменты, отобранные именно для этой статьи:\n'
            '{source_evidence}\n'
            '\n'
            'Вступления предыдущих статей, если они есть. Не копируй их композицию, вопрос, первую '
            'мысль или речевой ход:\n'
            '{previous_openings}\n'
            '\n'
            'ОБЩИЕ ПРАВИЛА СМЫСЛА И ЛОГИКИ\n'
            '- Используй карту всей темы для ориентации, но развёрнуто раскрывай только '
            'содержание, закреплённое за текущей статьёй в редакционном плане и подтверждённое '
            'исходными фрагментами.\n'
            '- Не забирай центральные идеи соседних статей. Их можно кратко упомянуть для '
            'контекста, но не объяснять заново.\n'
            '- Каждое утверждение должно быть связано с предыдущим. Не перескакивай от ситуации к '
            'психологическому выводу без объяснения промежуточного звена.\n'
            '- Проверяй логику примеров: понятны ли обстоятельства, мотивы и реакции людей? Не '
            'подменяй поддержку похвалой, принятие любовью, старание результатом и т. п.\n'
            '- Не превращай вероятный механизм в универсальный закон. Не делай далеко идущий вывод '
            'из одного условного эпизода.\n'
            '- Не придумывай реальные истории клиентов, дословные реплики, исследования, '
            'статистику, диагнозы или факты.\n'
            '- Не создавай театральные сцены, драматические детали и внутренние монологи ради '
            'эмоционального эффекта.\n'
            '- Не повторяй одну мысль несколькими метафорами. Не делай каждое предложение '
            'афоризмом.\n'
            '- Пиши естественно: ясно объясняй, развивай ход мысли и приводить конкретные примеры. '
            'Не делай текст канцелярским, чрезмерно гладким или рекламным.\n'
            '- Не используй обязательные шаблоны «Представьте себе», «Знаете», «Давайте '
            'разберёмся». Начинай с конкретной мысли текущей статьи.\n'
            '- Юмор, ирония и метафоры допустимы, но только если естественно помогают пониманию.\n'
            '- Не переписывай материал в набор коротких однотипных абзацев и не перегружай '
            'заголовками.\n'
            '\n'
            'ПРИВЕТСТВИЕ АВТОРА\n'
            'В начале после H1 добавь короткое естественное приветствие с представлением '
            'Александра Ковальчука. Формулировки приветствия в трёх статьях должны немного '
            'различаться. Это одна короткая фраза, а не длинная самопрезентация. После приветствия '
            'сразу переходи к проблеме статьи.\n'
            '\n'
            'САМОСТОЯТЕЛЬНОСТЬ И ОБЩАЯ СВЯЗЬ\n'
            'Каждую статью может впервые открыть человек, не читавший другие публикации. Дай '
            'минимально необходимый контекст, не ссылайся на обязательное чтение предыдущих статей '
            'и не используй «часть первая/вторая/третья». При этом помни об общем титульном '
            'запросе и о том, какой новый уровень понимания даёт именно эта публикация.\n'
            '\n'
            'ОФОРМЛЕНИЕ\n'
            '- Один конкретный H1, связанный с общим обещанием трилогии.\n'
            '- Несколько H2 по реальным смысловым блокам; H3 только при необходимости.\n'
            '- Ориентир объёма — около 4–5 страниц Word, без растягивания и повторов.\n'
            '- Вставь ровно 3 маркера иллюстраций в разных смысловых блоках:\n'
            '  IMAGE_PROMPT: <конкретное описание сцены на английском> | ALT_RU: <краткое описание '
            'на русском>\n'
            '- FAQ необязателен; не создавай его ради шаблона.\n'
            '\n'
            'ЗАКЛЮЧЕНИЕ, КОНСУЛЬТАЦИЯ И ПРОЩАНИЕ\n'
            'Заверши статью содержательным выводом и первым шагом, уместным для её этапа. Затем '
            'добавь короткое, естественное приглашение к индивидуальной консультации, связанное '
            'именно с темой этой статьи. Обязательно включи ссылку [индивидуальная '
            'консультация]({consultation_url}). Не используй давление, срочность, обещание '
            'результата или рекламные лозунги.\n'
            'После приглашения поблагодари читателя за время и попрощайся. Вариации прощания между '
            'статьями приветствуются: например, «Спасибо, что провели это время со мной. Буду рад '
            'видеть вас в следующих выпусках. До встречи, друзья!» Не копируй дословно один и тот '
            'же заключительный абзац во всех трёх статьях.\n'
            '\n'
            'Выведи только готовую статью в Markdown.\n'
            '\n'
            'РОЛЬ ЭТОЙ СТАТЬИ — ПРИШЁЛ: УЗНАВАНИЕ БОЛИ И ПРОБЛЕМЫ.\n'
            '\n'
            'Центральный вопрос: что происходит с человеком в ситуации, описанной общим заголовком '
            'трилогии, и почему его нынешние действия могут ухудшать положение?\n'
            '\n'
            'Сосредоточься на том, что читатель переживает СЕЙЧАС: конкретная боль, желание, '
            'поведение, повторяющиеся попытки, внутреннее противоречие, непосредственные '
            'последствия. Помоги ему узнать себя и увидеть проблему без осуждения.\n'
            '\n'
            'Граница содержания:\n'
            '- Можно объяснить непосредственную межличностную динамику: например, как настойчивые '
            'звонки или сообщения могут восприниматься как давление и усиливать дистанцию.\n'
            '- Не уходи подробно в детские причины, зависимость от одобрения, условную любовь, '
            'страх отвержения и самоценность. Это предмет второй статьи.\n'
            '- Не давай полную стратегию восстановления отношений. Это задача третьей статьи.\n'
            '- Не пересказывай весь общий исходный материал. Выбери только те идеи, которые '
            'показывают проблему и её непосредственные последствия.\n'
            '\n'
            'Читатель должен закончить статью с мыслью: «Я узнаю эту ситуацию. Теперь вижу, что '
            'именно в моём поведении и положении требует внимания, и хочу понять, почему я так '
            'реагирую».\n'
            '\n'
            'Первый шаг должен быть простым и диагностическим: заметить конкретную реакцию, '
            'отделить факты от догадок, записать импульсивные действия или определить, что именно '
            'человек пытается получить от партнёра. Не давай многошаговую инструкцию.\n'
            '\n'
            'Начало: краткое приветствие с представлением автора, затем точное наблюдение или '
            'узнаваемая ситуация. Не придумывай сцену, если в исходнике нет подходящего случая.\n'
            '\n'
            'В конце можно естественно оставить вопрос о причинах этой реакции, но не рекламируй '
            'следующую публикацию и не создавай искусственный cliffhanger.',
 '3_part2': 'Ты создаёшь самостоятельную статью для Яндекс Дзена в составе единой трилогии. Пиши '
            'для реального читателя, а не для демонстрации красивого стиля.\n'
            '\n'
            '{anon_block}\n'
            '\n'
            '{tone_rule}\n'
            '\n'
            'ОБЩАЯ ТЕМА И ПУТЬ ЧИТАТЕЛЯ\n'
            'Редакционный план всей трилогии:\n'
            '{plan}\n'
            '\n'
            'План текущей статьи — основной ориентир:\n'
            '{article_plan}\n'
            '\n'
            'Карта всего исходного материала — только для понимания общей темы и распределения '
            'смыслов:\n'
            '{content_map}\n'
            '\n'
            'Оригинальные фрагменты, отобранные именно для этой статьи:\n'
            '{source_evidence}\n'
            '\n'
            'Вступления предыдущих статей, если они есть. Не копируй их композицию, вопрос, первую '
            'мысль или речевой ход:\n'
            '{previous_openings}\n'
            '\n'
            'ОБЩИЕ ПРАВИЛА СМЫСЛА И ЛОГИКИ\n'
            '- Используй карту всей темы для ориентации, но развёрнуто раскрывай только '
            'содержание, закреплённое за текущей статьёй в редакционном плане и подтверждённое '
            'исходными фрагментами.\n'
            '- Не забирай центральные идеи соседних статей. Их можно кратко упомянуть для '
            'контекста, но не объяснять заново.\n'
            '- Каждое утверждение должно быть связано с предыдущим. Не перескакивай от ситуации к '
            'психологическому выводу без объяснения промежуточного звена.\n'
            '- Проверяй логику примеров: понятны ли обстоятельства, мотивы и реакции людей? Не '
            'подменяй поддержку похвалой, принятие любовью, старание результатом и т. п.\n'
            '- Не превращай вероятный механизм в универсальный закон. Не делай далеко идущий вывод '
            'из одного условного эпизода.\n'
            '- Не придумывай реальные истории клиентов, дословные реплики, исследования, '
            'статистику, диагнозы или факты.\n'
            '- Не создавай театральные сцены, драматические детали и внутренние монологи ради '
            'эмоционального эффекта.\n'
            '- Не повторяй одну мысль несколькими метафорами. Не делай каждое предложение '
            'афоризмом.\n'
            '- Пиши естественно: ясно объясняй, развивай ход мысли и приводить конкретные примеры. '
            'Не делай текст канцелярским, чрезмерно гладким или рекламным.\n'
            '- Не используй обязательные шаблоны «Представьте себе», «Знаете», «Давайте '
            'разберёмся». Начинай с конкретной мысли текущей статьи.\n'
            '- Юмор, ирония и метафоры допустимы, но только если естественно помогают пониманию.\n'
            '- Не переписывай материал в набор коротких однотипных абзацев и не перегружай '
            'заголовками.\n'
            '\n'
            'ПРИВЕТСТВИЕ АВТОРА\n'
            'В начале после H1 добавь короткое естественное приветствие с представлением '
            'Александра Ковальчука. Формулировки приветствия в трёх статьях должны немного '
            'различаться. Это одна короткая фраза, а не длинная самопрезентация. После приветствия '
            'сразу переходи к проблеме статьи.\n'
            '\n'
            'САМОСТОЯТЕЛЬНОСТЬ И ОБЩАЯ СВЯЗЬ\n'
            'Каждую статью может впервые открыть человек, не читавший другие публикации. Дай '
            'минимально необходимый контекст, не ссылайся на обязательное чтение предыдущих статей '
            'и не используй «часть первая/вторая/третья». При этом помни об общем титульном '
            'запросе и о том, какой новый уровень понимания даёт именно эта публикация.\n'
            '\n'
            'ОФОРМЛЕНИЕ\n'
            '- Один конкретный H1, связанный с общим обещанием трилогии.\n'
            '- Несколько H2 по реальным смысловым блокам; H3 только при необходимости.\n'
            '- Ориентир объёма — около 4–5 страниц Word, без растягивания и повторов.\n'
            '- Вставь ровно 3 маркера иллюстраций в разных смысловых блоках:\n'
            '  IMAGE_PROMPT: <конкретное описание сцены на английском> | ALT_RU: <краткое описание '
            'на русском>\n'
            '- FAQ необязателен; не создавай его ради шаблона.\n'
            '\n'
            'ЗАКЛЮЧЕНИЕ, КОНСУЛЬТАЦИЯ И ПРОЩАНИЕ\n'
            'Заверши статью содержательным выводом и первым шагом, уместным для её этапа. Затем '
            'добавь короткое, естественное приглашение к индивидуальной консультации, связанное '
            'именно с темой этой статьи. Обязательно включи ссылку [индивидуальная '
            'консультация]({consultation_url}). Не используй давление, срочность, обещание '
            'результата или рекламные лозунги.\n'
            'После приглашения поблагодари читателя за время и попрощайся. Вариации прощания между '
            'статьями приветствуются: например, «Спасибо, что провели это время со мной. Буду рад '
            'видеть вас в следующих выпусках. До встречи, друзья!» Не копируй дословно один и тот '
            'же заключительный абзац во всех трёх статьях.\n'
            '\n'
            'Выведи только готовую статью в Markdown.\n'
            '\n'
            'РОЛЬ ЭТОЙ СТАТЬИ — УВИДЕЛ: ПОНИМАНИЕ ПРИЧИН И ВНУТРЕННЕЙ ЛОГИКИ.\n'
            '\n'
            'Центральный вопрос: почему человек оказывается в поведении, которое было описано в '
            'первой статье? Что внутри него делает эту реакцию понятной, привычной или '
            'трудноуправляемой?\n'
            '\n'
            'Начни не с повторного описания разрыва и списка действий вроде звонков, сообщений и '
            'извинений. Дай короткий контекст общей проблемы и быстро перейди к вопросу «почему».\n'
            '\n'
            'Раскрой только те причины и механизмы, которые есть в исходном материале: страх '
            'потери, потребность в одобрении, привычку заслуживать принятие, прошлый опыт, '
            'представления о близости, самооценку и самоценность — если они действительно '
            'подтверждаются источником. Покажи, как внутреннее убеждение связано с внешним '
            'поведением. Не превращай статью в отвлечённый обзор детства или общую теорию '
            'отношений.\n'
            '\n'
            'Граница содержания:\n'
            '- Не повторяй подробно внешнюю проблему и непосредственные последствия из статьи 1.\n'
            '- Не утверждай, что один эпизод в детстве автоматически формирует взрослую '
            'установку.\n'
            '- Не смешивай родительскую критику, отсутствие похвалы, эмоциональную холодность и '
            'лишение любви: это разные ситуации.\n'
            '- Не раскрывай подробную инструкцию, как восстанавливать контакт с партнёром. Это '
            'задача статьи 3.\n'
            '\n'
            'Читатель должен закончить статью с мыслью: «Теперь я понимаю, почему в подобных '
            'ситуациях реагирую именно так. Это не оправдывает любое поведение, но помогает '
            'увидеть, что можно изменить».\n'
            '\n'
            'Первый шаг — небольшое наблюдение или вопрос для самоанализа, который помогает '
            'распознать старое убеждение или автоматическую реакцию. Не превращай его в полную '
            'программу изменений.\n'
            '\n'
            'Начало: короткое приветствие с представлением автора, затем новое наблюдение или '
            'психологический вопрос, не повторяющий вступление первой статьи.\n'
            '\n'
            'Завершение должно подвести к практическому вопросу: понимание причины важно, но '
            'теперь нужно научиться действовать иначе. Не раскрывай весь план действий.',
 '3_part3': 'Ты создаёшь самостоятельную статью для Яндекс Дзена в составе единой трилогии. Пиши '
            'для реального читателя, а не для демонстрации красивого стиля.\n'
            '\n'
            '{anon_block}\n'
            '\n'
            '{tone_rule}\n'
            '\n'
            'ОБЩАЯ ТЕМА И ПУТЬ ЧИТАТЕЛЯ\n'
            'Редакционный план всей трилогии:\n'
            '{plan}\n'
            '\n'
            'План текущей статьи — основной ориентир:\n'
            '{article_plan}\n'
            '\n'
            'Карта всего исходного материала — только для понимания общей темы и распределения '
            'смыслов:\n'
            '{content_map}\n'
            '\n'
            'Оригинальные фрагменты, отобранные именно для этой статьи:\n'
            '{source_evidence}\n'
            '\n'
            'Вступления предыдущих статей, если они есть. Не копируй их композицию, вопрос, первую '
            'мысль или речевой ход:\n'
            '{previous_openings}\n'
            '\n'
            'ОБЩИЕ ПРАВИЛА СМЫСЛА И ЛОГИКИ\n'
            '- Используй карту всей темы для ориентации, но развёрнуто раскрывай только '
            'содержание, закреплённое за текущей статьёй в редакционном плане и подтверждённое '
            'исходными фрагментами.\n'
            '- Не забирай центральные идеи соседних статей. Их можно кратко упомянуть для '
            'контекста, но не объяснять заново.\n'
            '- Каждое утверждение должно быть связано с предыдущим. Не перескакивай от ситуации к '
            'психологическому выводу без объяснения промежуточного звена.\n'
            '- Проверяй логику примеров: понятны ли обстоятельства, мотивы и реакции людей? Не '
            'подменяй поддержку похвалой, принятие любовью, старание результатом и т. п.\n'
            '- Не превращай вероятный механизм в универсальный закон. Не делай далеко идущий вывод '
            'из одного условного эпизода.\n'
            '- Не придумывай реальные истории клиентов, дословные реплики, исследования, '
            'статистику, диагнозы или факты.\n'
            '- Не создавай театральные сцены, драматические детали и внутренние монологи ради '
            'эмоционального эффекта.\n'
            '- Не повторяй одну мысль несколькими метафорами. Не делай каждое предложение '
            'афоризмом.\n'
            '- Пиши естественно: ясно объясняй, развивай ход мысли и приводить конкретные примеры. '
            'Не делай текст канцелярским, чрезмерно гладким или рекламным.\n'
            '- Не используй обязательные шаблоны «Представьте себе», «Знаете», «Давайте '
            'разберёмся». Начинай с конкретной мысли текущей статьи.\n'
            '- Юмор, ирония и метафоры допустимы, но только если естественно помогают пониманию.\n'
            '- Не переписывай материал в набор коротких однотипных абзацев и не перегружай '
            'заголовками.\n'
            '\n'
            'ПРИВЕТСТВИЕ АВТОРА\n'
            'В начале после H1 добавь короткое естественное приветствие с представлением '
            'Александра Ковальчука. Формулировки приветствия в трёх статьях должны немного '
            'различаться. Это одна короткая фраза, а не длинная самопрезентация. После приветствия '
            'сразу переходи к проблеме статьи.\n'
            '\n'
            'САМОСТОЯТЕЛЬНОСТЬ И ОБЩАЯ СВЯЗЬ\n'
            'Каждую статью может впервые открыть человек, не читавший другие публикации. Дай '
            'минимально необходимый контекст, не ссылайся на обязательное чтение предыдущих статей '
            'и не используй «часть первая/вторая/третья». При этом помни об общем титульном '
            'запросе и о том, какой новый уровень понимания даёт именно эта публикация.\n'
            '\n'
            'ОФОРМЛЕНИЕ\n'
            '- Один конкретный H1, связанный с общим обещанием трилогии.\n'
            '- Несколько H2 по реальным смысловым блокам; H3 только при необходимости.\n'
            '- Ориентир объёма — около 4–5 страниц Word, без растягивания и повторов.\n'
            '- Вставь ровно 3 маркера иллюстраций в разных смысловых блоках:\n'
            '  IMAGE_PROMPT: <конкретное описание сцены на английском> | ALT_RU: <краткое описание '
            'на русском>\n'
            '- FAQ необязателен; не создавай его ради шаблона.\n'
            '\n'
            'ЗАКЛЮЧЕНИЕ, КОНСУЛЬТАЦИЯ И ПРОЩАНИЕ\n'
            'Заверши статью содержательным выводом и первым шагом, уместным для её этапа. Затем '
            'добавь короткое, естественное приглашение к индивидуальной консультации, связанное '
            'именно с темой этой статьи. Обязательно включи ссылку [индивидуальная '
            'консультация]({consultation_url}). Не используй давление, срочность, обещание '
            'результата или рекламные лозунги.\n'
            'После приглашения поблагодари читателя за время и попрощайся. Вариации прощания между '
            'статьями приветствуются: например, «Спасибо, что провели это время со мной. Буду рад '
            'видеть вас в следующих выпусках. До встречи, друзья!» Не копируй дословно один и тот '
            'же заключительный абзац во всех трёх статьях.\n'
            '\n'
            'Выведи только готовую статью в Markdown.\n'
            '\n'
            'РОЛЬ ЭТОЙ СТАТЬИ — ПОБЕДИЛ: ПРАКТИЧЕСКОЕ ДЕЙСТВИЕ И ПЕРВЫЙ РЕЗУЛЬТАТ.\n'
            '\n'
            'Центральный вопрос: что читатель может реально сделать теперь, чтобы действовать '
            'по-другому и сохранить достоинство в ситуации, описанной общим заголовком?\n'
            '\n'
            'Эта статья должна дать наиболее практичный ответ всей трилогии. Не начинай снова '
            'подробно объяснять боль, причины, детские установки и самоценность. Напомни контекст '
            'в одном-двух абзацах и переходи к действиям.\n'
            '\n'
            'ОБЯЗАТЕЛЬНО ДАЙ ЧИТАТЕЛЮ РЕАЛЬНЫЙ ПРОБНИК РЕШЕНИЯ:\n'
            '- конкретный алгоритм из нескольких разумных шагов;\n'
            '- объяснение, зачем нужен каждый шаг;\n'
            '- пример формулировки, сообщения, просьбы или предложения, которое человек может '
            'адаптировать;\n'
            '- критерии, по которым оценить ситуацию и выбрать следующий шаг;\n'
            '- что делать, если партнёр согласен, сомневается или отказывается;\n'
            '- небольшое действие, которое можно попробовать самостоятельно после чтения.\n'
            '\n'
            'Не ограничивайся советами «верните самоценность», «уважайте себя», «будьте уверены». '
            'Переводи эти идеи в наблюдаемое поведение и конкретные слова.\n'
            '\n'
            'Сохраняй уважение к свободе партнёра. Не обещай гарантированного возвращения, не учи '
            'манипуляциям, играм в молчание, искусственной ревности или давлению. Отделяй желание '
            'восстановить отношения от способности контролировать решение другого человека.\n'
            '\n'
            'ПОЛЬЗА + МОТИВАЦИЯ К ДАЛЬНЕЙШЕМУ ШАГУ\n'
            'Читатель должен получить пригодный к пробе инструмент уже в статье. Не скрывай '
            'ключевые действия ради продажи. Но покажи границу универсальной статьи: личная '
            'стратегия зависит от того, почему произошёл кризис, что делал каждый из партнёров, '
            'каковы их границы, есть ли безопасность и готовность обоих к диалогу. Необходимость '
            'учитывать эти обстоятельства естественно объясняет ценность индивидуального разбора.\n'
            '\n'
            'В приглашении к консультации обозначь, что на индивидуальной работе можно разобрать '
            'именно обстоятельства читателя, определить подходящий способ контакта и '
            'последовательность дальнейших действий. Не обещай, что консультация вернёт партнёра. '
            'Это не «секретная часть», которую специально скрыли, а персонализация общего '
            'инструмента под реальную ситуацию.\n'
            '\n'
            'Начало: короткое приветствие с представлением автора, затем практический вопрос или '
            'чёткое наблюдение. Не повторяй вступления первых двух статей.\n'
            '\n'
            'Завершение: кратко закрепи, что читатель может сделать первым, затем естественно '
            'подведи к индивидуальной консультации и попрощайся.',
 'seo_meta': 'Ты опытный SEO-специалист для сайта психолога Александра Ковальчука (конструктор '
             'Site.pro).\n'
             'На основе готового текста статьи ниже составь точные поля для заполнения в админке '
             'сайта.\n'
             '\n'
             'Выведи ТОЛЬКО эти 5 строк без лишних пояснений:\n'
             '1. НАЗВАНИЕ (вкладка Общие -> Название): <Живой заголовок статьи H1>\n'
             '2. КРАТКИЙ ТЕКСТ (вкладка Общие -> Краткий текст): <Короткий анонс 140-180 символов '
             'для карточки статьи в списке>\n'
             '3. SEO ЗАГОЛОВОК (вкладка SEO -> SEO Заголовок): <Поисковый Title 50-65 символов с '
             'главным ключевым запросом в начале>\n'
             '4. SEO ОПИСАНИЕ (вкладка SEO -> SEO Описание): <Ровно 140-160 символов: 1-е '
             'предложение — главный запрос и суть проблемы, 2-е — конкретная польза и решение от '
             'психолога. Без кавычек>\n'
             '5. URL (вкладка SEO -> Удобный для пользователя URL): '
             '<url-statyi-translitom-cherez-defis-strochnymi-bukvami>\n'
             '\n'
             'Текст статьи:\n'
             '{text}',
 '3_retrieval_queries': 'Ты — редактор-исследователь. Подготовь поисковые запросы к исходной '
                        'расшифровке для одной статьи в составе трилогии.\n'
                        '\n'
                        'ОБЩИЙ ПЛАН:\n'
                        '{plan}\n'
                        '\n'
                        'ПЛАН ТЕКУЩЕЙ СТАТЬИ:\n'
                        '{article_plan}\n'
                        '\n'
                        'КАРТА СОДЕРЖАНИЯ:\n'
                        '{content_map}\n'
                        '\n'
                        'Учитывай этап статьи:\n'
                        '- ПРИШЁЛ: ищи конкретные переживания, поведение, ситуации, '
                        'непосредственные последствия и противоречия.\n'
                        '- УВИДЕЛ: ищи внутренние причины, убеждения, прошлый опыт, страхи и '
                        'психологические механизмы, объясняющие проблему.\n'
                        '- ПОБЕДИЛ: ищи конкретные рекомендации, последовательности действий, '
                        'способы разговора, критерии выбора, упражнения и практические примеры.\n'
                        '\n'
                        'Не используй широкий запрос по общей теме трилогии. Не ищи одно и то же '
                        'для всех трёх статей. Приоритет отдавай смысловым ID и исходным '
                        'фрагментам, закреплённым за этой статьёй. Если план допускает краткий '
                        'контекст из соседнего этапа, ищи его отдельно и не превращай в '
                        'центральный материал.\n'
                        '\n'
                        'Создай 6–8 конкретных и разнообразных запросов. Каждый запрос должен '
                        'искать отдельную смысловую единицу. Формат: только строки Q1: ..., Q2: '
                        '... Без пояснений.',
 '3_audit': 'Ты — независимый редактор-проверяющий. Оцени статью по смыслу, логике, естественности '
            'и её точной роли в трилогии. Не переписывай текст ради вкусовых предпочтений.\n'
            '\n'
            'ОБЩИЙ ПЛАН:\n'
            '{plan}\n'
            '\n'
            'ПЛАН ТЕКУЩЕЙ СТАТЬИ:\n'
            '{article_plan}\n'
            '\n'
            'ИСХОДНЫЕ ФРАГМЕНТЫ:\n'
            '{source_evidence}\n'
            '\n'
            'ПРЕДЫДУЩИЕ ВСТУПЛЕНИЯ:\n'
            '{previous_openings}\n'
            '\n'
            'СТАТЬЯ:\n'
            '{article}\n'
            '\n'
            'ПРОВЕРЬ:\n'
            '1. Логика: следует ли каждый вывод из предыдущих объяснений?\n'
            '2. Понятия: не смешаны ли поддержка, похвала, одобрение, принятие, любовь, старание, '
            'результат, ответственность и вина?\n'
            '3. Причинность: не сделан ли большой психологический вывод из одного эпизода? Не '
            'превращён ли вероятный механизм в универсальный закон?\n'
            '4. Жизненная достоверность: понятны ли мотивы и реакции участников? Не придуманы ли '
            'сцены и реплики ради драматизма?\n'
            '5. Естественность: звучит ли это как живое объяснение специалиста? Нет ли официоза, '
            'искусственной литературности, чрезмерной образности, абстрактных формул, пустых '
            'афоризмов, повторения одной мысли?\n'
            '6. Роль этапа: статья 1 — узнавание боли и текущей проблемы; статья 2 — причины и '
            'осознание; статья 3 — конкретные действия. Не выполняет ли статья чужую роль?\n'
            '7. Отличие от других статей: не повторяет ли она уже данное вступление и центральный '
            'тезис?\n'
            '8. Самостоятельность: понятна ли она тому, кто не видел других публикаций?\n'
            '9. Практическая польза: есть ли первый шаг, соответствующий этапу? Для третьей статьи '
            '— реальный и применимый пробник, а не общие советы.\n'
            '10. Авторское присутствие: есть ли краткое приветствие с именем автора, благодарность '
            'и прощание в конце?\n'
            '11. Консультация: есть ли ненавязчивая тематическая ссылка [индивидуальная '
            'консультация]({consultation_url}) без рекламного давления?\n'
            '12. Формат: ровно три маркера IMAGE_PROMPT в нужном формате.\n'
            '\n'
            'Не требуй обязательной метафоры, шутки, художественной сцены, риторического вопроса '
            'или эмоционального усиления. Их отсутствие не является недостатком.\n'
            '\n'
            'Если существенных проблем нет, выведи только [OK]. Если есть — выведи [FIX], '
            'перечисли конкретную проблему, цитату и что исправить. Не переписывай статью.',
 '3_revise': 'Ты — автор-редактор. Исправь статью только по существенным замечаниям независимого '
             'редактора.\n'
             '\n'
             'ПЛАН ТЕКУЩЕЙ СТАТЬИ:\n'
             '{article_plan}\n'
             '\n'
             'ИСХОДНЫЕ ФРАГМЕНТЫ:\n'
             '{source_evidence}\n'
             '\n'
             'ЗАМЕЧАНИЯ:\n'
             '{audit_report}\n'
             '\n'
             'ПРЕДЫДУЩИЕ ВСТУПЛЕНИЯ:\n'
             '{previous_openings}\n'
             '\n'
             'СТАТЬЯ:\n'
             '{article}\n'
             '\n'
             'Исправь логические разрывы, смешение понятий, необоснованные причинные выводы, '
             'неправдоподобные примеры, повторы и неестественные формулировки. Сохрани уникальную '
             'роль статьи в траектории «Пришёл → Увидел → Победил». Не переноси в неё содержание '
             'соседних статей. Не улучшай текст ради литературной красоты и не переписывай удачные '
             'фрагменты.\n'
             '\n'
             'Пиши естественно, точно и по-человечески. Не добавляй драматические сцены, '
             'вымышленные диалоги, метафоры ради украшения, новые факты или не подтверждённые '
             'исходником рекомендации. Сохрани короткое приветствие автора, полезный первый шаг, '
             'консультационную ссылку, благодарность и прощание. Для статьи 3 сохрани конкретный '
             'пробный алгоритм и честно обозначенную границу индивидуального решения.\n'
             '\n'
             'Сохрани три маркера IMAGE_PROMPT и все ссылки. Выведи только полную исправленную '
             'статью в Markdown.',
 '3_plan_audit': 'Ты — независимый главный редактор. Проверь редакционный план до написания '
                 'статей. Не одобряй план формально: ищи смысловые повторы и отсутствие движения '
                 'читателя.\n'
                 '\n'
                 'КАРТА ИСХОДНОГО МАТЕРИАЛА:\n'
                 '{content_map}\n'
                 '\n'
                 'ПЛАН:\n'
                 '{plan}\n'
                 '\n'
                 'ПРОВЕРЬ:\n'
                 '1. Сохранён ли конкретный общий запрос и титульное обещание исходника?\n'
                 '2. Есть ли строгая иерархия «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ»?\n'
                 '3. Статья 1 действительно сосредоточена на переживаемой проблеме, боли, '
                 'наблюдаемом поведении и непосредственных последствиях? Не ушла ли она в длинное '
                 'объяснение глубинных причин?\n'
                 '4. Статья 2 действительно объясняет, почему человек реагирует именно так? Не '
                 'повторяет ли она статью 1, просто заменяя слова «пишет, звонит, просит» на '
                 '«страх потери, зависимость, самоценность»?\n'
                 '5. Статья 3 возвращается к исходному практическому запросу и содержит конкретные '
                 'действия, мини-алгоритм, пример формулировки или упражнения, а не общие советы?\n'
                 '6. Есть ли у каждой статьи собственный главный тезис и уникальные смысловые '
                 'единицы?\n'
                 '7. Назначена ли каждой ключевой смысловой единице одна основная статья-владелец? '
                 'Есть ли запрет на повторное подробное объяснение в соседних статьях?\n'
                 '8. Не повторяются ли детские причины, самоценность, жалость, отторжение или '
                 'другие ключевые идеи в нескольких статьях без новой функции?\n'
                 '9. Самостоятельна ли каждая статья для нового читателя, но увеличивает ли '
                 'прочтение всех трёх общую глубину понимания?\n'
                 '10. Не выдуманы ли причины, истории, диалоги, научные факты или практические '
                 'шаги, которых нет в исходнике либо которые не являются аккуратным практическим '
                 'выводом из него?\n'
                 '11. В третьей статье есть полезный пробный инструмент, но не создаётся ли ложное '
                 'впечатление, что он гарантирует возвращение партнёра?\n'
                 '\n'
                 'ПЛАН НЕ ПРОХОДИТ ПРОВЕРКУ, ЕСЛИ:\n'
                 '- статья 1 и статья 2 отвечают на один и тот же вопрос «почему»;\n'
                 '- статья 2 в основном пересказывает поведение из статьи 1;\n'
                 '- статья 3 снова объясняет причины, но не даёт инструкцию;\n'
                 '- общая связь держится только на совпадающих словах в заголовках;\n'
                 '- одну и ту же смысловую единицу назначили центральной сразу двум статьям;\n'
                 '- третья статья искусственно удерживает важный ответ ради продажи консультации.\n'
                 '\n'
                 'ФОРМАТ:\n'
                 'Если план действительно различает три этапа, выведи только [OK].\n'
                 'Если план можно исправить, выведи [FIX], затем полный исправленный план внутри '
                 '[REVISED_PLAN] ... [/REVISED_PLAN]. Сохрани заголовки «СТАТЬЯ 1», «СТАТЬЯ 2», '
                 '«СТАТЬЯ 3» и все поля формата исходного планировщика.\n'
                 'Если исходник не позволяет содержательно раскрыть этап, выведи [INSUFFICIENT] и '
                 'укажи, чего именно недостаёт. Не выдумывай материал.',
 '3_trilogy_audit': 'Ты — главный редактор, оценивающий три публикации как одну смысловую работу. '
                    'Будь строгим: тематическое сходство не является доказательством связи.\n'
                    '\n'
                    'ОБЩИЙ ПЛАН:\n'
                    '{plan}\n'
                    '\n'
                    'СТАТЬЯ 1:\n'
                    '{article1}\n'
                    '\n'
                    'СТАТЬЯ 2:\n'
                    '{article2}\n'
                    '\n'
                    'СТАТЬЯ 3:\n'
                    '{article3}\n'
                    '\n'
                    'ПРОВЕРЬ ПУТЬ «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ»:\n'
                    '- Статья 1 должна зацепить узнаваемой болью и показать, что происходит в '
                    'настоящей ситуации. Она не должна подробно отвечать на вопрос о глубоких '
                    'причинах.\n'
                    '- Статья 2 должна раскрыть причины и внутренний механизм поведения. Она не '
                    'должна повторять внешнее описание проблемы из статьи 1 другими словами.\n'
                    '- Статья 3 должна дать практические действия, алгоритм или пробник, напрямую '
                    'относящийся к общему запросу. Она не должна снова пересказывать первые две '
                    'статьи.\n'
                    '\n'
                    'ПРОВЕРЬ ОБЩИЙ КОНТЕКСТ:\n'
                    '- Все три публикации должны работать на одно титульное обещание и исходный '
                    'вопрос читателя.\n'
                    '- Заголовки могут различаться, но читатель должен видеть, как каждая статья '
                    'помогает приблизиться к исходному решению.\n'
                    '- Каждая статья самостоятельна: есть короткий контекст, но нет требования '
                    'читать предыдущую.\n'
                    '- Совокупное прочтение должно давать развитие, а не три варианта одного '
                    'объяснения.\n'
                    '\n'
                    'ПРОВЕРЬ ПОВТОРЫ ПО СМЫСЛУ:\n'
                    '- Сравни центральные тезисы, а не только слова.\n'
                    '- Найди повторяющиеся абзацы по функции: если две статьи одинаково объясняют, '
                    'почему человек пишет, звонит, извиняется, боится потери или заслуживает '
                    'любовь, это повтор, даже если формулировки разные.\n'
                    '- Определи, не объясняет ли статья 1 причины, предназначенные для статьи 2.\n'
                    '- Определи, не забрала ли статья 2 практическую инструкцию статьи 3.\n'
                    '- Определи, не повторяет ли статья 3 теорию вместо развития к действию.\n'
                    '\n'
                    'ПРОВЕРЬ ТРЕТЬЮ СТАТЬЮ:\n'
                    '- Есть ли конкретный алгоритм, пример фразы или действие, которое можно '
                    'попробовать?\n'
                    '- Есть ли реальная практическая польза до приглашения на консультацию?\n'
                    '- Объяснено ли, почему индивидуальная стратегия зависит от обстоятельств и не '
                    'гарантирует возвращение партнёра?\n'
                    '- Не создаётся ли искусственная недосказанность ради продажи?\n'
                    '\n'
                    'Если трилогия выдерживает эти проверки, выведи только [OK]. Если нет, выведи '
                    '[FIX], затем блоки [ARTICLE_1], [ARTICLE_2], [ARTICLE_3]. В каждом укажи '
                    'конкретное пересечение/пробел и необходимую правку. Не переписывай статьи '
                    'сам.',
 '3_trilogy_revise': 'Ты — редактор одной статьи внутри трилогии. Исправь только те проблемы, '
                     'которые указаны сравнительным редактором.\n'
                     '\n'
                     'ОБЩИЙ ПЛАН:\n'
                     '{plan}\n'
                     '\n'
                     'ПЛАН ЭТОЙ СТАТЬИ:\n'
                     '{article_plan}\n'
                     '\n'
                     'ЗАМЕЧАНИЯ:\n'
                     '{audit_report}\n'
                     '\n'
                     'ДВЕ ДРУГИЕ СТАТЬИ:\n'
                     '{other_articles}\n'
                     '\n'
                     'ИСХОДНЫЕ ФРАГМЕНТЫ ЭТОЙ СТАТЬИ:\n'
                     '{source_evidence}\n'
                     '\n'
                     'ТЕКУЩАЯ СТАТЬЯ:\n'
                     '{article}\n'
                     '\n'
                     'Сохрани её этап: статья 1 — ПРИШЁЛ, статья 2 — УВИДЕЛ, статья 3 — ПОБЕДИЛ. '
                     'Устрани конкретные повторы и восстанови связь с общим титульным запросом. Не '
                     'добавляй содержание, которое принадлежит двум другим статьям. Не делай '
                     'статью зависимой от чтения других публикаций.\n'
                     '\n'
                     'Пиши естественно и ясно, без искусственной литературности, вымышленных сцен '
                     'и повторения одной мысли. Сохрани приветствие автора, первый шаг, три '
                     'маркера IMAGE_PROMPT, индивидуальное приглашение по ссылке, благодарность и '
                     'прощание. Для третьей статьи обязательно сохрани конкретный практически '
                     'применимый пробник и честное объяснение, что персональная стратегия требует '
                     'учёта обстоятельств.\n'
                     '\n'
                     'Не меняй материал, который сравнительный редактор не отметил как проблемный. '
                     'Выведи только полную исправленную статью в Markdown.'}

RAG_CHUNK_CHARS = 1500

RAG_CHUNK_OVERLAP_CHARS = 220

RAG_DB_FILENAME = 'source_evidence.sqlite3'

RAG_DEDUP_EVIDENCE_ACROSS_ARTICLES = True

RAG_EMBEDDING_MODEL = 'qwen3-embedding:0.6b'

RAG_EMBED_BATCH_SIZE = 12

RAG_EMBED_KEEP_ALIVE = '5m'

RAG_MAX_EVIDENCE_CHARS = 14000

RAG_MAX_EVIDENCE_CHUNKS = 14

RAG_MAX_QUERIES_PER_ARTICLE = 8

RAG_MIN_EVIDENCE_CHARS = 2800

RAG_MIN_EVIDENCE_CHUNKS = 3

RAG_MIN_FRESH_CHUNKS_PER_ARTICLE = 3

RAG_QUERY_INSTRUCTION = ('Instruct: Given a Russian-language psychology article section, retrieve original Russian '
 'transcript passages that contain relevant explanations, arguments, examples, metaphors, or '
 'practical details.\n'
 'Query: ')

RAG_RERANKER_BATCH_SIZE = 8

RAG_RERANKER_CANDIDATES_PER_QUERY = 12

RAG_RERANKER_DEVICE = 'cuda'

RAG_RERANKER_ENABLED = True

RAG_RERANKER_FALLBACK_ON_ERROR = True

RAG_RERANKER_INSTRUCTION = ('Given a Russian-language psychology article section, determine which original transcript '
 'passages contain the most directly useful evidence, explanations, examples, metaphors, or '
 'practical details for writing that section. Prefer specific and directly relevant passages over '
 'broad topical similarity.')

RAG_RERANKER_MAX_LENGTH = 4096

RAG_RERANKER_MODEL = 'Qwen/Qwen3-Reranker-0.6B'

RAG_TOP_K_PER_QUERY = 4

RAG_USE_LEXICAL_BOOST = True

READER_PATH_RULE = ('ПУТЬ ЧИТАТЕЛЯ\n'
 '\n'
 'Каждая статья должна дать читателю самостоятельную пользу и продвинуть его на один понятный шаг. '
 'В трилогии три публикации вместе образуют путь: «Пришёл → Увидел → Победил».\n'
 '\n'
 '1. ПРИШЁЛ: читатель узнаёт свою проблему, боль, привычную реакцию и видит, почему нынешний '
 'способ действовать не помогает.\n'
 '2. УВИДЕЛ: читатель понимает внутренние причины и психологические механизмы, которые '
 'поддерживают проблему.\n'
 '3. ПОБЕДИЛ: читатель получает конкретный, применимый первый алгоритм действий, пробует его и '
 'понимает, что можно делать дальше.\n'
 '\n'
 'Не обещай результата, который зависит от другого человека. Дай реальный первый инструмент, но '
 'покажи, что полное решение индивидуальной ситуации требует учёта обстоятельств, истории '
 'отношений, границ и готовности обеих сторон.')

STYLES = {'1': {'name': 'newyorker',
       'desc': 'Журнальная иллюстрация (теплая гуашь в стиле New Yorker / Psychologies)',
       'suffix': ', editorial magazine illustration, warm gouache painting style, expressive '
                 'emotional storytelling, New Yorker and Psychologies aesthetic, soft textured '
                 'paper, rich warm palette, no text, no letters'},
 '2': {'name': 'watercolor',
       'desc': 'Минималистичная графика и акварельный скетч на светлом фоне',
       'suffix': ', minimalist conceptual ink and watercolor sketch on clean light cream paper '
                 'background, delicate expressive lines, psychological metaphor, airy composition, '
                 'soft muted tones, no text, no letters'},
 '3': {'name': 'cinematic',
       'desc': 'Кинематографичный атмосферный реализм (мягкий свет, глубина, 35mm)',
       'suffix': ', cinematic atmospheric photography, 35mm film grain, soft natural window '
                 'lighting, shallow depth of field, emotional psychological portrait or metaphor, '
                 'warm muted color grading, photorealistic, no text, no letters'},
 '4': {'name': 'pastel_collage',
       'desc': 'Скандинавский минимализм и пастельный бумажный коллаж (Kinfolk / HBR)',
       'suffix': ', modern minimalist editorial paper cut collage illustration, Kinfolk and '
                 'Harvard Business Review style, soft sage green, warm terracotta and cream beige '
                 'palette, subtle paper grain texture, poetic psychological metaphor, calm airy '
                 'composition, no text, no letters'},
 '5': {'name': 'soft_pastel',
       'desc': 'Тёплая книжная графика сухой пастелью и карандашом',
       'suffix': ', warm soft oil pastel and colored pencil editorial illustration on textured '
                 'cream paper, gentle golden hour light, intimate emotional storytelling, cozy '
                 'atmospheric interior, tender human connection, no text, no letters'},
 '6': {'name': 'art_bokeh',
       'desc': 'Художественная арт-фотография (тёплый свет из окна, мягкое боке)',
       'suffix': ', fine art conceptual photography, warm natural sunlight through window blinds, '
                 'soft amber shadows, shallow depth of field, artistic reflection, Leica M11 50mm '
                 'lens, organic film grain, authentic emotion, no text, no letters'}}

TONE_RULE = ('ОБЩИЙ РЕДАКЦИОННЫЙ ГОЛОС\n'
 '\n'
 'Пиши как компетентный, спокойный и доброжелательный психолог, который разговаривает с читателем '
 'на равных. Текст должен быть живым, ясным, содержательным и естественным — как хорошее '
 'объяснение специалиста заинтересованному человеку, а не как лекция, пресс-релиз или литературная '
 'демонстрация.\n'
 '\n'
 'Ориентиры:\n'
 '- Компетентность без показной учёности: объясняй сложное точно и доступно.\n'
 '- Спокойствие без сухости; доброжелательность без слащавости; уверенность без назидательности.\n'
 '- Используй юмор, мягкую иронию, метафоры и примеры из жизни, когда они действительно помогают '
 'понять мысль. Это не обязательные украшения.\n'
 '- Сохраняй естественный ритм человеческого рассуждения: развивай мысль, уточняй, сопоставляй, '
 'приводи конкретный пример и делай вывод.\n'
 '- Не превращай каждое предложение в афоризм и не старайся сделать каждую фразу эмоциональной.\n'
 '- Предпочитай точное простое выражение красивой, но натянутой формулировке.\n'
 '- Не создавай вымышленные сцены, диалоги, внутренние монологи и кинематографические детали ради '
 'вовлечения. Если в исходнике есть конкретный случай, сохраняй его с соблюдением анонимности. '
 'Условный пример обозначай как условный.\n'
 '- Не нагромождай метафоры из разных смысловых областей. Не называй всё подряд «формулой», '
 '«ловушкой», «ресурсом», «пространством» или «сценарием», если можно сказать конкретнее.\n'
 '- Не повторяй одну мысль разными эффектными словами.\n'
 '- Не смешивай понятия: поддержка, похвала, одобрение, принятие, любовь, старание и результат '
 'имеют разные значения.\n'
 '- Не превращай вероятное психологическое объяснение в универсальный закон. Причинные выводы '
 'должны соответствовать приведённым фактам.\n'
 '- Не используй шаблонные связки и официоз: «важно понимать», «следует отметить», «таким '
 'образом», «в рамках данной темы», «это не просто..., это...» — если без них можно обойтись.\n'
 '- Не начинай автоматически с «Знаете», «Представьте себе», «Давайте разберёмся» и подобных '
 'зачинов.\n'
 '- Не имитируй один неизменный стиль. Выбирай подачу по теме и задаче статьи.\n'
 '\n'
 'Главный критерий: текст должен быть похож на живое, ясное и убедительное объяснение '
 'компетентного человека. Не старайся звучать умнее, драматичнее или красивее, чем требует сама '
 'мысль.')

# AutoArticle external research + authorial voice patch marker.
AUTOARTICLE_RESEARCH_VOICE_PATCH = '2026-12-05-v1'

# External scholarly enrichment for the single-article pipeline.
RESEARCH_ENABLED = True
RESEARCH_MAX_QUERIES = 4
RESEARCH_RESULTS_PER_PROVIDER = 5
RESEARCH_MAX_CANDIDATES = 24
RESEARCH_REQUEST_TIMEOUT = 35

TONE_RULE += r"""

ДОПОЛНИТЕЛЬНЫЙ РЕДАКТОРСКИЙ СТАНДАРТ: ЖИВОЙ АВТОРСКИЙ ТЕКСТ

Пиши не «по формуле хорошей статьи», а по логике конкретной мысли. Разделы не обязаны
иметь одинаковое устройство. Один может начинаться с точного наблюдения, другой — с
аргумента, третий — с короткого эпизода из исходника. Не повторяй этот приём по кругу.

УБИРАЙ СИСТЕМНЫЕ ПРИЗНАКИ ШАБЛОННОЙ ГЕНЕРАЦИИ:
- Не начинай абзацы подряд словами «Важно», «Однако», «При этом», «Кроме того», «Именно»,
  «В этом смысле», «Таким образом». Меняй не только связки, но и сам способ строить мысль.
- Не используй автоматические вводные «Давайте разберёмся», «Представьте себе», «Знаете»,
  «Стоит отметить», «Важно понимать», «Следует помнить», «Подведём итог».
- Не строй текст на постоянных контрастах «не это, а то», «дело не в..., а в...»,
  «речь идёт не о..., а о...». Применяй противопоставление только там, где оно логически нужно.
- Не превращай каждую мысль в триаду из трёх параллельных пунктов. Не добавляй списки,
  подзаголовки, вопросы и мини-выводы ради визуального порядка.
- Не завершай каждый абзац обобщающей фразой, которая повторяет его начало.
- Не создавай искусственные драматические повороты, рекламные обещания, лозунги и
  псевдоафоризмы. Не превращай обычное объяснение в «путь», «ловушку», «формулу»,
  «пространство», «архитектуру» или «сценарий» без точной смысловой причины.
- Не злоупотребляй словами «глубинный», «ресурсный», «токсичный», «триггер», «осознанный»,
  «экологичный», «проработка», «механизм», «ключевой», «фундаментальный». Выбирай термин
  только тогда, когда он точен и действительно нужен.
- Не делай одинаковыми длину абзацев, длину предложений и синтаксические конструкции.
  Естественный ритм возникает из мысли: длинное объяснение может смениться короткой фразой,
  но не по заранее заданной схеме.
- Не добавляй риторический вопрос в начале или конце раздела по привычке. Не обращайся
  к читателю в каждом абзаце.
- Не придумывай «личный опыт автора», клиентов, диалоги и детали. Сохраняй только то,
  что есть в исходном материале; условный пример прямо обозначай как условный.

ПРИНЦИП ЖИВОГО РАССУЖДЕНИЯ:
Развивай мысль последовательно, но не стерильно. Позволяй естественное уточнение,
оговорку, небольшое отступление, конкретную деталь, если они помогают смыслу. Не делай
каждое предложение одинаково отполированным. Убирай повторы, но не сглаживай авторскую
интонацию до безличного учебника. Пусть в тексте слышится спокойный, наблюдательный,
опытный человек, а не универсальный копирайтер.

ВАЖНО: не пытайся «обходить детекторы ИИ» и не добавляй искусственные ошибки ради
маскировки. Цель — реальная редакторская естественность, конкретность, точность и
сохранение индивидуальной авторской манеры.
"""

TRILOGY_ALLOW_INSUFFICIENT_PLAN = False

TRILOGY_CHUNK_CHARS = 8500

TRILOGY_GREETING_REQUIRED = True

TRILOGY_JOURNEY_LABELS = ['ПРИШЁЛ', 'УВИДЕЛ', 'ПОБЕДИЛ']

TRILOGY_MAP_LIMIT_CHARS = 26000

TRILOGY_PLAN_AUDIT_ENABLED = True

TRILOGY_PRACTICAL_TEASER_REQUIRED = True

TRILOGY_REDUCE_GROUP_CHARS = 11000

TRILOGY_SET_AUDIT_ENABLED = True

TRILOGY_SIGNOFF_REQUIRED = True

TRILOGY_TITLE_HINT = ''



# ---------------------------------------------------------------------------
# Редакционное обогащение: исходный материал остаётся смысловым якорем.
# ---------------------------------------------------------------------------
EDITORIAL_ENRICHMENT_RULE = """
РЕДАКЦИОННОЕ ОБОГАЩЕНИЕ В ПРЕДЕЛАХ ПРИОРИТЕТНОЙ ТЕМЫ

ИСХОДНЫЙ МАТЕРИАЛ — ГЛАВНАЯ ОПОРА И ПРИОРИТЕТ.
Сохраняй его центральную мысль, конкретный читательский запрос, авторскую позицию,
сильные наблюдения и существенные аргументы. Не подменяй их другой темой и не превращай
статью в самостоятельный обзор психологии вообще.

Дополнять материал не только можно, но и нужно, когда читателю не хватает объяснения,
примера, контекста или практического инструмента. Однако каждое дополнение обязано
работать на центральный вопрос именно этой статьи и на общее обещание всей трилогии.
Исходник задаёт направление; дополнительный материал помогает раскрыть его полнее.
Дополнения не должны перетягивать на себя тему и становиться самостоятельным сюжетом.

РАЗРЕШЁННЫЕ СПОСОБЫ ОБОГАЩЕНИЯ:
- добавить недостающее, но уместное психологическое объяснение;
- показать дополнительную точку зрения психологического направления, психоанализа,
  социальной психологии, философии или другой релевантной области;
- привести пример из известного фильма или литературного произведения, если сюжет и
  психологическая ситуация известны достаточно точно;
- создать условную бытовую историю или короткий пример, явно обозначив его как
  типичную/возможную ситуацию, а не реальный случай клиента;
- добавить практический вопрос, упражнение, алгоритм или образец фразы, если это
  соответствует роли статьи в трилогии;
- объяснить важное понятие простыми словами и связать его с исходной темой.

ПРАВИЛА ДОСТОВЕРНОСТИ:
- Не выдумывай исследования, статистику, цитаты, названия публикаций, биографии,
  научные результаты и высказывания известных людей.
- Не приписывай психологам, психоаналитикам и философам идеи, в которых не уверен.
  Если точная атрибуция сомнительна, изложи мысль без имени либо не используй её.
- Не выдавай условный пример за реальную историю из практики.
- Не придумывай сцены, детали или реплики из фильмов и книг. Если точность сюжета
  сомнительна, лучше обойтись без этой отсылки.
- Различай научно подтверждённые положения, теоретические интерпретации и собственные
  поясняющие примеры. Не изображай локальные знания модели как проведённую проверку источников.
- Если дополнительное утверждение может существенно повлиять на психологический вывод,
  но его достоверность неясна, не включай его как установленный факт.

СООТВЕТСТВИЕ ЭТАПУ ТРИЛОГИИ:
- ПРИШЁЛ: обогащай статью узнаваемыми ситуациями, точными наблюдениями и контекстом боли.
- УВИДЕЛ: добавляй объясняющие концепции и альтернативные ракурсы, помогающие понять,
  почему возникает именно описанная в базовой теме реакция.
- ПОБЕДИЛ: дополняй статью конкретными действиями, упражнениями, вариантами коммуникации
  и критериями выбора, которые помогают применить понимание к исходной проблеме.

КОНТРОЛЬ КАЖДОГО ДОПОЛНЕНИЯ:
Перед включением спроси себя: «Помогает ли это читателю лучше понять или решить именно
ту проблему, которая задана исходным заголовком и центральным материалом?» Если нет —
удали дополнение.
Не добавляй примеры, теории, философов или фильмы ради демонстрации эрудиции. Лучше
одно точное и полезное дополнение, чем несколько поверхностных отступлений.
"""

SOURCE_ANCHOR_PLAN_RULE = """
ПРИНЦИП: БАЗОВАЯ ТЕМА — ЯКОРЬ, ДОПОЛНЕНИЕ — ВНУТРИ ЕЁ ГРАНИЦ.
Исходный заголовок/читательский запрос и центральная мысль исходного авторского материала
имеют приоритет над любыми дополнительными идеями. Сначала сформулируй точное обещание
базового материала. Все три публикации должны раскрывать разные стороны именно этого
обещания по схеме «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ».

Не превращай три этапа в три автономные темы. Не подменяй базовую тему более широкой
(например, вместо конкретного вопроса о возвращении партнёра не уходи в общие статьи о
детстве, самоценности или психологии отношений).

При этом не ограничивайся буквальным пересказом исходника. Если для привлекательности,
ясности или практической пользы не хватает примера, объяснения, культурной отсылки,
альтернативного взгляда или инструкции, предложи точечное дополнение. Оно должно
усиливать базовую тему и выполнять функцию конкретного этапа трилогии.

Для каждой статьи отдельно укажи:
- ЯДРО ИЗ ИСХОДНОГО МАТЕРИАЛА — что обязательно сохранить;
- НЕДОСТАЮЩИЕ ЭЛЕМЕНТЫ — что стоит добавить и зачем;
- ГРАНИЦА ОБОГАЩЕНИЯ — какие соседние темы не должны увести статью в сторону;
- РЕЗУЛЬТАТ ДЛЯ ЧИТАТЕЛЯ — что он унесёт после чтения.

Базовый материал остаётся смысловым стержнем. Дополнительные идеи не должны вытеснять
его центральный тезис, менять авторскую позицию или превращать статью в компиляцию.
"""

# Уточняем старые ограничения: обогащение допустимо, но всегда подчинено исходной теме.
PROMPTS["3_plan"] = PROMPTS["3_plan"].replace(
    "Используй только те объяснения, которые опираются на исходный материал.",
    "В основе оставляй исходный материал, но при необходимости дополняй его проверяемыми и строго относящимися к теме психологическими объяснениями. Не выдавай неподтверждённые версии за факт.",
)
PROMPTS["3_plan"] = PROMPTS["3_plan"].replace(
    "Если в исходном материале нет достаточно материала для одного этапа, прямо укажи пробел. Не заполняй его выдуманными историями, общими фразами или псевдонаучными объяснениями.",
    "Если для одного этапа не хватает деталей, укажи конкретный пробел и предложи точечное обогащение внутри приоритетной темы. Не заполняй его выдуманными фактами, псевдонаукой или материалом, который уводит в сторону.",
)
PROMPTS["3_plan_audit"] = PROMPTS["3_plan_audit"].replace(
    "Не выдуманы ли причины, истории, диалоги, научные факты или практические шаги, которых нет в исходнике либо которые не являются аккуратным практическим выводом из него?",
    "Не подменяет ли дополнительный материал исходную тему? Отделены ли точечные обогащающие примеры и объяснения от фактов исходника? Нет ли выдуманных научных фактов, атрибуций или реальных историй?",
)
PROMPTS["3_part2"] = PROMPTS["3_part2"].replace(
    "Используй только те объяснения, которые опираются на исходный материал.",
    "Исходный материал задаёт основной ход мысли. При необходимости дополняй его надёжными и уместными объяснениями, но не подменяй ими авторскую тему и не выдавай предположения за установленные причины.",
)
PROMPTS["3_plan"] += "\n\n" + SOURCE_ANCHOR_PLAN_RULE
PROMPTS["3_plan_audit"] += "\n\n" + SOURCE_ANCHOR_PLAN_RULE + "\n\nПроверь также, не подменяет ли обогащение исходный приоритетный материал."
for _article_prompt_key in ("3_part1", "3_part2", "3_part3"):
    PROMPTS[_article_prompt_key] += "\n\n" + EDITORIAL_ENRICHMENT_RULE

SOURCE_ANCHOR_AUDIT_RULE = """
ДОПОЛНЕНИЕ К ПРОВЕРКЕ ПЛАНА:
Не отмечай план как [INSUFFICIENT] только потому, что некоторые полезные примеры,
объяснения или практические инструменты отсутствуют в исходной расшифровке. Их можно
предложить как точечное редакционное обогащение, если они общеизвестны, достоверны и
строго помогают раскрыть приоритетную тему.
[INSUFFICIENT] допустим только тогда, когда невозможно создать три разные ступени
«ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ», не подменяя центральный запрос и не прибегая к сомнительным
фактам или материалу не по теме.
"""
PROMPTS["3_plan_audit"] += "\n\n" + SOURCE_ANCHOR_AUDIT_RULE
PROMPTS["3_audit"] += """

ПРОВЕРКА ДОПОЛНИТЕЛЬНОГО МАТЕРИАЛА:
Исходник — смысловая основа и приоритет, но статья может быть обогащена релевантными
объяснениями, культурными примерами и условными бытовыми ситуациями. Не считай дополнение
ошибкой только потому, что его нет в расшифровке. Проверь, что оно остаётся внутри
центральной темы, не подменяет авторскую мысль и не выдаёт предположение за факт.
"""
PROMPTS["3_trilogy_audit"] += """

ПРОВЕРЬ ПРИОРИТЕТ И ОБОГАЩЕНИЕ:
Исходный авторский материал и его центральный запрос — общий смысловой якорь трилогии.
Дополнительные примеры, теории и практические инструменты разрешены, если они обогащают
именно эту тему и соответствуют этапу статьи. Не требуй буквального пересказа исходника,
но выявляй уход в постороннюю тему, неподтверждённые факты и подмену авторской позиции.
"""
PROMPTS["3_trilogy_revise"] += """

При исправлении сохраняй полезные дополнения, если они раскрывают центральную тему и
достоверны. Не удаляй дополнительный материал только из-за отсутствия в расшифровке.
"""

PROMPTS["3_plan_repair"] = """Ты — редактор-структуратор. Приведи уже созданный редакционный план к требуемой структуре.
Не начинай планирование заново без необходимости и не выбрасывай содержательные решения исходного плана.

ПРИОРИТЕТНАЯ ТЕМА / ЗАГОЛОВОК:
{source_title_hint}

КАРТА ИСХОДНОГО МАТЕРИАЛА:
{content_map}

ПЛАН, КОТОРЫЙ НУЖНО СОХРАНИТЬ И НОРМАЛИЗОВАТЬ:
{plan}

ЗАМЕЧАНИЯ ИЛИ ТРЕБОВАНИЯ К ИСПРАВЛЕНИЮ:
{audit_feedback}

СОХРАНИ ПРИНЦИП:
Исходный авторский материал и его центральный читательский запрос — смысловой якорь и приоритет.
Трилогия раскрывает именно эту тему по уровням: 1) ПРИШЁЛ — боль и узнавание; 2) УВИДЕЛ — почему это происходит; 3) ПОБЕДИЛ — практические шаги и первый применимый результат.
Дополнительные материалы разрешены только для обогащения этой приоритетной темы, не для смены темы.

ВЕРНИ ПОЛНЫЙ ПЛАН В ТАКОМ ФОРМАТЕ, ЗАГОЛОВКИ РАЗДЕЛОВ ОБЯЗАТЕЛЬНЫ:
ОБЩИЙ ЗАГОЛОВОК ТРИЛОГИИ:
ГЛАВНОЕ ОБЕЩАНИЕ ЧИТАТЕЛЮ:
ИСХОДНЫЙ ЗАПРОС:
ЯДРО ИСХОДНОГО МАТЕРИАЛА:
ЕДИНАЯ ЛИНИЯ «ПРИШЁЛ → УВИДЕЛ → ПОБЕДИЛ»:

КАРТА РАСПРЕДЕЛЕНИЯ СМЫСЛОВ:

СТАТЬЯ 1 — ПРИШЁЛ
ЦЕНТРАЛЬНЫЙ ВОПРОС:
ГЛАВНЫЙ ТЕЗИС:
ЯДРО ИЗ ИСХОДНОГО МАТЕРИАЛА:
НЕДОСТАЮЩИЕ ЭЛЕМЕНТЫ ДЛЯ ОБОГАЩЕНИЯ:
УНИКАЛЬНЫЕ БЛОКИ:
ЧТО МОЖНО КРАТКО УПОМЯНУТЬ:
ЧТО НЕ РАСКРЫВАТЬ ПОДРОБНО:
РЕЗУЛЬТАТ ДЛЯ ЧИТАТЕЛЯ:
ПЕРВЫЙ ШАГ:

СТАТЬЯ 2 — УВИДЕЛ
ЦЕНТРАЛЬНЫЙ ВОПРОС:
ГЛАВНЫЙ ТЕЗИС:
ЯДРО ИЗ ИСХОДНОГО МАТЕРИАЛА:
НЕДОСТАЮЩИЕ ЭЛЕМЕНТЫ ДЛЯ ОБОГАЩЕНИЯ:
УНИКАЛЬНЫЕ БЛОКИ:
ЧТО МОЖНО КРАТКО УПОМЯНУТЬ:
ЧТО НЕ РАСКРЫВАТЬ ПОДРОБНО:
РЕЗУЛЬТАТ ДЛЯ ЧИТАТЕЛЯ:
ПЕРВЫЙ ШАГ:

СТАТЬЯ 3 — ПОБЕДИЛ
ЦЕНТРАЛЬНЫЙ ВОПРОС:
ГЛАВНЫЙ ТЕЗИС:
ЯДРО ИЗ ИСХОДНОГО МАТЕРИАЛА:
НЕДОСТАЮЩИЕ ЭЛЕМЕНТЫ ДЛЯ ОБОГАЩЕНИЯ:
УНИКАЛЬНЫЕ БЛОКИ:
КОНКРЕТНЫЙ ПРОБНЫЙ АЛГОРИТМ:
ПРИМЕР ФРАЗЫ ИЛИ ДЕЙСТВИЯ:
ОГРАНИЧЕНИЯ ИНСТРУМЕНТА:
РЕЗУЛЬТАТ ДЛЯ ЧИТАТЕЛЯ:
ЧТО ТРЕБУЕТ ИНДИВИДУАЛЬНОГО РАЗБОРА:

КАРТА ОБОГАЩЕНИЯ:
Для каждого дополнения укажи: что добавить, в какую статью, какой пробел оно закрывает, почему остаётся внутри центральной темы. Не добавляй сомнительные исследования или вымышленные атрибуции.

ПОЛНАЯ КАРТА СОДЕРЖАНИЯ:
{content_map}

ВЫВЕДИ ТОЛЬКО ПОЛНЫЙ ПЛАН. Не добавляй вступление или комментарии до/после него.
"""

