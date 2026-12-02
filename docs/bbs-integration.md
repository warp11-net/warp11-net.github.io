# warp11.net: website and BBS integration

This document tells how the website operates with the D-Modem BBS
([D-Modem/bbs](https://github.com/D-Modem/bbs)) and with dmodem-login
([D-Modem/login](https://github.com/D-Modem/login)).

## 1. Contents of the repository

| Path | What it is |
| --- | --- |
| `index.html` | The landing page |
| `404.html` | The page for a path that does not exist |
| `assets/css/warp11.css` | The colour and type tokens of the brand |
| `assets/css/site.css` | The layout of the page |
| `assets/js/config.js` | The settings of the site (section 2) |
| `assets/js/site.js` | The connection details, the copy buttons and the live status panel |
| `assets/fonts/` | Antonio and Sauce Code Pro, as WOFF2 subsets, with their licences (OFL 1.1) |
| `assets/img/` | The logos, the square mark, the favicon, the social preview and the "Powered by D-Modem" button |
| `bbs/screens/` | The screens for the BBS (section 4) |
| `bbs/bbs.conf.warp11` | The parts of `bbs.conf` that the website needs (section 3) |
| `bbs/dmodem-login/` | The banner and the words for dmodem-login (section 5) |
| `tools/screens.py` | The script that makes the screens and the logon screen of the page (section 6) |

The images and fonts come from the warp11.net brand kit. Do not change
the colours or the logo here. Change them in the brand kit, then copy
the files again.

## 2. Site settings

All the settings are in `assets/js/config.js`.

| Setting | Default | What it sets |
| --- | --- | --- |
| `host` | `bbs.warp11.net` | The host name in the telnet, SSH, Gopher, Gemini and finger commands |
| `telnetPort` | `23` | The telnet port. The command shows the port only when it is not 23 |
| `sshPort` | `22` | The SSH port. The command shows `-p` only when it is not 22 |
| `dial` | `+1-858-339-9277` | The dial-in number. The copy button copies it. `null` shows "Number to be announced" and disables the copy button |
| `dialWords` | `+1-858-3EX-WARP` | The same number in letters, shown after the digits. `null` shows only the digits |
| `backup` | `+1-424-439-9277` | The backup dial-in number, shown under the main number. `null` hides the backup line |
| `backupWords` | `+1-424-HEY-WARP` | The backup number in letters. `null` shows only the digits |
| `api` | `https://bbs.warp11.net/api/v1` | The base URL of the HTTP API of the BBS |
| `terminal` | `https://bbs.warp11.net/terminal` | The web terminal of the BBS. `null` removes the web route and its buttons |
| `refreshSeconds` | `60` | The time between two status requests |
| `timeoutSeconds` | `8` | The maximum time of one status request |

## 3. Live status

### 3.1 How it operates

The status panel sends two requests to the HTTP API of the BBS:

- `GET /api/v1/system`: the counts of users, messages and areas, the
  nodes in use, the sysop, the message of the day and the new-user
  setting.
- `GET /api/v1/who`: the callers that are online, with their node, route
  and activity.

The two requests do not send a token or cookies. The panel sends them
again each `refreshSeconds`. It does not send them while the browser tab
is hidden.

If the BBS does not answer, the panel shows `NO CARRIER`. The lamp above
the logon screen becomes red. The page continues to operate.

### 3.2 BBS configuration

The browser sends the requests from the origin `https://warp11.net`.
Thus, the BBS must permit this origin. Put these lines in the `[http]`
section of `bbs.conf`:

```ini
[http]
anonymous = yes
cors = https://warp11.net
```

- `anonymous = yes` lets the page read `/system` and `/who` without a
  token. This is the default.
- `cors` accepts one origin only. Do not use `*`.

`bbs/bbs.conf.warp11` has a full example, with the BBS behind a reverse
proxy that has the TLS certificate.

### 3.3 Test

Do these steps to make sure that the BBS answers the page:

1. Run this command:

   ```sh
   curl -si -H 'Origin: https://warp11.net' https://bbs.warp11.net/api/v1/system
   ```

2. Make sure that the status is `200`.
3. Make sure that the answer has the header
   `Access-Control-Allow-Origin: https://warp11.net`.
4. Open <https://warp11.net/#status>. Make sure that the panel shows
   `ESTABLISHED`.

### 3.4 Privacy

`/who` gives the handles of the callers that are online. The status
panel shows them to all visitors. If you do not want this, set
`anonymous = no` in `[http]`. Then the panel shows `NO CARRIER`. Remove
the panel from `index.html` if you do this permanently.

## 4. BBS screens

`bbs/screens/` has four screens. The BBS shows each screen
automatically:

| Screen | When the BBS shows it |
| --- | --- |
| `logon` | When a caller connects, before the name prompt |
| `newuser` | Before the questions for a new caller |
| `welcome` | After a login, before the message of the day |
| `goodbye` | When a caller logs off |

Each screen has three files. The BBS sends each terminal the first file
that the terminal can show:

| File | Format | For |
| --- | --- | --- |
| `NAME.ans` | ANSI art, CP437, 16 colours, with a SAUCE record | ANSI terminals (SyncTERM, NetRunner, the web terminal) |
| `NAME.asc` | ASCII text with colour tags | All other text terminals |
| `NAME.3270` | Text with 3270 colour tags | TN3270 clients |

The screens use @-codes, for example `@USER@`, `@NODE@` and `@NEWMAIL@`.
The BBS replaces each code when it shows the screen. In the `.ans` files,
each code has a fixed width (for example `@USER:24@`). Thus, the art
keeps its shape for all names.

The logon screen leaves rows 23 and 24 empty, for the name prompt of the
BBS.

To install the screens:

1. Copy the files to the BBS computer:

   ```sh
   sudo mkdir -p /etc/bbs/screens
   sudo cp bbs/screens/* /etc/bbs/screens/
   ```

2. Set `screens_dir = /etc/bbs/screens` in the `[general]` section of
   `bbs.conf`.
3. Optional: copy the `[strings]` section of `bbs/bbs.conf.warp11`. It
   changes the name prompt to `AUTHENTICATE >`.

The BBS reads a screen each time that it shows it. You do not have to
restart the BBS.

The website also serves these files. Thus, a sysop can get them with
`curl`, for example
`curl -O https://warp11.net/bbs/screens/logon.ans`.

## 5. dmodem-login

Modem callers can see dmodem-login before the BBS. `bbs/dmodem-login/`
has its words and its banner:

- `banner.ans` is the logon art without @-codes. dmodem-login sends it
  as it is (CP437).
- `dmodem-login.conf.warp11` has the prompts, the connect message and
  the goodbye line.

To install them:

1. Copy `banner.ans` to `/etc/asterisk/dmodem-login.banner`.
2. Merge the lines of `dmodem-login.conf.warp11` into the `[general]`
   section of `dmodem-login.conf`.

## 6. Make the screens again

`tools/screens.py` makes all the files in `bbs/screens/`, the file
`bbs/dmodem-login/banner.ans`, and the logon screen in `index.html`.
The logon screen of the page is an SVG between the comments
`<!-- logon:begin -->` and `<!-- logon:end -->`. Do not edit it by hand.

The script uses only the Python standard library. Run it from the root
of the repository:

```sh
python3 tools/screens.py
```

Then commit all the changed files. The web page and the BBS then show
the same screen.

## 7. Fonts

The fonts in `assets/fonts/` are subsets of the TTF files in the brand
kit. They have Latin text, punctuation, arrows and the block and box
characters. To make them again, install `fonttools` and `brotli`, then
run `pyftsubset` for each font with `--flavor=woff2`.

Both fonts use the SIL Open Font License 1.1. The licences are
`assets/fonts/OFL-Antonio.txt` and `assets/fonts/OFL-SourceCodePro.txt`.
Sauce Code Pro is the Nerd Fonts build of Source Code Pro. The site
names it "W11 Mono", because the licence reserves the name "Source".

## 8. Preview and deployment

To see the site on your computer, run this command from the root of the
repository, then open <http://localhost:8000/>:

```sh
python3 -m http.server 8000
```

GitHub Pages serves the `main` branch from the root. The `.nojekyll` file
stops the Jekyll build.

To use the domain `warp11.net`:

1. Set the custom domain in the Pages settings of the repository.
2. Add the DNS records that GitHub Pages tells you to add.
3. Set "Enforce HTTPS".

## 9. Brand rules

Obey the rules of the brand guide on all pages and screens:

- Use a true black background.
- Put black text on a colour block. Do not put black text on black.
- Credit the stack with the "Powered by D-Modem" 88x31 button from
  [D-Modem/brand](https://github.com/D-Modem/brand/blob/main/docs/buttons.md),
  in the footer. Copy the button file to this site. Do not link to it on
  GitHub. Do not put the D-Modem logo next to the warp11.net logo.
- Do not use the delta insignia, show names, copied LCARS layouts or
  ship shapes.
