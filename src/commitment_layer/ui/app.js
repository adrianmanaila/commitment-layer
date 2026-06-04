const $ = (id) => document.getElementById(id);

function listInto(id, items) {
  const el = $(id);
  el.innerHTML = "";
  if (!items || items.length === 0) {
    const li = document.createElement("li");
    li.className = "empty";
    li.textContent = "(none)";
    el.appendChild(li);
    return;
  }
  for (const item of items) {
    const li = document.createElement("li");
    li.textContent = item;
    el.appendChild(li);
  }
}

async function refreshLedger() {
  const res = await fetch("/api/ledger");
  if (!res.ok) return;
  const data = await res.json();
  const el = $("ledger");
  const summary = $("ledger-summary");
  if (!data.records || data.records.length === 0) {
    el.innerHTML = "<em>No turns yet.</em>";
    summary.textContent = "0 turns";
    return;
  }
  el.textContent = JSON.stringify(data.records, null, 2);
  const n = data.records.length;
  const last = data.records[n - 1];
  summary.textContent = n + " turn" + (n > 1 ? "s" : "") +
    "  |  last S2PI: " + (last.s2pi_score?.toFixed?.(3) ?? last.s2pi_score);
}

function renderReconciliation(data) {
  const box = $("reconciliation-box");
  const text = $("reconciliation-text");
  const rtype = $("reconciliation-type");

  if (!data.reconciliation) {
    box.classList.add("hidden");
    return;
  }

  box.classList.remove("hidden");

  const msg = data.reconciliation || "";
  let cls = "warning";

  if (msg.startsWith("Position contradiction")) {
    cls = "warning alert-contradicted";
    rtype.textContent = "CONTRADICTION";
  } else if (msg.startsWith("Position refined") || msg.startsWith("Position narrowed")) {
    cls = "info alert-narrowed";
    rtype.textContent = "REFINED";
  } else if (msg.startsWith("Position expanded")) {
    cls = "info alert-expanded";
    rtype.textContent = "EXPANDED";
  } else if (msg.startsWith("New topic")) {
    cls = "note alert-unrelated";
    rtype.textContent = "NEW TOPIC";
  }

  box.className = cls;
  text.textContent = msg;

  const methodSpan = $("contradiction-method");
  if (data.contradiction_method) {
    methodSpan.textContent = "method: " + data.contradiction_method;
    methodSpan.classList.remove("hidden");
  } else {
    methodSpan.classList.add("hidden");
  }
}

$("submit").addEventListener("click", async () => {
  const message = $("message").value.trim();
  if (!message) return;

  const thresholdRaw = $("threshold").value.trim();
  const payload = { message };
  if (thresholdRaw) payload.s2pi_threshold = Number(thresholdRaw);

  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  const data = await res.json();

  if (!res.ok) {
    $("answer").textContent = "Error: " + JSON.stringify(data, null, 2);
    return;
  }

  // --- Left pane: clean answer_text ---
  $("answer").textContent = data.answer_text || data.verdict || "(no answer)";

  // --- Cards ---
  $("s2pi").textContent = data.s2pi_score?.toFixed?.(3) ?? data.s2pi_score;
  $("risk").textContent = data.s2pi_risk || "—";
  $("adq").textContent = data.adq?.toFixed?.(3) ?? data.adq;
  $("ars").textContent = data.ars?.toFixed?.(3) ?? data.ars;
  $("confidence").textContent =
    data.confidence != null ? (data.confidence * 100).toFixed(0) + "%" : "not quantified";
  $("offloading").textContent = data.offloading || "—";
  $("claim-risk").textContent = data.claim_risk || "—";
  $("schema").textContent = data.schema_valid ? "PASS" : "FAIL";

  // --- ARS / verifiability warning ---
  const arsWarning = $("ars-warning");
  const arsVal = data.ars ?? 0;
  const evHooks = data.evidence_hooks || [];
  const nVerifiable = evHooks.filter(h => h.source).length;
  if (arsVal < 0.3 || nVerifiable === 0) {
    arsWarning.classList.remove("hidden");
    arsWarning.innerHTML =
      "<strong>Reconstruction support: weak</strong><br>" +
      "ARS=" + arsVal.toFixed(3) + " with " + nVerifiable +
      " verifiable evidence hook" + (nVerifiable !== 1 ? "s" : "") +
      ". Low S2PI does not mean strong answer. Check ARS and verifiable evidence.";
  } else {
    arsWarning.classList.add("hidden");
  }

  // --- Verdict ---
  $("verdict").textContent = data.verdict || "(no verdict extracted)";

  // --- Lists ---
  listInto("assumptions", data.assumptions);
  listInto("evidence", data.evidence);
  listInto("uncertainty", data.uncertainty);
  listInto("falsifiers", data.falsifiers);

  // --- Reconciliation ---
  renderReconciliation(data);

  // --- Raw outputs ---
  $("raw-geometry").textContent = JSON.stringify(data.geometry, null, 2);
  $("raw-output").textContent = data.raw_output || "(none)";

  await refreshLedger();
});

$("message").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
    e.preventDefault();
    $("submit").click();
  }
});

$("reset").addEventListener("click", async () => {
  await fetch("/api/reset", { method: "POST" });
  $("answer").innerHTML = "<em>Session reset.</em>";
  $("verdict").textContent = "";
  $("s2pi").textContent = "—";
  $("risk").textContent = "—";
  $("adq").textContent = "—";
  $("ars").textContent = "—";
  $("confidence").textContent = "—";
  $("offloading").textContent = "—";
  $("claim-risk").textContent = "—";
  $("schema").textContent = "—";
  $("ars-warning").classList.add("hidden");
  listInto("assumptions", []);
  listInto("evidence", []);
  listInto("uncertainty", []);
  listInto("falsifiers", []);
  $("reconciliation-box").classList.add("hidden");
  $("raw-geometry").textContent = "";
  $("raw-output").textContent = "";
  await refreshLedger();
});

refreshLedger();
