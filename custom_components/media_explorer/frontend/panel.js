/* Media Explorer panel. Plain web component, no build step. */

const PANEL_PATH = "/media-explorer";
const ID_PREFIX = "media-source://";
const LOCAL_PREFIX = "media-source://media_source";
// Written by versions that had one setting for all folders; still the default
const PREFS_KEY = "media-explorer-prefs";
const DEFAULTS = { sort: "mtime", descending: true, view: "grid", tile: 200, interval: 5 };
const FILTERS = { kind: "all", only_new: false, only_starred: false, recursive: false };
const CRUMBS_KEY = "media-explorer-titles";
const PAGE_SIZE = 150;
const PARALLEL_THUMBNAILS = 6;
const HOVER_DELAY = 350;
const FEATURE_PLAY_MEDIA = 512;
const FEATURE_ENQUEUE = 2097152;
const QUEUE_LIMIT = 200;
const INTERVALS = [3, 5, 10, 30, 60]; // Seconds, also in api.py
const IDLE_TIME = 3000;
const MIN_SLIDE_TIME = 1000;
const TOAST_TIME = 10000;
const PROGRESS_STEP = 10; // Seconds of video between saving the position

// Material Design Icons (Apache 2.0)
const ICONS = {
  delete: "M19,4H15.5L14.5,3H9.5L8.5,4H5V6H19M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19Z",
  deleteClock: "M19 3H14.5L13.5 2H8.5L7.5 3H3V5H19M4 7V19A2 2 0 0 0 6 21H11.09A7 7 0 0 1 18 9.07V7M16 11A5 5 0 1 0 21 16A5 5 0 0 0 16 11M16.5 16.25L18.36 17.36L17.61 18.6L15 17V13H16.5Z",
  checkboxMultipleMarkedOutline: "M20,16V10H22V16A2,2 0 0,1 20,18H8C6.89,18 6,17.1 6,16V4C6,2.89 6.89,2 8,2H16V4H8V16H20M10.91,7.08L14,10.17L20.59,3.58L22,5L14,13L9.5,8.5L10.91,7.08M16,20V22H4A2,2 0 0,1 2,20V7H4V20H16Z",
  check: "M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z",
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  magnify: "M9.5,3A6.5,6.5 0 0,1 16,9.5C16,11.11 15.41,12.59 14.44,13.73L14.71,14H15.5L20.5,19L19,20.5L14,15.5V14.71L13.73,14.44C12.59,15.41 11.11,16 9.5,16A6.5,6.5 0 0,1 3,9.5A6.5,6.5 0 0,1 9.5,3M9.5,5C7,5 5,7 5,9.5C5,12 7,14 9.5,14C12,14 14,12 14,9.5C14,7 12,5 9.5,5Z",
  sortAscending: "M19 17H22L18 21L14 17H17V3H19M2 17H12V19H2M6 5V7H2V5M2 11H9V13H2V11Z",
  sortDescending: "M19 7H22L18 3L14 7H17V21H19M2 17H12V19H2M6 5V7H2V5M2 11H9V13H2V11Z",
  viewGrid: "M3,11H11V3H3M3,21H11V13H3M13,21H21V13H13M13,3V11H21V3",
  viewList: "M9,5V9H21V5M9,19H21V15H9M9,14H21V10H9M4,9H8V5H4M4,19H8V15H4M4,14H8V10H4V14Z",
  restore: "M13,3A9,9 0 0,0 4,12H1L4.89,15.89L4.96,16.03L9,12H6A7,7 0 0,1 13,5A7,7 0 0,1 20,12A7,7 0 0,1 13,19C11.07,19 9.32,18.21 8.06,16.94L6.64,18.36C8.27,20 10.5,21 13,21A9,9 0 0,0 22,12A9,9 0 0,0 13,3Z",
  refresh: "M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z",
  folder: "M10,4H4C2.89,4 2,4.89 2,6V18A2,2 0 0,0 4,20H20A2,2 0 0,0 22,18V8C22,6.89 21.1,6 20,6H12L10,4Z",
  image: "M8.5,13.5L11,16.5L14.5,12L19,18H5M21,19V5C21,3.89 20.1,3 19,3H5A2,2 0 0,0 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19Z",
  video: "M17,10.5V7A1,1 0 0,0 16,6H4A1,1 0 0,0 3,7V17A1,1 0 0,0 4,18H16A1,1 0 0,0 17,17V13.5L21,17.5V6.5L17,10.5Z",
  music: "M21,3V15.5A3.5,3.5 0 0,1 17.5,19A3.5,3.5 0 0,1 14,15.5A3.5,3.5 0 0,1 17.5,12C18.04,12 18.55,12.12 19,12.34V6.47L9,8.6V17.5A3.5,3.5 0 0,1 5.5,21A3.5,3.5 0 0,1 2,17.5A3.5,3.5 0 0,1 5.5,14C6.04,14 6.55,14.12 7,14.34V6L21,3Z",
  file: "M13,9V3.5L18.5,9M6,2C4.89,2 4,2.89 4,4V20A2,2 0 0,0 6,22H18A2,2 0 0,0 20,20V8L14,2H6Z",
  pin: "M16,12V4H17V2H7V4H8V12L6,14V16H11.2V22H12.8V16H18V14L16,12Z",
  star: "M12,17.27L18.18,21L16.54,13.97L22,9.24L14.81,8.62L12,2L9.19,8.62L2,9.24L7.45,13.97L5.82,21L12,17.27Z",
  starOutline: "M12,15.39L8.24,17.66L9.23,13.38L5.91,10.5L10.29,10.13L12,6.09L13.71,10.13L18.09,10.5L14.77,13.38L15.76,17.66M22,9.24L14.81,8.63L12,2L9.19,8.63L2,9.24L7.45,13.97L5.82,21L12,17.27L18.18,21L16.54,13.97L22,9.24Z",
  calendar: "M19,19H5V8H19M16,1V3H8V1H6V3H5C3.89,3 3,3.89 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V5C21,3.89 20.1,3 19,3H18V1M17,12H12V17H17V12Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  chevronLeft: "M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z",
  chevronRight: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
  download: "M5,20H19V18H5M19,9H15V3H9V9H5L12,16L19,9Z",
  cast: "M1,10V12A9,9 0 0,1 10,21H12C12,14.92 7.07,10 1,10M1,14V16A5,5 0 0,1 6,21H8A7,7 0 0,0 1,14M1,18V21H4A3,3 0 0,0 1,18M21,3H3C1.89,3 1,3.89 1,5V8H3V5H21V19H14V21H21A2,2 0 0,0 23,19V5C23,3.89 22.1,3 21,3Z",
  pause: "M14,19H18V5H14M6,19H10V5H6V19Z",
  slideshow: "M4 6H2V20C2 21.1 2.9 22 4 22H18V20H4V6M20 4V16H8V4H20M20 2H8C6.9 2 6 2.9 6 4V16C6 17.1 6.9 18 8 18H20C21.1 18 22 17.1 22 16V4C22 2.9 21.1 2 20 2M12 14.5V5.5L18 10L12 14.5Z",
  play: "M8,5.14V19.14L19,12.14L8,5.14Z",
  fileTree: "M3,3H9V7H3V3M15,10H21V14H15V10M15,17H21V21H15V17M13,13H7V18H13V20H7L5,20V9H7V11H13V13Z",
  imageMultiple: "M22,16V4A2,2 0 0,0 20,2H8A2,2 0 0,0 6,4V16A2,2 0 0,0 8,18H20A2,2 0 0,0 22,16M11,12L13.03,14.71L16,11L20,16H8M2,6V20A2,2 0 0,0 4,22H18V20H4V6",
};

