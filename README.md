# Vor Destatis: Wie genau kennt man die Inflationsrate, bevor sie veröffentlicht wird?

Am Tag der Schnellschätzung melden Nordrhein-Westfalen, Bayern, Baden-Württemberg, Hessen und Sachsen ihre
Inflationsraten am Vormittag. Das Statistische Bundesamt (Destatis) folgt um 14 Uhr. Was weiß man in den Stunden dazwischen?

**Antwort:** Eine Schätzung aus den fünf Länderzahlen lag im Mittel um 0,06 Prozentpunkte neben der amtlichen Zahl und traf
sie in 24 von 44 Monaten genau. Wer nur die Rate des Vormonats kennt, liegt im Mittel 0,34 Punkte daneben.

![Veränderung der Inflationsrate je Monat: vorher geschätzt und um 14 Uhr veröffentlicht](results/race.png)

| Verfahren | Mittlerer Fehler | Auf die Nachkommastelle richtig | Größter Fehler |
|---|---|---|---|
| Letzte Rate plus gewichtete Länderveränderung | 0,06 Punkte | 24 von 44 Monaten | +0,16 (Jan. 2024) |
| Einfaches Mittel der fünf Länderraten | 0,07 Punkte | 20 von 44 Monaten | +0,22 (Aug. 2023) |
| Nationale Rate des Vormonats | 0,34 Punkte | 6 von 44 Monaten | +1,60 (Sept. 2023) |

Das ist eine Rückrechnung. Jede einzelne Schätzung steht in [results/backtest.csv](results/backtest.csv).

## Was sich zeigt

1. Liegt die gerundete Schätzung daneben, dann knapp: in 18 Monaten um 0,1 und in 2 um 0,2 Punkte.
2. Die Gewichte bringen wenig. Das einfache Mittel kommt auf 0,07 Punkte. Der Vorsprung steckt in den Länderzahlen,
   nicht in der Formel.
3. Auf den Januartermin ist kein Verlass. Für Dezember 2024 meldeten vier der fünf Länder erst nach dem Bund, für
   Dezember 2025 zwei. Für diese Monate gibt es keine Schätzung.

## Wie gemessen wurde

- Schätzung = letzte bekannte Bundesrate + gewichtete Veränderung der Länderraten gegenüber dem Vormonat.
- Gewichtet wird mit dem Konsum der privaten Haushalte 2020. Auf die fünf Länder entfallen 64 Prozent davon.
- Zeitraum ist Februar 2023 bis November 2026, also die Zeit seit der Umstellung des Index auf das Basisjahr 2020. Ein
  Monat zählt nur, wenn alle fünf Länder spätestens am Tag der Schnellschätzung gemeldet haben: 44 von 46 Monaten.
- Regel, Länder, Gewichte und Zeitraum standen fest, bevor der erste Fehler berechnet war. Andere Varianten wurden nicht probiert.
- Alle Raten sind die zuerst veröffentlichten, abgelesen aus den Pressemitteilungen der Ämter. Eine spätere Korrektur
  geht erst in Schätzungen nach dem Tag der Korrektur ein. Das betrifft drei Länderwerte. Wo eine Erstmeldung ersetzt
  oder nicht mehr online ist, steht in `data/states.csv` ein Hinweis.

## Live-Protokoll

Der eigentliche Test beginnt jetzt: [live/record.jsonl](live/record.jsonl) ist leer und nimmt nur neue Monate auf. Die
nächste Schnellschätzung, die für Dezember 2026, erscheint am 5. Januar 2027 um 14 Uhr.

- An Veröffentlichungstagen schreibt `python live.py forecast` vormittags Uhrzeit, Länderraten, Quellen und Schätzung in eine
  neue Zeile und schickt sie zu GitHub. Nachmittags ergänzt `python live.py result` die amtliche Zahl und den Fehler.
