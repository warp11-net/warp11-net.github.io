#!/usr/bin/env python3
"""Make the warp11.net screens for the D-Modem BBS and dmodem-login.

This script writes these files:

  bbs/screens/NAME.ans     ANSI art, CP437, 16 colours, with a SAUCE record
  bbs/screens/NAME.asc     text with {tags}, for all text terminals
  bbs/screens/NAME.3270    text with {colour} tags, for 3270 terminals
  bbs/dmodem-login/banner.ans
                           the login art for dmodem-login (no @-codes)

NAME is logon, newuser, welcome and goodbye. The BBS shows these four
screens automatically (refer to docs/bbs-integration.md).

The script also puts the logon screen into index.html, between the
"logon:begin" and "logon:end" comments, as SVG. Thus, the web page shows
the same screen that a caller sees.

Use only the Python standard library. Run it from any directory:

    python3 tools/screens.py
"""
import datetime
import html
import os
import re
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCREENS = os.path.join(ROOT, "bbs", "screens")
LOGIN = os.path.join(ROOT, "bbs", "dmodem-login")
COLS = 80

# Brand colour: (24-bit hex, 16-colour index). Refer to the brand guide.
PAL = {
    "black": ("#000000", 0), "tangerine": ("#ff9c40", 3), "peach": ("#ffb27a", 7),
    "sand": ("#ffd7a8", 11), "orchid": ("#c98fd6", 5), "periwinkle": ("#9a9cff", 12),
    "sky": ("#8ec8ff", 6), "brick": ("#e0634f", 1), "ink": ("#f5ecdf", 15),
    "muted": ("#9d927f", 8),
}
# A classic terminal has only colours 0-7 behind the letters.
BG16 = {"sand": 3, "periwinkle": 4, "ink": 7, "muted": 0}

# Brand colour: the tags of a text screen (.asc) and of a 3270 screen.
# Each entry sets {bright} or {normal}, so that it does not keep the brightness of the entry before it.
ASC = {
    "tangerine": "{normal}{yellow}", "peach": "{normal}{white}", "sand": "{bright}{yellow}",
    "orchid": "{normal}{magenta}", "periwinkle": "{bright}{blue}", "sky": "{normal}{cyan}",
    "brick": "{normal}{red}", "ink": "{bright}{white}", "muted": "{normal}{white}",
}
T3270 = {
    "tangerine": "{normal}{yellow}", "peach": "{normal}{white}", "sand": "{bright}{yellow}",
    "orchid": "{normal}{pink}", "periwinkle": "{normal}{blue}", "sky": "{normal}{turquoise}",
    "brick": "{normal}{red}", "ink": "{bright}{white}", "muted": "{default}",
}

# The bar colours, in palette order.
SEQ = ["tangerine", "peach", "orchid", "periwinkle", "sky", "sand", "brick"]

# Block letters, 5 rows. "#" is a black pixel on the block colour.
GLYPHS = {
    "W": ["#...#", "#...#", "#.#.#", "#.#.#", ".#.#."],
    "A": [".##.", "#..#", "####", "#..#", "#..#"],
    "R": ["###.", "#..#", "###.", "#.#.", "#..#"],
    "P": ["###.", "#..#", "###.", "#...", "#..."],
    "1": [".#.", "##.", ".#.", ".#.", "###"],
}


