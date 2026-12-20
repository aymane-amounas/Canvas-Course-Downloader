# Changelog

Versions follow [semantic versioning](https://semver.org).

## 2.0.0 (not yet released)

A different tool behind the same name. It no longer downloads from Canvas. It organizes the offline course exports you download yourself.

### Why

- Version 1.0.0 asked each student to create a Canvas access token. [Instructure's OAuth documentation](https://developerdocs.instructure.com/services/canvas/oauth2/file.oauth.md) says asking other users to do that violates the Canvas API Policy, and the approved alternative needs a key from each school.
- It never asked for your school's address, and could lose files or whole courses that shared a name.

### How it works now

In Canvas, open a course, click Modules, then Export Course Content, and download the file. `canvas-downloader` checks it, unpacks it into one folder per course and opens it. The export keeps its own layout, so Canvas's offline viewer works as before.

### Changed

- New commands: `canvas-downloader`, `import`, `open`, `folder`.
- Courses are saved in `Downloads/Canvas Course Downloader/`, and the choice is remembered.
- No dependencies, no network access, no credentials.

### Removed

`--all`, `--course`, `--base-url`, `--output`, `--dry-run`, `--resume`, `--include-discussions`, `--max-file-size`, `--timeout`, `--retries`, `--verbose`, and the `CANVAS_BASE_URL` and `CANVAS_API_TOKEN` variables. Scripts that use them will stop working.

### Upgrading from 1.0.0

1. **Revoke the access token you created** (Canvas, Account, Settings, Approved Integrations) and remove `CANVAS_API_TOKEN` from your shell settings. The tool no longer needs it.
2. Install as described in the [README](README.md#install). If you used a cloned folder with `pip install -e .`, you can delete its `.venv`.
3. Your old `Canvas_Downloads` folder is left as it is. It is not converted or listed.

### Limits

- Your school must enable the Export Course Content button, and many do not. Concluded courses cannot be exported.
- An export is a snapshot, not a full backup. Locked content is left out, some links need the internet, and you need a new export to get later changes.
- Tested with invented exports laid out as Canvas's source code writes them, not yet with an export from a real course.
