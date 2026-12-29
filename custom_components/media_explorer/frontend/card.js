/* Media Explorer dashboard card. Plain web component, no build step.
 *
 * It stands alone, as Home Assistant loads it on every page and the panel only when it is opened. */

// Home Assistant 2025.12 replaces the browser's HTMLElement and customElements while it starts.
// Cards defined before that are lost, and nothing else makes sure that this file loads later.
await customElements.whenDefined("home-assistant");

const PANEL_PATH = "/media-explorer";
const ID_PREFIX = "media-source://";
const LOCAL_PREFIX = "media-source://media_source";
const DEFAULTS = { title: "", folder: LOCAL_PREFIX, count: 6, file_type: "all", subfolders: true };
const TYPES = ["all", "image", "video", "audio"];
const MAX_COUNT = 50;
const REFRESH_TIME = 60000;
const PARALLEL_THUMBNAILS = 4;

// Material Design Icons (Apache 2.0)
const ICONS = {
  image: "M8.5,13.5L11,16.5L14.5,12L19,18H5M21,19V5C21,3.89 20.1,3 19,3H5A2,2 0 0,0 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19Z",
  video: "M17,10.5V7A1,1 0 0,0 16,6H4A1,1 0 0,0 3,7V17A1,1 0 0,0 4,18H16A1,1 0 0,0 17,17V13.5L21,17.5V6.5L17,10.5Z",
  audio: "M21,3V15.5A3.5,3.5 0 0,1 17.5,19A3.5,3.5 0 0,1 14,15.5A3.5,3.5 0 0,1 17.5,12C18.04,12 18.55,12.12 19,12.34V6.47L9,8.6V17.5A3.5,3.5 0 0,1 5.5,21A3.5,3.5 0 0,1 2,17.5A3.5,3.5 0 0,1 5.5,14C6.04,14 6.55,14.12 7,14.34V6L21,3Z",
  play: "M8,5.14V19.14L19,12.14L8,5.14Z",
};

const STRINGS = {
  en: {
    description: "The latest files of a media folder",
    loading: "Loading…",
    empty: "There are no files here yet.",
    notFound: "The folder “{0}” was not found.",
    refused: "“{0}” is not in your media folders.",
    error: "Could not load the files: {0}",
    title: "Title",
    folder: "Folder",
    folderHint: "Choose a folder to see the folders inside it.",
    allFolders: "All media folders",
    count: "Number of files",
    file_type: "File type",
    all: "All",
    image: "Images",
    video: "Videos",
    audio: "Audio",
    subfolders: "Include subfolders",
  },
  de: {
    description: "Die neuesten Dateien eines Medienordners",
    loading: "Wird geladen…",
    empty: "Hier gibt es noch keine Dateien.",
    notFound: "Der Ordner „{0}“ wurde nicht gefunden.",
    refused: "„{0}“ liegt nicht in deinen Medienordnern.",
    error: "Die Dateien konnten nicht geladen werden: {0}",
    title: "Titel",
    folder: "Ordner",
    folderHint: "Wähle einen Ordner, um die Ordner darin zu sehen.",
    allFolders: "Alle Medienordner",
    count: "Anzahl der Dateien",
    file_type: "Dateityp",
    all: "Alle",
    image: "Bilder",
    video: "Videos",
    audio: "Audio",
    subfolders: "Unterordner einbeziehen",
  },
};

