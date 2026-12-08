# -*- coding: utf-8 -*-
"""Skin settings > Sounds (helper 0.3.139, skin 0.57.5; the user, 2026-12-08: "create all the sounds and let user
choose which ones user wants in a new Sounds category in the Aeon Fuse settings. default Glass - also an option to use
Kodi's default of course").

Kodi 22 takes interface sounds only from sounds add-ons; the five Aeon Fuse sets are resource.uisounds.aeonfuse.<set>
(the skin imports them), Kodi's own is resource.uisounds.kodi. The skin's rows read skin strings that this module
keeps in step with Kodi's settings (resources/lib/soundsets.py):
  RunScript(script.aeon.helper,sounds,set,<name>)   Sound set ('' Glass, felt, droplet, marimba, tick, kodi)
  RunScript(script.aeon.helper,sounds,mode,<name>)  Play GUI sounds ('' not while playing, always, never)
  RunScript(script.aeon.helper,sounds,vol,<n>)      Volume ('' 100 %, 80, 60, 40, 20)
  RunScript(script.aeon.helper,sounds,sync)         read Kodi's settings into the strings (service start, category)
  RunScript(script.aeon.helper,sounds,reset)        Glass, not while playing, 100 % (resetcat.py calls reset())
The first sync ever (Skin.HasSetting(aeon.snd.init) not set) makes Glass the set when Kodi still has its own default."""
import json

import xbmc
import xbmcgui

from resources.lib import soundsets as ss

SOUNDSKIN, GUIMODE, GUIVOL = 'lookandfeel.soundskin', 'audiooutput.guisoundmode', 'audiooutput.guisoundvolume'
S_NOT_INSTALLED, S_SOUNDS = 32893, 32883


def _log(msg):
    xbmc.log('[script.aeon.helper] sounds: %s' % msg, xbmc.LOGINFO)


def rpc(method, params):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    if 'error' in reply:
        _log('%s %s: %s' % (method, params, reply['error']))
    return reply


def get(setting):
    return (rpc('Settings.GetSettingValue', {'setting': setting}).get('result') or {}).get('value')


def put(setting, value):
    if get(setting) == value:
        return True
    return rpc('Settings.SetSettingValue', {'setting': setting, 'value': value}).get('result') is True


def ready(addon):
    """True when the sounds add-on is installed; a disabled one is enabled first"""
    reply = rpc('Addons.GetAddonDetails', {'addonid': addon, 'properties': ['enabled']})
    details = (reply.get('result') or {}).get('addon')
    if not details:
        return False
    if not details.get('enabled'):
        rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': True})
    return True


def sync():
    skin = get(SOUNDSKIN)
    if not xbmc.getCondVisibility('Skin.HasSetting(%s)' % ss.INIT):
        target = ss.first_default(skin)
        if target and ready(target) and put(SOUNDSKIN, target):
            _log('first start: %s' % target)
            skin = target
        xbmc.executebuiltin('Skin.SetBool(%s)' % ss.INIT)
    values = ss.mirror(skin, get(GUIMODE), get(GUIVOL))
    for call in ss.builtins(values):
        xbmc.executebuiltin(call)
    return values


def _skin_text(sid):
    import xbmcaddon
    return xbmcaddon.Addon('skin.aeon.fuse').getLocalizedString(sid)


def set_set(name):
    addon = ss.addon_id(name)
    if not ready(addon):
        xbmcgui.Dialog().notification(_skin_text(S_SOUNDS), _skin_text(S_NOT_INSTALLED) % addon,
                                      xbmcgui.NOTIFICATION_WARNING, 4000)
        sync()
        return
    if get(GUIMODE) == 0:                 # choosing a set turns the sounds back on
        put(GUIMODE, ss.mode_value(''))
    put(SOUNDSKIN, addon)
    sync()


def reset(names):
    """Reset this category: the given mirror strings back to their defaults, in Kodi too (Glass, not while playing,
    100 %); the strings themselves are written again by sync"""
    if ss.SET in names and ready(ss.addon_id('')):
        put(SOUNDSKIN, ss.addon_id(''))
    if ss.MODE in names:
        put(GUIMODE, ss.mode_value(''))
    if ss.VOL in names:
        put(GUIVOL, 100)
    sync()


def run(argv):
    what = argv[0] if argv else 'sync'
    value = argv[1] if len(argv) > 1 else ''
    if what == 'set':
        set_set(value)
    elif what == 'mode':
        put(GUIMODE, ss.mode_value(value))
        sync()
    elif what == 'vol':
        put(GUIVOL, ss.vol_value(value or 100))
        sync()
    elif what == 'reset':
        reset([ss.SET, ss.MODE, ss.VOL])
    else:
        sync()
