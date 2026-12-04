# pytauargus

Statistical disclosure control (SDC) for tabular data, with a Python library,
a command-line interface and an optional interactive terminal UI.

Protect sensitive cells with primary and secondary suppression, or apply
controlled rounding. The native [Tau-Argus engine](https://github.com/trygu/tauargus-engine)
uses the open-source [HiGHS](https://highs.dev/) solver. Released wheels bundle
both, so no separate engine or licensed solver is needed.

## Choose how to use it

| Interface | Use it for | Entry point |
| --- | --- | --- |
| [Python library](#python-library) | Protect DataFrames or Parquet data in Python; generate inputs or run existing batches | `from pytauargus import protect` |
| [Command-line interface](#command-line-interface) | Automate Parquet protection or run legacy `.arb` batches in scripts and pipelines | `tauargus` |
| [Interactive terminal UI](#interactive-terminal-ui) | Inspect tables, mark cells and preview suppression or rounding interactively | `tauargus-tui` |
| [MCP server](#mcp-server) | Let an AI assistant explore the data, protect the tables and report the session over the Model Context Protocol | `tauargus-mcp` |

The Python library and CLI are included in `pytauargus`. The TUI is the
separate, optional `pytauargus-tui` package and the MCP server is the
separate, optional `pytauargus-mcp` package; both use the same engine.

**Method support:** OPT, MOD and RND are implemented and regression-tested.
GH (hypercube) is implemented for flat, non-weighted tables and is
regression-tested; tables with a hierarchical dimension are rejected, and
linked or weighted tables are not yet supported. CKM has a dispatch path
without a dedicated end-to-end regression suite. NET and CTA are rejected
by the engine. See
[protection, audit and compatibility](#protection-audit-and-compatibility)
for the scope of validation and differences from legacy Tau-Argus.

## Install

Install the Python library and CLI:

```bash
pip install --upgrade pytauargus
tauargus --version
```

Choose extras for the workflows you need:

| Workflow | Install |
| --- | --- |
| Pandas examples and DataFrame output | `pip install --upgrade "pytauargus[dataframe]"` |
| Parquet files and cloud URLs, in Python or the CLI | `pip install --upgrade "pytauargus[parquet]"` |
| Interactive terminal UI | `pip install --upgrade "pytauargus[tui]"` |
| MCP server for AI assistants | `pip install --upgrade "pytauargus[mcp]"` |

Extras can be combined, for example `pip install "pytauargus[dataframe,parquet,tui]"`.
The TUI can also be installed directly with `pip install pytauargus-tui` and
the MCP server with `pip install pytauargus-mcp`; each installs
`pytauargus` and its CLI too.

Wheels are available for Python 3.11–3.15 on macOS arm64, Linux x86_64 and
aarch64 (glibc 2.28+), and Windows x64. For other platforms, see
[building from source](https://github.com/trygu/pytauargus/blob/master/docs/development.md#building-from-source).
To pin a release, install `pytauargus==<version>`;
see the [release history](https://pypi.org/project/pytauargus/#history).

## Python library

### Protect a DataFrame

Install the `dataframe` extra for this example. Each input row represents
one respondent. `protect()` builds the table and totals, applies the safety
rules, adds secondary suppression and returns the results.

```python
import pandas as pd
from pytauargus import protect

micro = pd.DataFrame({
    "Region": ["North"] * 6 + ["South"] * 6,
    "Sector": ["Retail"] * 3 + ["Services"] * 3
              + ["Retail"] * 3 + ["Services"] * 3,
    "Turnover": [100., 5., 5., 10., 10., 10., 20., 20., 20., 30., 30., 30.],
})
result = protect(
    micro, ["Region", "Sector"], response="Turnover",
    safety_rules="NK(2,75)", suppress="OPT(1)", workdir="tauargus_run",
)
table = result.tables[0]
publication = table.dataframe()[["Region", "Sector"]].copy()
publication["Turnover"] = table.safe()
publication.to_csv("protected.csv", index=False)
print(publication)
```

Here, `NK(2,75)` flags cells whose two largest contributors exceed 75% of the
response. `OPT(1)` selects optimal suppression for table 1.

`result.tables` contains one `TableResult` per requested table.
`table.safe()` masks primary and secondary suppressed responses with `x`;
`table.safe(None)` uses missing values instead. The example selects dimension
columns and adds the masked response to produce the publication table.

**`table.dataframe()` contains original responses and diagnostics.**
It does not mask them automatically. Masking with `safe()` does not perform
an audit; [audit is an explicit operation](#protection-audit-and-compatibility).

Pandas is optional for the core API: column dicts, lists of row dicts and
polars DataFrames are also accepted.

### Read and write Parquet

With the `parquet` extra, use a local Parquet path or an `s3://`, `gs://`
or `https://` URL in place of the DataFrame:

```python
from pytauargus import protect

result = protect(
    "s3://bucket/microdata.parquet",
    ["Region", "Sector"], response="Turnover",
    safety_rules="NK(2,75)", suppress="OPT(1)",
)
result.tables[0].to_parquet("s3://bucket/protected.parquet")
```

`to_parquet()` writes the dimension columns and response, with suppressed
cells as null. Cloud credentials come from the environment, as required by
pyarrow.

### Run an existing batch

```python
from pytauargus.engine import run_batch

engine = run_batch("demo.arb")
```

For multiple tables, result accessors, batch generators and lower-level
engine calls, see the
[Python API guide](https://github.com/trygu/pytauargus/blob/master/docs/python-api.md)
and [example notebooks](#examples-and-documentation).

## Command-line interface

The `tauargus` command runs without a display or interactive prompts.
Choose between direct protection of Parquet microdata and execution of
existing Tau-Argus batches.

### Protect Parquet microdata

Install the `parquet` extra, then specify the dimensions, response, safety
rule and output:

```bash
tauargus protect micro.parquet \
    --tables 'Region,Sector' --response Turnover \
    --safety 'NK(2,75)' --suppress 'OPT(1)' --out protected.parquet
```

The input can also be a cloud URL. A `.parquet` output suffix writes a
masked Parquet file; other output names write published CSV. Repeat
`--tables` to request multiple tables. No `.arb` file is needed.

### Run a legacy batch

Keep the `.arb` batch and its referenced data and metadata together.
Run from that directory:

```bash
tauargus run demo.arb
```

The batch specifies the tables, safety rules, protection methods and output
files. See the
[batch-file guide](https://github.com/trygu/pytauargus/blob/master/docs/batch-files.md)
for a complete batch example, path resolution and supported commands.

### Inspect, audit and export

```bash
tauargus explore demo.arb
tauargus tables demo.arb
tauargus audit demo.arb
tauargus save demo.arb --format csv --out protected.csv
tauargus save demo.arb --audit --format intermediate --out audit.tab
```

Each command starts a new engine run. Batch-based commands such as `tables`,
`audit` and `save` execute the batch before their additional action; they
do not continue a previous CLI session. An INTERMEDIATE audit export is
diagnostic output containing original values.

Use `tauargus --help` to list commands and `tauargus <command> --help`
for options. The
[CLI reference](https://github.com/trygu/pytauargus/blob/master/docs/batch-files.md#cli-commands)
also covers explicit suppression, rounding and apriori edits.

### Scripts, containers and batch services

The CLI returns exit code 0 on successful execution; errors are written to
stderr with a non-zero exit code. An audit reporting under-protected cells
still returns 0: inspect its findings separately.

The bundled engine and solver work in containers and CI without a licensed
solver or display. Linux wheels require glibc 2.28 or newer.
Run independent jobs in separate processes and working/output directories;
concurrent engine calls within one process are not validated.

## Interactive terminal UI

`tauargus-tui` opens existing `.arb` batches in an interactive table view.
Use it to inspect cell values and safety status, make draft cell marks and
preview changes before accepting them.

Install the `tui` extra, then launch:

```bash
tauargus-tui                         # browse batches and saved workspaces
tauargus-tui path/to/batch.arb        # open a batch
tauargus-tui path/to/batch.workspace.json  # reopen a workspace
```

![Table view with cells coloured by safety status](https://raw.githubusercontent.com/trygu/pytauargus/master/docs/tui-images/02-table0-unsafe.png)

A typical session:

1. Open a batch and browse its computed tables.
2. Inspect a cell's value and status; mark cells for suppression or retention.
3. Preview OPT suppression or RND rounding on a temporary copy.
4. Accept or cancel the preview, then run an audit to inspect feasibility intervals.
5. Save the workspace, or write a replay batch for headless execution.

The grid shows the first two dimensions and original responses, including
after rounding. Its `o` export writes a diagnostic INTERMEDIATE `.tab`,
so select publication output explicitly through the Python API or CLI.
Reopening a workspace or replaying a batch reruns the recipe and does not
guarantee identical numerical results.

See the [TUI overview](https://github.com/trygu/pytauargus/blob/master/tui/README.md)
for capabilities and limitations, and the
[full user guide](https://github.com/trygu/pytauargus/blob/master/docs/tui.md)
for keys, statuses, workspaces and replay.

## MCP server

`pytauargus-mcp` is a Model Context Protocol server for AI assistants such
as OpenCode or Claude Desktop. Point the assistant at a microdata file and
it explores the variables, advises on a protection method, assesses which
cells the safety rules flag, protects the tables and writes up the session
as a markdown report with a publish or hold verdict.

The server is a thin wrapper over the `pytauargus` API and runs locally on
stdio: the microdata and the results stay on the machine that hosts it, and
it makes no network calls.

Install the `mcp` extra, or run it with `uvx` without installing anything:

```bash
pip install "pytauargus[mcp]"     # gives the tauargus-mcp command
uvx pytauargus-mcp                # try it without installing
```

Add a `tauargus` server to your MCP client, for example in Claude Desktop:

```json
{
  "mcpServers": {
    "tauargus": { "command": "tauargus-mcp" }
  }
}
```

Nine tools cover the workflow: version, explore, build and run `.arb`
batches, protect, audit, assess, method advice, and the session report.
The report defaults to an internal working document that carries the
suppressed values; with `public=true` it renders a distribution copy with
every suppressed value redacted.

See the [MCP server README](https://github.com/trygu/pytauargus/blob/master/mcp/README.md)
for the tool list, client configuration examples and the method-advice
basis.

## Protection, audit and compatibility

Primary suppression hides sensitive cells, such as cells with few
contributors or a dominant respondent. Secondary suppression hides additional
cells so totals cannot reveal the primary cells, while minimising information
loss. Controlled rounding is an alternative protection method.

An audit checks whether suppressed cells have sufficient uncertainty under
the configured protection requirements. It calculates realised lower and upper
bounds consistent with the published totals. It runs in-process, with no
separate `intervalle.exe` installation.

From Python, audit the first table explicitly:

```python
rows = result.engine.audit(0)  # zero-based table index
```

From the CLI, use `tauargus audit demo.arb`; in the TUI, press `a`.
These calls audit the table produced by each workflow. Raw tables and audit
reports contain original values and should be kept with analyst artifacts.

The project uses the legacy Tau-Argus 4.1 batch grammar and file formats as
references. It does not guarantee complete feature compatibility or identical
suppression patterns. HiGHS can choose different secondary suppressions from
the legacy CPLEX backend. WRITETABLE types 6 (JJ) and 7 (CKM) are not implemented.
Solver time limits count monotonic wall-clock time on every OS. A modular
(MOD) run truncated by its per-subtable max-time limit logs a warning and
returns the best suppression pattern found so far.

See [compatibility and validation](https://github.com/trygu/pytauargus/blob/master/docs/compatibility.md)
for method support, regression coverage, legacy comparisons and operational limits.

## Examples and documentation

| Resource | Contents |
| --- | --- |
| [Quickstart notebook](https://github.com/trygu/pytauargus/blob/master/notebooks/01_quickstart.ipynb) | DataFrame protection, masked CSV, metadata and existing batches |
| [Protection and audit notebook](https://github.com/trygu/pytauargus/blob/master/notebooks/02_protection_and_audit.ipynb) | OPT/MOD, explicit audit, masked export and batch rounding |
| [Generators notebook](https://github.com/trygu/pytauargus/blob/master/notebooks/03_generators.ipynb) | Generated inputs, multiple tables and custom batches |
| [Python API guide](https://github.com/trygu/pytauargus/blob/master/docs/python-api.md) | Arguments, results, diagnostics and generators |
| [Batch files and CLI](https://github.com/trygu/pytauargus/blob/master/docs/batch-files.md) | Batch example, syntax and CLI commands |
| [TUI user guide](https://github.com/trygu/pytauargus/blob/master/docs/tui.md) | Interactive workflow and keyboard reference |
| [Compatibility and validation](https://github.com/trygu/pytauargus/blob/master/docs/compatibility.md) | Supported methods, numerical differences and test scope |
| [Development](https://github.com/trygu/pytauargus/blob/master/docs/development.md) | Source builds, repository layout, tests and running notebooks |

The native engine and thin bindings live in
[tauargus-engine](https://github.com/trygu/tauargus-engine).
The R front-end is [rtauargus](https://github.com/trygu/rtauargus.native).

## Acknowledgements

This project builds on Tau-Argus, its statistical methods and native
libraries, and the R and Python tools around it, developed by the people
named below.

### Original Tau-Argus and native libraries

The original Tau-Argus authors and contributors include Statistics
Netherlands (CBS), Peter-Paul de Wolf, Anco Hundepool, Sarah Giessing
(GHMITER and audit), Juan José Salazar González (optimisation methods),
and Jordi Castro (network solutions and CTA).

| Component | Authors and contributors |
| --- | --- |
| `libtauargus` (core) | Statistics Netherlands and Peter-Paul de Wolf. |
| `CSP` (cell suppression) | Matteo Fischetti, Juan José Salazar González, and M. D. Montes de Oca. |
| `CRP` (controlled rounding) | Juan José Salazar González. |
| `tauhitas` (modular suppression) | Statistics Netherlands and Peter-Paul de Wolf. |
| `taurounder` (rounding interface) | Statistics Netherlands and Peter-Paul de Wolf. |

The engine uses [HiGHS](https://highs.dev/) as its open-source LP/MIP solver.

### R and Python interfaces

[rtauargus](https://github.com/InseeFrLab/rtauargus) is developed at
INSEE / InseeFrLab by Pierre-Yves Berrard, Julien Jamme, Nathanaël Rastout,
Jeanne Pointet, Félix Beroud, André-Raymond Socard, Wistan Pomel,
Clara Baudry, and contributors.
Its metadata, batch and hierarchy generation logic was ported to
`pytauargus`; its `micro_rtauargus()` workflow also informed the high-level
`protect()` pipeline.

[PiArgus (`piargus`)](https://github.com/lverweijen/piargus), by
[Laurent Verweijen (`lverweijen`)](https://github.com/lverweijen) and
contributors, inspired the DataFrame-to-table workflow and `TableResult`
with its `safe()`, `status()`, `unsafe()` and `dataframe()` accessors.

[GaussSuppression](https://github.com/statisticsnorway/ssb-gausssuppression)
is developed at Statistics Norway by Øyvind Langsrud, Daniel Lupp,
Hege Bøvelstad and contributors. The protection regression tests adapt
the dominance example from its magnitude-table vignette.

## License

This project, including the Python library, CLI and original adaptations, is
distributed under **EUPL-1.2**; see [LICENCE](LICENCE).

Original Tau-Argus and EUPL 1.1 notices are retained; Article 5 permits the
later-version distribution. Separately identified third-party components keep
their original notices and terms. See [NOTICE.txt](NOTICE.txt),
[THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt) and [SOURCE.txt](SOURCE.txt).
The CSP historical-header ambiguity raised in [issue #26](https://github.com/trygu/pytauargus/issues/26)
is recorded in NOTICE.txt; rights-holder confirmation has not been received.
