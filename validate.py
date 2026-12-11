"""Check the evidence, replay instructions and input scope of a handoff package."""

import argparse
import json
import sys
from pathlib import Path, PureWindowsPath


def valid_path(name):
    """Use one portable, package-relative spelling for each path."""
    return (
        isinstance(name, str)
        and name.isprintable()
        and "\\" not in name
        and all(
            part not in ("", ".", "..") and not PureWindowsPath(part).drive
            for part in name.split("/")
        )
    )


def package_file(root, name):
    if not valid_path(name):
        return False
    path = root
    for part in name.split("/"):
        path = path / part
        if path.is_symlink():
            return False
    return path.is_file()


def input_files(root):
    directory = root / "inputs"
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("inputs/ must be a local directory")
    files = set()
    pending = [directory]
    while pending:
        for path in pending.pop().iterdir():
            name = path.relative_to(root).as_posix()
            if path.is_symlink() or not valid_path(name):
                raise ValueError(f"unsupported input path {name!r}")
            if path.is_dir():
                pending.append(path)
            elif path.is_file():
                files.add(name)
            else:
                raise ValueError(f"expected a regular input file at {name!r}")
    return files


def check_scope(root, agreed, note):
    if not isinstance(agreed, list) or not all(
        valid_path(name) and name.startswith("inputs/") for name in agreed
    ):
        return ["MANIFEST: agreed_inputs must list relative file paths under inputs/"]
    baseline = set(agreed)
    if len(baseline) != len(agreed):
        return ["MANIFEST: agreed_inputs contains a repeated path"]
    try:
        actual = input_files(root)
    except ValueError as error:
        return [f"INPUTS: {error}"]
    expected = {"+ " + name for name in actual - baseline}
    expected.update("- " + name for name in baseline - actual)
    lines = note.splitlines()
    recorded = [line for line in lines if line.startswith(("+ ", "- "))]
    reasons = [line[len("Reason:"):].strip() for line in lines if line.startswith("Reason:")]
    errors = []
    for entry in sorted(expected - set(recorded)):
        errors.append(f"SCOPE_CHANGE: missing change record {entry}")
    for entry in sorted(set(recorded) - expected):
        errors.append(f"SCOPE_CHANGE: stale change record {entry}")
    if len(set(recorded)) != len(recorded):
        errors.append("SCOPE_CHANGE: a change record is repeated")
    if expected and (len(reasons) != 1 or not reasons[0]):
        errors.append("SCOPE_CHANGE: write one nonempty Reason: line for the change")
    return errors


def usable_step(root, step):
    if not isinstance(step, dict):
        return False
    script = step.get("script")
    args = step.get("args")
    if not package_file(root, script) or not script.endswith(".py"):
        return False
    if not isinstance(args, list):
        return False
    for arg in args:
        if not isinstance(arg, str) or "\x00" in arg:
            return False
        try:
            arg.encode("utf-8")
        except UnicodeEncodeError:
            return False
    source = (root / script).read_bytes()
    if not source.strip():
        return False
    try:
        compile(source, script, "exec")
    except (SyntaxError, ValueError):
        return False
    return True


def manifest_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"repeated field {key!r}")
        result[key] = value
    return result


def invalid_constant(token):
    raise ValueError(f"{token} is not a JSON number")


def validate(root):
    errors = []
    note = ""
    for name in ("brief.md", "handoff.md", "change-request.md"):
        if not package_file(root, name):
            errors.append(f"DOCUMENT: missing local file {name}")
            continue
        content = (root / name).read_text(encoding="utf-8")
        if not content.strip():
            errors.append(f"DOCUMENT: empty file {name}")
        if name == "change-request.md":
            note = content

    if not package_file(root, "evidence.json"):
        return errors + ["MANIFEST: missing local file evidence.json"]
    try:
        data = json.loads(
            (root / "evidence.json").read_text(encoding="utf-8"),
            object_pairs_hook=manifest_object,
            parse_constant=invalid_constant,
        )
    except json.JSONDecodeError as error:
        return errors + [f"MANIFEST: {error.msg} at line {error.lineno}, column {error.colno}"]
    except ValueError as error:
        return errors + [f"MANIFEST: {error}"]
    if not isinstance(data, dict):
        return errors + ["MANIFEST: evidence.json must contain an object"]
    status = data.get("status")
    if status not in ("in_progress", "blocked", "done"):
        errors.append("MANIFEST: status must be in_progress, blocked or done")
    evidence = data.get("evidence")
    if not isinstance(evidence, list):
        errors.append("MANIFEST: evidence must be a list of file paths")
    elif status == "done" and not evidence:
        errors.append("EVIDENCE_MISSING: done requires at least one evidence file")
    else:
        for name in evidence:
            if not package_file(root, name):
                errors.append(f"EVIDENCE_MISSING: no local evidence file at {name!r}")

    steps = data.get("steps")
    usable = 0
    if not isinstance(steps, list):
        errors.append("MANIFEST: steps must be a list")
    else:
        for index, step in enumerate(steps, start=1):
            if usable_step(root, step):
                usable += 1
            else:
                errors.append(f"STEP: item {index} needs a readable Python script and string arguments")
    if status == "done" and not usable:
        errors.append("DONE_NO_RERUN: done requires a local Python step that can be rerun")
    errors.extend(check_scope(root, data.get("agreed_inputs"), note))
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, help="directory containing the filled templates")
    args = parser.parse_args()
    try:
        errors = validate(args.package.resolve(strict=True))
    except (OSError, UnicodeError, RuntimeError) as error:
        errors = [f"READ_ERROR: cannot read the package ({type(error).__name__})"]
    if errors:
        sys.stdout.reconfigure(errors="backslashreplace")
        for error in errors:
            print(error)
        return 1
    print("OK: package checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