const STRINGS = {
  en: {
    title: "Media Explorer",
    menu: "Open sidebar",
    search: "Filter by name",
    all: "All",
    image: "Images",
    video: "Videos",
    audio: "Audio",
    sort: "Sort by",
    mtime: "Date",
    taken: "Date taken",
    loadingTaken: "Reading when the photos were taken…",
    name: "Name",
    size: "Size",
    type: "Type",
    source: "Source order",
    ascending: "Ascending",
    descending: "Descending",
    grid: "Grid",
    list: "List",
    tile: "Thumbnail size",
    recursive: "Include subfolders",
    pin: "Pin this folder",
    pinned: "Pinned",
    unpin: "Unpin",
    pinGone: "not found",
    star: "Star",
    starred: "Starred",
    onlyStarred: "Only starred files",
    watched: "Watched",
    partlyWatched: "Partly watched",
    resumed: "Continued at {0}",
    startOver: "Start over",
    noStarred: "There are no starred files here.",
    notSaved: "Could not save this: {0}",
    notFound: "“{0}” was not found. It may have been deleted, moved or renamed.",
    refused: "“{0}” is not in your media folders.",
    jump: "Jump to date",
    noFilesOn: "No files on {0}. Showing the next day that has some.",
    new: "New",
    onlyNew: "Only files added since your last visit",
    noDate: "No date",
    noNew: "No files were added since your last visit.",
    refresh: "Refresh",
    empty: "This folder has no media.",
    noMatch: "Nothing matches your filter.",
    loading: "Loading…",
    error: "Could not open this folder: {0}",
    truncated: "Showing only the {0} newest files.",
    items: "{0} items",
    item: "1 item",
    close: "Close",
    previous: "Previous",
    next: "Next",
    download: "Download",
    playOn: "Play on…",
    playing: "Sent to {0}",
    playFailed: "Could not play: {0}",
    slideshow: "Slideshow",
    stopSlideshow: "Stop slideshow",
    pause: "Pause",
    continue: "Continue",
    interval: "Time per picture",
    seconds: "{0} s",
    queueOn: "Play all on…",
    queueing: "Sending {0} files to {1}…",
    queued: "{0} files are playing on {1}.",
    queuedOne: "“{0}” is playing on {1}.",
    queuedPart: "Only {0} of {1} files were sent to {2}.",
    queueLimit: "At most {0} files can be sent at once.",
    cannotShow: "Your browser cannot display this file.",
    select: "Select",
    selected: "{0} selected",
    selectAll: "Select all files",
    cancel: "Cancel",
    delete: "Delete",
    deleteOne: "Delete “{0}”?",
    deleteMany: "Delete {0} files?",
    deleteFolder: "Delete the folder “{0}”?",
    deleteMixed: "Delete {0} items?",
    folderEmpty: "It contains no files.",
    folderFiles: "Files inside folders that will also be deleted: {0}.",
    folderOther: "{0} of them are not shown in Media Explorer.",
    folderLink: "“{0}” is a link. Only the link is removed, not the files it points to.",
    protectedFolder: "it is, or contains, a media folder, a network share or another drive",
    deleteHint: "It can be restored from the trash for 30 days.",
    deleted: "“{0}” was moved to the trash.",
    deletedMany: "{0} items were moved to the trash.",
    deletedForever: "“{0}” was deleted forever.",
    deletedForeverMany: "{0} items were deleted forever.",
    driveFull: "The drive is too full for the trash.",
    driveFullHint: "You can cancel and empty the trash first, or delete without the trash.",
    undo: "Undo",
    trash: "Trash",
    trashEmpty: "The trash is empty.",
    trashHint: "Items are deleted for good after 30 days.",
    trashDate: "Deleted {0}",
    restore: "Restore",
    restored: "“{0}” was restored.",
    restoredMany: "{0} items were restored.",
    restoreFailed: "Could not restore {0}: {1}",
    nameTaken: "something with this name is there already",
    nameTakenOne: "There is already something named “{0}”",
    nameTakenMany: "{0} names are already taken",
    nameTakenHint: "What is there now stays as it is. You can restore under a new name, such as “{0}”.",
    restoreNewName: "Restore under a new name",
    parentTaken: "there is a file where its folder was",
    trashGone: "it is no longer in the trash",
    purge: "Delete forever",
    purgeOne: "Delete “{0}” forever?",
    purgeAll: "Empty trash",
    purgeMany: "Delete {0} items forever?",
    purgeHint: "This cannot be undone.",
    deleteFailed: "Could not delete {0}: {1}",
    deleteManyFailed: "Could not delete {0} items: {1}",
  },
  de: {
    title: "Media Explorer",
    menu: "Seitenleiste öffnen",
    search: "Nach Name filtern",
    all: "Alle",
    image: "Bilder",
    video: "Videos",
    audio: "Audio",
    sort: "Sortieren nach",
    mtime: "Datum",
    taken: "Aufnahmedatum",
    loadingTaken: "Die Aufnahmedaten der Fotos werden gelesen…",
    name: "Name",
    size: "Größe",
    type: "Typ",
    source: "Reihenfolge der Quelle",
    ascending: "Aufsteigend",
    descending: "Absteigend",
    grid: "Raster",
    list: "Liste",
    tile: "Größe der Vorschaubilder",
    recursive: "Unterordner einbeziehen",
    pin: "Diesen Ordner anheften",
    pinned: "Angeheftet",
    unpin: "Nicht mehr anheften",
    pinGone: "nicht gefunden",
    star: "Mit Stern markieren",
    starred: "Mit Stern",
    onlyStarred: "Nur Dateien mit Stern",
    watched: "Angesehen",
    partlyWatched: "Teilweise angesehen",
    resumed: "Fortgesetzt bei {0}",
    startOver: "Von vorn beginnen",
    noStarred: "Hier gibt es keine Dateien mit Stern.",
    notSaved: "Das konnte nicht gespeichert werden: {0}",
    notFound: "„{0}“ wurde nicht gefunden. Vielleicht wurde es gelöscht, verschoben oder umbenannt.",
    refused: "„{0}“ liegt nicht in deinen Medienordnern.",
    jump: "Zu Datum springen",
    noFilesOn: "Keine Dateien am {0}. Angezeigt wird der nächste Tag mit Dateien.",
    new: "Neu",
    onlyNew: "Nur Dateien, die seit deinem letzten Besuch dazugekommen sind",
    noDate: "Ohne Datum",
    noNew: "Seit deinem letzten Besuch sind keine Dateien dazugekommen.",
    refresh: "Aktualisieren",
    empty: "Dieser Ordner enthält keine Medien.",
    noMatch: "Kein Eintrag passt zum Filter.",
    loading: "Wird geladen…",
    error: "Ordner konnte nicht geöffnet werden: {0}",
    truncated: "Nur die {0} neuesten Dateien werden angezeigt.",
    items: "{0} Einträge",
    item: "1 Eintrag",
    close: "Schließen",
    previous: "Vorheriges",
    next: "Nächstes",
    download: "Herunterladen",
    playOn: "Abspielen auf…",
    playing: "An {0} gesendet",
    playFailed: "Wiedergabe fehlgeschlagen: {0}",
    slideshow: "Diashow",
    stopSlideshow: "Diashow beenden",
    pause: "Pause",
    continue: "Fortsetzen",
    interval: "Zeit pro Bild",
    seconds: "{0} s",
    queueOn: "Alle abspielen auf…",
    queueing: "{0} Dateien werden an {1} gesendet…",
    queued: "{0} Dateien werden auf {1} abgespielt.",
    queuedOne: "„{0}“ wird auf {1} abgespielt.",
    queuedPart: "Nur {0} von {1} Dateien wurden an {2} gesendet.",
    queueLimit: "Es können höchstens {0} Dateien auf einmal gesendet werden.",
    cannotShow: "Dein Browser kann diese Datei nicht anzeigen.",
    select: "Auswählen",
    selected: "{0} ausgewählt",
    selectAll: "Alle Dateien auswählen",
    cancel: "Abbrechen",
    delete: "Löschen",
    deleteOne: "„{0}“ löschen?",
    deleteMany: "{0} Dateien löschen?",
    deleteFolder: "Ordner „{0}“ löschen?",
    deleteMixed: "{0} Elemente löschen?",
    folderEmpty: "Er enthält keine Dateien.",
    folderFiles: "Dateien in Ordnern, die ebenfalls gelöscht werden: {0}.",
    folderOther: "{0} davon werden im Media Explorer nicht angezeigt.",
    folderLink: "„{0}“ ist eine Verknüpfung. Nur sie wird entfernt, nicht die Dateien, auf die sie verweist.",
    protectedFolder: "er ist oder enthält einen Medienordner, eine Netzwerkfreigabe oder ein anderes Laufwerk",
    deleteHint: "Du kannst das 30 Tage lang im Papierkorb rückgängig machen.",
    deleted: "„{0}“ wurde in den Papierkorb verschoben.",
    deletedMany: "{0} Elemente wurden in den Papierkorb verschoben.",
    deletedForever: "„{0}“ wurde endgültig gelöscht.",
    deletedForeverMany: "{0} Elemente wurden endgültig gelöscht.",
    driveFull: "Das Laufwerk ist zu voll für den Papierkorb.",
    driveFullHint: "Du kannst abbrechen und zuerst den Papierkorb leeren, oder ohne Papierkorb löschen.",
    undo: "Rückgängig",
    trash: "Papierkorb",
    trashEmpty: "Der Papierkorb ist leer.",
    trashHint: "Nach 30 Tagen wird alles endgültig gelöscht.",
    trashDate: "Gelöscht: {0}",
    restore: "Wiederherstellen",
    restored: "„{0}“ wurde wiederhergestellt.",
    restoredMany: "{0} Elemente wurden wiederhergestellt.",
    restoreFailed: "{0} konnte nicht wiederhergestellt werden: {1}",
    nameTaken: "dort gibt es schon etwas mit diesem Namen",
    nameTakenOne: "Es gibt dort schon etwas mit dem Namen „{0}“",
    nameTakenMany: "{0} Namen sind schon vergeben",
    nameTakenHint: "Was jetzt dort ist, bleibt unverändert. Du kannst unter einem neuen Namen wiederherstellen, zum Beispiel „{0}“.",
    restoreNewName: "Unter neuem Namen wiederherstellen",
    parentTaken: "wo der Ordner war, ist jetzt eine Datei",
    trashGone: "nicht mehr im Papierkorb",
    purge: "Endgültig löschen",
    purgeOne: "„{0}“ endgültig löschen?",
    purgeAll: "Papierkorb leeren",
    purgeMany: "{0} Elemente endgültig löschen?",
    purgeHint: "Das kann nicht rückgängig gemacht werden.",
    deleteFailed: "{0} konnte nicht gelöscht werden: {1}",
    deleteManyFailed: "{0} Elemente konnten nicht gelöscht werden: {1}",
  },
};

