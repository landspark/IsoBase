# IsoBase Core, Locale, and Utils

These are the only packages partly re-exported at top level:

```python
from isobase import LOGGER, file_system, LocaleManager, country, phone
```

## Core (`isobase.core`)

### Logging (`isobase.core.logger`)

- `LOGGER` — module-wide preconfigured logger (`colorlog`-formatted), exposed as `from isobase import LOGGER`.
- `init_logger(name, log_outfile=None, testing_mode=False, start=False) -> logging.Logger` — creates a colored stream-handler logger; `testing_mode=True` sets DEBUG level; `log_outfile` adds a file handler (`start=True` truncates existing file).
- `log_error_and_exit(log, msg)`.
- `str_to_log_level(s: str)`.
- `IsoBaseError(Exception)` — base library error.

### File System (`isobase.core.file_system`)

Use these instead of reimplementing:

- `make_directory(directory_path: str) -> None`
- `is_empty_directory(dir_path: str) -> bool`
- `remove_directory(directory_path: str, empty_only: bool = True) -> None`
- `remove_file(filepath: str) -> None`
- `move_file(source: str, destination: str) -> str`
- `copy_file(source: str, destination: str) -> str`

### Images (`isobase.core.image_service`)

- `convert_image_to_data_url(image: PIL.Image.Image) -> str` — OpenAI-style data URL.
- `convert_image_to_base64(image: PIL.Image.Image) -> Tuple[str, str]` — `(media_type, base64)` for Anthropic.

## Locale (`isobase.locale`)

Phone parsing/validation via `phonenumbers`, country/language metadata via `pycountry`, and locale resolution. Supports internal codes (`zh_cn`) and BCP 47 (`zh-CN`).

```python
from isobase import LocaleManager

loc = LocaleManager.resolve_from_phone("+8613366889900")
if loc:
    print(loc.flag, loc.country_name, loc.code_bcp47)

loc = LocaleManager("en-US")
print(loc.language_name)            # English

code = LocaleManager.resolve_code_from_phone("+1 615 818 0310", bcp47=True)
```

### `LocaleManager`

- `__init__(locale_code: str)`: normalizes `zh-CN`/`zh_cn` → `zh_cn` in `.code`.
- Properties: `.code`, `.code_bcp47`, `.language_name`, `.country_name`, `.flag` (cached on demand).
- Classmethods:
  - `is_valid(locale_code) -> bool`
  - `resolve_from_phone(raw_phone) -> Optional[LocaleManager]`
  - `resolve_code_from_phone(raw_phone, bcp47=False) -> Optional[str]`

### `isobase.locale.phone`

- `parse_phone_number(raw_phone: str, region_hint: str = "CN") -> Optional[phonenumbers.PhoneNumber]` (returns `None` if invalid)
- `region_code_for_number(number) -> Optional[str]`
- `format_e164(number)`, `format_international(number)`, `format_national(number)`, `format_rfc3966(number)` — each returns `Optional[str]`.

### `isobase.locale.country`

- `get_country_by_alpha2(code: str)` -> pycountry country or `None`
- `get_language_by_alpha2(code: str)` -> pycountry language or `None`

## Utils (`isobase.utils`)

### `JsonFixer`

```python
from isobase.utils import JsonFixer

fixed = JsonFixer.clean_and_fix_json(raw_llm_text)   # canonical JSON string
```

Extracts and repairs noisy/broken JSON-like LLM output (code fences, trailing commas, single quotes, unquoted keys, Python literals, unescaped quotes, balancing brackets, etc.). Raises `ValueError` if unrecoverable.

### `MarkdownFixer`

```python
from isobase.utils import MarkdownFixer

normalized = MarkdownFixer.normalize(text)
metadata, body = MarkdownFixer.extract_front_matter(text)
```

- `normalize(text: str) -> str`: BOM removal, line-ending unification, ATX heading spacing, fence normalization, etc.
- `is_fence_line(line: str) -> bool`
- `extract_front_matter(text: str) -> Tuple[Dict[str, Any], str]`: returns `(yaml_metadata, body)`; raises `ValueError` on invalid YAML front matter.

`MarkdownFixer` underpins `MarkdownChunker`.

### Misc helpers

```python
from isobase.utils import is_none_or_empty, none_if_empty

is_none_or_empty("")   # True (also None, empty sized objects such as [] / {} / b"")
is_none_or_empty(0)    # False
none_if_empty("")      # None; returns the value unchanged otherwise
```
