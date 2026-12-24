"""Nginx logging policy for AI Smart Bus (TASK 28C). Standard library only.

Why: Nginx error messages quote the request line WITH its query string, and the
API takes personal data in queries (?search= phone/e-mail). The default access log
formats ("combined", the image's "main") write $request (query included) and
$http_referer (the previous page's full URL, query included).

Policy checked here, on parsed configuration (comments are not directives):
  1. Every ``location`` block has exactly one ``error_log`` directive, at level
     crit, alert or emerg. A missing level means "error", which fails.
  2. Every ``log_format`` avoids variables that carry the query string, the
     Referer, the request body, cookies or the Authorization header.
  3. Every ``access_log`` (other than ``off``) names a format defined in the
     checked files that passes rule 2; no format means "combined", which fails.

Used by scripts/check_deploy_config.py; tested by scripts/tests/test_nginx_log_policy.py.
"""

import re
from dataclasses import dataclass
from typing import List, Optional

SAFE_ERROR_LEVELS = frozenset({"crit", "alert", "emerg"})
# Variables whose value can contain the query string, the Referer URL, the body,
# cookies or credentials.
BANNED_VARIABLES = frozenset({
    "request", "request_uri", "args", "query_string", "is_args",
    "http_referer", "request_body", "http_authorization", "http_cookie",
})
BANNED_PREFIXES = ("arg_", "cookie_")
_VARIABLE = re.compile(r"\$(?:\{(\w+)\}|(\w+))")


class ParseError(ValueError):
    pass


@dataclass
class Node:
    name: str
    args: List[str]
    line: int
    block: Optional[List["Node"]] = None

    @property
    def children(self):
        return self.block or []


def tokenize(text):
    """Yield (token, line). Comments start with '#' where a token may start."""
    i, n, line = 0, len(text), 1
    while i < n:
        c = text[i]
        if c == "\n":
            line += 1
            i += 1
        elif c.isspace():
            i += 1
        elif c == "#":
            while i < n and text[i] != "\n":
                i += 1
        elif c in "{};":
            yield c, line
            i += 1
        elif c in "'\"":
            quote, start_line, j, buf = c, line, i + 1, []
            while j < n and text[j] != quote:
                if text[j] == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                    continue
                if text[j] == "\n":
                    line += 1
                buf.append(text[j])
                j += 1
            if j >= n:
                raise ParseError(f"unterminated quote starting on line {start_line}")
            yield "".join(buf), start_line
            i = j + 1
        else:
            j, buf = i, []
            while j < n and not text[j].isspace() and text[j] not in ";{}'\"":
                if text[j] == "$" and j + 1 < n and text[j + 1] == "{":
                    end = text.find("}", j)
                    if end == -1:
                        raise ParseError(f"unterminated ${{ on line {line}")
                    buf.append(text[j:end + 1])
                    j = end + 1
                    continue
                buf.append(text[j])
                j += 1
            yield "".join(buf), line
            i = j


def parse(text):
    """Return the list of top-level directives (Node)."""
    tokens = list(tokenize(text))
    pos = 0

    def block(depth):
        nonlocal pos
        out = []
        while pos < len(tokens):
            tok, line = tokens[pos]
            if tok == "}":
                if depth == 0:
                    raise ParseError(f"unexpected '}}' on line {line}")
                pos += 1
                return out
            if tok in ("{", ";"):
                raise ParseError(f"unexpected '{tok}' on line {line}")
            name, args = tok, []
            pos += 1
            while pos < len(tokens) and tokens[pos][0] not in ("{", ";", "}"):
                args.append(tokens[pos][0])
                pos += 1
            if pos >= len(tokens) or tokens[pos][0] == "}":
                raise ParseError(f"directive '{name}' on line {line} is not terminated")
            if tokens[pos][0] == ";":
                pos += 1
                out.append(Node(name, args, line))
            else:
                pos += 1
                out.append(Node(name, args, line, block(depth + 1)))
        if depth:
            raise ParseError("missing '}' at end of file")
        return out

    return block(0)


def walk(nodes, parents=()):
    for node in nodes:
        yield node, parents
        if node.block is not None:
            yield from walk(node.block, parents + (node,))


def _where(node, parents):
    servers = [p for p in parents if p.name == "server"]
    listen = ""
    if servers:
        for d in servers[-1].children:
            if d.name == "listen":
                listen = " ".join(d.args)
                break
    return f"line {node.line} location {' '.join(node.args)}" + (f" (server listen {listen})" if listen else "")


def location_error_log_problems(nodes):
    """Return (number of locations, list of problems) for policy rule 1."""
    problems, count = [], 0
    for node, parents in walk(nodes):
        if node.name != "location" or node.block is None:
            continue
        count += 1
        logs = [d for d in node.children if d.name == "error_log"]
        where = _where(node, parents)
        if not logs:
            problems.append(f"{where}: no error_log")
            continue
        if len(logs) > 1:
            problems.append(f"{where}: {len(logs)} error_log directives (Nginx writes to every one)")
        for d in logs:
            level = d.args[1] if len(d.args) > 1 else "error"
            if level not in SAFE_ERROR_LEVELS:
                problems.append(f"{where}: error_log level '{level}' on line {d.line} (must be crit, alert or emerg)")
    return count, problems


def format_variables(node):
    """Variable names used in a log_format directive's format strings, lower-cased:
    Nginx variable names are case-insensitive ($REQUEST_URI is $request_uri;
    checked at run time in TASK 28D)."""
    strings = [a for a in node.args[1:] if not a.startswith("escape=")]
    names = []
    for s in strings:
        for braced, plain in _VARIABLE.findall(s):
            names.append((braced or plain).lower())
    return names


def banned_in(names):
    lowered = {v.lower() for v in names}  # case-insensitive, as in Nginx
    return sorted({v for v in lowered if v in BANNED_VARIABLES or v.startswith(BANNED_PREFIXES)})


def log_format_problems(nodes):
    """Return ({format name: variable names}, problems) for policy rule 2."""
    formats, problems = {}, []
    for node, _ in walk(nodes):
        if node.name != "log_format":
            continue
        if not node.args:
            problems.append(f"line {node.line}: log_format without a name")
            continue
        names = format_variables(node)
        formats[node.args[0]] = names
        bad = banned_in(names)
        if bad:
            problems.append(f"line {node.line}: log_format {node.args[0]} uses {', '.join('$' + b for b in bad)}")
    return formats, problems


def access_log_problems(nodes, formats):
    """Policy rule 3, given formats from every checked file. Returns problems."""
    problems = []
    for node, _ in walk(nodes):
        if node.name != "access_log" or not node.args or node.args[0] == "off":
            continue
        fmt = node.args[1] if len(node.args) > 1 and "=" not in node.args[1] else "combined"
        if fmt not in formats:
            problems.append(f"line {node.line}: access_log uses format '{fmt}', not defined in the checked files"
                            + (" (the built-in 'combined' writes $request and $http_referer)" if fmt == "combined" else ""))
        elif banned_in(formats[fmt]):
            problems.append(f"line {node.line}: access_log uses unsafe format '{fmt}'")
    return problems


def servers_without_access_log(nodes):
    """Server blocks with no access_log directive of their own (they inherit)."""
    out = []
    for node, _ in walk(nodes):
        if node.name == "server" and node.block is not None and not any(d.name == "access_log" for d in node.children):
            out.append(f"line {node.line}")
    return out
