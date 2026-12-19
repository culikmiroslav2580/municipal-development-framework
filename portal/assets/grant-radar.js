(() => {
  const root = document.querySelector("#dotacny-radar");
  if (!root) return;
  const query = root.querySelector("#grant-query");
  const status = root.querySelector("#grant-status");
  const topic = root.querySelector("#grant-topic");
  const rows = [...root.querySelectorAll("[data-grant]")];
  const fold = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const filter = () => {
    let count = 0;
    for (const row of rows) {
      row.hidden = !(fold(row.textContent).includes(fold(query.value.trim())) &&
        (!status.value || row.dataset.status === status.value) &&
        (!topic.value || row.dataset.topics.split("|").includes(topic.value)));
      if (!row.hidden) count++;
    }
    root.querySelector("#grant-count").textContent = count + " / " + rows.length + " záznamov";
  };
  query.addEventListener("input", filter);
  status.addEventListener("change", filter);
  topic.addEventListener("change", filter);
  root.querySelector("[data-grant-controls]").hidden = false;
  filter();
})();
