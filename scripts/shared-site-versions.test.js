import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const script = readFileSync(new URL("./shared-site-versions.js", import.meta.url), "utf8");
const base = "https://example.test/owner/project/";
const version = "v1.2.3";
const routes = {
  "": ["main"],
  "demos/sales/": ["main"],
  "book/Qué & why.html": ["café", "mdbook-menu-bar"],
};

// Exercise the actual deferred script without a network or a browser dependency.
function page(
  path = "",
  { from, requested, app, book, styles = [], navigationType = "push" } = {},
) {
  const requests = [];
  const frames = [];
  const handlers = {};
  const picker = new EventTarget();
  const root = { dataset: {} };
  const nav = new EventTarget();
  nav.style = { setProperty() {} };
  nav.getBoundingClientRect = () => ({ left: 100 });
  const elements = {
    "shared-site-version": picker,
    "shared-site-version-control": { parentElement: nav },
    "shared-site-version-links": {},
    "mdbook-menu-bar": book,
    main: app,
  };
  const location = new URL(base + version + "/" + path);
  location.assign = (url) => requests.push(url.href);
  const navigation = { activation: from && { from, navigationType, entry: { url: requested } } };
  const history = {
    state: [12, 34],
    replaceState(state, _, url) {
      expect(state).toBe(this.state);
      location.href = url;
    },
  };
  const document = Object.assign(new EventTarget(), {
    body: {},
    documentElement: root,
    currentScript: { src: base + "shared-site-versions.js", dataset: { version } },
    getElementById: (id) => elements[id],
    querySelector: (selector) => (selector.startsWith("script") ? app : app?.portal),
    querySelectorAll: () => styles,
  });
  class Observer {
    observe() {}
  }
  runInNewContext(script, {
    sharedSiteRoutes: { [version]: routes, master: routes },
    URL,
    document,
    history,
    innerWidth: 390,
    location,
    matchMedia: () => ({ matches: true }),
    scrollY: 620,
    window: { navigation, performance: { getEntriesByType: () => [{ name: requested }] } },
    ResizeObserver: Observer,
    MutationObserver: Observer,
    addEventListener: (type, callback) => (handlers[type] = callback),
    requestAnimationFrame: (callback) => frames.push(callback),
    setTimeout: (callback) => (handlers.timeout = callback),
    clearTimeout() {},
    scrollTo: ({ top }) => (root.scrollTop = top),
  });
  return {
    picker,
    location,
    navigation,
    handlers,
    requests,
    root,
    place: () => frames.shift()(),
    render() {
      while (frames.length) frames.shift()();
    },
    choose(value) {
      picker.value = value;
      picker.dispatchEvent(new Event("change"));
    },
  };
}

test("switch directly to the live route once, retaining only usable fragments", () => {
  for (const [source, target] of [
    ["?q=a%2Bb&x=2#main", "?q=a%2Bb&x=2#main"],
    ["demos/sales", "demos/sales/"],
    ["demos/sales/index.html?a=1#missing", "demos/sales/?a=1"],
    ["book/Qu%C3%A9%20%26%20why.html#caf%C3%A9", "book/Qu%C3%A9%20%26%20why.html#caf%C3%A9"],
    ["demos/sales/?x=1#%ZZ", "demos/sales/?x=1"],
    ["missing/?x=1#main", ""],
    ["bad%ZZ?x=1", ""],
  ]) {
    const { choose, requests, picker, handlers } = page(source);
    choose(version);
    choose("constructor");
    choose("master");
    expect(requests).toEqual([base + "master/" + target]);
    expect(picker.value).toBe(version);
    picker.value = "master";
    handlers.pageshow({ persisted: true });
    expect(picker.value).toBe(version);
    expect(requests).toHaveLength(1);
  }
});

test("retain a deep link when Dioxus drops its suffix on mount, then respect live routing", () => {
  const path = "demos/sales/?a=%2B&x=1&x=2#main";
  const app = { firstElementChild: {}, portal: { getBoundingClientRect: () => ({ left: 8 }) } };
  const site = page(path, { app });
  site.location.search = site.location.hash = "";
  site.render();
  expect(site.location.href).toBe(base + version + "/" + path);
  site.location.href = base + version + "/?other=1";
  site.handlers.pageshow();
  site.render();
  site.choose("master");
  expect(site.requests).toEqual([base + "master/?other=1"]);

  // The deferred picker can run after the async Wasm router has already mounted.
  for (const from of [undefined, { url: base + "master/demos/sales/" }]) {
    const requested = base + version + "/" + path;
    const late = page("demos/sales/", { app, from, requested });
    late.render();
    expect(late.location.href).toBe(requested);
  }

  for (const live of ["", "demos/sales/?updated=1", "demos/sales/#new"]) {
    const changed = page(path, { app });
    changed.location.href = base + version + "/" + live;
    changed.render();
    expect(changed.location.href).toBe(base + version + "/" + live);
  }
});

