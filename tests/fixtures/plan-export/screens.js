const Screens = (() => {
  const { frame, card } = Kit;
  const S = {
    "idle": () => frame(card({ title: "Quarterly report", lines: ["Revenue by month"], b: ["*Export"] })),
    "export-menu": () => frame(card({ title: "Export as", b: ["*PDF", "CSV"] })),
    "export-dialog": (d) => frame(card({ title: "Save as", lines: [d.file || "report.pdf"], b: ["Cancel", "*Save"] })),
    "shortcut": () => frame(card({ title: "Tip", lines: ["Cmd-E opens the export dialog."], b: ["*OK"] })),
    "exporting": () => frame(card({ title: "Exporting…", lines: ["40%"] })),
    "done": (d) => frame(card({ title: "Saved " + (d.file || "report.pdf"), b: ["*Show file"] })),
    "failed": () => frame(Kit.dlg("The export stopped", "The disk is full.", ["*OK"])),
  };
  const html = (id, data = {}) => (S[id] || (() => frame("")))(data);
  return { html, built: html, has: id => !!S[id], kit: Kit };
})();
