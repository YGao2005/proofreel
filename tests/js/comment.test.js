const test = require("node:test");
const assert = require("node:assert");
const Comments = require("../../src/proofreel/comment.js");

const box = { left: 10, top: 20, width: 400, height: 200 };

test("a point on a stretched picture maps to its natural pixels", () => {
  assert.deepEqual(Comments.naturalPoint(box, 800, 400, "fill", 110, 70), { x: 200, y: 100 });
  assert.deepEqual(Comments.naturalPoint(box, 1600, 1600, "fill", 410, 220), { x: 1600, y: 1600 });
});

test("contain leaves bars that are not the picture, and cover crops it", () => {
  // A square picture in a 400x200 box: contain draws it 200x200 from x 100, cover draws it 400x400 from y -100.
  assert.equal(Comments.naturalPoint(box, 1000, 1000, "contain", 50, 120), null);
  assert.deepEqual(Comments.naturalPoint(box, 1000, 1000, "contain", 210, 120), { x: 500, y: 500 });
  assert.deepEqual(Comments.naturalPoint(box, 1000, 1000, "cover", 210, 20), { x: 500, y: 250 });
  assert.deepEqual(Comments.naturalPoint(box, 100, 100, "scale-down", 210, 120), { x: 50, y: 50 });
});

test("a picture with no size yet has no point", () => {
  assert.equal(Comments.naturalPoint(box, 0, 0, "fill", 110, 70), null);
});

const make = (name, parent = null, id = "") => {
  const node = { nodeType: 1, localName: name, id, parentElement: parent, previousElementSibling: null, nextElementSibling: null, kids: [] };
  if (parent) {
    const last = parent.kids[parent.kids.length - 1];
    if (last) { last.nextElementSibling = node; node.previousElementSibling = last; }
    parent.kids.push(node);
  }
  return node;
};

test("the selector starts at the nearest unique id and counts only the same tags", () => {
  const body = make("body"), main = make("main", body, "app"), first = make("p", main), div = make("div", main), second = make("p", main);
  const img = make("img", div);
  assert.equal(Comments.selectorOf(second), "#app > p:nth-of-type(2)");
  assert.equal(Comments.selectorOf(first), "#app > p:nth-of-type(1)");
  assert.equal(Comments.selectorOf(img), "#app > div > img");
  assert.equal(Comments.selectorOf(img, () => false), "body > main > div > img");
  const odd = make("span", div, "1st");
  assert.equal(Comments.selectorOf(odd), "#app > div > span");
});

test("labels name the kind of thing and the start of its words", () => {
  assert.equal(Comments.labelOf({ tag: "h2", text: "Pricing" }), 'Heading "Pricing"');
  assert.equal(Comments.labelOf({ tag: "button", text: "  Save\n note " }), 'Button "Save note"');
  assert.equal(Comments.labelOf({ tag: "input", text: "", name: "Email" }), 'Field "Email"');
  assert.equal(Comments.labelOf({ tag: "text", svg: true, text: "Sign in" }), 'Diagram part "Sign in"');
  assert.equal(Comments.labelOf({ tag: "div", text: "" }), "The div box");
  assert.equal(Comments.labelOf({ tag: "main", text: "Board lesson", area: true }), 'Area "Board lesson"');
  assert.equal(Comments.labelOf({ tag: "li", text: "One", area: true }), 'List item "One"');
  assert.equal(Comments.labelOf({ tag: "p", text: "x".repeat(80) }).length, 'Paragraph ""'.length + 60);
});

test("a view hash drops the paused time of a review page, and a scroll anchor is no view", () => {
  assert.equal(Comments.viewOf("#run-2&t=12.3"), "#run-2");
  assert.equal(Comments.viewOf("#run-2"), "#run-2");
  assert.equal(Comments.viewOf("#"), "");
  assert.equal(Comments.viewOf(""), "");
  assert.equal(Comments.viewOf("#pricing", id => id === "pricing"), "");
  assert.equal(Comments.viewOf("#run-2&t=4", id => id === "pricing"), "#run-2");
});
