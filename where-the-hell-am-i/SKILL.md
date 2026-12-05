---
name: where-the-hell-am-i
description: "Understand any codebase without reading 500 files. Generates an interactive codebase map, explains how functions and files connect, traces how data moves through the application, and creates an interactive onboarding tutorial for new developers."
---

# Where the Hell Am I? (`/whereami`)

Understand any codebase without reading 500 files.

Run the bundled CLI directly with zero third-party dependencies (Python 3.10+):

```shell
python where-the-hell-am-i/scripts/whereami.py demo --verbose
python where-the-hell-am-i/scripts/whereami.py map ./path/to/repo --open
python where-the-hell-am-i/scripts/whereami.py connect ./path/to/repo <file-or-symbol>
python where-the-hell-am-i/scripts/whereami.py trace ./path/to/repo
python where-the-hell-am-i/scripts/whereami.py tour ./path/to/repo --interactive
```

See `references/output-formats.md` for worked examples and JSON schema details.