const STYLE = `
* { box-sizing: border-box; }
[hidden] { display: none !important; }
ha-card { height: 100%; overflow: hidden; }
h2 { margin: 0; padding: 12px 16px 0; font-size: var(--ha-card-header-font-size, 24px); font-weight: 400;
  color: var(--ha-card-header-color, var(--primary-text-color)); overflow-wrap: anywhere; }
p { margin: 0; padding: 16px; color: var(--secondary-text-color); overflow-wrap: anywhere; }
.files { display: grid; gap: 8px; padding: 12px; grid-template-columns: repeat(auto-fill, minmax(min(130px, 45%), 1fr)); }
button { min-width: 0; padding: 0; border: 0; border-radius: 8px; background: none; color: var(--primary-text-color); font: inherit;
  text-align: left; cursor: pointer; }
button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
.thumb { position: relative; display: grid; place-items: center; aspect-ratio: 4 / 3; overflow: hidden; border-radius: 8px;
  background: var(--secondary-background-color); color: var(--secondary-text-color); }
button:hover .thumb { filter: brightness(1.08); }
.thumb img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
svg { width: 40px; height: 40px; fill: currentColor; display: block; }
.badge { position: absolute; right: 6px; bottom: 6px; padding: 3px; border-radius: 50%; background: rgba(0,0,0,.6); color: #fff; }
.badge svg { width: 18px; height: 18px; }
.name, .date { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.name { padding-top: 4px; font-size: 14px; }
.date { color: var(--secondary-text-color); font-size: 12px; }
`;

const EDITOR_STYLE = `
:host { display: grid; gap: 16px; color: var(--primary-text-color); }
label { display: grid; gap: 4px; font-size: 14px; }
label.check { display: flex; align-items: center; gap: 8px; min-height: 40px; cursor: pointer; }
small { color: var(--secondary-text-color); }
input, select { font: inherit; color: inherit; accent-color: var(--primary-color); }
input:not([type=checkbox]), select { box-sizing: border-box; width: 100%; height: 44px; padding: 0 10px; border: 1px solid var(--divider-color);
  border-radius: 8px; background: var(--card-background-color); }
select option { background: var(--card-background-color); color: var(--primary-text-color); }
:focus-visible { outline: 2px solid var(--primary-color); }
`;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && !key.startsWith("aria")) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children);
  return node;
}

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", ICONS[name]);
  svg.append(path);
  return svg;
}

function translate(language, key, ...values) {
  const text = (STRINGS[(language || "en").split("-")[0]] || STRINGS.en)[key];
  return values.reduce((result, value, index) => result.replace(`{${index}}`, () => value), text);
}

const languageOf = (hass) => hass?.locale?.language || hass?.language;

/** The folder as a media ID, also if it was written like in a link. */
const folderId = (folder) => {
  const id = (folder || LOCAL_PREFIX).replace(/\/+$/, "");
  return id.startsWith(ID_PREFIX) ? id : ID_PREFIX + id.replace(/^\/+/, "");
};

/** The part of a media ID that people know, such as local/driveway. */
const folderName = (id) => id.slice(LOCAL_PREFIX.length + 1) || id;

class MediaExplorerCard extends HTMLElement {
  static getStubConfig() {
    return { count: DEFAULTS.count };
  }

  static getConfigElement() {
    return document.createElement("media-explorer-card-editor");
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.heading = el("h2");
    this.content = el("div");
    this.shadowRoot.append(el("style", {}, STYLE), el("ha-card", {}, this.heading, this.content));
    this.urls = [];
    this.request = 0;
    this.onVisibility = () => this.refresh();
  }

  setConfig(config) {
    const { count, file_type: type, folder } = { ...DEFAULTS, ...config };
    if (!Number.isInteger(count) || count < 1 || count > MAX_COUNT) throw new Error(`count must be a number from 1 to ${MAX_COUNT}`);
    if (!TYPES.includes(type)) throw new Error(`file_type must be one of ${TYPES.join(", ")}`);
    if (typeof folder !== "string") throw new Error("folder must be a text");
    this.config = { ...DEFAULTS, ...config, folder: folderId(folder) };
    this.heading.textContent = this.config.title;
    this.heading.hidden = !this.config.title;
    this.shown = undefined;
    this.refresh();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this.refresh();
  }

  connectedCallback() {
    document.addEventListener("visibilitychange", this.onVisibility);
    this.refresh();
  }

  disconnectedCallback() {
    document.removeEventListener("visibilitychange", this.onVisibility);
    clearTimeout(this.timer);
    this.request++;
    this.releaseThumbnails();
    this.shown = undefined;
  }

