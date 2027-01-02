# Änderungsprotokoll verbindlicher Regeln (Clip Arena News)

Nur der Eigentümer darf Regeln ändern. Jede Änderung an `config/rules.json`, `config/rights.json` oder
`src/news/rules.py` braucht hier eine neue Zeile mit dem neuen Fingerabdruck (`bin/clip-arena-news fingerabdruck`).
Ohne passenden Eintrag startet kein Lauf und die Tests schlagen fehl.

| Datum | Regel | Alt | Neu | Freigabe | Fingerabdruck |
|---|---|---|---|---|---|
| 2026-11-30 | Erstfassung | – | 0 € Zusatzkosten; nur belegte Fakten (Quelle je Aussage, News ≥ 2 unabhängige Quellen); zweiter, getrennter Faktencheck (Abweichung = verwerfen); keine privaten Infos/Gerüchte/erfundenen Zitate; Stimme/Figur nie echte Person, Creator sprechen nie selbst; keine fremden Bilder/Logos ohne Eintrag in rights.json; Websites nur mit Erlaubnis (robots.txt/AGB/TDM); Affiliate nur mit „Werbung“; Vorlagen rotieren; keine Secrets, kein Railway/AWS/Azure; 30–60 s, 9:16; erst privat hochladen | Eigentümer (Auftrag vom 30.11.2026) | – |
| 2026-11-30 | Veröffentlichung | Freigabe jeden Abend durch den Eigentümer, sonst nach 24 h verwerfen | **automatisch**: privat hochladen, YouTube schaltet nach 5 min öffentlich – nur mit bestandenem Faktencheck und bestandener Qualitätsprüfung (Modus „freigabe“ bleibt umschaltbar) | Eigentümer (Chat 30.11.2026: „automatische Freigabe, keine Bestätigung von mir notwendig“) | Fingerabdruck: d7b8a61f5b69 |
| 2026-12-01 | Stimme (keine Regel) | Qwen3-TTS (Ersatz Piper) | Chatterbox Multilingual (MIT) mit derselben synthetischen Kanal-Referenz; Ersatz Qwen3-TTS, dann Piper | Eigentümer (Chat 01.12.2026: „binde bitte Chatterbox mit ein“) | – |
| 2026-12-01 | Stimme (keine Regel) | Chatterbox mit alter Referenz, ruhig | Kanal-Stimme v2 `assets/stimme/kanal_stimme_v2.wav` (synthetisch per Beschreibung, „junger Mann, energiegeladen“), Chatterbox lebhaft (exaggeration 0.8) | Eigentümer (Chat 01.12.2026: Hörprobe „4“) | – |
| 2026-12-02 | Stimme (keine Regel) | Chatterbox mit Stimme 4 (`kanal_stimme_v2`, gemessen 254 Hz = weiblich, trotz Beschreibung „junger Mann“) | Qwen3 „Mix 1“ mit männlicher Vorlage `moderator_referenz` (≈ 150 Hz), gleiche Stimme wie Recap; Ersatz Chatterbox, dann Piper; neue Sperre: Vorlage > 165 Hz wird nicht benutzt | Eigentümer (Chat 02.12.2026: Mix 1, beide Kanäle) | – |
| 2027-01-02 | Skript (keine Regel) | Hook → Fakten → Urteil, abgeschlossenes Ende | „Dopamin-Loop“: offene Frage im Hook, Belohnung je Fakt, Auflösung erst im Urteil, Ende geht nahtlos in den Hook über; Quellen- und Faktencheck unverändert; 3 statt 2 Skript-Versuche; abschaltbar über `skript.dopamin_loop` | Eigentümer (Chat 02.01.2027) | – |
