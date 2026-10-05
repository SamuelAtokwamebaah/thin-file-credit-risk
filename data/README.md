# data/

**Nothing in this directory is committed.** The whole tree is gitignored, and so
are CSV, Parquet and zip files anywhere in the repository.

| directory | what belongs here |
|---|---|
| `raw/` | the Kaggle download, unmodified, exactly as it arrives |
| `interim/` | anything produced on the way, including the Parquet conversions |
| `processed/` | the modelling tables the pipeline builds |

`raw/` is treated as read-only. No script in this project writes to it. If a file
there is wrong, the fix is to download it again rather than patch it in place,
because a patched raw file is one nobody else can reproduce.

See [../docs/GETTING-THE-DATA.md](../docs/GETTING-THE-DATA.md).
