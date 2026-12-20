# Canvas Course Downloader

Keeps the courses you export from Canvas in one tidy folder, ready to read offline.

You export a course in Canvas. This tool checks the file, unpacks it beside your other courses and opens it. It does not sign in to Canvas, and it needs no password, key or token.

**[Step-by-step guide with pictures](docs/QUICKSTART.md)**

## Check this first

Open a course in Canvas and click **Modules**. You need a button called **Export Course Content**.

Schools choose whether to offer it, and many do not. If the button is missing, this tool cannot help with that course: it cannot make Canvas produce an export.

## What it does not do

- It does not list your courses or download anything from Canvas.
- It is not a full backup. An export is a snapshot of what you could open that day.
- Canvas leaves out locked content, and concluded courses cannot be exported this way. Some links still need the internet. Assignments cannot be submitted offline. See [Instructure's guide](https://community.instructure.com/en/en/kb/articles/661316-how-do-i-view-course-content-offline-as-an-html-file-as-a-student).
- It does not read instructor course backups (`.imscc`), ePub files or downloads from the Files page.

## Requirements

Windows, macOS or Linux, [Git](https://git-scm.com/downloads), and [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs a suitable Python for you.

## Install

Open Terminal on a Mac or Linux, or PowerShell on Windows, and run:

```bash
uv tool install git+https://github.com/aymane-amounas/Canvas-Course-Downloader
```

If `canvas-downloader` is then not found, run `uv tool update-shell` and open a new terminal.

`pipx install` with the same address also works, if you have Python 3.10 or newer. Upgrade with `uv tool upgrade canvas-course-downloader`. Remove with `uv tool uninstall canvas-course-downloader`; your courses stay where they are.

## Where is the export?

After you click Export Course Content, your browser saves a ZIP in your Downloads folder, named after the course with a date. Some browsers, such as Safari, unzip it into a folder; both work. This is the student offline export. It is not the `.imscc` course backup that instructors make.

## Use

```bash
canvas-downloader
```

The first run asks where to keep your courses. Press Enter for `~/Downloads/Canvas Course Downloader/` (`~` is your home folder). It then lists the exports it finds in your Downloads folder: type a number, or drag a file into the window.

| Command | What it does |
|---|---|
| `canvas-downloader` | Guided import |
| `canvas-downloader import PATH` | Import one export: the ZIP, or the folder if your browser already unzipped it |
| `canvas-downloader open` | Open the folder that holds your courses |
| `canvas-downloader folder` | Show that folder; add a path to change it |
| `canvas-downloader --version` | Version |

## Where files are saved

```
Canvas Course Downloader/
├── Introduction to Computer Science/
│   ├── 2026-12-20 14.05/     open index.html
│   └── 2027-01-15 09.30/     a later export, beside the old one
└── Mathematics 101/
```

Nothing is overwritten. Export again to get new material; importing the same file twice changes nothing. Courses that share a title get separate folders. Changing the folder does not move earlier courses.

To change it later, run `canvas-downloader folder /path/to/new/place`. To find your courses, run `canvas-downloader open`.

## Compatibility

| System | Status |
|---|---|
| macOS (Apple silicon), Python 3.14 | Tests, clean `uv` install and full workflow passed, on disks that do and do not ignore capitals |
| macOS, Python 3.10 | Tests passed |
| Linux (arm64 container), Python 3.10 and 3.13 | Tests, clean `uv` install and command line workflow passed. No desktop, so opening files and browsers is untested |
| Windows (GitHub Actions), Python 3.10 and 3.13 | Tests passed. Not tried by hand: the install, the prompts and opening a course |
| macOS and Linux (GitHub Actions) | Tests passed |
| Intel Macs | Not tested |

No system has been tested with an export from a real Canvas course.

## Troubleshooting

| You see | Do this |
|---|---|
| No Export Course Content button | Your school or instructor has not enabled it, or the course has ended |
| "course backup for instructors" or "ePub" | Use the button on the Modules page |
| "damaged or the download did not finish" | Download the export again |
| "is not an export" | Choose the ZIP or the unzipped folder, not a file inside it |
| "missing or incomplete" after import | Export and download again |
| "could not be saved on this computer" | Those file names are not allowed here; open them from the ZIP or Canvas |
| Your export is not listed | Drag it into the window |
| `canvas-downloader: command not found` | Run `uv tool update-shell`, then open a new terminal |

## Privacy and safety

The tool makes no network connections and sends nothing anywhere. It remembers one setting: your folder.

Opening a course runs the code Canvas put inside the export, so only import files you downloaded from your own Canvas. Keep your courses to yourself: Canvas's export page says you may not share their content without your institution's written permission.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

Tests use invented exports laid out as Canvas's [export code](https://github.com/instructure/canvas-lms/blob/master/lib/cc/exporter/web_zip/zip_package.rb) writes them. They are not real course exports.

See the [changelog](CHANGELOG.md) for what changed from 1.0.0.

## License

MIT, see [LICENSE](LICENSE). This project isn't affiliated with Instructure or Canvas.

---
<sub>Built by [lethebyte](https://github.com/aymane-amounas)</sub>
