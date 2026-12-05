"""Terminal brand colors; preserve semantic hot cue colors separately."""
WHITE = "#ffffff"
BLACK = "#000000"
RED = "#e21221"
ANSI_WHITE = "\033[38;2;255;255;255m"
ANSI_BLACK_BG = "\033[48;2;0;0;0m"
ANSI_RED = "\033[38;2;226;18;33m"
RESET = "\033[0m"

# White lettering with a red lower accent, against black.
BANNER_COLORS = (ANSI_WHITE, ANSI_WHITE, ANSI_WHITE, ANSI_WHITE, ANSI_RED, ANSI_RED)

PROMPT_STYLE = {
    "selected": "fg:#ffffff bg:#e21221 bold",
    "option": "fg:#ffffff bg:#000000",
    "frame.border": "fg:#e21221 bg:#000000",
    "frame.label": "fg:#ffffff bg:#000000 bold",
    "placeholder": "",
    "menu": "fg:#ffffff bg:#000000",
}
