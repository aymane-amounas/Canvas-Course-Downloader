---
title: Canvas Course Downloader
description: A Python CLI that pulls your Canvas course materials down for offline study.
date: 2026-11-16
featured: false
tags:
  - Python
  - CLI
---

A Python CLI that pulls your Canvas course materials down for offline study, because I did not love that all my course material lived only in Canvas.

It walks a course and lays everything out in folders on disk. Each module becomes a folder with its files and exported pages. It finds files embedded in pages, assignments, the syllabus and discussions, not just the ones under Files. Assignments keep their instructions, due dates, points and rubric. Anything outside a module lands in an unorganized folder so nothing goes missing.

One rule it is strict about: it only takes what your account can already open in a browser. It is a best-effort archive, not a full backup. It cannot get past course permissions, locked content or protected streaming. Discussions are off by default and opt-in, because those posts can hold other students data.

The reliability bits are the part I like most: atomic downloads with .part files, retries and timeouts, API requests pinned to the Canvas host, and a manifest.json tracking every file with its size and SHA-256 hash.

Where it stands: v1.0.0 and working. The closest thing I have to a finished tool. I only touch it when something breaks. MIT.
