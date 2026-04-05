# Peplink GPS Backup

Two small Python scripts for working with Peplink GPS history:

- `peplink-gps-backup.py` syncs all daily GPX history currently available from a router into the current directory as `YYYYMMDD.gpx.bz2`.
- `combine-gpx-files.py` reads saved `.gpx.bz2` files from stdin, decompresses them on the fly, and passes the data to `gpsbabel`.

## Download Available History

### Configure

Set these environment variables before running `peplink-gps-backup.py`:

```bash
# required
export PEPLINK_PASSWORD='your-password'

# optional
export PEPLINK_HOST='192.168.50.1'
export PEPLINK_USERNAME='admin'
```

### Run

```bash
export PEPLINK_PASSWORD='your-password'
./peplink-gps-backup.py [--log-level LOG_LEVEL] [--force]
```

By default, the script skips the whole sync if today's file was already downloaded within the last 24 hours. Use `--force` to bypass that freshness check and sync again immediately.

### Automate With Cron

Example cron job to check once per hour and send log output to the system journal:

```cron
17 * * * * cd /path/to/backup/destination && PEPLINK_PASSWORD='your-password' /path/to/peplink-gps-backup.py --log-level=INFO 2>&1 | logger -t peplink-gps-backup
```

On systemd-based systems, the log can be queried with `journalctl -t peplink-gps-backup`.

## Combine Saved Files

`combine-gpx-files.py` expects input filenames on stdin, one per line. It decompresses each `.gpx.bz2` file and passes the command-line arguments straight through to `gpsbabel`.

This is handy for producing a single GPX file for tools like Google My Maps. Track simplification is often necessary to stay within upload limits.

Example: combine every file on or after `20251225.gpx.bz2` and simplify the result with a 5-meter tolerance:

```bash
printf '%s\n' *.gpx.bz2 | \
  awk -F. '$1 ~ /^[0-9]{8}$/ && $1 >= 20251225' | \
  ./combine-gpx-files.py -x simplify,error=5m -o gpx -F combined.gpx
```
