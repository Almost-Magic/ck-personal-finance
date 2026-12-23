(function () {
  const cue = document.getElementById("startHereCue");
  const dismissed = (() => { try { return localStorage.getItem("ckStartHereDismissed") === "1"; } catch (_) { return false; } })();
  if (cue && !dismissed) cue.hidden = false;

  const go = document.getElementById("startHereGo");
  if (go) go.onclick = () => {
    const btn = document.getElementById("ck-import-btn");
    if (btn) btn.click();
    const panel = document.getElementById("ck-import-panel");
    if (panel) panel.scrollIntoView({ block: "nearest" });
    if (cue) cue.hidden = true;
    try { localStorage.setItem("ckStartHereDismissed", "1"); } catch (_) {}
  };
  const dismiss = document.getElementById("startHereDismiss");
  if (dismiss) dismiss.onclick = () => {
    if (cue) cue.hidden = true;
    try { localStorage.setItem("ckStartHereDismissed", "1"); } catch (_) {}
  };

  const help = document.createElement("p");
  help.id = "eli10";
  help.className = "plain-help";
  help.textContent = "In plain words: read the sentence under the title, then take one next step. Nothing is sent anywhere.";
  const copy = document.getElementById("screenCopy");
  if (copy && copy.parentNode) copy.parentNode.appendChild(help);

  function mountContact() {
    const bar = document.getElementById("ck-widget-btnbar");
    if (!bar) { setTimeout(mountContact, 200); return; }
    if (document.getElementById("ck-contact-btn")) return;
    const btn = document.createElement("button");
    btn.id = "ck-contact-btn";
    btn.type = "button";
    btn.textContent = "Contact";
    btn.style.cssText = "margin-right:8px;padding:8px 14px;border-radius:20px;border:1px solid #999;background:#111;color:#fff;cursor:pointer";
    bar.insertBefore(btn, bar.firstChild);
    const panel = document.createElement("div");
    panel.id = "contactPanel";
    panel.innerHTML = '<strong>Contact and feedback</strong>'
      + '<p style="margin:6px 0;color:#b9b1a0">Notes stay on this computer. Nothing is sent. You can also email advisory@almostmagic.net.au yourself.</p>'
      + '<label>Your note</label><textarea id="ck-feedback-msg" rows="4"></textarea>'
      + '<label>Your email, if you want a reply later (optional)</label><input id="ck-feedback-contact" type="email">'
      + '<button type="button" id="ck-feedback-save">Save on this computer</button>'
      + '<p id="ck-feedback-status" style="margin-top:6px"></p>'
      + '<p style="margin-top:8px;color:#b9b1a0">Patent Pending</p>';
    document.body.appendChild(panel);
    btn.onclick = () => { panel.style.display = panel.style.display === "block" ? "none" : "block"; };
    document.getElementById("ck-feedback-save").onclick = async () => {
      const status = document.getElementById("ck-feedback-status");
      const message = (document.getElementById("ck-feedback-msg").value || "").trim();
      if (!message) {
        status.textContent = "Write a short note first. Nothing was saved.";
        return;
      }
      try {
        const res = await fetch("/api/personal-finance/feedback", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            kind: "feedback",
            message: document.getElementById("ck-feedback-msg").value,
            contact: document.getElementById("ck-feedback-contact").value
          })
        });
        const data = await res.json();
        status.textContent = res.ok ? data.note : (data.detail || "Could not save that note.");
      } catch (_) {
        status.textContent = "Could not save that note. Try again.";
      }
    };
  }
  mountContact();

  const menu = document.getElementById("mobileMenu");
  if (menu && window.matchMedia("(max-width: 1180px)").matches) menu.open = false;

  document.addEventListener("click", (event) => {
    const tip = event.target.closest(".tip");
    document.querySelectorAll(".tip.open").forEach((el) => {
      if (el !== tip) el.classList.remove("open");
    });
    if (tip) {
      event.preventDefault();
      tip.classList.toggle("open");
    }
  });
})();