- Beides läuft auf einem normalen Rechner. Destatis und IT.NRW beantworten Abrufe von GitHub-Servern nicht.
- Nach 13:45 Uhr, oder wenn die amtliche Zahl schon online ist, verweigert das Programm die Schätzung. Der Monat wird dann
  als verpasst eingetragen. Das gilt auch, wenn ein Land fehlt oder seine Meldung nicht eindeutig lesbar ist.
- `python live.py verify` prüft in der Git-Historie, dass keine Zeile geändert und keine Schätzung zu spät eingetragen
  wurde. Eine umgeschriebene Historie oder eine falsch gestellte Uhr erkennt es nicht. Dagegen legt ein GitHub-Workflow zu
  jeder neuen Zeile einen Zeitstempel in einem öffentlichen Verzeichnis ab, das der Eigentümer des Repos nicht ändern kann.
  Erst dieser Zeitstempel belegt, dass eine Schätzung vor 14 Uhr da war.

## Was das nicht sagt

- Die Uhrzeit ist nicht für jeden Monat belegt. NRW und Sachsen nennen selbst 10 Uhr, Hessens Sitemap führt
  entsprechende Zeiten. Bayern und Baden-Württemberg nennen nur den Tag. Dass sie vor 14 Uhr melden, stützt sich auf
  zwei Marktberichte vom 31. Januar 2025 (nur Bayern) und vom 29. Mai 2026.
- Destatis veröffentlicht die Ländergewichte nicht. Der Haushaltskonsum ist eine Näherung.
- Weitere Länder melden ebenfalls vorab, zum Beispiel Brandenburg. Sie sind hier nicht dabei.
- Alle Raten sind auf eine Stelle gerundet. Schon deshalb kann die Schätzung um 0,1 danebenliegen.
- Ändert ein Amt eine alte Meldung ohne Hinweis, fällt das hier nicht auf.
- Ein Handelssignal ist das nicht: Die Länderzahlen kennt am Vormittag jeder.

## Ausführen

```
pip install -r requirements.txt
python backtest.py        # Tabelle, results/backtest.csv und results/race.png
python -m pytest          # prüft auch, ob diese README zu den Ergebnissen passt
python check_data.py      # lädt alle Meldungen neu und vergleicht sie mit data/, etwa 30 Minuten
```

## Quellen (abgerufen am 23. Dezember 2026)

- Pressemitteilungen von [Destatis](https://www.destatis.de/DE/Themen/Wirtschaft/Preise/Verbraucherpreisindex/_inhalt.html),
  [IT.NRW](https://www.it.nrw/), [Bayern](https://www.statistik.bayern.de/presse/mitteilungen/),
  [Baden-Württemberg](https://www.statistik-bw.de/volkswirtschaft-und-branchen/preise/verbraucherpreise/),
  [Hessen](https://statistik.hessen.de/Themen-A-Z/Verbraucherpreise) und
  [Sachsen](https://www.statistik.sachsen.de/html/presse.html). Der Link zu jedem Wert steht in `data/`.
- Gewichte: [Statistischer Bericht P I 8 – j/20](https://www.statistischebibliothek.de/mir/servlets/MCRFileNodeServlet/BBHeft_derivate_00027374/SB_P01-08-00_2020j01_BE.pdf),
  Tabelle 7, Amt für Statistik Berlin-Brandenburg, Juni 2022
- Termine 2027: [Hessen](https://statistik.hessen.de/unsere-zahlen/preise/veroeffentlichungstermine-verbraucherpreisindex-hessen),
  gleichlautend [NRW](https://www.it.nrw/verbraucherpreisindex-fuer-nordrhein-westfalen-veroeffentlichungstermine-2027-128991).
  Uhrzeiten: NRW ebenda, [Sachsen](https://www.statistik.sachsen.de/html/presse-wochenvorschau.html)
- Marktberichte: [MNI](https://www.mnimarkets.com/articles/german-state-cpis-come-in-on-the-soft-side-1738314136997),
  [IG](https://www.ig.com/de/nachrichten-und-trading-ideen/deutschland-inflation-mai-laenderdaten-rueckgang-260529)

Code unter [MIT-Lizenz](LICENSE). Code und Auswertung sind mit KI-Unterstützung entstanden.
