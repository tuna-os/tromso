#!/usr/bin/env python3
"""Print one GitHub error annotation for each element that BuildStream failed.

The log of a job needs repository rights. An annotation does not, so a failed
image build names its element and error to every reader.

Usage: report-bst-failures.py CONSOLE_LOG
"""

import re
import sys

# GitHub keeps ten error annotations of a step, of 4096 characters each.
MAX_ANNOTATIONS = 10
MAX_CHARS = 3800

# message-format in buildstream-ci.conf: [wallclock][elapsed][key][action:element]
HEADER = re.compile(r"^\[\d\d:\d\d:\d\d\]\[[-\d:]+\]\[[^\]]*\]\[ *([^:\]]+):([^\]]*?) *\] (\w+) *(.*)$")
# Printed after the last message; not part of a failure.
SUMMARY = re.compile(r"^(Failure|Pipeline|Resolved key) Summary$")
CAUSE = re.compile(r"error|undefined reference|not found|no such file|cannot|denied|failed", re.IGNORECASE)


def failures(lines):
    """Map "action element" to its last failure, without those a retry fixed."""
    found, body = {}, None
    for line in lines:
        if SUMMARY.match(line):
            break
        match = HEADER.match(line)
        if not match:
            if body is not None:
                body.append(line.strip())
            continue
        action, element, kind, text = match.groups()
        name, body = f"{action} {element}", None
        if kind == "SUCCESS":
            found.pop(name, None)
        elif kind in ("FAILURE", "ERROR"):
            found.pop(name, None)
            body = found[name] = [text]
    # "Build" of the whole run fails with its elements and says nothing more.
    elements = {name: text for name, text in found.items() if not name.endswith(" core activity")}
    return elements or found


def shorten(body):
    """The first message, the lines that look like the cause, then the end."""
    lines = [line[:400] for line in body if line and set(line) != {"="}]
    causes = [line for line in lines[1:] if CAUSE.search(line)]
    head = "\n".join(lines[:1] + causes)[:MAX_CHARS // 2]
    tail = "\n".join(lines[1:])
    room = MAX_CHARS - len(head)
    return f"{head}\n--- end of the log ---\n{tail[-room:]}" if tail else head


def annotation(title, message):
    escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return f"::error title={title}::{escaped}"


def main():
    with open(sys.argv[1], encoding="utf-8", errors="replace") as log:
        lines = log.read().splitlines()
    found = list(failures(lines).items())
    if not found:
        # No element failed: a project load error, or a stop from outside.
        if not any(HEADER.match(line) for line in lines):
            print(annotation("BuildStream", "\n".join(lines[-20:])[-MAX_CHARS:]))
        return
    if len(found) > MAX_ANNOTATIONS:
        rest = [name for name, _ in found[MAX_ANNOTATIONS - 1:]]
        found = found[:MAX_ANNOTATIONS - 1] + [(f"{len(rest)} more failures", rest)]
    for name, body in found:
        print(annotation(name, shorten(body)))


if __name__ == "__main__":
    main()
