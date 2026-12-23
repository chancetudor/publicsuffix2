#!/usr/bin/env python3
"""Compare publicsuffix2 (Rust) with python-publicsuffix2 on the same list.

    pip install publicsuffix2==2.20191221
    cargo build --example parity
    python3 tests/parity/compare.py

Each difference must match one entry in DIFFERENCES. An unknown difference
makes the script fail. A "fix" entry that no longer occurs also makes it fail,
so that the table stays correct.
"""

import collections
import itertools
import pathlib
import subprocess
import sys

import publicsuffix2

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIST = ROOT / "tests/fixtures/public_suffix_list.dat"
BINARY = ROOT / "target/debug/examples/parity"

# (idna, wildcard, strict). The order must match examples/parity.rs.
MODES = list(itertools.product((True, False), (True, False), (False, True)))

ODD_HOSTS = """
WWW.Example.COM
BÜCHER.de
www.食狮.公司.cn
example.com.
.example.com
example.com..
a..com
.
..
com.
 example.com
localhost
foo.example
a.b.foo.example
192.168.0.1
1.1.1.1.
google.*
www.run.app
""".strip("\n").split("\n")


def hosts():
    """Every list name and parent name, with zero to two extra labels."""
    found = set(ODD_HOSTS)
    for line in LIST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        labels = line.split()[0].lstrip("!").replace("*", "zz").split(".")
        for start in range(len(labels)):
            name = ".".join(labels[start:])
            forms = {name}
            if not name.isascii():
                forms.add(name.encode("idna").decode())
            for form in forms:
                found.update((form, "a." + form, "b.a." + form))
    return sorted(found)


# id: (verdict, description, test). The first matching test wins.
# A test gets (host, idna, wildcard, strict, function, rust, python).
DIFFERENCES = {
    "malformed": (
        "keep",
        "Empty labels (a..com, example.com.., '.'): Rust gives None.",
        lambda h, i, w, s, f, r, p: r is None and (".." in h or h == "."),
    ),
    "unlisted-no-wildcard": (
        "keep",
        "wildcard off, strict off, unlisted suffix: Rust gives the last label.",
        lambda h, i, w, s, f, r, p: (
            f == "tld"
            and not w
            and not s
            and p is None
            and r == h.rstrip(".").split(".")[-1]
        ),
    ),
    "punycode-output": (
        "fix",
        "Unicode input: Rust gives Punycode by default. Python keeps Unicode.",
        lambda h, i, w, s, f, r, p: (
            i and not h.isascii() and r is not None and "xn--" in r
        ),
    ),
}


def python_results(psl, host, wildcard, strict):
    return (
        ("tld", psl.get_tld(host, wildcard=wildcard, strict=strict)),
        ("sld", psl.get_sld(host, wildcard=wildcard, strict=strict)),
    )


def main():
    names = hosts()
    run = subprocess.run(
        [str(BINARY), str(LIST)],
        input="".join(n + "\n" for n in names),
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    rows = run.stdout.split("\n")[:-1]
    assert len(rows) == len(names), "Rust and Python host counts differ"

    # For Unicode input, compare both Rust modes with Python idna=False.
    # The Punycode (idna=True) Python list is for Punycode input only.
    unicode_psl = publicsuffix2.PublicSuffixList(str(LIST), idna=False)
    puny_psl = publicsuffix2.PublicSuffixList(str(LIST), idna=True)

    seen = collections.defaultdict(list)
    compared = 0
    for host, row in zip(names, rows):
        fields = iter(None if v == "-" else v for v in row.split("\t"))
        psl = puny_psl if "xn--" in host else unicode_psl
        for idna, wildcard, strict in MODES:
            for function, expected in python_results(psl, host, wildcard, strict):
                actual = next(fields)
                compared += 1
                if actual == expected:
                    continue
                case = (host, idna, wildcard, strict, function, actual, expected)
                key = next(
                    (k for k, (_, _, test) in DIFFERENCES.items() if test(*case)),
                    "unknown",
                )
                seen[key].append(case)

    print(f"{len(names)} hosts, {compared} results compared")
    for key, (verdict, description, _) in DIFFERENCES.items():
        print(f"\n[{verdict}] {key}: {len(seen[key])}\n  {description}")
        for case in seen[key][:3]:
            print("   ", describe(case))

    failed = False
    if seen["unknown"]:
        failed = True
        print(f"\nUNKNOWN differences: {len(seen['unknown'])}")
        for case in seen["unknown"][:30]:
            print("   ", describe(case))
    for key, (verdict, _, _) in DIFFERENCES.items():
        if verdict == "fix" and not seen[key]:
            failed = True
            print(f"\n'{key}' no longer occurs. Remove it from DIFFERENCES.")
    return 1 if failed else 0


def describe(case):
    host, idna, wildcard, strict, function, rust, python = case
    return (
        f"{function}({host!r}) idna={idna} wildcard={wildcard} strict={strict}: "
        f"rust={rust!r} python={python!r}"
    )


if __name__ == "__main__":
    sys.exit(main())
