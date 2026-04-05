#!/usr/bin/env python3

import bz2
import os
import subprocess
import shutil
import sys


def main():
    command = ['gpsbabel', *sys.argv[1:], '-i', 'gpx']
    inputs = []
    for line in sys.stdin:
        read_fd, write_fd = os.pipe()
        command.extend(['-f', f'/dev/fd/{read_fd}'])
        inputs.append((read_fd, write_fd, line.rstrip('\n')))

    process = subprocess.Popen(
        command,
        pass_fds=[read_fd for read_fd, _, _ in inputs],
    )

    for read_fd, write_fd, input_path in inputs:
        os.close(read_fd)
        with bz2.open(input_path, 'rb') as source, \
             os.fdopen(write_fd, 'wb') as destination:
            shutil.copyfileobj(source, destination)

    raise SystemExit(process.wait())


if __name__ == '__main__':
    main()