test("skip transitions outside this project's published version directories", () => {
  for (const [url, allowed] of [
    [base + "master/book/", true],
    [base + version + "/book/", false],
    [base + "unlisted/", false],
    ["https://example.test/owner/other/master/", false],
    ["https://other.test/owner/project/master/", false],
    [undefined, false],
  ]) {
    const entry = { url };
    const { handlers } = page("", { from: entry });
    let skipped = 0;
    const viewTransition = { skipTransition: () => skipped++ };
    handlers.pageswap({ activation: { entry }, viewTransition });
    handlers.pagereveal({ viewTransition });
    expect(skipped).toBe(allowed ? 0 : 2);
  }
});

test("release the old view on mount or timeout and leave other animations running", () => {
  const from = { url: base + "master/" };
  const finished = [];
  const app = {
    getAnimations: () =>
      ["portal-destination-appear", "consumer"].map((animationName) => ({
        animationName,
        finish: () => finished.push(animationName),
      })),
  };
  const stalled = page("", { from, app });
  stalled.place();
  expect(stalled.root.dataset.sharedVersionPending).toBeDefined();
  stalled.handlers.timeout();
  expect(stalled.root.dataset.sharedVersionPending).toBeUndefined();
  app.firstElementChild = {};
  page("", { app }).place();
  expect(finished).toEqual([]);
  const loaded = page("", { from, app });
  loaded.place();
  expect(loaded.root.dataset.sharedVersionPending).toBeUndefined();
  expect(finished).toEqual(["portal-destination-appear"]);
  stalled.handlers.pageshow();
  stalled.render();
  expect(finished).toEqual(["portal-destination-appear", "portal-destination-appear"]);
  stalled.handlers.pageshow();
  stalled.render();
  expect(finished).toHaveLength(2);
});

test("wait for mount styles and release the snapshot even when one fails", () => {
  const styles = [new EventTarget(), new EventTarget(), { sheet: {} }, { disabled: true }];
  const site = page("", {
    from: { url: base + "master/" },
    app: { firstElementChild: {} },
    styles,
  });
  site.render();
  styles[0].dispatchEvent(new Event("load"));
  site.render();
  expect(site.root.dataset.sharedVersionPending).toBeDefined();
  styles[1].dispatchEvent(new Event("error"));
  site.render();
  expect(site.root.dataset.sharedVersionPending).toBeUndefined();
});

test("save chapter position without overwriting consumer state or blocking navigation", () => {
  const path = "book/Qu%C3%A9%20%26%20why.html";
  const book = { id: "mdbook-menu-bar", insertBefore() {}, querySelector() {} };
  for (const existing of [undefined, { data: "consumer" }, new Error("unavailable")]) {
    const site = page(path, { book });
    let saved;
    site.navigation.currentEntry = {
      getState() {
        if (existing instanceof Error) throw existing;
        return existing;
      },
    };
    site.navigation.updateCurrentEntry = ({ state }) => (saved = state);
    site.choose("master");
    expect(site.requests).toEqual([base + "master/" + path]);
    expect(saved).toEqual(
      existing === undefined
        ? { sharedVersionChapter: { path: "/owner/project/master/" + path, top: 620 } }
        : undefined,
    );
  }
});

test("only restore the matching unanchored chapter on a fresh switch", () => {
  const book = { insertBefore() {}, querySelector() {} };
  const path = "book/Qu%C3%A9%20%26%20why.html";
  const from = {
    url: base + "master/" + path,
    getState: () => ({
      sharedVersionChapter: { path: "/owner/project/" + version + "/" + path, top: 620 },
    }),
  };
  for (const [route, navigationType, expected] of [
    [path, "push", 620],
    [path, "traverse", undefined],
    [path + "#chapter", "push", undefined],
    ["book/another.html", "push", undefined],
  ]) {
    const chapter = page(route, { book, from, navigationType });
    chapter.place();
    expect(chapter.root.scrollTop).toBe(expected);
  }
});
