#!/usr/bin/env python3

import bz2
import urllib.request
import urllib.error
import urllib.parse
import http.cookiejar
import ssl
import json
import os
import logging
import errno
import argparse
import glob
from xml.etree import ElementTree

DEFAULT_HOST = '192.168.50.1'
DEFAULT_USERNAME = 'admin'


def get_config():
    password = os.environ.get('PEPLINK_PASSWORD')
    if not password:
        raise RuntimeError('PEPLINK_PASSWORD environment variable is required')

    return {
        'host': os.environ.get('PEPLINK_HOST'),
        'username': os.environ.get('PEPLINK_USERNAME'),
        'password': password,
    }


class NoPathCookiePolicy(http.cookiejar.DefaultCookiePolicy):
    def path_return_ok(self, path, request):
        return True


def make_opener():
    # Enable cookie storage, ignoring the path. The cookie returned by the
    # server using the REST API is scoped to the path /api but the session is
    # good as well for the web UI which we have to download the GPX files from.
    cookie_jar = http.cookiejar.CookieJar(NoPathCookiePolicy())
    cookie_handler = urllib.request.HTTPCookieProcessor(cookie_jar)

    # Disable TLS certificate verification. Given it's a host
    # on the local network, it will naturally be unknown to any CA.
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    https_handler = urllib.request.HTTPSHandler(context=ssl_context)

    return urllib.request.build_opener(cookie_handler, https_handler)


def is_response_ok(response):
    return response.get('stat') == 'ok'


class GPXDownloader:
    def __init__(self, config):
        self._host = config.get('host') or DEFAULT_HOST
        self._username = config.get('username') or DEFAULT_USERNAME
        self._password = config['password']
        self._opener = make_opener()
        self._authenticated = False

    def api_request(self, path, data=None):
        if data is not None:
            data = urllib.parse.urlencode(data).encode('utf-8')
        url = f'https://{self._host}/api/{path}'
        with self._opener.open(url, data=data) as response:
            return json.load(response)

    def login(self):
        if self._authenticated:
            return
        data = {'username': self._username, 'password': self._password}
        response = self.api_request('login', data)
        if not is_response_ok(response):
            raise Exception('Failed to login')
        self._authenticated = True


    def logout(self):
        if not self._authenticated:
            return
        response = self.api_request('logout', {})
        if is_response_ok(response):
            self._authenticated = False
        else:
            logging.warning('Failed to logout')


    def list_dates(self):
        # What the web UI fills its list of GPS files from. The dates are in
        # the router's time zone.
        url = f'https://{self._host}/cgi-bin/MANGA/data.cgi?option=gpxinfo'
        with self._opener.open(url) as response:
            tree = ElementTree.parse(response)
        return [element.text for element in tree.iter('fn')]


    def download_gpx_files(self, force):
        self.login()
        dates = self.list_dates()
        if not dates:
            logging.warning('The router lists no GPX files')
        # Only the newest saved file can be incomplete: any older one was
        # downloaded when the router already had a later day. That holds
        # because the oldest is downloaded first, and any failure ends the run.
        newest = max(glob.glob('[0-9]' * 8 + '.gpx.bz2'), default='')
        for date in sorted(dates):
            filename = date + '.gpx.bz2'
            if not force and filename < newest and os.path.exists(filename):
                continue
            url = f'https://{self._host}/cgi-bin/MANGA/download_gpx.cgi?date={date}'
            with self._opener.open(url) as response:
                content = response.read()
            # Expired since the router listed it.
            if b'Requested GPX file is no longer exist' in content:
                continue
            # The router can fail like this, with a success status.
            if not content:
                raise RuntimeError(f'Router returned an empty file for {date}')
            with bz2.open(filename, 'wb') as file:
                file.write(content)
            logging.info(f'Downloaded {filename}')


    def run(self, force):
        try:
            try:
                self.download_gpx_files(force)
            finally:
                self.logout()
        except urllib.error.URLError as e:
            eno = getattr(e.reason, 'errno', None)
            if eno not in {errno.EHOSTUNREACH, errno.ENETUNREACH, errno.ETIMEDOUT}:
                raise
            logging.info('Cannot reach router, nothing to do for now')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--log-level', default='INFO')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    logging.basicConfig(
        format='[%(asctime)s] ' + logging.BASIC_FORMAT,
        level=args.log_level
    )
    GPXDownloader(get_config()).run(args.force)
