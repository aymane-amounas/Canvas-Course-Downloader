# Canvas Course Downloader

A command line tool that saves your Canvas courses to folders on your computer.

All my course material lives on Canvas and I wanted a copy I could keep and read offline. The tool only reaches what your own account can already open. It isn't a full Canvas backup.

## Install

You need Python 3.10 or newer and a Canvas access token.

```bash
git clone https://github.com/aymane-amounas/Canvas-Course-Downloader.git
cd Canvas-Course-Downloader
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

On Windows, activate with `.venv\Scripts\Activate.ps1`. If you only want the dependencies, run `pip install -r requirements.txt`.

## Set your token

In Canvas, go to Account, Settings, New Access Token. The wording differs between schools. Then set two variables:

```bash
export CANVAS_BASE_URL="https://your-school.instructure.com"
export CANVAS_API_TOKEN="your-token"
```

PowerShell uses `$env:CANVAS_BASE_URL = "..."`. If you leave the token unset, the tool asks for it and hides what you type.

Treat the token like a password. Don't commit it or share it, and revoke it in Canvas if it leaks.

## Use it

```bash
canvas-downloader                                   # pick courses from a list
canvas-downloader --all                             # every active course
canvas-downloader --course 123456 --course 67890    # specific courses
canvas-downloader --all --output ~/University       # choose the folder
canvas-downloader --all --dry-run                   # show what would be written
canvas-downloader --all --include-discussions       # also save discussions
canvas-downloader --all --max-file-size 500         # skip files over 500 MB
canvas-downloader --all --timeout 60 --retries 8
```

`--base-url` overrides the variable, `--help` lists everything, and `python -m canvas_downloader` works if you didn't install the command.

## What gets saved

Each course becomes a folder, with one folder per module.

| From Canvas | What you get |
|---|---|
| Modules and pages | Files in their module folder, pages as readable text |
| Course files and embedded links | Downloaded, including files linked inside pages and assignments |
| Syllabus, announcements, course info | Text and linked resources |
| Assignments | Instructions, due date, points, rubric summary |
| Quizzes | Quiz and question metadata, when the API exposes it |
| Discussions | Only with `--include-discussions` |
| Video players | The link only. Protected streams are not downloaded |

Files that belong to no module go to `_unorganized_files`. The course metadata files contain JSON with a `.txt` extension, so they open anywhere.

It won't get Kaltura, Panopto, Canvas Studio or YouTube video, locked or unpublished content, or anything your account can't open. Failures are listed in `errors.txt` and `report.json`, and the rest of the run continues.

## Running it again

`manifest.json` records each file's path, size and SHA-256 hash. On the next run, files that still match are skipped. Downloads go to a `.part` file and are renamed only when complete. There's no partial resume, so an interrupted file starts again.

## Privacy

Everything stays on your machine. Nothing is sent anywhere except your Canvas host, over HTTPS. The token is never written to disk or logs and is never attached to downloads from other hosts. Links that resolve to a private or loopback address are refused.

Discussions are off by default because they contain other students' names and posts. The output is ordinary files, so anyone who can read your disk or backups can read them. Deleting the output folder removes everything.

Use it only for courses you're allowed to access, and follow your school's rules on copyright and data.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

34 tests run against local fixtures, with no Canvas account or network needed. GitHub Actions runs them on Python 3.10 to 3.13.

For a pull request, open an issue first, add a test for behaviour changes, and never attach tokens or course material.

## License

MIT, see [LICENSE](LICENSE). This project isn't affiliated with Instructure or Canvas.

---
<sub>Built by [lethebyte](https://github.com/aymane-amounas)</sub>