class Grid:
    """A screen of character cells. Each cell has text, a letter colour and a background colour.

    Usually the text of a cell is one character. An @-code (for example @NODE:2@) is in
    one cell, and the cells that it fills when the BBS shows it are empty (""). The
    "sample" of a cell is the text that the web page shows in place of the code.
    """

    def __init__(self, rows):
        """Make an empty, black grid of 80 columns and the given number of rows."""
        self.rows = rows
        self.c = [[[" ", "ink", "black", None] for _ in range(COLS)] for _ in range(rows)]

    def put(self, r, col, ch, fg="ink", bg="black"):
        """Set one cell. Ignore a cell that is not on the grid."""
        if 0 <= r < self.rows and 0 <= col < COLS:
            self.c[r][col] = [ch, fg, bg, None]

    def text(self, r, col, s, fg="ink", bg="black"):
        """Write a line of text, one character in each cell, from the given column."""
        for i, ch in enumerate(s):
            self.put(r, col + i, ch, fg, bg)

    def right(self, r, end, s, fg="ink", bg="black"):
        """Write a line of text that ends just before column `end`."""
        self.text(r, end - len(s), s, fg, bg)

    def code(self, r, col, code, width, sample, fg="ink", bg="black"):
        """Write an @-code that fills `width` cells. The web page shows `sample` there."""
        self.put(r, col, code, fg, bg)
        self.c[r][col][3] = sample.ljust(width)[:width]
        for k in range(1, width):
            self.put(r, col + k, "", fg, bg)

    def fill(self, r0, r1, c0, c1, colour):
        """Fill a rectangle with the given background colour."""
        for r in range(r0, r1 + 1):
            for col in range(c0, c1 + 1):
                self.put(r, col, " ", "ink", colour)

    def block(self, r0, r1, c0, c1, colour, left=False, right=False):
        """Draw a console block. Half-block characters make the round ends on a tall block."""
        self.fill(r0, r1, c0, c1, colour)
        if r1 - r0 >= 2:
            for r, ch in ((r0, "▄"), (r1, "▀")):
                if left:
                    self.put(r, c0, ch, colour, "black")
                if right:
                    self.put(r, c1, ch, colour, "black")

    def word(self, r, col, s):
        """Draw block letters in black on a block that is already filled.

        Each pixel is two columns wide, so that it is almost square in an 8x16 cell.
        """
        for ch in s:
            g = GLYPHS[ch]
            for dr, row in enumerate(g):
                for dc, px in enumerate(row):
                    if px == "#":
                        self.put(r + dr, col + 2 * dc, " ", "ink", "black")
                        self.put(r + dr, col + 2 * dc + 1, " ", "ink", "black")
            col += 2 * len(g[0]) + 2

    def bars(self, r, cols, widths, half=None, start=2):
        """Draw a row of console bars. `half` is "top" or "bottom" for half-height bars."""
        ch = {"top": "▀", "bottom": "▄", None: "█"}[half]
        col = start
        for c, w in zip(cols, widths):
            for k in range(w):
                self.put(r, col + k, ch, c, "black")
            col += w + 1

    def tab(self, r, colour, s, fg):
        """Draw a short colour tab at column 2, then a line of text after it."""
        self.put(r, 2, "▐", colour)
        self.text(r, 3, "      ", "ink", colour)
        self.put(r, 9, "▌", colour)
        self.text(r, 11, s, fg)


def word_width(s):
    """Give the width in columns of a word in block letters."""
    return 2 * sum(len(GLYPHS[c][0]) for c in s) + 2 * (len(s) - 1)


def logo(g, top, node=True):
    """Draw the full logo on rows top to top+6, and the status lines under it.

    Return the column after the logo. When `node` is true, the second status
    line has the @NODE@ code. When it is false (for dmodem-login), it does not.
    """
    bot, c = top + 6, 2
    ww = word_width("WARP")
    w1 = 3 + ww + 2
    g.block(top, bot, c, c + w1 - 1, "tangerine", left=True)
    g.word(top + 1, c + w1 - 2 - ww, "WARP")
    c2 = c + w1 + 1
    w11 = word_width("11")
    w2 = 2 + w11 + 2
    g.block(top, bot, c2, c2 + w2 - 1, "orchid")
    g.word(top + 1, c2 + w2 - 2 - w11, "11")
    c3 = c2 + w2 + 1
    w3 = 12
    g.block(top, top + 2, c3, c3 + w3 - 1, "sky", right=True)
    g.text(top + 2, c3 + w3 - 6, ".NET", "black", "sky")
    g.block(bot - 2, bot, c3, c3 + 4, "peach")
    g.block(bot - 2, bot, c3 + 6, c3 + w3 - 1, "brick", right=True)
    end = c3 + w3
    g.right(top + 8, end, "SUBSPACE LINK ESTABLISHED", "periwinkle")
    if node:
        tail = " · SYSTEM ACTIVE"
        g.right(top + 9, end, tail, "sky")
        g.code(top + 9, end - len(tail) - 2, "@NODE:-2@", 2, "01", "sky")
        g.right(top + 9, end - len(tail) - 2, "NODE ", "sky")
    else:
        g.right(top + 9, end, "SYSTEM ACTIVE", "sky")
    g.text(top + 8, 2, "ESTABLISH LINK. ENGAGE.", "sand")
    g.text(top + 9, 2, "A new BBS for unexplored cyberspace", "muted")
    return end


