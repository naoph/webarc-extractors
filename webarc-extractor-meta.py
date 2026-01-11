#! /usr/bin/env python3

import argparse
import json
import sys
import urllib

from argparse import ArgumentTypeError

import bs4
import magic
import requests

import fs.tarfs
import fs.memoryfs

HEADERS = {"User-Agent": "chungus/0.1"}

MIMEMAP = {
    "image/vnd.microsoft.icon": "favicon.ico",
    "image/png": "favicon.png",
    "image/jpeg": "favicon.jpeg",
    "image/gif": "favicon.gif",
    "image/svg+xml": "favicon.svg",
}

def url_type(arg):
    url = urllib.parse.urlparse(arg)
    if all((url.scheme, url.netloc)):
        return arg
    raise ArgumentTypeError("Invalid URL")

def extract_title(soup):
    title = soup.find("title").text
    return title

def extract_favicon(soup, url):
    candidates = []
    link_icon = soup.find("link", {"rel": "icon"})
    if link_icon is not None:
        candidates.append(link_icon.attrs.get("href"))
    candidates.append("/favicon.ico")
    return [urllib.parse.urljoin(url, c) for c in candidates]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url", type=url_type)
    parser.add_argument("cookies_unused")
    args = parser.parse_args()
    (url, cookies) = (args.url, args.cookies_unused)
    response = requests.get(url, headers=HEADERS)
    data = response.content
    soup = bs4.BeautifulSoup(data, parser="lxml", features="lxml")

    title = extract_title(soup)
    favicon_candidates = extract_favicon(soup, url)

    favicon_data = None
    favicon_mime = None
    for candidate in favicon_candidates:
        fav_response = requests.get(candidate, headers=HEADERS)
        if fav_response.status_code < 400:
            favicon_data = fav_response.content
            favicon_mime = magic.from_buffer(favicon_data, mime=True)
            if favicon_mime in MIMEMAP:
                break
            else:
                favicon_data = None
                favicon_mime = None

    #print("title: " + title)
    #print("favicon_mime: " + ("none" if favicon_mime is None else favicon_mime))
    #print("favicon_data length: " + ("none" if favicon_data is None else str(len(favicon_data))))

    if favicon_mime is None:
        favicon_filename = None
    else:
        favicon_filename = MIMEMAP[favicon_mime]

    data_dict = {
        "title": title,
        "favicon_filename": favicon_filename,
    }
    data_json = json.dumps(data_dict)

    memfs = fs.memoryfs.MemoryFS()
    bin = memfs.openbin("/tarbin", "w")
    tar = fs.tarfs.TarFS(bin, write=True, compression="gz")
    tar.open("/metadata.json", "w").write(data_json)
    if favicon_data is not None:
        tar.open("/" + favicon_filename, "wb").write(favicon_data)
    tar.write_tar()
    tarball = memfs.readbytes("/tarbin")
    sys.stdout.buffer.write(tarball)
    sys.stdout.flush()

if __name__ == "__main__":
    main()
