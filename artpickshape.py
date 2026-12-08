# -*- coding: utf-8 -*-
"""0.3.136: Choose art warns when a picture has the wrong shape for the art type (the user, 2026-12-08: "choose art
modal should warn when the aspect ratio for a chosen artwork is incorrect for the artwork type").

While the art picker (FileBrowser over an information page, skin 0.56.60) is open, a short-lived thread follows the
focused picture of list 450 and measures it: Kodi's texture cache first (the list has already drawn it), else the
start of the file (artshape.image_size; the box has no Pillow). It keeps in Window(Home):
  aeon.artbad   1 when the picture's shape is wrong for the type (aeon.arttypeid), else empty
  aeon.artshape the picture's shape, e.g. 16:9 (also when it fits)
  aeon.artwant  the shape the type should have, e.g. 2:3
Types without a rule (clear logo, clear art, character art) never warn; neither does a picture whose size is unknown."""
import threading

import xbmc
import xbmcgui
import xbmcvfs

import artguard
from resources.lib import artshape

OPEN = ('Window.IsVisible(filebrowser) + Window.IsVisible(movieinformation) + '
        '!String.IsEmpty(Window(Home).Property(aeon.arttypeid))')
PROPS = ('aeon.artbad', 'aeon.artshape', 'aeon.artwant')


def file_size(path):
    """(width, height) read from the start of the file, or None."""
    handle = None
    try:
        handle = xbmcvfs.File(path)
        data = b''
        for upto in (65536, 524288):
            chunk = bytes(handle.readBytes(upto - len(data)))
            data += chunk
            size = artshape.image_size(data)
            if size or len(data) < upto:
                return size
        return None
    except Exception:
        return None
    finally:
        if handle is not None:
            handle.close()


class ArtPickShape(object):
    def __init__(self):
        self.thread = None
        self.sizes = {}

    def tick(self):
        if self.thread is not None and self.thread.is_alive():
            return
        if xbmc.getCondVisibility(OPEN):
            self.thread = threading.Thread(target=self.follow, name='aeon-artpickshape')
            self.thread.start()

    def size(self, icon):
        path = artshape.unwrap(icon)
        if path not in self.sizes:
            got = None
            try:
                got = artguard.cached_size(path)
            except Exception:
                got = None
            self.sizes[path] = got or file_size(path)
        return self.sizes[path]

    def follow(self):
        home = xbmcgui.Window(10000)
        monitor = xbmc.Monitor()
        last = None
        try:
            while xbmc.getCondVisibility(OPEN):
                kind = home.getProperty('aeon.arttypeid')
                icon = xbmc.getInfoLabel('Container(450).ListItem.Icon')
                folder = xbmc.getCondVisibility('Container(450).ListItem.IsFolder')
                key = (kind, icon, folder)
                if key != last:
                    last = key
                    shape = want = bad = ''
                    rule = artshape.pick_rule(kind)
                    if icon and not folder:
                        size = self.size(icon)
                        if size and size[0] and size[1]:
                            shape = artshape.ratio_name(*size)
                            if rule and not artshape.pick_fits(kind, *size):
                                bad, want = '1', artshape.WANT.get(rule, '')
                    home.setProperty('aeon.artshape', shape)
                    home.setProperty('aeon.artwant', want)
                    home.setProperty('aeon.artbad', bad)
                if monitor.waitForAbort(0.1):
                    return
        finally:
            for p in PROPS:
                home.clearProperty(p)