def mini_logo(g, r, end=78):
    """Draw the small one-row logo, [WARP][11][.NET], that ends at column `end`."""
    parts = [("WARP", "tangerine"), ("11", "orchid"), (".NET", "sky")]
    widths = [len(s) + 3 for s, _ in parts]
    col = end - sum(widths) - (len(parts) - 1)
    for i, ((s, colour), w) in enumerate(zip(parts, widths)):
        g.fill(r, r, col, col + w - 1, colour)
        if i == 0:
            g.put(r, col, "▐", colour, "black")
        if i == len(parts) - 1:
            g.put(r, col + w - 1, "▌", colour, "black")
        g.text(r, col + w - len(s) - 1, s, "black", colour)
        col += w + 1


def screen_logon(node=True):
    """Make the logon screen (24 rows). Rows 22 and 23 stay free for the prompt of the BBS."""
    g = Grid(22)
    g.bars(0, SEQ, [14, 12, 6, 6, 12, 10, 10], half="bottom")
    logo(g, 2, node)
    g.tab(13, "tangerine", "WELCOME ABOARD, CALLER", "sand")
    g.tab(15, "peach", "V.92 MODEM · TELNET · SSH · GOPHER · GEMINI", "peach")
    g.tab(17, "orchid", "ENTER NEW TO ESTABLISH IDENTITY", "orchid")
    g.tab(19, "sky", "HANG UP ANY TIME. NO HARD FEELINGS.", "sky")
    g.bars(21, list(reversed(SEQ)), [10, 10, 12, 6, 6, 12, 14], half="top")
    return g


def screen_welcome():
    """Make the welcome screen. The BBS shows it after a login, before the message of the day."""
    g = Grid(13)
    g.bars(0, SEQ, [14, 12, 6, 6, 12, 10, 10], half="bottom")
    mini_logo(g, 2)
    g.text(2, 2, "WELCOME ABOARD, ", "sand")
    g.code(2, 18, "@USER:24@", 24, "CALLER", "sand")
    rows = [
        ("tangerine", "LAST CALL", "@LASTON:20@", 20, "2026-11-27"),
        ("peach", "CALLS", "@CALLS:8@", 8, "42"),
        ("orchid", "POSTS", "@POSTS:8@", 8, "7"),
        ("sky", "NEW MAIL", "@NEWMAIL:8@", 8, "1"),
    ]
    for i, (colour, label, code, width, sample) in enumerate(rows):
        r = 4 + i * 2
        g.tab(r, colour, label, colour)
        g.code(r, 24, code, width, sample, "ink")
    g.text(4, 46, "NODE ", "muted")
    g.code(4, 51, "@NODE:-2@", 2, "01", "periwinkle")
    g.text(4, 54, "VIA ", "muted")
    g.code(4, 58, "@VIA:10@", 10, "modem", "periwinkle")
    g.text(6, 46, "CREW ON DECK ", "muted")
    g.code(6, 59, "@ONLINE:3@", 3, "3", "periwinkle")
    g.bars(12, list(reversed(SEQ)), [10, 10, 12, 6, 6, 12, 14], half="top")
    return g


def screen_newuser():
    """Make the new-user screen. The BBS shows it before the questions for a new caller."""
    g = Grid(14)
    g.bars(0, SEQ, [14, 12, 6, 6, 12, 10, 10], half="bottom")
    mini_logo(g, 2)
    g.text(2, 2, "ESTABLISH IDENTITY", "sand")
    g.tab(4, "tangerine", "PICK A HANDLE. YOU KEEP IT FOR ALL ROUTES.", "sand")
    g.tab(6, "peach", "ONE PASSWORD FOR MODEM, TELNET, SSH AND THE WEB.", "peach")
    g.tab(8, "orchid", "NO FEES, NO ADS, NO SALES. BE KIND TO THE CREW.", "orchid")
    g.tab(10, "sky", "THE SYSOP READS EVERY APPLICATION. HAIL ANY TIME.", "sky")
    g.bars(13, list(reversed(SEQ)), [10, 10, 12, 6, 6, 12, 14], half="top")
    return g


def screen_goodbye():
    """Make the goodbye screen. The BBS shows it when a caller logs off."""
    g = Grid(9)
    g.bars(0, SEQ, [14, 12, 6, 6, 12, 10, 10], half="bottom")
    mini_logo(g, 2)
    g.text(2, 2, "LINK CLOSED. THANKS FOR CALLING, ", "sand")
    g.code(2, 35, "@USER:16@", 16, "CALLER", "sand")
    g.tab(4, "brick", "HANG UP ANY TIME. NO HARD FEELINGS.", "brick")
    g.tab(6, "sky", "WARP11.NET · ESTABLISH LINK. ENGAGE.", "sky")
    g.bars(8, list(reversed(SEQ)), [10, 10, 12, 6, 6, 12, 14], half="top")
    return g