  getCardSize() {
    return (this.config?.title ? 1 : 0) + 3 * Math.ceil((this.config?.count || DEFAULTS.count) / 3);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 3, rows: "auto" };
  }

  t(key, ...values) {
    return translate(languageOf(this._hass), key, ...values);
  }

  async refresh() {
    clearTimeout(this.timer);
    if (!this._hass || !this.config || !this.isConnected || document.hidden) return;
    const request = ++this.request;
    const { folder, count, file_type: kind, subfolders } = this.config;
    if (!this.shown) this.showMessage(this.t("loading"));
    const start = performance.now();
    try {
      const message = { type: "media_explorer/latest", media_id: folder, count, kind, recursive: Boolean(subfolders) };
      const { items } = await this._hass.callWS(message);
      if (request !== this.request) return;
      this.show(items);
    } catch (err) {
      if (request !== this.request) return;
      this.shown = undefined;
      const key = { not_found: "notFound", invalid_format: "refused" }[err.code];
      this.showMessage(key ? this.t(key, folderName(folder)) : this.t("error", err.message || err.code || err));
    }
    // Large folders on slow drives are read less often
    this.timer = setTimeout(() => this.refresh(), Math.max(REFRESH_TIME, 20 * (performance.now() - start)));
  }

  showMessage(text) {
    this.releaseThumbnails();
    this.content.replaceChildren(el("p", { role: "status" }, text));
  }

  show(items) {
    // Nothing flickers while there is nothing new
    const shown = JSON.stringify([languageOf(this._hass), items]);
    if (shown === this.shown) return;
    this.shown = shown;
    if (!items.length) {
      this.showMessage(this.t("empty"));
      return;
    }
    this.releaseThumbnails();
    const options = {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: this._hass.locale?.time_zone === "server" ? this._hass.config.time_zone : undefined,
    };
    const format = new Intl.DateTimeFormat(languageOf(this._hass) || "en", options);
    const waiting = [];
    const buttons = items.map((item) => {
      const thumb = el("div", { className: "thumb" }, icon(item.type));
      if (item.type === "video") thumb.append(el("span", { className: "badge" }, icon("play")));
      if (item.type !== "audio" && item.mime !== "image/svg+xml") waiting.push({ item, thumb });
      return el(
        "button",
        { type: "button", title: item.folder ? `${item.folder}/${item.title}` : item.title, onclick: () => this.open(item) },
        thumb,
        el("div", { className: "name" }, item.title),
        el("div", { className: "date" }, format.format(item.mtime * 1000)),
      );
    });
    this.content.replaceChildren(el("div", { className: "files" }, ...buttons));
    const { signal } = (this.controller = new AbortController());
    for (let index = 0; index < PARALLEL_THUMBNAILS; index++) this.loadThumbnails(waiting, signal);
  }

  /** Loads thumbnails with the user's login, one after the other. */
  async loadThumbnails(waiting, signal) {
    while (waiting.length && !signal.aborted) {
      const { item, thumb } = waiting.shift();
      try {
        const query = new URLSearchParams({ id: item.id, v: item.mtime });
        const response = await this._hass.fetchWithAuth(`/api/media_explorer/thumbnail?${query}`, { signal });
        if (!response.ok) continue;
        const blob = await response.blob();
        if (signal.aborted) return;
        const src = URL.createObjectURL(blob);
        this.urls.push(src);
        thumb.prepend(el("img", { src, alt: "" }));
      } catch {
        // Aborted or offline: the icon stays
      }
    }
  }

  releaseThumbnails() {
    this.controller?.abort();
    for (const url of this.urls.splice(0)) URL.revokeObjectURL(url);
  }

  /** The panel opens the viewer, as for any link to a file. */
  open(item) {
    const path = item.id.slice(ID_PREFIX.length).split("/").map(encodeURIComponent).join("/");
    history.pushState(null, "", `${PANEL_PATH}/${path}`);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }
}

class MediaExplorerCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  setConfig(config) {
    this.config = config;
    this.update();
  }

  set hass(hass) {
    this._hass = hass;
    this.update();
  }

  t(key, ...values) {
    return translate(languageOf(this._hass), key, ...values);
  }

  update() {
    if (!this.config || !this._hass) return;
    if (!this.titleInput) this.build();
    const config = { ...DEFAULTS, ...this.config };
    // Setting the same value again would move the cursor
    if (this.titleInput.value !== config.title) this.titleInput.value = config.title;
    if (this.shadowRoot.activeElement !== this.countInput) this.countInput.value = config.count;
    this.typeSelect.value = config.file_type;
    this.subfoldersInput.checked = config.subfolders;
    const folder = folderId(config.folder);
    if (folder !== this.folder) this.loadFolders(folder);
  }

  build() {
    this.titleInput = el("input", { type: "text", oninput: () => this.change({ title: this.titleInput.value }) });
    this.folderSelect = el("select", { onchange: () => this.change({ folder: this.folderSelect.value }) });
    this.countInput = el("input", {
      type: "number",
      min: 1,
      max: MAX_COUNT,
      step: 1,
      required: true,
      oninput: () => this.countInput.validity.valid && this.change({ count: Number(this.countInput.value) }),
      onblur: () => this.update(),
    });
    this.typeSelect = el(
      "select",
      { onchange: () => this.change({ file_type: this.typeSelect.value }) },
      ...TYPES.map((value) => el("option", { value }, this.t(value))),
    );
    this.subfoldersInput = el("input", { type: "checkbox", onchange: () => this.change({ subfolders: this.subfoldersInput.checked }) });
    this.shadowRoot.append(
      el("style", {}, EDITOR_STYLE),
      el("label", {}, this.t("title"), this.titleInput),
      el("label", {}, this.t("folder"), this.folderSelect, el("small", {}, this.t("folderHint"))),
      el("label", {}, this.t("count"), this.countInput),
      el("label", {}, this.t("file_type"), this.typeSelect),
      el("label", { className: "check" }, this.subfoldersInput, this.t("subfolders")),
    );
  }

  /** Offers the way to the chosen folder, and the folders inside it. */
  async loadFolders(folder) {
    this.folder = folder;
    const parts = folder.slice(LOCAL_PREFIX.length + 1).split("/").filter(Boolean);
    const above = parts.map((_, index) => [LOCAL_PREFIX, ...parts.slice(0, index + 1)].join("/"));
    const options = [LOCAL_PREFIX, ...above];
    if (!options.includes(folder)) options.push(folder); // Not a local folder: the card says so
    const show = () => {
      this.folderSelect.replaceChildren(
        ...options.map((value) => el("option", { value }, value === LOCAL_PREFIX ? this.t("allFolders") : folderName(value))),
      );
      this.folderSelect.value = folder;
    };
    show();
    try {
      const { items } = await this._hass.callWS({ type: "media_explorer/browse", media_id: folder, visit: false });
      if (this.folder !== folder) return;
      const collator = new Intl.Collator(languageOf(this._hass), { numeric: true, sensitivity: "base" });
      const inside = items.filter((item) => item.type === "folder").map((item) => item.id);
      options.push(...inside.sort(collator.compare));
      show();
    } catch {
      // The folder is gone: the ones above it can still be chosen
    }
  }

  change(change) {
    const config = { ...this.config, ...change };
    for (const [key, value] of Object.entries(DEFAULTS)) if (config[key] === value) delete config[key];
    this.config = config;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
    this.update();
  }
}

if (!customElements.get("media-explorer-card")) {
  customElements.define("media-explorer-card", MediaExplorerCard);
  customElements.define("media-explorer-card-editor", MediaExplorerCardEditor);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "media-explorer-card",
    name: "Media Explorer",
    // Read when the list of cards is opened, when the language is known
    get description() {
      return translate(document.documentElement.lang, "description");
    },
    preview: true,
    documentationURL: "https://github.com/lmeyer3/homeassistant-media-browser#dashboard-card",
  });
}
