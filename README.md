# nginx-logrot

Size-based rotation for nginx access logs. Files at or above the configured threshold are gzip-compressed, the original log is truncated, and archives beyond the retention count are removed.

Retention is applied per log file after the new archive is written.

Run:

```sh
python -m logrot.cli --dir /var/log/nginx --max-bytes 10485760 --keep 7
```

The default pattern is `*.log`; pass `--dry-run` to inspect planned changes without touching files.

Source: https://github.com/jysu17/nginx-logrot