def sauce(title, rows, size):
    """Make a SAUCE record for an ANSI file of `size` bytes."""
    now = datetime.date.today().strftime("%Y%m%d")

    def pad(s, n):
        """Encode s in CP437, then cut or fill it with spaces to n bytes."""
        return s.encode("cp437")[:n].ljust(n, b" ")

    return (b"\x1a" + b"SAUCE00" + pad(title, 35) + pad("warp11.net", 20) + pad("D-Modem", 20)
            + now.encode() + struct.pack("<IBBHHHHBB", size, 1, 1, COLS, rows, 0, 0, 0, 0)
            + b"IBM VGA".ljust(22, b"\0"))


def sgr16(fg, bg):
    """Give the ANSI escape sequence for a brand colour pair on a 16-colour terminal."""
    f, b = PAL[fg][1], BG16.get(bg, PAL[bg][1])
    if b > 7:
        b -= 8
    return f"\x1b[0;{'1;' if f > 7 else ''}{30 + (f & 7)};{40 + b}m"


def cells(g, r):
    """Give the cells of row r without the black spaces at its end."""
    row = g.c[r]
    end = COLS
    while end > 0 and row[end - 1][0] in (" ", "") and row[end - 1][2] == "black":
        end -= 1
    return row[:end]


def emit_ans(g):
    """Give the grid as ANSI text with 16 colours. Lines end in CR LF."""
    out = []
    for r in range(g.rows):
        last = None
        for ch, fg, bg, _ in cells(g, r):
            code = sgr16(fg, bg)
            if code != last:
                out.append(code)
                last = code
            out.append(ch)
        out.append("\x1b[0m")
        if r < g.rows - 1:
            out.append("\r\n")
    return "".join(out) + "\r\n"


def text_screen(title, lines, table):
    """Make a short text screen: a title line, then lines of (brand colour, text)."""
    out = [table["sand"] + title]
    out.append(table["tangerine"] + "=" * 10 + " " + table["orchid"] + "=" * 6 + " " + table["sky"] + "=" * 12)
    out.append("")
    for colour, s in lines:
        out.append(table[colour] + s if s else "")
    return "\n".join(out) + "\n{reset}\n"


# The text versions of the screens. They do not try to copy the block art.
# They use only ASCII, because a 3270 or a 7-bit terminal cannot show "·".
TEXT = {
    "logon": ("WARP 11 . NET    ESTABLISH LINK. ENGAGE.", [
        ("muted", "A new BBS for unexplored cyberspace"),
        ("periwinkle", "SUBSPACE LINK ESTABLISHED - NODE @NODE@ - @VIA@"),
        ("", ""),
        ("sand", "WELCOME ABOARD, CALLER"),
        ("orchid", "ENTER NEW TO ESTABLISH IDENTITY"),
        ("sky", "HANG UP ANY TIME. NO HARD FEELINGS."),
    ]),
    "welcome": ("WELCOME ABOARD, @USER@", [
        ("tangerine", "LAST CALL  @LASTON@"),
        ("peach", "CALLS      @CALLS@"),
        ("orchid", "POSTS      @POSTS@"),
        ("sky", "NEW MAIL   @NEWMAIL@"),
        ("", ""),
        ("periwinkle", "NODE @NODE@ VIA @VIA@ - @ONLINE@ ON DECK"),
    ]),
    "newuser": ("ESTABLISH IDENTITY", [
        ("sand", "PICK A HANDLE. YOU KEEP IT FOR ALL ROUTES."),
        ("peach", "ONE PASSWORD FOR MODEM, TELNET, SSH AND THE WEB."),
        ("orchid", "NO FEES, NO ADS, NO SALES. BE KIND TO THE CREW."),
        ("sky", "THE SYSOP READS EVERY APPLICATION. HAIL ANY TIME."),
    ]),
    "goodbye": ("LINK CLOSED. THANKS FOR CALLING, @USER@.", [
        ("brick", "HANG UP ANY TIME. NO HARD FEELINGS."),
        ("sky", "WARP11.NET - ESTABLISH LINK. ENGAGE."),
    ]),
}


# Cell size of the web version, in SVG units. A monospace letter is 0.6 em wide.
CW, CH, FONT = 12, 24, 20
# Block character: the part of the cell that it fills (x, y, width, height), as fractions.
SHAPES = {"█": (0, 0, 1, 1), "▄": (0, .5, 1, .5), "▀": (0, 0, 1, .5), "▐": (.5, 0, .5, 1), "▌": (0, 0, .5, 1)}


