"""Zahlen für die Sprachausgabe ausschreiben (64 → vierundsechzig, 50.000 Euro → fünfzigtausend Euro,
1,5 Millionen → eins Komma fünf Millionen). Die Untertitel behalten die Ziffern."""
import re

_E = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf",
      "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"]
_Z = ["", "", "zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig"]


def _unter_tausend(n, ein="ein"):
    if n < 20:
        return {1: ein}.get(n, _E[n]) if n else ""
    if n < 100:
        e, z = n % 10, n // 10
        return (({1: "ein"}.get(e, _E[e]) + "und") if e else "") + _Z[z]
    h, r = divmod(n, 100)
    return ("ein" if h == 1 else _E[h]) + "hundert" + _unter_tausend(r, ein)


def ganzzahl(n):
    n = int(n)
    if n == 0:
        return "null"
    if n < 0:
        return "minus " + ganzzahl(-n)
    if n >= 10 ** 12:
        return str(n)
    teile = []
    mrd, n = divmod(n, 10 ** 9)
    mio, n = divmod(n, 10 ** 6)
    tsd, n = divmod(n, 1000)
    if mrd:
        teile.append("eine Milliarde" if mrd == 1 else _unter_tausend(mrd) + " Milliarden")
    if mio:
        teile.append("eine Million" if mio == 1 else _unter_tausend(mio) + " Millionen")
    rest = (_unter_tausend(tsd) + "tausend" if tsd else "") + (_unter_tausend(n, "eins") if n else "")
    if rest:
        teile.append(rest)
    return " ".join(teile)


_NUM = re.compile(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?(?![\w])")


MONATE = "Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"
_ORD = {1: "erste", 3: "dritte", 7: "siebte", 8: "achte"}


def ordinal(n):
    """28 → achtundzwanzigsten (Datum: „am 28. November“)."""
    if n < 20:
        return (_ORD.get(n) or _E[n] + "te") + "n"
    return ganzzahl(n) + "sten"


def modellnummer(digits):
    """Grafikkarten-Modelle werden paarweise gesprochen: 5070 → fünfzig siebzig, 9070 → neunzig siebzig."""
    if len(digits) == 4:
        a, b = int(digits[:2]), int(digits[2:])
        return ganzzahl(a) + " " + ("hundert" if b == 0 else ganzzahl(b))
    return ganzzahl(int(digits))


def ausschreiben(text):
    text = re.sub(r"\b(\d{1,2})\.\s+(" + MONATE + r")\b", lambda m: ordinal(int(m.group(1))) + " " + m.group(2), text)
    text = re.sub(r"\b([A-Z]{2,4})\s+(\d{4})(?![\d.,])", lambda m: m.group(1) + " " + modellnummer(m.group(2)), text)

    def rep(m):
        ganz = ganzzahl(m.group(1).replace(".", ""))
        if m.group(2):
            ganz += " Komma " + " ".join(_E[int(d)] for d in m.group(2))
        return ganz
    t = _NUM.sub(rep, text)
    t = t.replace("%", " Prozent").replace("€", " Euro")
    return re.sub(r"\s+", " ", t).strip()
