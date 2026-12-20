---
title: Canvas Course Downloader
description: Keeps Canvas offline course exports in one tidy folder, with no login.
date: 2026-11-16
featured: false
tags:
  - Python
  - CLI
---

A small Python tool for offline study. You export a course from Canvas's Modules page, and it checks the file, unpacks it into one folder per course and opens it. No password or token.

It used to download courses through the Canvas API. That asked students to create access tokens, which Instructure's rules do not allow for shared apps, and it could silently lose files that had the same name. I removed it.

The limit is honest and large: it only works where a school has enabled the export button. Version 2.0.0. Tested with invented exports and Canvas's own viewer, not yet with a real one. MIT.
