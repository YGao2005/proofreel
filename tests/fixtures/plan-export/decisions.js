const DecisionInfo = (() => {
  const D = {
    "d-formats": { ctx: "People ask for spreadsheets as often as for print.", opts: [
      { sees: "One menu item.", cost: "None." }, { sees: "Two menu items.", cost: "A small CSV writer." }, { sees: "Three menu items.", cost: "A spreadsheet library." }] },
  };
  return { KINDS: Kit.KINDS, of: id => D[id] };
})();
