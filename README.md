# Media Explorer for Home Assistant

A media browser for your Home Assistant sidebar with the things the built-in one lacks:

- **Sorting** by date, date taken, name, size or type, in either direction
- **Days**: sorted by date, files appear under headings such as Today and Yesterday, and you can jump to a date
- **Thumbnails** for images and videos, created on demand and cached
- **Video previews**: hover over a video to play it muted in place
- **Full-screen viewer** with arrow keys and swiping, download, and "Play on…" for your media players
- **Slideshow** of a folder in full screen, with an adjustable interval
- **Play all** videos and music of a folder on a media player that supports queues
- **Resume** videos where you stopped, and see which ones you have watched
- **Delete** single files from the viewer, or select many files and folders at once, with undo and a trash (administrators only)
- **Filters** by name and by images, videos or audio
- **New** files since your last visit have a badge and their own filter
- **Include subfolders** to see everything below a folder at once, for example all camera snapshots by date
- **Dashboard card** with the latest files of a folder
- **Direct links** to a file or folder, for example from a notification
- **Favourites**: pin folders to the top level and star files, with a filter for starred files
- **Continues where you left off**: the last folder opens again, and each folder keeps its sorting, filters, view and thumbnail size
- Grid with adjustable thumbnail size, or a list
- English and German, light and dark themes, phones

It shows the same sources as the built-in media browser, which stays available.

## Installation

