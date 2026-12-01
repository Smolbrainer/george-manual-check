"""Check the SE 212 george user manual against george itself (see README.md).
Exit code 0 if nothing unexpected, 1 otherwise. Standard library only."""
import argparse
import html
import pathlib
import re
import sys
import time
import urllib.request

MANUAL = "https://student.cs.uwaterloo.ca/~se212/george/george-docs-1/"
GEORGE = "https://student.cs.uwaterloo.ca/~se212/george/ask-george/cgi-bin/george.cgi/check"
HEADER = "#u name\n#a 01\n#q 01\n"
UA = {"User-Agent": "george-manual-check"}

# Text that marks an example as "meant to produce an error".
EXPECTED_MARKERS = [
    (re.compile(r"//.*--\s*Error"), "example shows the expected error in a comment"),
    (re.compile(r"\bby\s+magic\b"), "demonstrates the magic placeholder rule"),
    (re.compile(r"//\s*incorrect", re.I), "labelled incorrect in the manual"),
]
# Phrases in the paragraph before an example that mark it as incomplete on purpose.
EXPECTED_CONTEXT = [
    (re.compile(r"without closing all the branches", re.I), "unfinished proof shown on purpose"),
]
# Errors that only concern the #u / #a / #q header, not the example itself.
HEADER_ERROR = re.compile(r"Missing #\w directive|No questions in file")
UNKNOWN_RULE = re.compile(r"[Uu]nknown [Rr]ule:? ['`](\w+)|'(\w+)' is not a known")

# How to ask george about a list of rule names, per page.
PROBES = {
    "tp": lambda rules: "#check TP\na <-> a\n\n1) a\n" + "".join(
        f"{i}) a by {r}\n" for i, r in enumerate(rules, 2)),
    "nd": lambda rules: "#check ND\na |- a\n\n1) a premise\n" + "".join(
        f"{i}) a by {r} on 1\n" for i, r in enumerate(rules, 2)),
    "st": lambda rules: "#check ST\na |- a\n\n1) a\n2) !a\n" + "".join(
        f"by {r} on 1\n{i}) a\n" for i, r in enumerate(rules, 3)),
    "pc": lambda rules: "#check PC\nproc p(x) {\n    assert(true);\n" + "".join(
        f"    assert(true) by {r};\n" for r in rules) + "}\n",
}


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")


def ask(source):
    req = urllib.request.Request(GEORGE, data=source.encode(), headers={**UA, "Content-type": "text/plain"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read().decode("utf-8", errors="replace")


def plain(fragment):
    # only strip real tags: george's own <->, <=>, <| and <-| must survive
    return html.unescape(re.sub(r"</?[A-Za-z][^<>]*>", "", fragment))


def pages():
    index = fetch(MANUAL + "index.html")
    names = dict.fromkeys(re.findall(r'href="([a-z]+)\.html"', index))
    return [n for n in names if n != "index"]


def examples(page_html):
    """Yield (source, text just before the example) for each #check example."""
    for m in re.finditer(r"<pre[^>]*>(.*?)</pre>", page_html, flags=re.S | re.I):
        src = plain(m.group(1))
        if "#check" in src and not re.search(r"^\s*\.\.\.\s*$", src, flags=re.M):   # skip "..." templates
            yield src.strip("\n"), " ".join(plain(page_html[max(0, m.start() - 600):m.start()]).split())


def listed_rules(page_html):
    """Rule names the page lists: table cells / list items that are a bare identifier."""
    cells = re.findall(r"<(?:td|li)[^>]*>\s*([a-z][a-z0-9_]*)\s*</(?:td|li)>", page_html, flags=re.I)
    return list(dict.fromkeys(cells))


def errors(feedback):
    lines = [l.strip() for l in feedback.splitlines()]
    return [l for l in lines if l.startswith("-- Error") or "syntax errors" in l
            or re.match(r"line \d+:\d+ ", l)]


def expected_reason(src, context):
    for rx, why in EXPECTED_MARKERS:
        if rx.search(src):
            return why
    for rx, why in EXPECTED_CONTEXT:
        if rx.search(context):
            return why
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="write the markdown report to this file")
    ap.add_argument("--delay", type=float, default=1.5, help="seconds between requests to george")
    ap.add_argument("--save", help="directory to save each example as a .grg file")
    a = ap.parse_args()

    problems, notes, rows, version = [], [], [], "?"
    for page in pages():
        page_html = fetch(MANUAL + page + ".html")
        for k, (src, context) in enumerate(examples(page_html), 1):
            name = f"{page}.html example {k}"
            full = src if "#u" in src else HEADER + src
            if a.save:
                d = pathlib.Path(a.save)
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{page}_{k}.grg").write_text(full + "\n", encoding="utf-8")
            feedback = ask(full)
            time.sleep(a.delay)
            m = re.search(r"George Version (\S+)", feedback)
            version = m.group(1) if m else version
            errs = errors(feedback)
            real = [e for e in errs if not HEADER_ERROR.search(e)]
            why = expected_reason(src, context)
            if why and real:
                verdict = "ok (fails as the manual says)"
            elif why:
                verdict = "UNEXPECTED PASS"
                problems.append((name, f"manual presents this as an error ({why}) but george reports none", src, []))
            elif real:
                verdict = "FAILS"
                problems.append((name, "george rejects this example", src, real))
            else:
                verdict = "ok"
            if errs and not real:
                notes.append(f"{name}: only header errors ({'; '.join(errs)})")
            rows.append((name, verdict))
            print(f"{name}: {verdict}", flush=True)

        if page in PROBES:
            rules = listed_rules(page_html)
            if rules:
                feedback = ask(HEADER + PROBES[page](rules))
                time.sleep(a.delay)
                unknown = [x or y for x, y in UNKNOWN_RULE.findall(feedback)]
                unknown = [r for r in rules if r in unknown]
                verdict = "ok" if not unknown else "UNKNOWN: " + ", ".join(unknown)
                rows.append((f"{page}.html rule names ({len(rules)} listed)", verdict))
                print(f"{page}.html rule names ({len(rules)}): {verdict}", flush=True)
                for r in unknown:
                    problems.append((f"{page}.html rule list", f"lists `{r}` but george does not recognize it", None, []))

    out = [f"# george manual check ({time.strftime('%Y-%m-%d')}, George Version {version})", "",
           f"{len(rows)} checks, {len(problems)} problem(s).", ""]
    if problems:
        out.append("## Problems\n")
        for name, what, src, errs in problems:
            out.append(f"### {name}\n\n{what}.\n")
            if errs:
                out.append("```\n" + "\n".join(errs) + "\n```\n")
            if src:
                out.append("```\n" + src + "\n```\n")
    if notes:
        out += ["## Notes\n"] + [f"- {n}" for n in notes] + [""]
    out += ["## All checks\n", "| Check | Result |", "|---|---|"] + [f"| {n} | {v} |" for n, v in rows]
    report = "\n".join(out) + "\n"
    if a.out:
        pathlib.Path(a.out).write_text(report, encoding="utf-8")
        print(f"\nReport written to {a.out}")
    else:
        print("\n" + report)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
