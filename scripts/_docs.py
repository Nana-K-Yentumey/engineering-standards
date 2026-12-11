"""Documentation checks: relative links in Markdown and commands in README code blocks.

Pure functions over text. Callers pass an `exists` predicate that answers whether a
repository-relative path is a file or folder in the repository.
"""

from __future__ import annotations

import posixpath
import re
import shlex
from collections.abc import Callable, Iterable, Sequence
from urllib.parse import unquote

Exists = Callable[[str], bool]

MARKDOWN_FILE = re.compile(r"\.(?:md|markdown)$", re.IGNORECASE)
FENCE_OPEN = re.compile(r"^\s{0,3}(?P<fence>`{3,}|~{3,})\s*(?P<info>[\w+-]*)")
INLINE_CODE = re.compile(r"(`+).*?\1")
LINK_PATTERNS = (
    re.compile(r"!?\[[^\]]*\]\(\s*<?(?P<target>[^)\s>]+)>?[^)]*\)"),  # [text](target "title")
    re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(?P<target>[^\s>]+)"),  # [label]: target
    re.compile(r"\b(?:src|href)\s*=\s*[\"'](?P<target>[^\"']+)[\"']", re.IGNORECASE),  # HTML
)
NOT_A_FILE_LINK = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)|\{\{", re.IGNORECASE)

SHELL_LANGUAGES = frozenset({"bash", "sh", "shell", "zsh", "console"})
PROMPT = re.compile(r"^\s*\$\s+")
SHELL_COMMENT = re.compile(r"(^|\s)#.*$")
COMMAND_SEPARATORS = frozenset({"&&", "||", ";", "|", "&"})
INTERPRETERS = frozenset({"python", "python3", "bash", "sh", "zsh", "node", "ruby", "perl", "pwsh"})
SCRIPT_SUFFIXES = (".py", ".sh", ".bash", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".ps1")
RUNS_INLINE_CODE = frozenset({"-m", "-c", "-e"})
UNCHECKABLE = re.compile(r"[$*?~<>{}\[\]]")


def broken_links(markdown_path: str, markdown: str, exists: Exists) -> list[tuple[int, str]]:
    """(line, target) for each relative link or image whose file doesn't exist."""
    broken = []
    for number, target in markdown_links(markdown):
        path = link_path(markdown_path, target)
        if path is not None and not exists(path):
            broken.append((number, target))
    return broken


def markdown_links(markdown: str) -> Iterable[tuple[int, str]]:
    """(line, target) for each link, image or reference definition outside code."""
    for number, line, fence_info in _classify_lines(markdown):
        if fence_info is not None:
            continue
        visible = INLINE_CODE.sub("", line)
        for pattern in LINK_PATTERNS:
            for match in pattern.finditer(visible):
                yield number, match.group("target")


def link_path(markdown_path: str, target: str) -> str | None:
    """The repository path a link points at; None for external, anchor, placeholder or outside links.

    Resolves like GitHub: relative to the Markdown file's folder, or to the repository root when
    the target starts with '/'.
    """
    if NOT_A_FILE_LINK.search(target):
        return None
    target = unquote(target.split("#", 1)[0].split("?", 1)[0])
    if not target:
        return None
    base = "" if target.startswith("/") else posixpath.dirname(markdown_path)
    path = posixpath.normpath(posixpath.join(base, target.lstrip("/")))
    return None if path == ".." or path.startswith("../") else path


def missing_command_files(markdown: str, exists: Exists) -> list[tuple[int, str]]:
    """(line, operand) for README commands that run or copy repository files which don't exist."""
    missing = []
    directory = ""
    for number, command in shell_commands(markdown):
        if command[0] == "cd":
            directory = _change_directory(directory, command[1:], exists)
            continue
        for operand in file_operands(command):
            path = posixpath.normpath(posixpath.join(directory, operand))
            if path != ".." and not path.startswith("../") and not exists(path):
                missing.append((number, operand))
    return missing


def shell_commands(markdown: str) -> Iterable[tuple[int, list[str]]]:
    """(line, tokens) for each simple command in bash, sh, shell, zsh or console code blocks."""
    for number, line, fence_info in _classify_lines(markdown):
        if fence_info not in SHELL_LANGUAGES:
            continue
        if fence_info == "console" and not PROMPT.match(line):
            continue  # console blocks mix commands ('$ ...') with their output
        for command in split_commands(line):
            yield number, command


def split_commands(line: str) -> list[list[str]]:
    """Split one shell line into simple commands, dropping a leading prompt and any comment."""
    text = SHELL_COMMENT.sub("", PROMPT.sub("", line, count=1))
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:
        return []  # unbalanced quotes: don't guess
    commands: list[list[str]] = [[]]
    for token in tokens:
        if token in COMMAND_SEPARATORS:
            commands.append([])
        else:
            commands[-1].append(token)
    return [command for command in commands if command]


def file_operands(command: Sequence[str]) -> list[str]:
    """Arguments of one command that should name files in the repository."""
    candidates = [command[0]] if command[0].startswith(("./", "../")) else []
    for index, word in enumerate(command):
        if word in INTERPRETERS or (index == 0 and word == "cp"):
            operand = _first_operand(command[index + 1 :])
            if operand is not None and (word == "cp" or "/" in operand or operand.endswith(SCRIPT_SUFFIXES)):
                candidates.append(operand)
            break
    return [candidate for candidate in candidates if not UNCHECKABLE.search(candidate)]


def _first_operand(arguments: Sequence[str]) -> str | None:
    """The first argument that isn't an option; None when the command runs a module or inline code."""
    for argument in arguments:
        if argument in RUNS_INLINE_CODE:
            return None
        if not argument.startswith("-"):
            return argument
    return None


def _change_directory(current: str, arguments: Sequence[str], exists: Exists) -> str:
    """Follow `cd` into repository folders; any other target (the clone folder, ~) means the root."""
    if not arguments:
        return ""
    target = posixpath.normpath(posixpath.join(current, arguments[0]))
    if target == ".":
        return ""
    return target if not target.startswith("..") and exists(target) else current


def _classify_lines(markdown: str) -> Iterable[tuple[int, str, str | None]]:
    """(line, text, fence info) for each line; the info is None outside fenced code blocks.

    Fence lines themselves are skipped. Inside a block the info is its language, or '' if none.
    """
    fence: str | None = None
    info = ""
    for number, line in enumerate(markdown.splitlines(), start=1):
        if fence is None:
            opening = FENCE_OPEN.match(line)
            if opening:
                fence, info = opening.group("fence"), opening.group("info").lower()
            else:
                yield number, line, None
        elif line.strip().startswith(fence) and not line.strip().strip(fence[0]):
            fence = None
        else:
            yield number, line, info