Requires Home Assistant 2025.12 or newer and [HACS](https://hacs.xyz).

1. In HACS, open the menu in the top right and choose **Custom repositories**.
2. Add `https://github.com/lmeyer3/homeassistant-media-browser` with the type **Integration**.
3. Download **Media Explorer** and restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration** and pick **Media Explorer**.

To install manually, copy `custom_components/media_explorer` to your `config/custom_components` folder and continue with the restart in step 3.

## Your media folders

Home Assistant uses `/media` by default. Add more, such as a NAS share, in `configuration.yaml`:

```yaml
homeassistant:
  media_dirs:
    local: /media
    snapshots: /config/snapshots
```

## Dashboard card

Add the card **Media Explorer** to a dashboard to see the latest files of a folder; tapping one opens it in the viewer. If the card is not offered after installing or updating, reload the page. Everything can be set in the card's editor, or in YAML:

```yaml
type: custom:media-explorer-card
title: Driveway
folder: media-source://media_source/local/driveway
count: 6
file_type: video
subfolders: true
```

| Option | Meaning | Default |
| --- | --- | --- |
| `title` | Heading of the card | none |
| `folder` | Folder in your media folders | all media folders |
| `count` | Number of files, from 1 to 50 | `6` |
| `file_type` | `all`, `image`, `video` or `audio` | `all` |
| `subfolders` | Also show files further down | `true` |

The latest files are those with the latest modification date. The card looks for new ones every minute while it is on screen, and less often if the folder takes long to read. Cards that show the same folder share one search for about a minute, so a new file can take up to two minutes to appear; deleted ones disappear the next time the card looks. Looking at a dashboard does not count as a visit, so files stay marked as new in the panel.

## Links to a file or folder

A link such as `/media-explorer/media_source/local/cam/clip.mp4` opens the panel with that file in the viewer, and a link to a folder opens the folder. `local` is the name of the media folder in `media_dirs`, and the rest is the path inside it. You can also open a folder and copy its address from the browser. Characters such as spaces, `#`, `?` and `%` have to be encoded, which `urlencode` does in templates.

This automation takes a picture on motion and opens it when you tap the notification:

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.driveway_motion
    to: "on"
actions:
  - variables:
      file: "driveway/{{ now().strftime('%Y-%m-%d %H-%M-%S') }}.jpg"
  - action: camera.snapshot
    target:
      entity_id: camera.driveway
    data:
      filename: "/media/{{ file }}"
  - action: notify.mobile_app_my_phone
    data:
      message: Motion in the driveway
      data:
        # Android
        clickAction: "/media-explorer/media_source/local/{{ file | urlencode }}"
        # iPhone and iPad
        url: "/media-explorer/media_source/local/{{ file | urlencode }}"
```

For a notification inside Home Assistant, put the link in the message:

```yaml
  - action: persistent_notification.create
    data:
      message: "[Show the picture](/media-explorer/media_source/local/{{ file | urlencode }})"
```

If the file is gone, the nearest folder above it opens with a message. Links only work for logged-in users and never lead outside the media folders, to hidden files or into the trash.

## Good to know

- Generated thumbnails, video previews, dates, sizes, downloads and "Include subfolders" need local media folders. Other sources, such as cameras or Radio Browser, provide no dates or sizes. They can be sorted by name and show the thumbnails they supply.
- "Date" is the file's modification date. "Date taken" is read from the photo itself (EXIF data in JPEG, TIFF, PNG and WebP files). Files without it, including videos and HEIC photos, are sorted by their modification date instead. If the camera did not store its time zone, the one of Home Assistant is assumed. The first time, a folder with many photos takes a while to open like this; after that the dates of up to 100,000 photos are remembered, and only new or changed ones are read. Days follow the time zone set in your Home Assistant user profile.
- A file is new if its date is later than the end of your last visit, for each user separately. A visit ends when you open no folder for 30 minutes; until then the badges stay. Files copied with an older date, and files of sources without dates, are never marked as new. On your very first visit nothing is new.
- "Include subfolders" shows at most the 5,000 newest files by modification date; starred ones are always among them.
- Whether a video plays depends on your browser. H.265 recordings, for example, often do not, but still get a thumbnail.
- Thumbnails are stored in `config/.cache/media_explorer`, up to about 500 MB. The limit is applied when Home Assistant starts. You can delete the folder at any time.
- Deleting moves files and folders to a trash, from which administrators can restore them. After 30 days they are deleted for good; this is checked when Home Assistant starts and once a day. A folder goes with everything in it, including files Media Explorer does not show; the confirmation says how many. Restoring never overwrites or merges: if the name is taken by now, you can restore under a new name, such as “photo (2).jpg”, or leave the item in the trash.
- The trash is a hidden folder named `.media_explorer~trash` in the media folder, or in the topmost folder of a drive mounted below it, so files never move between drives. Deleted files keep using disk space until they leave the trash. If a drive is too full even to move something to the trash, Media Explorer asks whether to delete it without the trash.
- Users who are not administrators cannot open deleted files through Home Assistant, neither here nor in the built-in media browser. This does not cover other ways to the drive, such as a network share, a DLNA server or a file manager. If a media folder is inside `config/www`, Home Assistant serves its files to anyone who knows the address, even without a login; deleted files then get a new, random address.
- Media folders themselves, mounted drives and network shares cannot be deleted. Home Assistant needs write access to the media folder.
- The last folder and the settings of each folder are remembered for your user, on all your devices. The text in "Filter by name" and the "New" filter are not. A folder you have not changed yet looks like the one above it. If a folder is gone, the nearest one above it opens.
- Favourites are stored for your user, on all your devices. Pin a folder with the pin at the top right while it is open, and star a file in the viewer. The filter shows the starred files of the open folder; turn on "Include subfolders" to find those further down. If a pinned folder or starred file is moved or renamed, it has to be marked again.
- The slideshow and "Play all on…" take the files in the order and with the filters you see; turn on "Include subfolders" to add those further down. The slideshow starts with the first file, or in the viewer with the open one. Videos and music play to their end, and it starts again after the last file. Space pauses it, Escape stops it. The interval is remembered like the other settings of a folder. iPhones show it without hiding the browser's own bars.
- "Play all on…" shows media players that support queues, if the folder has videos or music. It replaces what is in the queue, with at most 200 files; pictures are left out.
- Videos opened in the viewer continue where you stopped, for your user on all devices; "Start over" goes back to the beginning. A bar shows how far you got, and a check mark that you have seen the end (the last 5 %). The first 3 seconds, hover previews and playing on a media player do not count. This is remembered for the 5,000 videos you watched last, and forgotten when a file is changed, moved or renamed.
- Like the built-in media browser, every logged-in user can see all media.

## Removing

Removing the integration does not touch the trash, but nothing deletes old files from it any more. So before you remove Media Explorer, open the trash, restore what you want to keep and choose **Empty trash**.

If it is removed already, you can install it again: after the restart, everything older than 30 days is deleted for good and the rest is back in the trash. Or clear it by hand. In a terminal with access to your media folders, this lists every trash in `/media`; repeat it for your other media folders:

```sh
find /media -type d -name ".media_explorer~trash"
```

Each trash has one hidden folder per item with the deleted file or folder under its old name, and a `.json` file that says where it was. Move out what you want to keep, then delete the `.media_explorer~trash` folders.

Media Explorer's own data can go too: `.cache/media_explorer`, `.storage/media_explorer.trash` and `.storage/media_explorer.users` in your `config` folder.

## Tests

```sh
docker run --rm -v "$PWD:/work:ro" -w /work --entrypoint sh \
  ghcr.io/home-assistant/home-assistant:stable \
  -c "pip install -q pytest && python -m pytest -p no:cacheprovider"
```

The questions the panel asks before deleting are tested with Node.js 22 or newer:

```sh
node --test tests/panel.test.mjs
```

## License

[MIT](LICENSE)
