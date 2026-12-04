(() => {
  const controls = document.querySelector(".research-controls");
  if (!controls) return;
  const rows = Array.from(document.querySelectorAll("[data-topic][data-year]"));
  function filter() {
    const fields = Array.from(controls.querySelectorAll("select"));
    for (const row of rows) {
      row.hidden = fields.some(field => field.value && row.dataset[field.dataset.field] !== field.value);
    }
    for (const series of document.querySelectorAll("[data-series]")) {
      series.hidden = !series.querySelector("[data-year]:not([hidden])");
    }
    document.querySelector("[data-no-matches]").hidden = rows.some(row => !row.hidden);
  }
  controls.hidden = false;
  controls.addEventListener("change", filter);
  filter();
})();
