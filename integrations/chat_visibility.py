"""Presentation only for plain chat content, independent of the model runtime.

One instance per response. Feed only assistant text. Forward native tool,
approval, status, reasoning and usage events separately. A marker is never a
tool request. This is not an HTML sanitizer or an authorization mechanism.
"""

import re

NOTICE = (
    "Hermes devolvió una llamada de herramienta como texto. "
    "Revisa la actividad del agente antes de repetir la petición."
)
EMPTY = (
    "Hermes terminó sin texto visible. "
    "Comprueba el historial y la actividad del agente antes de repetir la petición."
)

_LIMIT = 128
_BLANK = " \t\r\n\ufeff\u200b"
_WRAPPER = "<tool_call>"
_TAGS = ("<function=", "<parameter=")
_CHILDREN = _TAGS + ('{"', '{\\"')
_ENTITY = re.compile(r"&(?:[lg]t?)?$")
_SPACE = re.compile(r"[ \t\r\n]+(?=[=>]|$)")
_SPECIAL = re.compile(r"[<&\x60~\r\n]")


def _normal(s):
    """Match a bounded candidate. Visible content always uses the source bytes."""
    s = s.casefold().replace("\ufeff", "").replace("\u200b", "")
    s = s.replace("&lt;", "<").replace("&gt;", ">")
    return _SPACE.sub("", _ENTITY.sub("", s))


def _verdict(s, start):
    head = _normal(s)
    if head in _TAGS or (start and head == _WRAPPER):
        return "block"
    if any(tag.startswith(head) for tag in (_WRAPPER, *_TAGS)):
        return "wait"
    if head.startswith(_WRAPPER):
        child = head[len(_WRAPPER) :].lstrip()
        if child in _CHILDREN:
            return "block"
        if any(tag.startswith(child) for tag in _CHILDREN):
            return "wait"
    return "text"


def use_chat_guard(session_header):
    """Cover the default OpenAI-compatible chat and the known Pipe convention."""
    return isinstance(session_header, str) and (
        not session_header.strip()
        or re.fullmatch(r"owui-[0-9a-f]{64}", session_header.strip()) is not None
    )


class ChatContent:
    """Hold only ambiguous prefixes. Stop at a generated envelope outside Markdown.

    The rest of the text cannot prove an operation succeeded. Keep delivering
    progress and approvals in the caller, then flush a single notice at EOF.
    """

    def __init__(self):
        self._pending = ""
        self._start = True
        self._ticks = 0
        self._fence = None
        self._inline = 0
        self._closed = False
        self._visible = False
        self.blocked = False
        self._awaiting_reply = False

    def tool_completed(self):
        """Resume only on a trusted lifecycle event, never on a model-generated tag.

        A completion ends a tool round. It does not imply that the tool succeeded.
        Keep the notice pending until the next round has produced visible text.
        """
        if self._closed:
            raise ValueError("La respuesta ya está cerrada")
        if not self.blocked:
            return False
        self._awaiting_reply = True
        self.blocked = False
        self._start = True
        return True

    def _mark(self):
        ticks = self._ticks
        self._ticks = 0
        if not ticks:
            return
        if self._start and abs(ticks) >= 3:
            if self._fence is None:
                self._fence = ticks
            elif ticks * self._fence > 0 and abs(ticks) >= abs(self._fence):
                self._fence = None
        elif not self._fence and ticks > 0:
            if not self._inline:
                self._inline = ticks
            elif self._inline == ticks:
                self._inline = 0
        self._start = False

    def feed(self, text):
        if self._closed or not isinstance(text, str):
            raise ValueError("Se esperaba un fragmento de texto en una respuesta abierta")
        if self.blocked or not text:
            return ""
        if not self._pending and not self._ticks and not _SPECIAL.search(text):
            if text.strip(_BLANK):
                self._start = False
                self._visible = True
                self._awaiting_reply = False
            return text

        out = []
        for ch in text:
            if self._pending:
                verdict = _verdict(self._pending + ch, self._start)
                if verdict == "block" or (verdict == "wait" and len(self._pending) >= _LIMIT):
                    self.blocked = True
                    self._pending = ""
                    break
                if verdict == "wait":
                    self._pending += ch
                    continue
                out.append(self._pending)
                self._start = self._pending.endswith(("\n", "\r"))
                self._pending = ""
            tick = 1 if ch == chr(96) else -1 if ch == "~" else 0
            if self._ticks and tick * self._ticks <= 0:
                self._mark()
            if tick:
                self._ticks += tick
            elif ch in "\r\n":
                self._start = True
                self._inline = 0
            elif not self._inline and not self._fence and ch in "<&":
                self._pending = ch
                continue
            elif ch not in _BLANK:
                self._start = False
            out.append(ch)
        result = "".join(out)
        if result.strip(_BLANK):
            self._visible = True
            self._awaiting_reply = False
        return result

    def finish(self, *, explain_empty=False):
        if self._closed:
            return ""
        self._closed = True
        tail = self._pending
        self._pending = ""
        if tail:
            head = _normal(tail)
            if head.startswith(("<function", "<parameter")) or (
                self._start and head.startswith("<tool_ca")
            ) or (head.startswith(_WRAPPER) and head[len(_WRAPPER) :].strip().startswith(("<", "{"))):
                self.blocked = True
        if self.blocked or (self._awaiting_reply and not tail.strip(_BLANK)):
            return ("\n\n" if self._visible else "") + NOTICE
        if explain_empty and not self._visible and not tail.strip(_BLANK):
            return EMPTY
        return tail


def visible_answer(text, *, explain_empty=False):
    """Equivalent handling when the whole reply is available."""
    stream = ChatContent()
    return stream.feed(text) + stream.finish(explain_empty=explain_empty)
