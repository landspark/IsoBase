# IsoBase Workflow Engine (`isobase.workflow`)

A JSON "order" describes a nested execution tree. Each unit calls a Python API registered in `UNIT_API_MAPPER`. Execution status can be persisted to a SQL database; `GeneralWorkUnit` can pickle snapshots for pause/resume.

## Execution Hierarchy

`ExecutionEntity` (base, status sync) → `WorkUnit` (single step) → `WorkFlow` (sequential units) → `GeneralWorkUnit` (outermost entry). Control units: `WorkFlow`, `ControlWorkUnit`, `IterativeWorkUnit`, `LoopWorkUnit`, `ClusterBatchWorkUnit`.

## Order Format

```json
{
  "api": "general",
  "store_as": "general",
  "args": {
    "target_model": "gpt-4",
    "workunits": [
      {
        "api": "my_api",
        "store_as": "producer_1",
        "args": { "fruit_name": "`target_model`" }
      },
      {
        "api": "loop",
        "store_as": "loop_results",
        "args": {
          "loop_data": "`some_list`",
          "loop_datum_varname": "current_item",
          "workunits": [
            { "api": "my_api", "args": { "fruit_name": "`current_item`" } }
          ]
        }
      }
    ]
  }
}
```

- Unit keys: `api` (API key), `store_as` (variable name for return value; optional), `args` (kwargs).
- Strings wrapped in backticks (`` "`var_name`" ``) are resolved at runtime from the nearest workflow's intermediate/outer data mappers (outermost first, nearest wins). `JsonConfigVariableFormatter` handles formatting/parsing.
- All other `args` keys at the `general` root (besides `workunits` / `working_directory`) become globally available variables.
- `working_directory` can be supplied in `general.args`; explicit `working_directory=` passed to the constructor takes priority.
- Built-in widget APIs: `get_item(obj, index=0)`, `get_attr(obj, attr_chain)`.
- Control `api` keys: `general`, `workflow`, `loop`, `cluster_batch` (cluster batch is under construction).

### Loop

- `loop_data`: iterable (usually supplied via `` "`var`" ``).
- `loop_datum_varname`: variable name bound to the current item; reference inside body as `` "`current_url`" ``.
- `workunits`: body units.
- `run_in_subfolders: true`: each iteration runs in its own numbered subdirectory.

## Registering Custom APIs

```python
from isobase.workflow import UNIT_API_MAPPER

def my_api(fruit_name: str) -> str:
    """Do something.

    Args:
        fruit_name: Name of the fruit.
    """
    return f"processed {fruit_name}"

UNIT_API_MAPPER.update({"my_api": my_api})
```

Registration must happen **before** constructing/loading the workflow.

Inspection rules (`WorkUnit.self_inspection_and_args_reassembly`):
- Parameters without defaults are required; missing required args mark `FAILED_INITIALIZATION`.
- If a parameter has a type annotation, runtime argument values are checked against it (with variable-mapped values skipping type inspection when appropriate). Unannotated params skip type checks.
- A trailing `*args`/`**kwargs` (only when named `args`/`kwargs`/`arg`/`kwarg`) swallows all remaining `args` keys without type inspection; both `*args` and `**kwargs` together are unsupported.
- Return value is stored under `store_as`; if `store_as` is absent, return value is discarded.
- Raising an exception sets `EXIT_WITH_ERROR` (or re-raises when `debug=True`).

## Running a Workflow

```python
from isobase.database import SqlDbService
from isobase.workflow import GeneralWorkUnit

general = GeneralWorkUnit.from_json_filepath(
    json_filepath="path/to/order.json",
    working_directory="your/workdir",   # defaults to process cwd at import time
    save_snapshot=True,
    sql_service=SqlDbService.sqlite("your/workdir/database.db", overwrite=True),
    debug=False,
    data_mapper_for_init={"client_instance": non_json_object},
)
return_key, return_value = general.execute()
pickle_filepath = general.latest_pickle_filepath
```

