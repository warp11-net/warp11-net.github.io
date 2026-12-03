/*
 * warp11.net landing page: the connection details, the copy buttons and the
 * live status panel. The status panel reads GET /system and GET /who from the
 * HTTP API of the D-Modem BBS. These two requests do not need a token when
 * bbs.conf has "anonymous = yes" in [http].
 */
(function () {
  "use strict";

  var cfg = window.WARP11 || {};

  /**
   * Give the first element that matches a CSS selector, or null.
   * @param {string} sel The CSS selector.
   * @param {ParentNode} [root] The element in which to look. The default is the document.
   * @returns {Element|null}
   */
  function $(sel, root) {
    return (root || document).querySelector(sel);
  }

  /**
   * Give all the elements that match a CSS selector, as an array.
   * @param {string} sel The CSS selector.
   * @param {ParentNode} [root] The element in which to look. The default is the document.
   * @returns {Element[]}
   */
  function $all(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }

  /**
   * Make the connection commands from the settings in config.js.
   * @returns {Object<string, string>} One command or address for each route.
   */
  function routes() {
    var h = cfg.host || "bbs.warp11.net";
    var tp = cfg.telnetPort && cfg.telnetPort !== 23 ? " " + cfg.telnetPort : "";
    var sp = cfg.sshPort && cfg.sshPort !== 22 ? " -p " + cfg.sshPort : "";
    return {
      dial: cfg.dial || "",
      dialShow: cfg.dial ? cfg.dial + (cfg.dialWords ? " · " + cfg.dialWords : "") : "Number to be announced",
      backupShow: cfg.backup ? cfg.backup + (cfg.backupWords ? " · " + cfg.backupWords : "") : "",
      telnet: "telnet " + h + tp,
      ssh: "ssh" + sp + " new@" + h,
      terminal: cfg.terminal || "",
      gopher: "gopher://" + h + "/",
      gemini: "gemini://" + h + "/",
      finger: "finger @" + h
    };
  }

  /**
   * Write the connection commands into the page, and set the web terminal links.
   * When there is no web terminal, remove its route and its buttons.
   */
  function fillRoutes() {
    var r = routes();
    $all("[data-field]").forEach(function (el) {
      var v = r[el.getAttribute("data-field")];
      if (v) el.textContent = v;
    });
    $all("[data-href='terminal']").forEach(function (el) {
      if (r.terminal) {
        el.href = r.terminal;
        el.rel = "noopener";
      } else if (el.closest(".route")) {
        el.closest(".route").remove();
      } else {
        el.remove();
      }
    });
    var backup = $("[data-backup]");
    if (backup && !cfg.backup) backup.hidden = true;
    var dial = $("[data-copy='dial']");
    if (dial && !cfg.dial) {
      dial.disabled = true;
      dial.textContent = "Soon";
    }
  }

  /**
   * Copy a text to the clipboard. Use the Clipboard API, or a hidden text area
   * in a browser that does not have it.
   * @param {string} text The text to copy.
   * @returns {Promise<void>}
   */
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      if (ok) {
        resolve();
      } else {
        reject(new Error("copy failed"));
      }
    });
  }

  /**
   * Connect each copy button to its command. The button shows "Copied" for a
   * short time after a click.
   */
  function wireCopy() {
    var r = routes();
    $all("[data-copy]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var text = r[btn.getAttribute("data-copy")];
        copyText(text).then(function () {
          btn.textContent = "Copied";
          btn.classList.add("done");
          setTimeout(function () {
            btn.textContent = "Copy";
            btn.classList.remove("done");
          }, 1600);
        }, function () {
          btn.textContent = "Select";
        });
      });
    });
  }

  /**
   * Get JSON from a path of the BBS API. Stop the request after the timeout.
   * @param {string} path The path after the API base, for example "/system".
   * @returns {Promise<any>} The decoded JSON.
   */
  function getJSON(path) {
    var ctl = "AbortController" in window ? new AbortController() : null;
    var t = ctl ? setTimeout(function () { ctl.abort(); }, (cfg.timeoutSeconds || 8) * 1000) : null;
    return fetch(cfg.api + path, {
      headers: { Accept: "application/json" },
      credentials: "omit",
      cache: "no-store",
      signal: ctl ? ctl.signal : undefined
    }).then(function (res) {
      if (t) clearTimeout(t);
      if (!res.ok) throw new Error("HTTP " + res.status);
      return res.json();
    }, function (err) {
      if (t) clearTimeout(t);
      throw err;
    });
  }

  /**
   * Set the text of each status value that has the given data-v name.
   * @param {string} name The value name, for example "users".
   * @param {string|number} text The text to show.
   */
  function setValue(name, text) {
    $all("[data-v='" + name + "']").forEach(function (el) {
      el.textContent = String(text);
    });
  }

  /**
   * Give a number with thousands separators, or "--" when it is not a number.
   * @param {*} n The value.
   * @returns {string}
   */
  function num(n) {
    return typeof n === "number" ? n.toLocaleString("en-US") : "--";
  }

  /**
   * Give the time since a moment, in short words ("12 MIN", "3 H").
   * @param {string} iso The moment, as an RFC 3339 time.
   * @returns {string}
   */
  function since(iso) {
    var s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (!isFinite(s) || s < 0) return "--";
    if (s < 60) return "JUST NOW";
    if (s < 3600) return Math.floor(s / 60) + " MIN";
    if (s < 86400) return Math.floor(s / 3600) + " H";
    return Math.floor(s / 86400) + " D";
  }

  /**
   * Write the list of callers online into the "Who's aboard" table.
   * @param {Array<{node:number,user:string,via:string,since:string,doing:string}>} nodes
   *   The answer of GET /who.
   */
  function renderWho(nodes) {
    var body = $("[data-who]");
    if (!body) return;
    body.textContent = "";
    if (!nodes.length) {
      var tr = document.createElement("tr");
      var td = document.createElement("td");
      td.colSpan = 5;
      td.className = "empty";
      td.textContent = "No crew aboard. The bridge is yours.";
      tr.appendChild(td);
      body.appendChild(tr);
      return;
    }
    nodes.forEach(function (n) {
      var tr = document.createElement("tr");
      [String(n.node).padStart(2, "0"), n.user, n.via, n.doing || "", since(n.since)].forEach(function (v) {
        var td = document.createElement("td");
        td.textContent = v;
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
  }

  /**
   * Show the status of the BBS in the panel and in the bar above the logon screen.
   * @param {boolean} up True when the BBS answered.
   * @param {Object} [sys] The answer of GET /system.
   * @param {Array} [who] The answer of GET /who.
   */
  function render(up, sys, who) {
    var panel = $("[data-status]");
    var lamp = $("[data-lamp]");
    var word = $("[data-link-word]");
    panel.classList.toggle("online", up);
    panel.classList.toggle("offline", !up);
    if (lamp) lamp.className = "lamp " + (up ? "on" : "off");
    if (word) word.textContent = up ? "SUBSPACE LINK ESTABLISHED" : "NO CARRIER";
    var stamp = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    if (!up) {
      setValue("link", "NO CARRIER");
      setValue("checked", "The board did not answer at " + stamp + ". It will try again.");
      renderWho([]);
      var empty = $("[data-who] .empty");
      if (empty) empty.textContent = "No signal from the board.";
      return;
    }
    setValue("link", "ESTABLISHED");
    setValue("nodes", num(sys.online) + " / " + num(sys.max_nodes));
    setValue("users", num(sys.users));
    setValue("messages", num(sys.messages));
    setValue("areas", num(sys.areas));
    setValue("sysop", sys.sysop || "--");
    setValue("newusers", sys.new_users === false ? "CLOSED" : "WELCOME");
    var motd = $("[data-v='motd']");
    if (motd) {
      motd.textContent = (sys.motd || "").trim();
      motd.hidden = !motd.textContent;
    }
    renderWho(who || []);
    setValue("checked", "Checked at " + stamp + ".");
  }

  /**
   * Ask the BBS for its status, then show it. Ask again after the refresh time.
   * Do not ask while the tab is hidden.
   */
  function poll() {
    if (!cfg.api) return;
    if (document.hidden) {
      setTimeout(poll, 5000);
      return;
    }
    Promise.all([getJSON("/system"), getJSON("/who")]).then(function (r) {
      render(true, r[0], r[1]);
    }, function () {
      render(false);
    }).then(function () {
      setTimeout(poll, (cfg.refreshSeconds || 60) * 1000);
    });
  }

  /**
   * Start the page: the routes, the copy buttons and the status panel.
   */
  function start() {
    fillRoutes();
    wireCopy();
    poll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
