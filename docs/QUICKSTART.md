# Quick start

The course shown here is invented. Pictures of Canvas are labelled illustrations; your school's Canvas may look different.

**Before you start:** install the tool ([how](../README.md#install)).

## 1. Open Modules

In Canvas, open the course and click **Modules**.

![Illustration: the Modules link in a course](assets/1-open-modules.png)

## 2. Export the course

Click **Export Course Content**. No button means your school does not offer this, and the tool cannot help with that course.

![Illustration: the Export Course Content button](assets/2-export-button.png)

## 3. Download the ZIP

Stay on the page until it downloads, or use the link Canvas emails you. If your browser unzips it into a folder, that is fine.

![Illustration: the finished export](assets/3-download-zip.png)

## 4. Start the tool

Type `canvas-downloader` in a terminal (Terminal on a Mac, PowerShell on Windows). The first time, press Enter to accept the folder or type another.

![The first run asking where to save courses](assets/4-first-run.png)

## 5. Pick your export

Type its number and press Enter, or drag the file into the window. In these pictures `~` stands for your home folder; the tool prints the full path.

![The list of exports found in Downloads](assets/5-pick-export.png)

## 6. Imported

The tool shows where the course went (`~/Downloads/Canvas Course Downloader/` unless you chose another) and what is not in it.

![A successful import with its folder and notes](assets/6-imported.png)

## 7. Read offline

Press Enter to open it. This is Canvas's own offline viewer.

![The invented course open in the browser](assets/7-offline-course.png)

Later, find your courses with `canvas-downloader open`.

## If something goes wrong

Run `canvas-downloader` again. An interrupted import leaves nothing behind that looks complete, and importing the same export twice changes nothing.

![A repeated import reporting that nothing changed](assets/8-already-imported.png)