def emit_svg(g, prompt="AUTHENTICATE > "):
    """Give the grid as an inline SVG, for the web page.

    Backgrounds and block characters become rectangles, so that the art has no
    seams at any size. Text becomes <text> runs of fixed width. Under the art is
    the prompt line, with a blinking cursor.
    """
    rows = g.rows + 1
    out = [f'<svg class="ansi-svg" viewBox="0 0 {COLS * CW} {rows * CH}" role="img" shape-rendering="crispEdges" '
           f'aria-labelledby="logon-title"><title id="logon-title">The warp11.net logon screen</title>']

    def rect(x, y, w, h, colour):
        """Add a filled rectangle in a brand colour."""
        out.append(f'<rect class="s-{colour}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"/>')

    def text(col, r, s, colour):
        """Add a run of text that starts in cell (r, col)."""
        if s.strip():
            out.append(f'<text class="s-{colour}" x="{col * CW}" y="{r * CH + 18}" textLength="{len(s) * CW}" '
                       f'lengthAdjust="spacingAndGlyphs" xml:space="preserve">{html.escape(s)}</text>')

    for r in range(g.rows):
        # backgrounds: one rectangle for each run of one colour
        col = 0
        while col < COLS:
            bg = g.c[r][col][2]
            run = col
            while run < COLS and g.c[r][run][2] == bg:
                run += 1
            if bg != "black":
                rect(col * CW, r * CH, (run - col) * CW, CH, bg)
            col = run
        # block characters, then text runs
        col, buf, start, colour = 0, [], 0, None
        for col in range(COLS + 1):
            cell = g.c[r][col] if col < COLS else [" ", "ink", "black", None]
            ch, fg = cell[0], cell[1]
            ch = cell[3] if cell[3] is not None else ch
            if ch in SHAPES:
                x, y, w, h = SHAPES[ch]
                rect((col + x) * CW, (r + y) * CH, w * CW, h * CH, fg)
                ch = " "
            if ch == "":
                continue
            if buf and (fg != colour or ch == " " and cell[2] == "black" and not buf[-1].strip()):
                text(start, r, "".join(buf), colour)
                buf = []
            if not buf:
                start, colour = col, fg
            buf.append(ch)
        if buf:
            text(start, r, "".join(buf), colour)
    text(2, g.rows, prompt, "ink")
    out.append(f'<rect class="s-tangerine cursor" x="{(2 + len(prompt)) * CW}" y="{g.rows * CH + 3}" '
               f'width="{CW}" height="{CH - 4}"/>')
    out.append("</svg>")
    return "".join(out)


def write(path, data):
    """Write bytes or text (as UTF-8) to a file. Print its path."""
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
    print(os.path.relpath(path, ROOT))


def ans_file(g, title):
    """Give the grid as a CP437 .ans file with a SAUCE record."""
    body = emit_ans(g).encode("cp437")
    return body + sauce(title, g.rows, len(body))


def inject(path, name, fragment):
    """Put an HTML fragment into a file, between the comments NAME:begin and NAME:end."""
    with open(path, encoding="utf-8") as f:
        page = f.read()
    pat = re.compile(rf"(<!-- {name}:begin -->).*?(<!-- {name}:end -->)", re.S)
    if not pat.search(page):
        raise SystemExit(f"{path}: no {name}:begin / {name}:end comments")
    page = pat.sub(lambda m: m.group(1) + fragment + m.group(2), page)
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    print(os.path.relpath(path, ROOT), f"({name})")


def main():
    """Write all the screens, the dmodem-login banner and the logon screen of index.html."""
    os.makedirs(SCREENS, exist_ok=True)
    os.makedirs(LOGIN, exist_ok=True)
    grids = {"logon": screen_logon(), "welcome": screen_welcome(),
             "newuser": screen_newuser(), "goodbye": screen_goodbye()}
    for name, g in grids.items():
        write(os.path.join(SCREENS, name + ".ans"), ans_file(g, f"warp11.net {name}"))
        title, lines = TEXT[name]
        write(os.path.join(SCREENS, name + ".asc"), text_screen(title, lines, ASC))
        write(os.path.join(SCREENS, name + ".3270"), text_screen(title, lines, T3270))
    write(os.path.join(LOGIN, "banner.ans"), ans_file(screen_logon(node=False), "warp11.net banner"))
    inject(os.path.join(ROOT, "index.html"), "logon", emit_svg(grids["logon"]))


if __name__ == "__main__":
    main()
