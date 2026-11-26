const Screens = (() => {
  const { frame, card } = Kit;
  const S = {
    "report-page": () => frame(card({ title: "Quarterly report", lines: ["Revenue by month"], b: ["*Export"] })),
    "export-menu": () => frame(card({ title: "Export as", b: ["*PDF", "CSV"] })),
    "exporting": () => frame(card({ title: "Exporting…", lines: ["40%"] })),
    "done": () => frame(card({ title: "Saved report.pdf", b: ["*Show file"] })),
    "failed": () => frame(Kit.dlg("The export stopped", "The disk is full.", ["*OK"])),
  };
  const html = id => (S[id] || (() => frame("")))();
  return { html, built: html, has: id => !!S[id], kit: Kit };
})();
