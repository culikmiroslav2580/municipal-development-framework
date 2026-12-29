(() => {
  const root = document.querySelector("#dotacny-radar");
  if (!root) return;
  root.querySelector("[data-grant-stale]").hidden = Date.now() - Date.parse(root.dataset.checked + "T00:00:00Z") < 3 * 86400000;
  const query = root.querySelector("#grant-query");
  const status = root.querySelector("#grant-status");
  const topic = root.querySelector("#grant-topic");
  const rows = [...root.querySelectorAll("[data-grant]")];
  const reset = root.querySelector("#grant-reset");
  const empty = root.querySelector("#grant-empty");
  const fold = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const filter = () => {
    let count = 0;
    for (const row of rows) {
      row.hidden = !(fold(row.textContent).includes(fold(query.value.trim())) &&
        (!status.value || row.dataset.status === status.value) &&
        (!topic.value || row.dataset.topics.split("|").includes(topic.value)));
      if (!row.hidden) count++;
    }
    root.querySelector("#grant-count").textContent = count + " z " + rows.length + " záznamov";
    reset.disabled = !query.value && !status.value && !topic.value;
    empty.hidden = count !== 0;
  };
  query.addEventListener("input", filter);
  status.addEventListener("change", filter);
  topic.addEventListener("change", filter);
  reset.addEventListener("click", () => {
    query.value = status.value = topic.value = "";
    filter();
    query.focus();
  });
  root.querySelector("[data-grant-controls]").hidden = false;
  filter();
})();
