# Agent handoff templates

[English](README.md) · [简体中文](README.zh-CN.md) · Deutsch

Wenn ich eine Aufgabe übernehme, die als `done` markiert ist, will ich wissen, welche Inputs vereinbart waren, wo das Ergebnis liegt und wie ich es prüfen kann. Ich nutze diese vier Vorlagen, um diese Informationen festzuhalten, und ein lokales Python-Skript, um das ausgefüllte Paket zu prüfen.

## Die Beispiele ausprobieren

Ich habe diese Befehle unter macOS im Wurzelverzeichnis des Repositorys mit Python 3.9.6 und 3.14.6 ausgeführt. Beide Beispiele nutzen ausgedachte Kachelzahlen und die Python-Standardbibliothek.

```sh
python3 validate.py example/complete
(cd example/complete && python3 convert.py --check)
```

Der erste Befehl gibt `OK: package checks passed` aus. Der zweite liest beide CSV-Batches und vergleicht Header, Zeilenreihenfolge und Werte mit dem gespeicherten Ergebnis. Ich erwarte drei Formen, darunter sieben Balkenkacheln (zwei aus dem ersten Batch und fünf aus dem zweiten). Beide Befehle beenden sich mit 0.

```sh
python3 validate.py example/broken
```

Ich erwarte, dass sich dieser Befehl mit 1 beendet. Der Handoff sagt `done`, aber das gespeicherte Ergebnis fehlt (`EVIDENCE_MISSING`), die Replay-Liste ist leer (`DONE_NO_RERUN`) und der zweite Input hat weder einen Änderungseintrag noch eine Begründung (`SCOPE_CHANGE`).

## Ein Paket ausfüllen

1. Ich kopiere `brief.md`, `handoff.md`, `change-request.md` und `evidence.json` in ein Verzeichnis. Im Brief schreibe ich das erwartete Ergebnis auf und woran man es erkennt. Ich lege `inputs/` an, lege die vereinbarten Dateien dort ab und liste ihre paketrelativen Pfade in `agreed_inputs` auf.
2. Wenn sich der Umfang ändert, behalte ich diese ursprüngliche Liste. In `change-request.md` schreibe ich eine `Reason:`-Zeile, die den aktuellen Unterschied erklärt, und dann eine Zeile pro Hinzufügung oder Entfernung, zum Beispiel `+ inputs/extra.csv` oder `- inputs/base.csv`. Die Prüfung bezieht versteckte Dateien und Unterverzeichnisse mit ein.
3. Im Handoff halte ich die letzte erfolgreiche Aktion fest, die erste auszuführende Prüfung, das erwartete Ergebnis und was man sich ansehen soll, wenn sie fehlschlägt. In `evidence.json` liste ich die gespeicherten Dateien unter `evidence` auf. Jeder Eintrag in `steps` hat eine lokale `.py`-Datei in `script` und eine Liste einzelner Argument-Strings in `args`. Eine leere Liste bedeutet keine Argumente.
4. Ich setze `status` auf `in_progress`, `blocked` oder `done` und übergebe das Verzeichnis an `validate.py`. Für `done` brauche ich mindestens eine Evidence-Datei und einen Replay-Schritt. Für die Dokumente und das JSON nutze ich UTF-8, gebe jedem JSON-Feld einen einzigen Wert und schreibe relative Pfade mit Schrägstrichen. Laufwerkspräfixe lasse ich in jeder Pfadkomponente weg, und ich nutze lokale Dateien und Verzeichnisse ohne symbolische Links.

Die festgehaltene Prüfung führe ich selbst aus, um das Ergebnis zu verifizieren. Der Validator prüft, ob Dateien vorhanden sind, und die Python-Syntax. Er vergleicht die Dateinamen der Inputs mit der festgehaltenen Baseline. Änderungen an Dateiinhalten, eine umgeschriebene Baseline, fehlende Skript-Abhängigkeiten und die Genauigkeit des geschriebenen Handoffs brauchen eine separate Prüfung.

## Tests ausführen

```sh
tests/run.sh
```

Ich nutze eine POSIX-Shell und ein beschreibbares temporäres Verzeichnis. Der Runner nutzt standardmäßig `python3` oder den Interpreter, den ich mit `PYTHON` wähle. Die Tests laufen offline auf temporären Kopien. Einer ändert eine gespeicherte Summe und prüft, dass der Replay den Unterschied meldet.