const STYLE = `
/* Home Assistant's wrapper has no height, but pads custom panels by the safe area */
:host { position: relative; display: flex; flex-direction: column; box-sizing: border-box;
  height: calc(100dvh - var(--safe-area-inset-top, 0px) - var(--safe-area-inset-bottom, 0px));
  background: var(--primary-background-color); color: var(--primary-text-color);
  font-family: var(--ha-font-family-body, Roboto, sans-serif); --tile: 200px; }
* { box-sizing: border-box; }
button, input, select { font: inherit; color: inherit; }
button { background: none; border: 0; cursor: pointer; padding: 0; }
:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
svg { width: 24px; height: 24px; fill: currentColor; display: block; }
[hidden] { display: none !important; }
header { display: flex; align-items: center; gap: 4px; flex: none; min-height: var(--header-height, 56px);
  padding: 0 12px; background: var(--app-header-background-color, var(--primary-color));
  color: var(--app-header-text-color, #fff); border-bottom: var(--app-header-border-bottom, none); }
nav { display: flex; align-items: center; flex: 1; min-width: 0; overflow-x: auto; scrollbar-width: none;
  font-size: 18px; white-space: nowrap; }
nav button { padding: 8px 6px; border-radius: 6px; opacity: .8; }
nav button:hover { opacity: 1; text-decoration: underline; }
nav button[aria-current] { opacity: 1; font-weight: 500; text-decoration: none; cursor: default; }
nav svg { width: 18px; flex: none; opacity: .6; }
.icon { width: 40px; height: 40px; flex: none; display: grid; place-items: center; border-radius: 50%; }
.icon:hover { background: rgba(127,127,127,.2); }
.controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 10px 16px; flex: none;
  background: var(--card-background-color); border-bottom: 1px solid var(--divider-color); }
.search { display: flex; align-items: center; gap: 6px; flex: 1 1 180px; max-width: 340px; height: 38px; padding: 0 10px;
  border: 1px solid var(--divider-color); border-radius: 8px; }
.search:focus-within { border-color: var(--primary-color); }
.search svg { width: 20px; color: var(--secondary-text-color); flex: none; }
.search input { flex: 1; min-width: 0; border: 0; background: none; outline: none; }
.group { display: flex; border: 1px solid var(--divider-color); border-radius: 8px; overflow: hidden; height: 38px; }
.group > * { padding: 0 11px; border: 0; background: none; display: grid; place-items: center; }
.group > * + * { border-left: 1px solid var(--divider-color); }
.group button:hover { background: rgba(127,127,127,.12); }
.group [aria-pressed=true] { background: var(--primary-color); color: var(--text-primary-color, #fff); }
.group :focus-visible { outline-offset: -2px; }
.group svg { width: 20px; height: 20px; }
.queue { height: 38px; max-width: 190px; padding: 0 8px; border: 1px solid var(--divider-color); border-radius: 8px; }
select { background-color: var(--card-background-color); }
select option { background: var(--card-background-color); color: var(--primary-text-color); }
.jump { position: relative; align-items: center; }
.group.jump svg { width: 20px; padding: 0; margin-left: 10px; color: var(--secondary-text-color); }
/* The browser's own calendar button, invisibly over the icon */
.jump-input::-webkit-calendar-picker-indicator { position: absolute; left: 0; top: 0; width: 38px; height: 100%; margin: 0; padding: 0;
  opacity: 0; cursor: pointer; }
.group .jump-input { border: 0; padding: 0 10px 0 8px; height: 100%; min-width: 120px; }
label.check { display: flex; align-items: center; gap: 6px; cursor: pointer; min-height: 38px; }
input[type=checkbox], input[type=range] { accent-color: var(--primary-color); }
input[type=range] { width: 100px; }
.count { margin-left: auto; color: var(--secondary-text-color); font-size: 13px; }
main { flex: 1; min-height: 0; overflow-y: auto; padding: 16px; overscroll-behavior: contain; }
.message { text-align: center; padding: 48px 16px; color: var(--secondary-text-color); }
.note { margin: 0 0 12px; color: var(--secondary-text-color); font-size: 13px; }
.items.grid { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(min(var(--tile), 45%), 1fr)); }
.item { text-align: left; color: inherit; min-width: 0; }
.thumb { position: relative; display: grid; place-items: center; overflow: hidden; color: var(--secondary-text-color);
  background: var(--secondary-background-color); }
.thumb img, .thumb video { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.thumb img ~ svg { visibility: hidden; }
.thumb.contain img { object-fit: contain; padding: 14%; }
.thumb .badge { position: absolute; right: 6px; bottom: 6px; padding: 3px; border-radius: 50%;
  background: rgba(0,0,0,.6); color: #fff; }
.thumb .new { position: absolute; right: 6px; top: 6px; padding: 2px 8px; border-radius: 10px; font-size: 12px; font-weight: 500;
  background: var(--primary-color); color: var(--text-primary-color, #fff); }
.badge svg { width: 18px; height: 18px; }
.thumb .star { display: none; position: absolute; left: 6px; bottom: 6px; padding: 3px; border-radius: 50%;
  background: rgba(0,0,0,.6); color: #ffc107; }
.starred .star { display: block; }
.star svg { width: 18px; height: 18px; }
.list .star { left: 2px; bottom: 2px; padding: 1px; }
.list .star svg { width: 14px; height: 14px; }
.thumb .progress { position: absolute; left: 0; right: 0; bottom: 0; height: 4px; background: rgba(0,0,0,.6); }
.progress span { display: block; height: 100%; background: var(--primary-color); }
.pins { margin: 0 0 20px; }
.pins h2 { margin: 0 0 8px; font-size: 15px; font-weight: 500; }
.pins ul { display: flex; flex-wrap: wrap; gap: 8px; list-style: none; margin: 0; padding: 0; }
.pins li { display: flex; max-width: 100%; border: 1px solid var(--divider-color); border-radius: 8px; overflow: hidden;
  background: var(--card-background-color); }
.pins li > button { display: flex; align-items: center; min-height: 44px; }
.pins li > button:hover { background: rgba(127,127,127,.12); }
.pins li > button:focus-visible { outline-offset: -2px; }
.pins .open { gap: 8px; min-width: 0; padding: 0 4px 0 12px; text-align: left; }
.pins .open > svg { flex: none; color: var(--primary-color); }
.pins .open > div { min-width: 0; }
.pins .missing > svg { opacity: .4; }
.pins .unpin { flex: none; width: 40px; justify-content: center; color: var(--secondary-text-color); }
.pins .unpin svg { width: 18px; height: 18px; }
.pin[aria-pressed=false] svg { opacity: .55; }
.bar [aria-pressed=true] { color: #ffc107; }
.name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.meta { color: var(--secondary-text-color); font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.day { margin: 0; padding: 12px 0 0; font-size: 15px; font-weight: 500; }
.grid .day { grid-column: 1 / -1; }
.list .day { padding: 20px 8px 8px; }
.day:first-child { padding-top: 0; }
.grid .item { display: flex; flex-direction: column; background: var(--card-background-color); overflow: hidden;
  border: 1px solid var(--divider-color); border-radius: var(--ha-card-border-radius, 12px); }
.grid .item:hover { border-color: var(--primary-color); }
.grid .thumb { aspect-ratio: 4 / 3; width: 100%; }
.grid .thumb > svg { width: 56px; height: 56px; }
.grid .text { padding: 8px 10px 10px; width: 100%; }
.grid .name { font-size: 14px; }
.grid .date, .grid .bytes { display: inline; }
.grid .bytes:not(:empty)::before { content: " · "; }
.list .item { display: grid; width: 100%; grid-template-columns: 72px minmax(0, 1fr) 170px 80px; gap: 14px;
  align-items: center; padding: 6px 8px; border-bottom: 1px solid var(--divider-color); }
.list .item:hover { background: var(--secondary-background-color); }
.list .thumb { width: 72px; height: 48px; border-radius: 6px; }
.list .text { display: contents; }
.list .date, .list .bytes { font-size: 13px; }
.list .bytes { text-align: right; }
.list .badge { right: 2px; bottom: 2px; padding: 1px; }
.list .new { right: 2px; top: 2px; padding: 0 5px; font-size: 10px; }
.list .badge svg { width: 14px; height: 14px; }
.folder .thumb { color: var(--primary-color); }
.selection { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 8px 16px; flex: none;
  border-bottom: 1px solid var(--divider-color); background: var(--card-background-color); }
.selection .label { flex: 1; min-width: 100px; }
.text-button { height: 38px; padding: 0 14px; border-radius: 8px; border: 1px solid var(--divider-color); }
.text-button:hover { background: rgba(127,127,127,.12); }
.text-button.danger { background: var(--error-color, #db4437); border-color: transparent; color: #fff; }
.text-button.danger:hover { filter: brightness(1.1); }
.text-button:disabled { opacity: .4; cursor: default; filter: none; }
.toggle { border: 1px solid var(--divider-color); border-radius: 8px; width: 38px; height: 38px; }
.toggle[aria-pressed=true], .filter[aria-pressed=true] { background: var(--primary-color); color: var(--text-primary-color, #fff); }
.mark { display: none; position: absolute; z-index: 1; left: 6px; top: 6px; width: 24px; height: 24px; border-radius: 50%;
  place-items: center; border: 2px solid #fff; background: rgba(0,0,0,.4); color: #fff; }
.mark svg { width: 16px; height: 16px; opacity: 0; }
.selecting .mark { display: grid; }
.item[aria-pressed=true] .mark { background: var(--primary-color); }
.item[aria-pressed=true] .mark svg { opacity: 1; }
.item[aria-pressed=true] { border-color: var(--primary-color); box-shadow: inset 0 0 0 2px var(--primary-color); }
.list .mark { left: 2px; top: 2px; }
dialog.confirm { width: min(420px, calc(100vw - 32px)); height: fit-content; margin: auto; padding: 24px; border-radius: 16px;
  background: var(--card-background-color); color: var(--primary-text-color); }
dialog.confirm[open] { display: block; }
dialog.confirm::backdrop { background: rgba(0,0,0,.6); }
.confirm h2 { margin: 0 0 8px; font-size: 18px; font-weight: 500; overflow-wrap: anywhere; }
.confirm p { margin: 0 0 20px; white-space: pre-line; color: var(--secondary-text-color); }
.confirm div { display: flex; justify-content: flex-end; gap: 8px; }
dialog.trash { width: min(640px, calc(100vw - 32px)); height: fit-content; max-height: calc(100dvh - 32px); margin: auto;
  border-radius: 16px; background: var(--card-background-color); color: var(--primary-text-color); }
dialog.trash::backdrop { background: rgba(0,0,0,.6); }
.trash header { background: none; color: inherit; border: 0; padding: 8px 8px 0 24px; }
.trash h2 { flex: 1; margin: 0; font-size: 18px; font-weight: 500; }
.trash .note { margin: 0; padding: 0 24px 12px; }
.trash ul { flex: 1; min-height: 0; overflow-y: auto; list-style: none; margin: 0; padding: 0 12px 0 24px; }
.trash li { display: flex; align-items: center; gap: 12px; padding: 6px 0; border-top: 1px solid var(--divider-color); }
.trash li > svg { flex: none; color: var(--secondary-text-color); }
.trash li > div { flex: 1; min-width: 0; }
.trash footer { flex: none; padding: 12px 24px 20px; text-align: right; border-top: 1px solid var(--divider-color); }
.toast { position: absolute; z-index: 2; left: 50%; bottom: 24px; transform: translateX(-50%); display: flex; align-items: center;
  gap: 8px; width: max-content; max-width: min(560px, calc(100% - 32px)); padding: 8px 8px 8px 16px; border-radius: 8px;
  background: #323232; color: #fff; box-shadow: 0 2px 10px rgba(0,0,0,.4); }
.toast span { white-space: pre-line; max-height: 40vh; overflow-y: auto; overflow-wrap: anywhere; padding: 6px 8px 6px 0; }
.toast button { flex: none; padding: 8px 12px; border-radius: 6px; color: #8ecbff; font-weight: 500; }
.toast button:hover { background: rgba(255,255,255,.12); }
.toast.resumed { top: 16px; bottom: auto; }
dialog { width: 100vw; height: 100dvh; max-width: none; max-height: none; margin: 0; padding: 0; border: 0;
  background: #000; color: #fff; overflow: hidden; }
dialog[open] { display: flex; flex-direction: column; }
dialog::backdrop { background: #000; }
.bar { display: flex; align-items: center; gap: 4px; padding: 8px; padding-top: max(8px, env(safe-area-inset-top));
  background: #111; flex: none; }
.bar .text { flex: 1; min-width: 0; padding: 0 6px; }
.bar .meta { color: #bbb; }
.bar select { background: #222; border: 1px solid #555; border-radius: 8px; height: 36px; max-width: 160px; padding: 0 8px; }
.bar select option { background: #222; color: #fff; }
.stage { position: relative; flex: 1; min-height: 0; display: grid; place-items: center; touch-action: pan-y pinch-zoom; }
.stage:fullscreen { background: #000; }
.media { position: absolute; inset: 0; display: grid; place-items: center; }
.media > img, .media > video { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
.media > audio { width: min(520px, 90%); }
.stage p { padding: 24px; text-align: center; }
.arrow { position: absolute; z-index: 1; top: calc(50% - 24px); width: 48px; height: 48px; background: rgba(0,0,0,.5); }
.arrow:hover { background: rgba(80,80,80,.8); }
.arrow.previous { left: 8px; } .arrow.next { right: 8px; }
.status { position: absolute; z-index: 1; bottom: 70px; padding: 8px 14px; border-radius: 8px; background: rgba(0,0,0,.8); }
.status:empty { display: none; }
.show { position: absolute; z-index: 2; top: max(12px, env(safe-area-inset-top)); left: 50%; transform: translateX(-50%); display: flex;
  align-items: center; gap: 4px; padding: 4px; border-radius: 24px; background: rgba(0,0,0,.7); }
.show select { height: 36px; padding: 0 6px; border: 0; border-radius: 8px; background: none; }
.show select option { background: #222; color: #fff; }
.sliding .toast.resumed { top: 76px; }
.show, .arrow { transition: opacity .3s; }
.idle { cursor: none; }
.idle .show, .idle .arrow { opacity: 0; pointer-events: none; }
@media (max-width: 640px) {
  .controls { padding: 8px; gap: 8px; }
  .search { max-width: none; flex-basis: 100%; }
  .controls input[type=range] { display: none; }
  main { padding: 8px; }
  .items.grid { gap: 8px; }
  .list .item { grid-template-columns: 72px minmax(0, 1fr) auto; }
  .list .text { display: block; min-width: 0; }
  .list .item .bytes { display: none; }
  .bar select { max-width: 110px; }
  .bar .slides { display: none; } /* There is one above the folder too */
}
`;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && !key.startsWith("aria")) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((child) => child != null));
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

const iconButton = (name, label, onclick, className = "icon") =>
  el("button", { type: "button", className, title: label, "aria-label": label, onclick }, icon(name));

const readJson = (storage, key) => {
  try {
    return JSON.parse(storage.getItem(key)) || {};
  } catch {
    return {};
  }
};

const writeJson = (storage, key, value) => {
  try {
    storage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage is full or blocked; the setting then lasts until reload
  }
};

const idToPath = (id) =>
  id ? `${PANEL_PATH}/${id.slice(ID_PREFIX.length).split("/").map(encodeURIComponent).join("/")}` : PANEL_PATH;

