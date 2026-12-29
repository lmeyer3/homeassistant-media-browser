/** Tests for the questions the panel asks, with just enough of a browser. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

class Element extends EventTarget {
  classList = { toggle() {} };
  open = false;

  append(...children) {
    this.children = children;
  }

  setAttribute() {}

  showModal() {
    this.open = true;
  }

  close(value) {
    if (value !== undefined) this.returnValue = value;
    if (!this.open) return;
    this.open = false;
    setTimeout(() => this.dispatchEvent(new Event("close"))); // Later, as in browsers
  }

  click(detail = 1) {
    this.dispatchEvent(Object.assign(new Event("click"), { detail }));
  }
}

function createPanel() {
  let Panel;
  const context = vm.createContext({
    HTMLElement: class extends Element {
      attachShadow() {
        this.shadowRoot = new Element();
      }
    },
    customElements: { get() {}, define: (_, panel) => (Panel = panel) },
    document: { createElement: () => new Element() },
    sessionStorage: { getItem: () => null },
  });
  const file = new URL("../custom_components/media_explorer/frontend/panel.js", import.meta.url);
  vm.runInContext(readFileSync(file, "utf8"), context);
  const panel = new Panel();
  panel.buildConfirm();
  return panel;
}

/** Asks two questions at once and notes the answers. */
function askTwo(panel) {
  const answers = {};
  for (const name of ["restore", "purge"]) panel.confirm(name, "", name).then((yes) => (answers[name] = yes));
  return answers;
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 20));

test("an answer only counts for the question on screen", async () => {
  const panel = createPanel();
  const answers = askTwo(panel);
  assert.equal(panel.confirmTitle.textContent, "restore");
  panel.confirmButton.click();
  await settle();
  assert.deepEqual(answers, { restore: true });
  assert.ok(panel.confirmDialog.open);
  assert.equal(panel.confirmTitle.textContent, "purge");
  panel.confirmButton.click(2); // The second half of a double click
  await settle();
  assert.deepEqual(answers, { restore: true });
  panel.confirmDialog.dispatchEvent(new Event("cancel")); // Escape
  await settle();
  assert.deepEqual(answers, { restore: true, purge: false });
  assert.ok(!panel.confirmDialog.open);
});

test("leaving cancels all questions, but not later ones", async () => {
  const panel = createPanel();
  const answers = askTwo(panel);
  panel.dropQuestions();
  const later = panel.confirm("later", "", "later");
  await settle();
  assert.deepEqual(answers, { restore: false, purge: false });
  assert.ok(panel.confirmDialog.open);
  panel.confirmButton.click();
  assert.equal(await later, true);
});

test("closing the window any other way cancels", async () => {
  const panel = createPanel();
  const answer = panel.confirm("purge", "", "purge");
  panel.confirmDialog.close();
  assert.equal(await answer, false);
});
