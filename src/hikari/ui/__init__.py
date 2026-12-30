"""Terminal UI: theme, banner, dashboard, messages, prompts."""
from ..core.progress import set_hook
from .header import banner
from .dashboard import menu, target_info
from .messages import error, footer, section, spinner, success, warning
from .paint import ask, paint, say
from .prompts import ask_choice, confirm, pause
from .term import clear_screen, color, panel_width, strip_ansi, terminal_width, visible_len
from .theme import BOLD, DIM, IDENTITY, RESET, SEP

set_hook(spinner)

__all__ = [
    "ask", "paint", "say", "banner", "menu", "target_info", "error", "footer", "section", "spinner", "success", "warning",
    "ask_choice", "confirm", "pause", "clear_screen", "color", "panel_width", "strip_ansi",
    "terminal_width", "visible_len", "BOLD", "DIM", "IDENTITY", "RESET", "SEP",
]