const pathToId = (path) => {
  const rest = (path || "").replace(/^\//, "");
  if (!rest) return "";
  try {
    return ID_PREFIX + rest.split("/").map(decodeURIComponent).join("/");
  } catch {
    return "";
  }
};

/** Loads thumbnails with the user's login, a few at a time, only while visible. */
class ThumbnailLoader {
  constructor(root) {
    this.queue = new Set();
    this.active = new Map();
    this.urls = new Set();
    this.jobs = new WeakMap();
    this.observer = new IntersectionObserver(
      (entries) => {
        for (const { target, isIntersecting } of entries) {
          if (isIntersecting) this.queue.add(target);
          else {
            this.queue.delete(target);
            this.active.get(target)?.abort();
          }
        }
        this.next();
      },
      { root, rootMargin: "300px" },
    );
  }

  add(target, load) {
    this.jobs.set(target, load);
    this.observer.observe(target);
  }

  next() {
    for (const target of this.queue) {
      if (this.active.size >= PARALLEL_THUMBNAILS) return;
      if (this.active.has(target)) continue; // Aborted, but not settled yet
      this.queue.delete(target);
      this.run(target);
    }
  }

  async run(target) {
    const controller = new AbortController();
    this.active.set(target, controller);
    try {
      const response = await this.jobs.get(target)(controller.signal);
      if (response.ok) {
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        const url = URL.createObjectURL(blob);
        this.urls.add(url);
        target.prepend(el("img", { src: url, alt: "" }));
      }
      this.observer.unobserve(target);
    } catch {
      // Aborted or offline: tried again when it scrolls back into view
    } finally {
      this.active.delete(target);
      this.next();
    }
  }

  clear() {
    this.observer.disconnect();
    this.queue.clear();
    for (const controller of this.active.values()) controller.abort();
    for (const url of this.urls) URL.revokeObjectURL(url);
    this.urls.clear();
  }
}

class MediaExplorerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.user = { last: [], folders: {} };
    this.prefs = { ...DEFAULTS, ...FILTERS };
    this.opening = true;
    // Folders of other sources have opaque IDs, so remember how we got there
    this.crumbs = readJson(sessionStorage, CRUMBS_KEY);
    this.filter = "";
    this.items = [];
    this.visible = [];
    this.selecting = false;
    this.selected = new Set();
    this.questions = [];
    this.request = 0;
    this.onPopState = () => {
      if (this.dialog?.open && !history.state?.mediaExplorerItem) this.hideViewer();
    };
    // The last event that is certain when an app or tab is closed
    this.onVisibility = () => document.hidden && this.saveProgress();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this.start();
    else this.updateMenu();
  }

  get hass() {
    return this._hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this.updateMenu();
  }

  set route(route) {
    this._route = route;
    this.start();
  }

  connectedCallback() {
    window.addEventListener("popstate", this.onPopState);
    document.addEventListener("visibilitychange", this.onVisibility);
    // Home Assistant keeps panels around: rebuild what disconnecting released
    if (this.content && this.loaded) this.render();
    // It was only out of sight for a while, not opened anew
    if (this.loaded && this._route && pathToId(this._route.path) === this.currentId) this.opening = false;
  }

  disconnectedCallback() {
    window.removeEventListener("popstate", this.onPopState);
    document.removeEventListener("visibilitychange", this.onVisibility);
    if (this.dialog?.open) this.hideViewer();
    if (this.trashDialog?.open) this.closeTrash();
    this.dropQuestions();
    this.hideToast();
    this.opening = true;
    this.stopHover();
    this.loader?.clear();
    this.more?.disconnect();
  }

  t(key, ...values) {
    const language = (this._hass?.locale?.language || this._hass?.language || "en").split("-")[0];
    const text = (STRINGS[language] || STRINGS.en)[key];
    return values.reduce((result, value, index) => result.replace(`{${index}}`, () => value), text);
  }

  get locale() {
    return this._hass.locale?.language || "en";
  }

  async start() {
    if (!this._hass || !this._route || this.starting) return;
    if (!this.content) this.build();
    if (this.opening) {
      this.opening = false;
      this.starting = true;
      this.showMessage(this.t("loading"));
      try {
        this.user = await this._hass.callWS({ type: "media_explorer/user_data" });
      } catch {
        // The panel works without, it just does not remember
      }
      this.starting = false;
      const { last } = this.user;
      if (!pathToId(this._route.path) && last.length) {
        last.forEach(({ id, title }, index) => (this.crumbs[id] = { title, parent: last[index - 1]?.id || "" }));
        this.reopening = true;
        this.navigate(last[last.length - 1].id, true);
        return;
      }
      this.currentId = undefined;
    }
    const id = pathToId(this._route.path);
    if (id !== this.currentId) this.load(id);
  }

  // ---------------------------------------------------------------- Layout

  build() {
    const pressable = (name, label, onclick) => el("button", { type: "button", title: label, "aria-label": label, onclick }, icon(name));

    this.menuButton = iconButton("menu", this.t("menu"), () =>
      this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })),
    );
    this.nav = el("nav");
    this.searchInput = el("input", {
      type: "search",
      placeholder: this.t("search"),
      "aria-label": this.t("search"),
      oninput: () => {
        this.filter = this.searchInput.value;
        clearTimeout(this.searchTimer);
        this.searchTimer = setTimeout(() => this.render(), 150);
      },
    });
    this.kindButtons = ["all", "image", "video", "audio"].map((kind) =>
      el(
        "button",
        {
          type: "button",
          value: kind,
          onclick: () => {
            this.savePrefs({ kind });
          },
        },
        this.t(kind),
      ),
    );
    this.kindGroup = el("div", { className: "group" }, ...this.kindButtons);
    this.newButton = el(
      "button",
      {
        type: "button",
        className: "text-button filter",
        title: this.t("onlyNew"),
        onclick: () => {
          // Not remembered: soon nothing is new, and the folder would look empty
          this.prefs.only_new = !this.prefs.only_new;
          this.render();
        },
      },
      this.t("new"),
    );
    this.starredButton = el(
      "button",
      {
        type: "button",
        className: "text-button filter",
        title: this.t("onlyStarred"),
        onclick: () => this.savePrefs({ only_starred: !this.prefs.only_starred }),
      },
      this.t("starred"),
    );
    this.pinButton = iconButton("pin", this.t("pin"), () => this.togglePin(), "icon pin");
    this.pinButton.hidden = true;
    this.sortSelect = el("select", {
      title: this.t("sort"),
      "aria-label": this.t("sort"),
      onchange: () => {
        const sort = this.sortSelect.value;
        // Newest and largest first, but names from A to Z
        this.savePrefs({ sort, descending: ["mtime", "taken", "size"].includes(sort) });
      },
    });
    this.orderButton = el("button", {
      type: "button",
      onclick: () => this.savePrefs({ descending: !this.prefs.descending }),
    });
    this.dateInput = el("input", {
      type: "date",
      className: "jump-input",
      "aria-label": this.t("jump"),
      onchange: () => this.jumpTo(this.dateInput.value),
    });
    this.dateLabel = el("label", { className: "group jump", title: this.t("jump"), hidden: true }, icon("calendar"), this.dateInput);
    this.gridButton = pressable("viewGrid", this.t("grid"), () => this.savePrefs({ view: "grid" }));
    this.listButton = pressable("viewList", this.t("list"), () => this.savePrefs({ view: "list" }));
    this.tileInput = el("input", {
      type: "range",
      min: 120,
      max: 400,
      step: 20,
      title: this.t("tile"),
      "aria-label": this.t("tile"),
      oninput: () => {
        this.prefs.tile = Number(this.tileInput.value);
        this.style.setProperty("--tile", `${this.prefs.tile}px`);
      },
      onchange: () => this.saveView({ tile: this.prefs.tile }),
    });
    this.recursiveInput = el("input", {
      type: "checkbox",
      onchange: () => {
        this.prefs.recursive = this.recursiveInput.checked;
        this.saveView({ recursive: this.prefs.recursive });
        this.load(this.currentId);
      },
    });
    this.recursiveLabel = el("label", { className: "check" }, this.recursiveInput, this.t("recursive"));
    this.slideshowButton = iconButton("slideshow", this.t("slideshow"), () => this.openSlideshow(), "icon toggle");
    this.queueSelect = el("select", { className: "queue", title: this.t("queueOn"), "aria-label": this.t("queueOn"), onchange: () => this.queueOn() });
    this.count = el("span", { className: "count", role: "status" });
    this.selectButton = iconButton("checkboxMultipleMarkedOutline", this.t("select"), () => this.setSelecting(!this.selecting), "icon toggle");
    this.trashButton = iconButton("deleteClock", this.t("trash"), () => this.openTrash(), "icon toggle");
    this.selectionLabel = el("span", { className: "label", role: "status" });
    this.deleteSelectedButton = el(
      "button",
      { type: "button", className: "text-button danger", onclick: () => this.deleteSelected() },
      this.t("delete"),
    );
    this.selectionBar = el(
      "div",
      { className: "selection", hidden: true },
      this.selectionLabel,
      el("button", { type: "button", className: "text-button", onclick: () => this.selectAll() }, this.t("selectAll")),
      el("button", { type: "button", className: "text-button", onclick: () => this.setSelecting(false) }, this.t("cancel")),
      this.deleteSelectedButton,
    );
    this.content = el("main");

    this.shadowRoot.append(
      el("style", {}, STYLE),
      el("header", {}, this.menuButton, this.nav, this.pinButton, iconButton("refresh", this.t("refresh"), () => this.load(this.currentId))),
      el(
        "div",
        { className: "controls" },
        el("div", { className: "search" }, icon("magnify"), this.searchInput),
        this.kindGroup,
        this.newButton,
        this.starredButton,
        el("div", { className: "group" }, this.sortSelect, this.orderButton),
        this.dateLabel,
        el("div", { className: "group" }, this.gridButton, this.listButton),
        this.tileInput,
        this.recursiveLabel,
        this.slideshowButton,
        this.queueSelect,
        this.selectButton,
        this.trashButton,
        this.count,
      ),
      this.selectionBar,
      this.content,
    );
    this.buildViewer();
    this.buildTrash();
    this.buildConfirm();
    this.toast = el("div", { className: "toast", role: "status", hidden: true });
    this.shadowRoot.append(this.toast);
    this.updateMenu();
  }

  updateMenu() {
    if (!this.menuButton) return;
    this.trashButton.hidden = !this._hass?.user?.is_admin;
    this.menuButton.hidden = !this._narrow && this._hass?.dockedSidebar !== "always_hidden";
  }

  savePrefs(change) {
    Object.assign(this.prefs, change);
    this.saveView(change);
    if (this.prefs.sort === "taken" && this.folder?.local && !this.folder.taken) this.load(this.currentId);
    else this.render();
  }

  /** The ID to remember a folder by: a single media folder has two. */
  settingsId(id) {
    return id === LOCAL_PREFIX ? this.user.local_root || id : id;
  }

  /** Remembers changed settings for this folder and this user. */
  saveView(settings) {
    const id = this.settingsId(this.currentId);
    this.user.folders[id] = { ...this.user.folders[id], ...settings };
    this.remember({ type: "media_explorer/set_folder", media_id: id, settings });
  }

  /** Not worth an error message: it then lasts until the panel is reopened. */
  remember(message) {
    this._hass.callWS(message).catch(() => {});
  }

  /** Folders without own settings look like the folder above, but show everything. */
  loadView(id) {
    const { folders } = this.user;
    this.prefs = { ...DEFAULTS, ...readJson(localStorage, PREFS_KEY), ...FILTERS };
    for (const { id: above } of this.trail(id)) {
      const saved = folders[this.settingsId(above)] || {};
      for (const key of Object.keys(DEFAULTS)) this.prefs[key] = saved[key] ?? this.prefs[key];
    }
    Object.assign(this.prefs, folders[this.settingsId(id)], { only_new: false });
    this.tileInput.value = this.prefs.tile;
    this.style.setProperty("--tile", `${this.prefs.tile}px`);
    this.recursiveInput.checked = this.prefs.recursive;
  }

  // ------------------------------------------------------------------ Data

  navigate(id, replace = false) {
    this.opening = false;
    history[replace ? "replaceState" : "pushState"](null, "", idToPath(id));
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace } }));
  }

  /** Opens the folder above one that is gone, until there is one. */
  leaveMissing(id, refused) {
    const above = this.trail(id).slice(0, -1).pop()?.id || "";
    this.missing ??= this.t(refused ? "refused" : "notFound", this.trail(id).pop().title);
    const topmost = id.startsWith(`${LOCAL_PREFIX}/`) && !above;
    this.navigate(topmost || refused ? LOCAL_PREFIX : above, true);
  }

  /** With quiet the shown items stay until the new ones are there. */
  async load(id, quiet = false) {
    const request = ++this.request;
    const { linked } = this;
    this.linked = undefined;
    if (id !== this.currentId) {
      if (this.dialog.open) this.hideViewer(); // Opened from a notification, for example
      this.dropQuestions(); // They are about the folder that was left
      this.currentId = id;
      this.filter = this.searchInput.value = "";
      this.dateInput.value = "";
      this.loadView(id);
      this.folder = undefined;
      this.pinButton.hidden = true;
      this.renderCrumbs();
    }
    const taken = this.prefs.sort === "taken";
    if (!quiet) {
      if (this.trashDialog.open) this.closeTrash(); // The browser's back button
      this.loaded = false;
      this.setSelecting(false);
      this.count.textContent = "";
      this.showMessage(this.t(taken ? "loadingTaken" : "loading"));
    }
    let folder;
    try {
      folder = await this._hass.callWS({ type: "media_explorer/browse", media_id: id, recursive: this.prefs.recursive, taken, file: linked });
      folder.taken = taken;
    } catch (err) {
      if (request !== this.request) return;
      if (err.code === "is_file") {
        // A link to a file: open its folder, and then the file in the viewer
        const [above, file] = this.trail(id).slice(-2);
        this.linked = file.id;
        this.navigate(above.id, true);
        return;
      }
      const isLocal = id === LOCAL_PREFIX || id.startsWith(`${LOCAL_PREFIX}/`);
      // Other sources do not tell if the folder is gone or just does not answer
      if (id && (isLocal ? ["not_found", "invalid_format"].includes(err.code) : this.reopening)) {
        this.leaveMissing(id, err.code === "invalid_format");
        return;
      }
      this.loaded = false;
      this.showMessage(this.t("error", err.message || err.code || err));
      return;
    }
    if (request !== this.request) return;
    this.folder = folder;
    this.items = folder.items;
    this.loaded = true;
    if (id && !folder.local) {
      this.crumbs[id] = { parent: "", ...this.crumbs[id], title: folder.title || this.crumbs[id]?.title };
    }
    if (this.isConnected) this.render(quiet);
    const file = linked && this.items.find((item) => item.id === linked);
    if (file && this.isConnected) this.open(file);
    if (this.missing) this.showToast(this.missing);
    this.missing = undefined;
    this.reopening = false;
    const [, ...trail] = this.trail(id);
    if (trail[trail.length - 1]?.id !== this.user.last[this.user.last.length - 1]?.id) {
      this.user.last = trail;
      this.remember({ type: "media_explorer/set_last", trail });
    }
  }

  get sortOptions() {
    if (this.items.every((item) => item.mtime === undefined)) return ["source", "name"];
    const photos = this.folder.taken || this.items.some((item) => item.type === "image");
    return ["mtime", ...(photos ? ["taken"] : []), "name", "size", "type"];
  }

  /** The chosen sorting, or the source's own order where there are no dates. */
  get sorting() {
    const { sort, descending } = this.prefs;
    if (this.sortOptions.includes(sort)) return { sort, descending };
    return this.sortOptions[0] === "source" ? { sort: "source", descending: false } : { sort: "mtime", descending: true };
  }

  /** The date that files are sorted by and show: photos may know when they were taken. */
  dateOf(item) {
    return (this.sorting.sort === "taken" ? item.taken : undefined) ?? item.mtime;
  }

  /** Files without a date are never new, and folders only change. */
  isNew(item) {
    return item.type !== "folder" && item.mtime > this.folder.new_since;
  }

  computeVisible() {
    const needle = this.filter.trim().toLocaleLowerCase();
    const items = this.items.filter(
      (item) =>
        (this.prefs.kind === "all" || item.type === this.prefs.kind || item.type === "folder") &&
        (!this.prefs.only_new || this.isNew(item)) &&
        (!this.prefs.only_starred || (item.starred && item.type !== "folder")) &&
        (!needle || item.title.toLocaleLowerCase().includes(needle)),
    );
    const { sort, descending } = this.sorting;
    if (sort === "source") return descending ? items.reverse() : items;
    const collator = new Intl.Collator(this.locale, { numeric: true, sensitivity: "base" });
    const byName = (a, b) => collator.compare(a.title, b.title);
    const byDate = (a, b) => (this.dateOf(a) ?? 0) - (this.dateOf(b) ?? 0);
    const compare = {
      name: byName,
      mtime: byDate,
      taken: byDate,
      size: (a, b) => (a.size ?? 0) - (b.size ?? 0),
      type: (a, b) => collator.compare(a.mime || "", b.mime || ""),
    }[sort];
    const sign = descending ? -1 : 1;
    const isFile = (item) => (item.type === "folder" ? 0 : 1);
    return items.sort((a, b) => isFile(a) - isFile(b) || sign * compare(a, b) || byName(a, b));
  }

  // ------------------------------------------------------------- Rendering

  showMessage(text) {
    this.stopHover();
    this.loader?.clear();
    this.more?.disconnect();
    this.content.replaceChildren(el("p", { className: "message" }, text));
  }

  /** The way to a folder from the top level. */
  trail(id) {
    const trail = [];
    if (id === LOCAL_PREFIX || id.startsWith(`${LOCAL_PREFIX}/`)) {
      const parts = id.slice(LOCAL_PREFIX.length + 1).split("/").filter(Boolean);
      parts.forEach((title, index) => trail.push({ title, id: [LOCAL_PREFIX, ...parts.slice(0, index + 1)].join("/") }));
      if (!parts.length) trail.push({ title: this.crumbs[id]?.title || "media", id });
    } else {
      const seen = new Set();
      for (let at = id; at && !seen.has(at); at = this.crumbs[at]?.parent) {
        seen.add(at);
        trail.unshift({ title: this.crumbs[at]?.title || at.split("/").pop(), id: at });
      }
    }
    trail.unshift({ title: this.t("title"), id: "" });
    return trail;
  }

  renderCrumbs() {
    const trail = this.trail(this.currentId);
    this.nav.replaceChildren(
      ...trail.flatMap((crumb, index) => {
        const last = index === trail.length - 1;
        const button = el("button", { type: "button", onclick: () => !last && this.navigate(crumb.id) }, crumb.title);
        if (last) button.setAttribute("aria-current", "page");
        return index ? [icon("chevronRight"), button] : [button];
      }),
    );
    this.nav.scrollLeft = this.nav.scrollWidth;
  }

  renderControls() {
    const { sort, descending } = this.sorting;
    this.sortSelect.replaceChildren(...this.sortOptions.map((value) => el("option", { value }, this.t(value))));
    this.sortSelect.value = sort;
    const order = this.t(descending ? "descending" : "ascending");
    this.orderButton.replaceChildren(icon(descending ? "sortDescending" : "sortAscending"));
    this.orderButton.title = order;
    this.orderButton.setAttribute("aria-label", order);
    this.orderButton.hidden = sort === "source";
    for (const button of this.kindButtons) button.setAttribute("aria-pressed", button.value === this.prefs.kind);
    this.kindGroup.hidden = !this.items.some((item) => ["image", "video", "audio"].includes(item.type));
    this.pinButton.hidden = !this.currentId;
    this.pinButton.setAttribute("aria-pressed", Boolean(this.folder.pinned));
    this.starredButton.setAttribute("aria-pressed", this.prefs.only_starred);
    this.starredButton.hidden = !this.prefs.only_starred && this.items.every((item) => item.type === "folder");
    this.newButton.setAttribute("aria-pressed", this.prefs.only_new);
    this.newButton.hidden = !this.prefs.only_new && !this.items.some((item) => item.type !== "folder" && item.mtime !== undefined);
    this.gridButton.setAttribute("aria-pressed", this.prefs.view === "grid");
    this.listButton.setAttribute("aria-pressed", this.prefs.view === "list");
    this.tileInput.hidden = this.prefs.view !== "grid";
    this.recursiveLabel.hidden = !this.folder.local;
    this.selectButton.hidden = !this.canDelete || !this.items.length;
  }

  /** With keepPlace the list stays scrolled where it is. */
  render(keepPlace = false) {
    if (!this.loaded) return;
    const scrollTop = keepPlace ? this.content.scrollTop : 0;
    const minimum = keepPlace ? this.content.querySelectorAll(".item").length : 0;
    this.renderCrumbs();
    this.renderControls();
    this.visible = this.computeVisible();
    // Never keep something selected, and thus deletable, that is filtered out
    const visibleIds = new Set(this.visible.map((item) => item.id));
    for (const id of this.selected) if (!visibleIds.has(id)) this.selected.delete(id);
    this.updateSelection();
    this.renderDateInput();
    this.slideshowButton.hidden = this.visible.every((item) => item.type === "folder");
    this.renderPlayers(this.queueSelect, this.t("queueOn"), FEATURE_PLAY_MEDIA | FEATURE_ENQUEUE);
    this.queueSelect.hidden ||= !this.playable.length;
    const total = this.visible.length;
    this.count.textContent = total === 1 ? this.t("item") : this.t("items", total.toLocaleString(this.locale));
    if (!total) {
      let text = this.items.length ? "noMatch" : "empty";
      if (this.prefs.only_new && !this.items.some((item) => this.isNew(item))) text = "noNew";
      else if (this.prefs.only_starred && !this.items.some((item) => item.starred)) text = "noStarred";
      this.showMessage(this.t(text));
      return;
    }
    this.stopHover();
    this.loader?.clear();
    this.more?.disconnect();
    this.loader = new ThumbnailLoader(this.content);

    const list = el("div", { className: `items ${this.prefs.view}${this.selecting ? " selecting" : ""}` });
    this.list = list;
    const end = el("div");
    let shown = 0;
    let lastDay;
    const append = () => {
      for (const item of this.visible.slice(shown, shown + PAGE_SIZE)) {
        const day = this.grouped && item.type !== "folder" ? this.dayOf(item) : undefined;
        if (day !== lastDay) list.append(el("h2", { className: "day", "data-day": day }, this.formatDay(day)));
        lastDay = day;
        list.append(this.renderItem(item));
      }
      shown += PAGE_SIZE;
    };
    this.showUntil = (index) => {
      while (shown <= index && shown < total) append();
    };
    do append();
    while (shown < Math.min(minimum, total));
    this.more = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return;
        append();
        this.more.unobserve(end);
        // Observing again reports the new position, so tall screens keep filling
        if (shown < total) this.more.observe(end);
      },
      { root: this.content, rootMargin: "1000px" },
    );
    if (shown < total) this.more.observe(end);
    const note = this.folder.truncated
      ? el("p", { className: "note" }, this.t("truncated", this.items.length.toLocaleString(this.locale)))
      : null;
    this.content.replaceChildren(...[this.renderPins(), note, list, end].filter(Boolean));
    this.content.scrollTop = scrollTop;
  }

  // ----------------------------------------------------------- Favourites

  /** The pinned folders, which the top level shows first. */
  renderPins() {
    const { pins } = this.folder;
    if (!pins?.length) return null;
    return el(
      "section",
      { className: "pins", "aria-labelledby": "pins-title" },
      el("h2", { id: "pins-title" }, this.t("pinned")),
      el(
        "ul",
        {},
        ...pins.map((pin) => {
          // Folders of a camera often have the same names, so show where they are
          const above = pin.id.startsWith(`${LOCAL_PREFIX}/`) ? pin.id.slice(LOCAL_PREFIX.length + 1).split("/").slice(0, -1).join("/") : "";
          const meta = pin.missing ? this.t("pinGone") : above;
          return el(
            "li",
            {},
            el(
              "button",
              { type: "button", className: `open${pin.missing ? " missing" : ""}`, title: above ? `${above}/${pin.title}` : pin.title, onclick: () => this.openPin(pin) },
              icon("folder"),
              el("div", {}, el("div", { className: "name" }, pin.title), meta ? el("div", { className: "meta" }, meta) : null),
            ),
            iconButton("close", `${this.t("unpin")}: ${pin.title}`, () => this.unpin(pin), "unpin"),
          );
        }),
      ),
    );
  }

  openPin({ id, title }) {
    this.crumbs[id] = { parent: "", ...this.crumbs[id], title };
    writeJson(sessionStorage, CRUMBS_KEY, this.crumbs);
    this.navigate(id); // If it is gone, this opens the nearest folder above
  }

  /** Saves a favourite and returns if that worked. */
  async saveFavourite(message) {
    try {
      await this._hass.callWS(message);
      return true;
    } catch (err) {
      this.showToast(this.t("notSaved", err.message || err.code || err));
      return false;
    }
  }

  async togglePin() {
    const { folder } = this;
    if (!folder) return;
    const title = this.trail(this.currentId).pop().title;
    const pinned = !folder.pinned;
    if (!(await this.saveFavourite({ type: "media_explorer/pin", media_id: folder.id, title, pinned }))) return;
    folder.pinned = pinned;
    if (this.folder === folder) this.pinButton.setAttribute("aria-pressed", pinned);
  }

  async unpin(pin) {
    const { folder } = this;
    if (!(await this.saveFavourite({ type: "media_explorer/pin", media_id: pin.id, title: pin.title, pinned: false }))) return;
    const index = folder.pins.indexOf(pin);
    folder.pins = folder.pins.filter((other) => other !== pin);
    if (this.folder !== folder) return;
    this.render(true);
    const rest = this.content.querySelectorAll(".unpin");
    (rest[Math.min(index, rest.length - 1)] || this.content.querySelector(".item"))?.focus();
  }

  async toggleStar() {
    const item = this.playlist[this.index];
    const starred = !item.starred;
    if (!(await this.saveFavourite({ type: "media_explorer/star", media_id: item.id, starred }))) return;
    // The list may have been loaded again since the viewer was opened
    for (const other of [item, ...this.items]) if (other.id === item.id) other.starred = starred;
    if (this.playlist[this.index] === item) this.renderStar(item);
    if (this.prefs.only_starred) this.render(true);
    else for (const button of this.list.querySelectorAll(".item")) button.classList.toggle("starred", Boolean(button.item.starred));
  }

  renderStar(item) {
    this.starButton.replaceChildren(icon(item.starred ? "star" : "starOutline"));
    this.starButton.setAttribute("aria-pressed", Boolean(item.starred));
  }

  // ---------------------------------------------------------------- Items

  renderItem(item) {
    const isFolder = item.type === "folder";
    const thumb = el("div", { className: "thumb" }, icon({ folder: "folder", image: "image", video: "video", audio: "music" }[item.type] || "file"));
    if (this.isNew(item)) thumb.append(el("span", { className: "new" }, this.t("new")));
    if (!isFolder) thumb.append(el("span", { className: "star", role: "img", "aria-label": this.t("starred") }, icon("star")));
    thumb.append(el("span", { className: "mark" }, icon("check")));
    if (item.thumbnail) {
      if (isFolder) thumb.classList.add("contain");
      const image = el("img", { alt: "", loading: "lazy", onerror: () => image.remove() });
      image.referrerPolicy = "no-referrer";
      image.src = item.thumbnail;
      thumb.prepend(image);
    } else if (this.folder.local && (item.type === "image" || item.type === "video") && item.mime !== "image/svg+xml") {
      const query = new URLSearchParams({ id: item.id, v: item.mtime });
      this.loader.add(thumb, (signal) => this._hass.fetchWithAuth(`/api/media_explorer/thumbnail?${query}`, { signal }));
    }
    const name = item.folder ? `${item.folder}/${item.title}` : item.title;
    const button = el(
      "button",
      { type: "button", className: `item ${item.type}${item.starred ? " starred" : ""}`, title: name, onclick: (ev) => this.activate(item, ev.shiftKey) },
      thumb,
      el(
        "div",
        { className: "text" },
        el("div", { className: "name" }, item.title),
        el("div", { className: "meta date" }, this.formatDate(this.dateOf(item))),
        el("div", { className: "meta bytes" }, this.formatSize(item.size)),
      ),
    );
    button.item = item;
    this.markSelected(button);
    this.markProgress(button);
    if (item.type === "video" && this.folder.local) {
      button.addEventListener("pointerenter", (ev) => ev.pointerType === "mouse" && this.startHover(item, thumb));
      button.addEventListener("pointerleave", () => this.stopHover());
    }
    return button;
  }

  /** Shows on a video if it was watched, and how far. */
  markProgress({ item, firstChild: thumb }) {
    if (item.type !== "video") return;
    for (const old of thumb.querySelectorAll(".badge, .progress")) old.remove();
    const { watched, position, duration } = item.progress || {};
    const label = (key) => ({ role: "img", title: this.t(key), "aria-label": this.t(key) });
    thumb.append(el("span", { className: "badge", ...(watched ? label("watched") : {}) }, icon(watched ? "check" : "play")));
    if (!position) return;
    const bar = el("span", { style: `width:${(100 * position) / duration}%` });
    thumb.append(el("span", { className: "progress", ...label("partlyWatched") }, bar));
  }

  // ----------------------------------------------------------------- Days

  /** Users can choose the server's time zone instead of their device's. */
  get timeZone() {
    return this._hass.locale?.time_zone === "server" ? this._hass.config.time_zone : undefined;
  }

  /** Creating formats is slow, so keep them while language and time zone stay. */
  dateFormat(name, locale, options) {
    const key = `${locale} ${options.timeZone}`;
    this.formats ??= {};
    if (this.formats[name]?.key !== key) this.formats[name] = { key, format: new Intl.DateTimeFormat(locale, options) };
    return this.formats[name].format;
  }

  get grouped() {
    return ["mtime", "taken"].includes(this.sorting.sort);
  }

  /** The day as in 2026-12-31, or an empty text without a date. */
  dayOf(item) {
    return this.dayAt(this.dateOf(item));
  }

  dayAt(seconds) {
    if (seconds === undefined) return "";
    const options = { timeZone: this.timeZone, year: "numeric", month: "2-digit", day: "2-digit" };
    const parts = {};
    for (const { type, value } of this.dateFormat("key", "en-u-ca-gregory-nu-latn", options).formatToParts(seconds * 1000)) parts[type] = value;
    return `${parts.year.padStart(4, "0")}-${parts.month}-${parts.day}`;
  }

  formatDay(day) {
    if (!day) return this.t("noDate");
    const date = Date.parse(day);
    const today = Date.parse(this.dayAt(Date.now() / 1000));
    const ago = Math.round((date - today) / 86400000);
    if (ago === 0 || ago === -1) {
      const text = new Intl.RelativeTimeFormat(this.locale, { numeric: "auto" }).format(ago, "day");
      return text.charAt(0).toLocaleUpperCase(this.locale) + text.slice(1);
    }
    return this.dateFormat("day", this.locale, { timeZone: "UTC", weekday: "long", year: "numeric", month: "long", day: "numeric" }).format(date);
  }

  renderDateInput() {
    const days = this.grouped ? this.visible.filter((item) => item.type !== "folder" && item.mtime !== undefined) : [];
    this.dateLabel.hidden = !days.length;
    if (!days.length) return;
    const ends = [this.dayOf(days[0]), this.dayOf(days[days.length - 1])].sort();
    [this.dateInput.min, this.dateInput.max] = ends;
    this.dateInput.style.colorScheme = this._hass.themes?.darkMode ? "dark" : "light";
  }

  /** Scrolls to a day, or to the next one with files. */
  jumpTo(day) {
    // While typing a year, the browser reports years such as 0002
    if (!day || !this.dateInput.validity.valid) return;
    const { descending } = this.sorting;
    const index = this.visible.findIndex((item) => {
      if (item.type === "folder" || item.mtime === undefined) return false;
      return descending ? this.dayOf(item) <= day : this.dayOf(item) >= day;
    });
    if (index < 0) return;
    this.showUntil(index);
    const found = this.dayOf(this.visible[index]);
    const heading = this.list.querySelector(`[data-day="${found}"]`);
    this.content.scrollTop += heading.getBoundingClientRect().top - this.content.getBoundingClientRect().top - 8;
    if (found !== day) this.showToast(this.t("noFilesOn", this.formatDay(day)));
  }

  formatDate(seconds) {
    if (seconds === undefined) return "";
    const options = { timeZone: this.timeZone, dateStyle: "medium", timeStyle: "short" };
    return this.dateFormat("time", this.locale, options).format(seconds * 1000);
  }

  /** A position in a video, as in 1:02:03. */
  formatPosition(seconds) {
    const parts = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, Math.floor(seconds) % 60];
    if (!parts[0]) parts.shift();
    return parts.map((part, index) => (index ? String(part).padStart(2, "0") : part)).join(":");
  }

  formatSize(bytes) {
    if (bytes === undefined) return "";
    const units = ["B", "kB", "MB", "GB", "TB"];
    let unit = 0;
    let value = bytes;
    while (value >= 1000 && unit < units.length - 1) {
      value /= 1000;
      unit++;
    }
    return `${value.toLocaleString(this.locale, { maximumFractionDigits: value < 10 && unit ? 1 : 0 })} ${units[unit]}`;
  }

  // -------------------------------------------------- Selecting and deleting

  get canDelete() {
    return Boolean(this.folder?.local && this._hass.user?.is_admin);
  }

  setSelecting(selecting) {
    this.selecting = selecting;
    this.selected.clear();
    this.lastSelected = undefined;
    this.list?.classList.toggle("selecting", selecting);
    this.updateSelection();
  }

  activate(item, range) {
    if (!this.selecting) {
      this.open(item);
      return;
    }
    const from = this.visible.indexOf(this.lastSelected);
    const to = this.visible.indexOf(item);
    if (range && from >= 0) {
      for (const other of this.visible.slice(Math.min(from, to), Math.max(from, to) + 1)) {
        // Folders take everything inside along, so only an own click selects them
        if (other.type !== "folder" || other === item) this.selected.add(other.id);
      }
    } else if (!this.selected.delete(item.id)) this.selected.add(item.id);
    this.lastSelected = item;
    this.updateSelection();
  }

  selectAll() {
    for (const item of this.visible) if (item.type !== "folder") this.selected.add(item.id);
    this.updateSelection();
  }

  markSelected(button) {
    if (this.selecting) button.setAttribute("aria-pressed", this.selected.has(button.item.id));
    else button.removeAttribute("aria-pressed");
  }

  updateSelection() {
    this.selectButton.setAttribute("aria-pressed", this.selecting);
    this.selectionBar.hidden = !this.selecting;
    this.selectionLabel.textContent = this.t("selected", this.selected.size.toLocaleString(this.locale));
    this.deleteSelectedButton.disabled = !this.selected.size || Boolean(this.deleting);
    for (const button of this.list?.querySelectorAll(".item") || []) this.markSelected(button);
  }

  buildConfirm() {
    this.confirmTitle = el("h2", { id: "confirm-title" });
    this.confirmText = el("p");
    this.confirmButton = el("button", { type: "button", className: "text-button danger", onclick: (ev) => ev.detail < 2 && this.answer(true) });
    this.confirmDialog = el(
      "dialog",
      {
        className: "confirm",
        "aria-labelledby": "confirm-title",
        oncancel: (ev) => {
          ev.preventDefault();
          this.answer(false);
        },
        // Escape may close it without a cancelable event
        onclose: () => !this.confirmDialog.open && this.answer(false),
      },
      this.confirmTitle,
      this.confirmText,
      el(
        "div",
        {},
        el("button", { type: "button", className: "text-button", onclick: () => this.answer(false) }, this.t("cancel")),
        this.confirmButton,
      ),
    );
    this.shadowRoot.append(this.confirmDialog);
  }

  /** Asks one question at a time; further ones wait for their turn. */
  confirm(title, text, action, danger = true) {
    return new Promise((resolve) => {
      this.questions.push({ title, text, action, danger, resolve });
      if (this.questions.length === 1) this.ask();
    });
  }

  /** Shows the first question that waits. */
  ask() {
    const [{ title, text, action, danger }] = this.questions;
    this.confirmButton.classList.toggle("danger", danger);
    this.confirmTitle.textContent = title;
    this.confirmText.textContent = text;
    this.confirmButton.textContent = action;
    this.confirmDialog.showModal();
  }

  /** Answers the question on screen, and no other. */
  answer(yes) {
    const question = this.questions.shift();
    this.confirmDialog.close();
    question?.resolve(yes);
    if (this.questions.length) this.ask();
  }

  /** Cancels the question on screen and those that wait. */
  dropQuestions() {
    const dropped = this.questions.splice(0);
    this.confirmDialog?.close();
    for (const { resolve } of dropped) resolve(false);
  }

  /** With forever it asks about items that the trash has no space for. */
  confirmDelete(items, folders, forever = false) {
    const number = (value) => value.toLocaleString(this.locale);
    const [first] = items;
    let title;
    if (forever) title = items.length === 1 ? this.t("purgeOne", first.title) : this.t("purgeMany", number(items.length));
    else if (items.length === 1) title = this.t(first.type === "folder" ? "deleteFolder" : "deleteOne", first.title);
    else title = this.t(folders.length ? "deleteMixed" : "deleteMany", number(items.length));
    const text = forever ? [this.t("driveFull"), this.t("driveFullHint")] : [];
    const files = folders.reduce((sum, { info }) => sum + info.files, 0);
    const other = folders.reduce((sum, { info }) => sum + info.other, 0);
    if (files) text.push(this.t("folderFiles", number(files)));
    else if (items.length === 1 && folders.length && !folders[0].info.is_link) text.push(this.t("folderEmpty"));
    if (other) text.push(this.t("folderOther", number(other)));
    for (const { item, info } of folders) if (info.is_link) text.push(this.t("folderLink", item.title));
    text.push(this.t(forever ? "purgeHint" : "deleteHint"));
    return this.confirm(title, text.join("\n"), this.t(forever ? "purge" : "delete"));
  }

  /** Asks, deletes, and returns an error text if something is left over. */
  async deleteItems(items) {
    if (this.deleting) return undefined;
    this.deleting = true;
    this.updateSelection();
    const { currentId } = this;
    const folders = [];
    let confirmed = false;
    try {
      for (const item of items) {
        if (item.type !== "folder") continue;
        try {
          folders.push({ item, info: await this._hass.callWS({ type: "media_explorer/folder_info", media_id: item.id }) });
        } catch (err) {
          return this.t("deleteFailed", item.title, this.deleteError(err));
        }
      }
      // Counting can take a while: do not ask about a folder that was left
      if (this.isConnected && this.currentId === currentId) confirmed = await this.confirmDelete(items, folders);
    } finally {
      if (!confirmed) {
        this.deleting = false;
        this.updateSelection();
      }
    }
    if (!confirmed) return undefined;
    const gone = new Set();
    const failed = [];
    const trashed = [];
    const noSpace = [];
    const purged = [];
    const remove = async (type, item) => {
      try {
        const { trash_id: id } = await this._hass.callWS({ type, media_id: item.id, folder: item.type === "folder" });
        gone.add(item.id);
        if (id) trashed.push({ id, title: item.title, type: item.type, mediaId: item.id });
        else purged.push(item);
      } catch (err) {
        if (err.code === "not_found") gone.add(item.id); // Someone else was faster
        else if (err.code === "no_space") noSpace.push(item);
        else failed.push({ item, message: this.deleteError(err) });
      }
    };
    for (const item of items) await remove("media_explorer/delete", item);
    if (noSpace.length && this.isConnected && this.currentId === currentId) {
      const left = folders.filter(({ item }) => noSpace.includes(item));
      if (await this.confirmDelete(noSpace, left, true)) {
        for (const item of noSpace) await remove("media_explorer/delete_forever", item);
      }
    }
    this.deleting = false;
    this.items = this.items.filter((item) => !gone.has(item.id));
    if (this.isConnected) {
      this.render(true);
      if (trashed.length) {
        const text =
          trashed.length === 1
            ? this.t("deleted", trashed[0].title)
            : this.t("deletedMany", trashed.length.toLocaleString(this.locale));
        this.showToast(text, this.t("undo"), () => this.undoDelete(trashed));
      } else if (purged.length) {
        const count = purged.length.toLocaleString(this.locale);
        this.showToast(purged.length === 1 ? this.t("deletedForever", purged[0].title) : this.t("deletedForeverMany", count));
      }
    }
    if (!failed.length) return undefined;
    const [{ item, message }] = failed;
    return failed.length === 1
      ? this.t("deleteFailed", item.title, message)
      : this.t("deleteManyFailed", failed.length.toLocaleString(this.locale), message);
  }

  deleteError(err) {
    const key = { protected_folder: "protectedFolder", already_exists: "nameTaken", parent_taken: "parentTaken" }[err.code];
    return key ? this.t(key) : err.message || err.code || String(err);
  }

  async deleteSelected() {
    const items = this.visible.filter((item) => this.selected.has(item.id));
    if (!items.length) return;
    const error = await this.deleteItems(items);
    if (error) {
      this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message: error }, bubbles: true, composed: true }));
    } else if (!this.selected.size) this.setSelecting(false);
  }

  async deleteShown() {
    this.stopSlideshow();
    const item = this.playlist[this.index];
    const error = await this.deleteItems([item]);
    if (!this.dialog.open) return;
    if (error) {
      this.status.textContent = error;
      return;
    }
    if (this.items.some((other) => other.id === item.id)) return; // Cancelled
    this.playlist = this.playlist.filter((other) => other !== item);
    if (this.playlist.length) this.show(Math.min(this.index, this.playlist.length - 1));
    else this.closeViewer();
  }

  // ------------------------------------------------------- Trash and undo

  showToast(text, action, onaction) {
    this.hideToast();
    // Everything outside an open modal dialog is covered and cannot be clicked
    const top = [this.trashDialog, this.dialog].find((dialog) => dialog.open);
    (top || this.shadowRoot).append(this.toast);
    this.toast.replaceChildren(el("span", {}, text));
    if (action) {
      const run = () => {
        this.hideToast();
        onaction();
      };
      this.toast.append(el("button", { type: "button", onclick: run }, action));
    }
    this.toast.hidden = false;
    const expire = () => {
      // Do not take the button away from under someone's finger or focus
      if (this.toast.matches(":hover, :focus-within")) this.toastTimer = setTimeout(expire, 1000);
      else this.hideToast();
    };
    this.toastTimer = setTimeout(expire, TOAST_TIME);
  }

  hideToast() {
    clearTimeout(this.toastTimer);
    if (this.toast) this.toast.hidden = true;
  }

  async undoDelete(trashed) {
    await this.restoreItems(trashed);
    if (!this.dialog.open) return;
    // Back to the file that was deleted from the viewer
    const restored = this.visible.find((item) => item.id === trashed[0].mediaId);
    if (!restored) return;
    this.playlist = this.visible.filter((item) => item.type !== "folder");
    this.show(this.playlist.indexOf(restored));
  }

  /** Puts items back where they were, and says how that went. */
  async restoreItems(items) {
    const failed = [];
    const taken = [];
    const restored = [];
    const restore = async (item, newName) => {
      try {
        const { name } = await this._hass.callWS({ type: "media_explorer/trash/restore", trash_id: item.id, new_name: newName });
        restored.push(name);
      } catch (err) {
        if (err.code === "already_exists") taken.push(item);
        else failed.push(this.t("restoreFailed", item.title, err.code === "not_found" ? this.t("trashGone") : this.deleteError(err)));
      }
    };
    for (const item of items) await restore(item, false);
    if (taken.length && this.isConnected) {
      const [{ title, type }] = taken;
      const dot = type === "folder" ? -1 : title.lastIndexOf(".");
      const example = dot > 0 ? `${title.slice(0, dot)} (2)${title.slice(dot)}` : `${title} (2)`;
      const question = taken.length === 1 ? this.t("nameTakenOne", title) : this.t("nameTakenMany", taken.length.toLocaleString(this.locale));
      if (await this.confirm(question, this.t("nameTakenHint", example), this.t("restoreNewName"), false)) {
        for (const item of taken) await restore(item, true);
      }
    }
    if (this.isConnected && restored.length) await this.load(this.currentId, this.loaded);
    if (!this.isConnected) return;
    if (failed.length) this.showToast(failed.join("\n"));
    else if (restored.length === 1) this.showToast(this.t("restored", restored[0]));
    else if (restored.length) this.showToast(this.t("restoredMany", restored.length.toLocaleString(this.locale)));
  }

  buildTrash() {
    this.trashList = el("ul");
    this.trashNote = el("p", { className: "note", role: "status" });
    this.emptyTrashButton = el(
      "button",
      { type: "button", className: "text-button danger", onclick: () => this.purge(this.trashItems) },
      this.t("purgeAll"),
    );
    this.trashFooter = el("footer", {}, this.emptyTrashButton);
    this.trashDialog = el(
      "dialog",
      { className: "trash", "aria-labelledby": "trash-title", onclose: () => this.hideToast() },
      el(
        "header",
        {},
        el("h2", { id: "trash-title" }, this.t("trash")),
        iconButton("close", this.t("close"), () => this.trashDialog.close()),
      ),
      this.trashNote,
      this.trashList,
      this.trashFooter,
    );
    this.shadowRoot.append(this.trashDialog);
  }

  async openTrash() {
    this.hideToast();
    this.trashItems = [];
    this.trashList.replaceChildren();
    this.trashFooter.hidden = true;
    this.trashNote.textContent = this.t("loading");
    this.trashDialog.showModal();
    await this.loadTrash();
  }

  closeTrash() {
    this.dropQuestions();
    this.trashDialog.close();
  }

  async loadTrash() {
    try {
      this.trashItems = (await this._hass.callWS({ type: "media_explorer/trash/list" })).items;
    } catch (err) {
      this.trashNote.textContent = err.message || err.code || String(err);
      return;
    }
    this.trashNote.textContent = this.t(this.trashItems.length ? "trashHint" : "trashEmpty");
    this.trashFooter.hidden = !this.trashItems.length;
    this.trashList.replaceChildren(
      ...this.trashItems.map((item) =>
        el(
          "li",
          {},
          icon({ folder: "folder", image: "image", video: "video", audio: "music" }[item.type] || "file"),
          el(
            "div",
            {},
            el("div", { className: "name", title: item.title }, item.title),
            el("div", { className: "meta", title: item.folder }, item.folder),
            el("div", { className: "meta" }, [this.t("trashDate", this.formatDate(item.deleted)), this.formatSize(item.size)].filter(Boolean).join(" · ")),
          ),
          iconButton("restore", `${this.t("restore")}: ${item.title}`, () => this.restoreFromTrash(item)),
          iconButton("delete", `${this.t("purge")}: ${item.title}`, () => this.purge([item])),
        ),
      ),
    );
  }

  async restoreFromTrash(item) {
    if (this.changingTrash) return;
    this.changingTrash = true;
    try {
      await this.restoreItems([item]);
      await this.refreshTrash(item);
    } finally {
      this.changingTrash = false;
    }
  }

  async purge(items) {
    if (this.changingTrash) return;
    this.changingTrash = true;
    try {
      const title =
        items.length === 1 ? this.t("purgeOne", items[0].title) : this.t("purgeMany", items.length.toLocaleString(this.locale));
      if (!(await this.confirm(title, this.t("purgeHint"), this.t("purge")))) return;
      const failed = [];
      for (const item of items) {
        try {
          await this._hass.callWS({ type: "media_explorer/trash/delete", trash_id: item.id });
        } catch (err) {
          if (err.code !== "not_found") failed.push(this.t("deleteFailed", item.title, this.deleteError(err)));
        }
      }
      await this.refreshTrash(items[0]);
      if (failed.length && this.isConnected) this.showToast(failed.join("\n"));
    } finally {
      this.changingTrash = false;
    }
  }

  /** Keeps the keyboard focus near the item that is gone. */
  async refreshTrash(item) {
    const index = this.trashItems.indexOf(item);
    await this.loadTrash();
    const rows = this.trashList.children;
    const next = rows[Math.min(index, rows.length - 1)] || this.trashDialog;
    next.querySelector("button").focus();
  }

  // --------------------------------------------------------- Hover preview

  startHover(item, thumb) {
    this.stopHover();
    const hover = (this.hover = {});
    hover.timer = setTimeout(async () => {
      try {
        const { url } = await this.resolve(item);
        if (this.hover !== hover) return;
        hover.video = el("video", { muted: true, loop: true, playsInline: true, src: url });
        // Keep the thumbnail until there is a frame to show
        hover.video.addEventListener("playing", () => this.hover === hover && thumb.append(hover.video), { once: true });
        await hover.video.play();
      } catch {
        // Not playable here: the thumbnail stays
      }
    }, HOVER_DELAY);
  }

  stopHover() {
    const hover = this.hover;
    this.hover = undefined;
    if (!hover) return;
    clearTimeout(hover.timer);
    if (hover.video) {
      hover.video.remove();
      hover.video.removeAttribute("src");
      hover.video.load(); // Stops the download
    }
  }

  // ---------------------------------------------------------------- Viewer

  resolve(item) {
    return this.folder.local
      ? this._hass.callWS({ type: "media_explorer/resolve", media_id: item.id })
      : this._hass.callWS({ type: "media_source/resolve_media", media_content_id: item.id });
  }

  open(item) {
    this.stopHover();
    if (item.type === "folder") {
      this.crumbs[item.id] = { title: item.title, parent: this.currentId };
      writeJson(sessionStorage, CRUMBS_KEY, this.crumbs);
      this.navigate(item.id);
      return;
    }
    this.playlist = this.visible.filter((other) => other.type !== "folder");
    if (!this.playlist.includes(item)) this.playlist = [item]; // From a link, but filtered out
    // An own history entry lets the phone's back button close the viewer
    history.pushState({ mediaExplorerItem: true }, "");
    this.deleteButton.hidden = !this.canDelete;
    this.renderPlayers(this.playerSelect, this.t("playOn"), FEATURE_PLAY_MEDIA);
    this.dialog.showModal();
    this.show(this.playlist.indexOf(item));
  }

  buildViewer() {
    this.viewerName = el("div", { className: "name" });
    this.viewerMeta = el("div", { className: "meta" });
    this.playerSelect = el("select", { "aria-label": this.t("playOn"), onchange: () => this.playOn() });
    this.downloadLink = el("a", { className: "icon", title: this.t("download"), "aria-label": this.t("download"), style: "color:inherit" }, icon("download"));
    this.starButton = iconButton("starOutline", this.t("star"), () => this.toggleStar());
    this.deleteButton = iconButton("delete", this.t("delete"), () => this.deleteShown());
    this.previousButton = iconButton("chevronLeft", this.t("previous"), () => this.show(this.index - 1), "icon arrow previous");
    this.nextButton = iconButton("chevronRight", this.t("next"), () => this.show(this.index + 1), "icon arrow next");
    this.status = el("div", { className: "status", role: "status" });
    this.resumedText = el("span");
    this.resumedBar = el(
      "div",
      { className: "toast resumed", role: "status", hidden: true },
      this.resumedText,
      el("button", { type: "button", onclick: () => this.startOver() }, this.t("startOver")),
    );
    this.pauseButton = iconButton("pause", this.t("pause"), () => this.pauseSlideshow());
    this.intervalSelect = el(
      "select",
      {
        title: this.t("interval"),
        "aria-label": this.t("interval"),
        onchange: () => {
          this.prefs.interval = Number(this.intervalSelect.value);
          this.saveView({ interval: this.prefs.interval });
          this.scheduleSlide();
        },
      },
      ...INTERVALS.map((value) => el("option", { value }, this.t("seconds", value))),
    );
    this.slideshowBar = el(
      "div",
      { className: "show", role: "group", "aria-label": this.t("slideshow"), hidden: true },
      this.pauseButton,
      this.intervalSelect,
      iconButton("close", this.t("stopSlideshow"), () => this.stopSlideshow()),
    );
    this.media = el("div", { className: "media" });
    this.stage = el(
      "div",
      {
        className: "stage",
        onpointermove: () => this.wake(),
        onpointerdown: () => this.wake(),
        // The browser's own ways to leave full screen, such as Escape
        onfullscreenchange: () => this.slideshow?.fullscreen && !this.shadowRoot.fullscreenElement && this.stopSlideshow(),
      },
      this.media,
      this.previousButton,
      this.nextButton,
      this.slideshowBar,
      this.resumedBar,
      this.status,
    );
    let touch;
    this.stage.addEventListener("touchstart", (ev) => {
      // Players need horizontal drags for seeking, zoomed pages for panning
      const usable = ev.touches.length === 1 && !ev.target.closest("video, audio") && (window.visualViewport?.scale ?? 1) <= 1.01;
      touch = usable ? ev.touches[0] : undefined;
    }, { passive: true });
    this.stage.addEventListener("touchend", (ev) => {
      if (!touch) return;
      const x = ev.changedTouches[0].clientX - touch.clientX;
      const y = ev.changedTouches[0].clientY - touch.clientY;
      if (Math.abs(x) > 50 && Math.abs(x) > 2 * Math.abs(y)) this.show(this.index + (x < 0 ? 1 : -1));
      touch = undefined;
    });
    this.dialog = el(
      "dialog",
      {
        oncancel: (ev) => {
          ev.preventDefault();
          if (this.slideshow) this.stopSlideshow();
          else this.closeViewer();
        },
        // Escape may close it without a cancelable event
        onclose: () => history.state?.mediaExplorerItem && this.closeViewer(),
        onkeydown: (ev) => {
          this.wake();
          if (ev.target.closest("select, video, audio")) return;
          if (ev.key === "ArrowLeft") this.show(this.index - 1);
          else if (ev.key === "ArrowRight") this.show(this.index + 1);
          else if (ev.key === " " && this.slideshow && !ev.target.closest("button, a")) this.pauseSlideshow();
          else return;
          ev.preventDefault();
        },
      },
      el(
        "div",
        { className: "bar" },
        iconButton("close", this.t("close"), () => this.closeViewer()),
        el("div", { className: "text" }, this.viewerName, this.viewerMeta),
        this.playerSelect,
        iconButton("slideshow", this.t("slideshow"), () => (this.slideshow ? this.stopSlideshow() : this.startSlideshow()), "icon slides"),
        this.starButton,
        this.downloadLink,
        this.deleteButton,
      ),
      this.stage,
    );
    this.shadowRoot.append(this.dialog);
  }

  closeViewer() {
    if (history.state?.mediaExplorerItem) history.back(); // onPopState hides it
    else this.hideViewer();
  }

  hideViewer() {
    this.showing = undefined;
    this.stopSlideshow();
    this.dropQuestions();
    this.stopMedia();
    this.media.replaceChildren();
    this.dialog.close();
    // An offered undo stays available
    if (this.toast.parentNode === this.dialog) this.shadowRoot.append(this.toast);
  }

  /** Resumes a video in the viewer, and remembers how far it was watched. */
  watch(item, player) {
    const watching = (this.watching = { item, player, ready: false });
    const save = () => this.watching === watching && this.saveProgress();
    player.addEventListener(
      "loadedmetadata",
      () => {
        if (this.watching !== watching) return;
        const position = item.progress?.position;
        if (position && position < player.duration) {
          player.currentTime = position;
          this.showResumed(position);
        }
        watching.saved = player.currentTime;
        watching.ready = true;
      },
      { once: true },
    );
    player.addEventListener("timeupdate", () => Math.abs(player.currentTime - watching.saved) >= PROGRESS_STEP && save());
    player.addEventListener("pause", save);
    player.addEventListener("ended", save);
  }

  async saveProgress() {
    const { item, player, ready, saved } = this.watching || {};
    // Live streams have no end
    if (!ready || player.currentTime === saved || !Number.isFinite(player.duration)) return;
    const position = (this.watching.saved = player.currentTime);
    const message = { type: "media_explorer/set_progress", media_id: item.id, position, duration: player.duration, mtime: item.mtime };
    let progress;
    try {
      ({ progress } = await this._hass.callWS(message));
    } catch {
      return; // Tried again with the next position
    }
    // The list may have been loaded again since the viewer was opened
    for (const other of [item, ...this.items]) if (other.id === item.id) other.progress = progress;
    for (const button of this.list?.querySelectorAll(".item.video") || []) if (button.item.id === item.id) this.markProgress(button);
  }

  showResumed(position) {
    this.hideResumed();
    this.resumedText.textContent = this.t("resumed", this.formatPosition(position));
    this.resumedBar.hidden = false;
    const expire = () => {
      if (this.resumedBar.matches(":hover, :focus-within")) this.resumedTimer = setTimeout(expire, 1000);
      else this.hideResumed();
    };
    this.resumedTimer = setTimeout(expire, TOAST_TIME);
  }

  hideResumed() {
    clearTimeout(this.resumedTimer);
    this.resumedBar.hidden = true;
  }

  startOver() {
    const { player } = this.watching;
    this.hideResumed();
    player.currentTime = 0;
    player.focus();
    player.play().catch(() => {}); // The player shows that it is paused
  }

  stopMedia() {
    this.saveProgress();
    this.watching = undefined; // Before the events of stopping, which report position 0
    this.hideResumed();
    for (const media of this.stage.querySelectorAll("video, audio")) {
      media.pause();
      media.removeAttribute("src");
      media.load();
    }
  }

  async show(index) {
    const item = this.playlist[index];
    if (!item) return;
    this.index = index;
    const showing = (this.showing = {});
    this.stopMedia();
    this.viewerName.textContent = item.title;
    this.viewerMeta.textContent = [`${index + 1} / ${this.playlist.length}`, this.formatDate(this.dateOf(item)), this.formatSize(item.size)]
      .filter(Boolean)
      .join(" · ");
    this.status.textContent = "";
    this.renderStar(item);
    this.previousButton.hidden = index === 0;
    this.nextButton.hidden = index === this.playlist.length - 1;
    this.downloadLink.hidden = true;
    this.loadingSlide = true;
    this.slideStart = performance.now();
    clearTimeout(this.slideTimer);
    const place = (node) => {
      this.media.replaceChildren(node);
      this.loadingSlide = false;
      this.scheduleSlide();
    };
    // In a slideshow the last picture stays until the next one is there
    if (!this.slideshow) this.media.replaceChildren(el("p", {}, this.t("loading")));

    let media;
    try {
      media = await this.resolve(item);
    } catch (err) {
      if (this.showing === showing) place(el("p", {}, err.message || this.t("cannotShow")));
      return;
    }
    if (this.showing !== showing) return;
    if (this.folder.local) {
      this.downloadLink.href = media.url;
      this.downloadLink.download = item.title;
      this.downloadLink.hidden = false;
    }
    const onerror = () => this.showing === showing && place(el("p", {}, this.t("cannotShow")));
    const mime = media.mime_type || "";
    if (mime.startsWith("image/") || mime.startsWith("multipart/")) {
      const image = el("img", { alt: item.title, src: media.url, onerror });
      // Camera streams never finish loading
      if (this.slideshow && mime.startsWith("image/")) {
        try {
          await image.decode();
        } catch {
          // Shown as far as it goes; without any picture, onerror says so
        }
        if (this.showing !== showing) return;
      }
      place(image);
    } else {
      const tag = mime.startsWith("audio/") ? "audio" : "video";
      const player = el(tag, { controls: true, autoplay: !this.slideshow?.paused, playsInline: true, src: media.url, onerror });
      if (tag === "video") this.watch(item, player);
      place(player);
      player.addEventListener("ended", () => this.showing === showing && this.scheduleSlide());
      if (this.slideshow && !this.slideshow.paused) this.playSlide(player);
    }
  }

  // ------------------------------------------------------------- Slideshow

  /** Shows all files as they are sorted and filtered now. */
  openSlideshow() {
    const first = this.visible.find((item) => item.type !== "folder");
    if (!first) return;
    this.open(first);
    this.startSlideshow();
  }

  startSlideshow() {
    const slideshow = (this.slideshow = { paused: false });
    this.intervalSelect.value = this.prefs.interval;
    this.stage.classList.add("sliding");
    this.slideshowBar.hidden = false;
    this.renderPause();
    this.pauseButton.focus();
    // Phones without full screen for pages show it in the viewer
    this.stage.requestFullscreen?.().then(
      () => {
        slideshow.fullscreen = true;
        if (this.slideshow !== slideshow) this.leaveFullscreen();
      },
      () => {},
    );
    // Only available with HTTPS
    navigator.wakeLock?.request("screen").then(
      (lock) => {
        slideshow.lock = lock;
        if (this.slideshow !== slideshow) lock.release();
      },
      () => {},
    );
    const player = this.media.querySelector("video, audio");
    if (player && !player.ended) this.playSlide(player);
    this.scheduleSlide();
  }

  stopSlideshow() {
    const { slideshow } = this;
    if (!slideshow) return;
    this.slideshow = undefined;
    clearTimeout(this.slideTimer);
    clearTimeout(this.idleTimer);
    this.stage.classList.remove("sliding", "idle");
    this.slideshowBar.hidden = true;
    slideshow.lock?.release();
    this.leaveFullscreen();
  }

  leaveFullscreen() {
    if (this.shadowRoot.fullscreenElement === this.stage) document.exitFullscreen().catch(() => {});
  }

  pauseSlideshow() {
    const { slideshow } = this;
    slideshow.paused = !slideshow.paused;
    const player = this.media.querySelector("video, audio");
    if (slideshow.paused) player?.pause();
    else if (player && !player.ended) this.playSlide(player);
    this.renderPause();
    this.scheduleSlide();
  }

  renderPause() {
    const { paused } = this.slideshow;
    const label = this.t(paused ? "continue" : "pause");
    this.pauseButton.replaceChildren(icon(paused ? "play" : "pause"));
    this.pauseButton.title = label;
    this.pauseButton.setAttribute("aria-label", label);
    this.wake();
  }

  /** Browsers may refuse to play sound without a click for each video. */
  playSlide(player) {
    player.play().catch((err) => {
      if (err.name !== "NotAllowedError") return;
      player.muted = true;
      player.play().catch(() => {});
    });
  }

  /** Moves on after the interval, or once a video or song is over. */
  scheduleSlide() {
    clearTimeout(this.slideTimer);
    // While a file is loading, this is called again once it is there
    if (!this.slideshow || this.slideshow.paused || this.loadingSlide) return;
    const player = this.media.querySelector("video, audio");
    if (player && !player.ended) return;
    // Not at once after very short or damaged recordings, which would race through the folder
    const rest = Math.max(0, MIN_SLIDE_TIME - (performance.now() - this.slideStart));
    this.slideTimer = setTimeout(() => this.nextSlide(), player ? rest : this.prefs.interval * 1000);
  }

  /** After the last file it starts again. */
  nextSlide() {
    this.show((this.index + 1) % this.playlist.length);
  }

  /** Shows the buttons of the slideshow for a while. */
  wake() {
    clearTimeout(this.idleTimer);
    this.stage.classList.remove("idle");
    if (this.slideshow && !this.slideshow.paused) this.idleTimer = setTimeout(() => this.stage.classList.add("idle"), IDLE_TIME);
  }

  // --------------------------------------------------------- Media players

  /** Fills a list with the players that have all these features. */
  renderPlayers(select, label, features) {
    const players = Object.values(this._hass.states)
      .filter(
        (state) =>
          state.entity_id.startsWith("media_player.") &&
          state.state !== "unavailable" &&
          ((state.attributes.supported_features || 0) & features) === features,
      )
      .map((state) => ({ id: state.entity_id, name: state.attributes.friendly_name || state.entity_id }))
      .sort((a, b) => a.name.localeCompare(b.name));
    select.hidden = !players.length;
    select.replaceChildren(
      el("option", { value: "" }, label),
      ...players.map(({ id, name }) => el("option", { value: id }, name)),
    );
  }

  async playOn() {
    const entityId = this.playerSelect.value;
    const name = this.playerSelect.selectedOptions[0].textContent;
    this.playerSelect.value = "";
    if (!entityId) return;
    const item = this.playlist[this.index];
    const { showing } = this;
    let text;
    try {
      await this._hass.callService(
        "media_player",
        "play_media",
        { media_content_id: item.id, media_content_type: item.mime || item.type },
        { entity_id: entityId },
      );
      for (const media of this.stage.querySelectorAll("video, audio")) media.pause();
      text = this.t("playing", name);
    } catch (err) {
      text = this.t("playFailed", err.message || err);
    }
    if (this.showing === showing) this.status.textContent = text;
  }

  /** Queues only make sense for what has a length. */
  get playable() {
    return this.visible.filter((item) => item.type === "video" || item.type === "audio");
  }

  /** Replaces what a player plays with the files, as sorted and filtered now. */
  async queueOn() {
    const entityId = this.queueSelect.value;
    const name = this.queueSelect.selectedOptions[0].textContent;
    this.queueSelect.value = "";
    const items = this.playable;
    if (!entityId || !items.length || this.queueing) return;
    this.queueing = true;
    this.queueSelect.disabled = true;
    const number = (value) => value.toLocaleString(this.locale);
    const sending = items.slice(0, QUEUE_LIMIT);
    this.showToast(this.t("queueing", number(sending.length), name));
    let queued = 0;
    let failed = 0;
    let error;
    for (const item of sending) {
      try {
        await this._hass.callService(
          "media_player",
          "play_media",
          { media_content_id: item.id, media_content_type: item.mime || item.type, enqueue: queued ? "add" : "replace" },
          { entity_id: entityId },
        );
        queued++;
      } catch (err) {
        error = err.message || String(err);
        // One bad file is skipped, but a player that takes none is given up
        if (++failed >= 3 && !queued) break;
      }
    }
    this.queueing = false;
    this.queueSelect.disabled = false;
    if (!this.isConnected) return;
    const text = [];
    if (!queued) text.push(this.t("playFailed", error));
    else if (queued < items.length) {
      text.push(this.t("queuedPart", number(queued), number(items.length), name));
      if (sending.length < items.length) text.push(this.t("queueLimit", number(QUEUE_LIMIT)));
      if (failed) text.push(this.t("playFailed", error));
    } else text.push(queued === 1 ? this.t("queuedOne", items[0].title, name) : this.t("queued", number(queued), name));
    this.showToast(text.join("\n"));
  }
}

if (!customElements.get("media-explorer-panel")) {
  customElements.define("media-explorer-panel", MediaExplorerPanel);
}
