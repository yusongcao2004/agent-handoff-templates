# Agent handoff templates

[English](README.md) · 简体中文 · [Deutsch](README.de.md)

当我接手一个标为 `done` 的任务时，我想知道约定了哪些输入、结果在哪里，以及我怎么检查它。我用这四个模板记录这些信息，并用一个本地 Python 脚本检查填好的交接包。

## 试试示例

我在 macOS 上从仓库根目录运行这些命令，用的是 Python 3.9.6 和 3.14.6。两个示例都使用编造的图块数量和 Python 标准库。

```sh
python3 validate.py example/complete
(cd example/complete && python3 convert.py --check)
```

第一条命令打印 `OK: package checks passed`。第二条读取两批 CSV，把表头、行顺序和数值与保存的结果比较。我期望得到三种形状，其中包括七个条形图块（第一批两个，第二批五个）。两条命令都以 0 退出。

```sh
python3 validate.py example/broken
```

我期望这条命令以 1 退出。交接说明写的是 `done`，但保存的结果不见了（`EVIDENCE_MISSING`），重放列表是空的（`DONE_NO_RERUN`），而且第二个输入既没有变更记录也没有理由（`SCOPE_CHANGE`）。

## 填写一个交接包

1. 我把 `brief.md`、`handoff.md`、`change-request.md` 和 `evidence.json` 复制到一个目录里。在 brief 里我写下预期结果以及如何辨认它。我创建 `inputs/`，把约定好的文件放进去，并在 `agreed_inputs` 里列出它们相对于交接包的路径。
2. 范围变化时，我保留原来的那份列表。在 `change-request.md` 里，我写一行 `Reason:` 说明当前的差异，然后每个新增或移除写一行，例如 `+ inputs/extra.csv` 或 `- inputs/base.csv`。检查会把隐藏文件和子目录也算进去。
3. 在 handoff 里，我记录最后一次成功的操作、要先运行的检查、预期结果，以及检查失败时要看什么。在 `evidence.json` 里，我把保存的文件列在 `evidence` 下。`steps` 里的每一项都在 `script` 中指定一个本地 `.py` 文件，并在 `args` 中给出一个由单独参数字符串组成的列表。空列表表示没有参数。
4. 我把 `status` 设为 `in_progress`、`blocked` 或 `done`，然后把目录传给 `validate.py`。对于 `done`，我至少需要一个证据文件和一个重放步骤。文档和 JSON 我都用 UTF-8，每个 JSON 字段只给一个值，相对路径用正斜杠书写。每个路径组成部分里我都不写盘符前缀，并且只用没有符号链接的本地文件和目录。

我会自己运行记录下来的检查来验证结果。验证器检查文件是否存在以及 Python 语法。它把输入文件名与记录的基线进行比较。文件内容的变化、被改写的基线、缺失的脚本依赖，以及交接说明写得是否准确，都需要另外检查。

## 运行测试

```sh
tests/run.sh
```

我使用 POSIX shell 和一个可写的临时目录。运行器默认使用 `python3`，或者用我通过 `PYTHON` 选择的解释器。测试在临时副本上离线运行。其中一个测试会改动一个保存的总数，并检查重放能报告出这个差异。
