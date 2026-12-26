# wellmanifest/conversation-atlas

A view of how a conversation develops over time: decisions, results and gaps.

Status: experimental. There is a contract, a validator and a browser view. Nothing creates a view from a real conversation yet.

```bash
python3 src/viewer/build.py examples/project-week.json view.html
```

This writes one HTML page that works offline. See the [documentation](docs/README.md).

It executes no tasks, and a picture is not evidence until it is validated. Missing data is not shown as zero.

- Scope: `scope://github.com/wellmanifest/conversation-atlas`
- Tasks: [TODO.md](TODO.md)