Other constructors:
- `from_json_string(json_str, ..., sql_service=None, ...)`
- `from_json_file_object(json_fobj, ..., sql_service=None, ...)`
- `from_dict(unit_dict, ..., sql_service=None, ...)`

All four constructors accept `sql_service`; when omitted, execution status is not persisted. Use `SqlDbService.sqlite(filepath, overwrite=False)` for a local SQLite file.

Behavior notes:
- `execute()` temporarily `chdir`s into `working_directory` and returns `(return_key, return_value)`.
- With `save_snapshot=False` and `debug=False`, initialization logs a warning and sleeps 5 seconds (Ctrl+C to cancel). Use `debug=True` in tests or `save_snapshot=True` in real runs.
- `save_snapshot=True` writes a pickle snapshot on completion, error, or pause and sets `latest_pickle_filepath`.

## Reload / Continue Computing

```python
reloaded = GeneralWorkUnit.load_snapshot_file(filepath=pickle_filepath)  # pass sql_service= if used before
reloaded.reload_json_filepath("path/to/updated_order.json")
# or: reloaded.reload_json_string(json_str) / reload_json_file_object(fobj)
# or: reloaded.reload(unit_dict, data_mapper_for_reload={...})
reloaded.execute()
```

- Reloading compares the new config against the snapshot. Architecture changes raise `ValueError`.
- Units already `EXIT_OK` are skipped if their args did not change; changed/errored/paused units are re-run; affected parents become `READY_WITH_UPDATES` / `SUSPECIOUS_UPDATES`.
- `data_mapper_for_reload` updates non-JSON init data (same keys as `data_mapper_for_init`).

## `StatusCode`

| Name | Value | Meaning |
| --- | --- | --- |
| `CREATED` | -9 | Initial |
| `PENDING` | -8 | Awaiting init |
| `INITIALIZING` | -7 | Initializing |
| `READY_TO_START` | -6 | Inspected, ready |
| `READY_WITH_UPDATES` | -5 | Args changed during reload |
| `SUSPECIOUS_UPDATES` | -4 | Possible updates detected during reload |
| `RUNNING` | -3 | Executing |
| `RUNNING_WITH_PAUSE_IN_INNER_UNITS` | -2 | Workflow/control unit paused inside |
| `EXPECTED_PAUSE` | -1 | Basic unit paused |
| `EXIT_OK` | 0 | Completed |
| `EXIT_WITH_ERROR_IN_INNER_UNITS` | 1 | Error in nested unit |
| `EXIT_WITH_ERROR` | 2 | Basic unit errored |
| `EXIT_WITH_ERROR_AND_PAUSE` | 3 | Both error and pause |
| `CANCELLED` | 7 | Cancelled |
| `DEPRECATED` | 8 | Deprecated |
| `FAILED_INITIALIZATION` | 9 | Init failed |

Very useful helper lists: `queued_status`, `pause_excluding_error_statuses`, `pause_including_error_statuses`, `error_excluding_pause_statuses`, `error_including_pause_statuses`, `error_or_pause_statuses`, `unexecutable_statuses`, `unexecuted_statuses`, `skippable_statuses`, plus `status_text_mapper`.

## Persistence

`GeneralWorkUnit` tracks execution records in SQL via `isobase.workflow.models` (`WorkflowExecutionRecord`) when a `sql_service` is provided; the table is created automatically with `create_table(checkfirst=True)`. Use `SqlDbService.sqlite(path, overwrite=True)` to reset an existing SQLite file. `debug=True` raises exceptions instead of recording errors.

## Lower-Level Entry Points

- `WorkFlow.from_json_filepath(json_filepath, working_directory=..., debug=False)` — run a bare workflow without the `general` wrapper.
- `WorkUnit.from_dict(unit_dict, workflow=None, working_directory=..., locator=[], sql_service=None, debug=False)` — single unit (useful in tests; requires API registered).
- `WorkUnit.execute() -> (return_key, return_value)`.
