/*
 * warp11.net site settings. Change these values when the BBS moves.
 * Refer to docs/bbs-integration.md in the private warp11-net/config repository for each value.
 */
window.WARP11 = {
  // The host name of the BBS. Telnet, SSH, Gopher, Gemini and finger use it.
  host: "bbs.warp11.net",

  // The ports. Leave a port at its usual value (23, 22) to keep it out of the commands.
  telnetPort: 23,
  sshPort: 22,

  // The dial-in number of the modem lines, as callers dial it. null shows "Number to be announced".
  dial: "+1-858-339-9277",

  // The same number in letters, shown next to the digits. null shows only the digits.
  dialWords: "+1-858-3EX-WARP",

  // The backup dial-in number, and the same number in letters. null hides the backup line.
  backup: "+1-424-439-9277",
  backupWords: "+1-424-HEY-WARP",

  // The HTTP API of the BBS ([http] in bbs.conf). Its "cors" setting must be this site's origin.
  api: "https://bbs.warp11.net/api/v1",

  // The web terminal of the BBS. null hides the web terminal buttons.
  terminal: "https://bbs.warp11.net/terminal",

  // The status panel asks the API again after this number of seconds.
  refreshSeconds: 60,

  // The status panel stops a request that takes longer than this number of seconds.
  timeoutSeconds: 8
};
