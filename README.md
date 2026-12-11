# Agent handoff templates

English · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md)

When I take over a task marked `done`, I want to know which inputs were
agreed, where the result is and how I can check it. I use these four
templates to record that information and a local Python script to check
the filled package.

## Try the examples

I ran these commands from the repository root on macOS with Python 3.9.6
and 3.14.6. Both examples use made-up tile counts and the Python standard
library.

```sh
python3 validate.py example/complete
(cd example/complete && python3 convert.py --check)
```

The first command prints `OK: package checks passed`. The second reads
both CSV batches and compares the header, row order and values with the
saved result. I expect three shapes, including seven bar tiles (two from
the first batch and five from the second). Both commands exit with 0.

```sh
python3 validate.py example/broken
```

I expect this command to exit with 1. The handoff says `done`, yet the
saved result is missing (`EVIDENCE_MISSING`), the replay list is empty
(`DONE_NO_RERUN`) and the second input has no change record or reason
(`SCOPE_CHANGE`).

## Fill a package

1. I copy `brief.md`, `handoff.md`, `change-request.md` and `evidence.json`
   into a directory. In the brief I write the expected result and how to
   recognize it. I create `inputs/`, put the agreed files there and list
   their package-relative paths in `agreed_inputs`.
2. I keep that original list when the scope changes. In `change-request.md`
   I write one `Reason:` line explaining the current difference, then one
   line per addition or removal, such as `+ inputs/extra.csv` or
   `- inputs/base.csv`. The check includes hidden files and subdirectories.
3. In the handoff I record the last successful action, the first check to
   run, the expected result and what to inspect if it fails. In
   `evidence.json` I list the saved files under `evidence`. Each entry in
   `steps` has a local `.py` file in `script` and a list of individual
   argument strings in `args`. An empty list means no arguments.
4. I set `status` to `in_progress`, `blocked` or `done` and pass the
   directory to `validate.py`. For `done` I need at least one evidence
   file and one replay step. I use UTF-8 for the documents and JSON,
   give each JSON field a single value and write relative paths with
   forward slashes. I leave drive prefixes out of every path component
   and use local files and directories without symbolic links.

I run the recorded check myself to verify the result. The validator checks
file presence and Python syntax. It compares input filenames against the
recorded baseline. Changes to file contents, a rewritten baseline, missing
script dependencies and the accuracy of the written handoff need a separate
check.

## Run the tests

```sh
tests/run.sh
```

I use a POSIX shell and a writable temporary directory. The runner uses
`python3` by default, or the interpreter I select with `PYTHON`. The tests
work offline on temporary copies. One changes a saved total and checks that
replay reports the difference.
