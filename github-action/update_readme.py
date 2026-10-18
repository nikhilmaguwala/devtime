#!/usr/bin/env python3
"""Fetch DevTime stats markdown and splice it between markers in a README. Stdlib only."""
import argparse
import re
import sys
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--url", required=True, help="e.g. https://api.example.com")
ap.add_argument("--token", required=True, help="public share token")
ap.add_argument("--readme", default="README.md")
ap.add_argument("--days", type=int, default=7)
ap.add_argument("--projects", default="false")
a = ap.parse_args()

endpoint = f"{a.url.rstrip('/')}/public/{a.token}/readme.md?days={a.days}&projects={a.projects}"
with urllib.request.urlopen(endpoint, timeout=120) as r:  # first call may wake a sleeping free host
    block = r.read().decode()

text = open(a.readme, encoding="utf-8").read()
pat = re.compile(r"(<!--DEVTIME:START-->).*?(<!--DEVTIME:END-->)", re.S)
if not pat.search(text):
    sys.exit("markers <!--DEVTIME:START--> / <!--DEVTIME:END--> not found in " + a.readme)
new = pat.sub(lambda m: f"{m.group(1)}\n{block}{m.group(2)}", text)
if new != text:
    open(a.readme, "w", encoding="utf-8").write(new)
    print("README updated")
else:
    print("no change")
