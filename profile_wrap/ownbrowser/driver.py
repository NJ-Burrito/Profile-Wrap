"""The owner's own Chrome or Edge, read and pressed through Windows accessibility.

No debugging port, no second sign-in, no injected script and no saved login state: this sees what is on
the owner's screen, the way a screen reader does. Only tabs on LinkedIn's site are touched, and the
message panel inside a page is cut out before anything is returned.
"""
from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass
from typing import Any, List, Optional

SITE = re.compile(r"^(?:https?://)?(?:[\w-]+\.)?linkedin\.com(?:[/?#]|$)", re.I)
# Places that stay closed: private messages, sign-in and security pages, account settings.
CLOSED_PATHS = ("messaging", "login", "uas", "checkpoint", "psettings", "mypreferences")  # profile-wrap-compliance-allow: credentials
MESSAGE_PANEL = re.compile(r"\bmsg-|messaging", re.I)
IDLE_SECONDS = 3


class BrowserError(Exception):
    """Something the owner has to do or know. The message says what."""


@dataclass
class Node:
    kind: str
    name: str
    ref: Any = None
    pressed: bool = False


def page_allowed(url: str) -> Optional[str]:
    """None when the page may be read, else why not."""
    if not SITE.match(url.strip()):
        return "this tab is not on linkedin.com; profile-wrap reads no other site"
    path = re.sub(r"^(?:https?://)?[^/]+", "", url.strip()).lstrip("/").lower()
    if re.split(r"[/?#]", path)[0] in CLOSED_PATHS:
        return "messages, sign-in and settings pages are never read"
    return None


def is_message_panel(class_name: str, element_id: str, name: str) -> bool:
    return bool(MESSAGE_PANEL.search(class_name) or MESSAGE_PANEL.search(element_id)
                or re.match(r"(?:messaging|المراسلة|الرسائل)\b", name.strip(), re.I) and len(name) < 40)


class WindowsDriver:
    """One browser window whose front tab title contains ``title``."""

    def __init__(self, title: str):
        if sys.platform != "win32":
            raise BrowserError("the own-browser lane needs Windows; use copy mode here")
        try:
            import comtypes
            import uiautomation
        except ImportError as exc:
            raise BrowserError(f"{exc.name} is missing; reinstall profile-wrap") from None
        self.a, self.COMError = uiautomation, comtypes.COMError
        every = [w for w in self.a.GetRootControl().GetChildren() if w.ClassName == "Chrome_WidgetWin_1"
                 and re.search(r" - (?:Google Chrome|.*Microsoft.* Edge)\W*$", w.Name)]
        hits = [w for w in every if title.lower() in w.Name.lower()]
        if len(hits) != 1:
            raise BrowserError(f"{len(hits)} browser windows have a front tab titled like {title!r}; "
                               "put the LinkedIn tab in front, or give more of its title")
        self.w = hits[0]

    def _page(self) -> Any:
        front = None
        try:
            for i in range(40):
                try:
                    docs = [c for c, _d in self.a.WalkControl(self.w, maxDepth=14)
                            if c.ControlTypeName == "DocumentControl" and c.Name
                            and c.BoundingRectangle.width() > 0 and c.GetFirstChildControl()]
                    if docs:
                        return max(docs, key=lambda d: d.BoundingRectangle.width() * d.BoundingRectangle.height())
                    if i == 3:  # a window that was never on screen has drawn nothing yet
                        self._wait_for_idle()
                        front = self.a.GetForegroundControl()
                        self.w.SetActive()  # type: ignore[attr-defined]
                except self.COMError:
                    pass
                time.sleep(.3)
        finally:
            if front:
                front.SetActive()  # type: ignore[attr-defined]
        raise BrowserError("the page gave nothing to read; click that tab once, then try again")

    def url(self) -> str:
        p = self._page().GetPattern(self.a.PatternId.ValuePattern)
        return p.Value if p else ""

    def nodes(self) -> List[Node]:
        for _ in range(6):
            try:
                out: List[Node] = []
                self._walk(self._page(), 0, out)
                return out
            except self.COMError:  # the page redrew while it was read
                time.sleep(.4)
        raise BrowserError("the page keeps changing; try again")

    def _walk(self, c: Any, depth: int, out: List[Node]) -> None:
        name = c.Name or ""
        if depth > 80 or len(out) > 6000 or is_message_panel(c.ClassName or "", c.AutomationId or "", name):
            return
        kind = c.ControlTypeName[:-7]
        pressed = False
        if kind == "Button":
            t = c.GetPattern(self.a.PatternId.TogglePattern)
            pressed = bool(t and t.ToggleState == self.a.ToggleState.On)
        out.append(Node(kind, name, c, pressed))
        for child in c.GetChildren():
            self._walk(child, depth + 1, out)

    def press(self, node: Node) -> None:
        s = node.ref.GetPattern(self.a.PatternId.ScrollItemPattern)
        if s:
            s.ScrollIntoView()
        for pattern, act in (("InvokePattern", "Invoke"), ("TogglePattern", "Toggle"),
                             ("SelectionItemPattern", "Select"), ("ExpandCollapsePattern", "Expand")):
            p = node.ref.GetPattern(getattr(self.a.PatternId, pattern))
            if p:
                getattr(p, act)()
                return
        raise BrowserError(f"{node.name!r} cannot be pressed")

    def text(self, node: Node) -> str:
        p = node.ref.GetPattern(self.a.PatternId.ValuePattern)
        return (p.Value if p else "").replace("\r\n", "\n")

    def fill(self, node: Node, text: str) -> None:
        p = node.ref.GetPattern(self.a.PatternId.ValuePattern)
        if not p or p.IsReadOnly:
            raise BrowserError(f"{node.name!r} cannot be filled")
        p.SetValue(text)

    def scroll(self, pages: int) -> float:
        best = None
        for n in self.nodes():
            p = n.ref.GetPattern(self.a.PatternId.ScrollPattern)
            if p and p.VerticallyScrollable:
                r = n.ref.BoundingRectangle
                if not best or r.width() * r.height() > best[0]:
                    best = (r.width() * r.height(), p)
        if not best:
            raise BrowserError("nothing scrolls on this page")
        p = best[1]
        for _ in range(abs(pages)):
            step = p.VerticalViewSize * .8 * (1 if pages > 0 else -1)
            p.SetScrollPercent(-1, min(100, max(0, p.VerticalScrollPercent + step)))
            time.sleep(2)
        return float(p.VerticalScrollPercent)

    def _wait_for_idle(self, patience: int = 60) -> None:
        import ctypes

        class Last(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        end = time.time() + patience
        while True:
            last = Last(ctypes.sizeof(Last))
            ctypes.windll.user32.GetLastInputInfo(ctypes.byref(last))
            if ((ctypes.windll.kernel32.GetTickCount() - last.dwTime) & 0xFFFFFFFF) / 1000 >= IDLE_SECONDS:
                return
            if time.time() > end:
                raise BrowserError("you are using the keyboard or mouse; nothing was taken, try again later")
            time.sleep(.2)
