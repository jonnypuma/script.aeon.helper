# -*- coding: utf-8 -*-
"""Skin settings > Sounds (helper 0.3.139, skin 0.57.5), the part without Kodi imports.

Kodi plays interface sounds from one kodi.resource.uisounds add-on (lookandfeel.soundskin), when
audiooutput.guisoundmode allows (1 not while playing, 2 always, 0 never) and at audiooutput.guisoundvolume per cent.
The skin's rows read three skin strings that the helper keeps in step with those settings; an empty string is the
default (Glass, not while playing, 100 %), so the changed-setting dots and Reset this category work as for any row:
  aeon.snd.set   '' Glass | felt | droplet | marimba | tick | kodi (Kodi's own) | none (no sounds add-on chosen in
                 Kodi) | other (another sounds add-on chosen in Kodi)
  aeon.snd.mode  '' | always | never
  aeon.snd.vol   '' | 80 | 60 | 40 | 20 | any other number set in Kodi"""

PREFIX = 'resource.uisounds.aeonfuse.'
KODI = 'resource.uisounds.kodi'
SETS = ['', 'felt', 'droplet', 'marimba', 'tick', 'kodi']          # the order of the row's options; '' = Glass
MODES = {'': 1, 'always': 2, 'never': 0}
VOLUMES = ['20', '40', '60', '80', '']                             # '' = 100 %
SET, MODE, VOL, INIT = 'aeon.snd.set', 'aeon.snd.mode', 'aeon.snd.vol', 'aeon.snd.init'


def addon_id(name):
    """the sounds add-on of a set name ('' = Glass)"""
    if name == 'kodi':
        return KODI
    return PREFIX + (name or 'glass')


def name_of(addon):
    """the set name the skin shows for Kodi's lookandfeel.soundskin value"""
    if not addon:
        return 'none'
    if addon == KODI:
        return 'kodi'
    if addon.startswith(PREFIX):
        key = addon[len(PREFIX):]
        if key == 'glass':
            return ''
        if key in SETS:
            return key
    return 'other'


def mode_value(name):
    return MODES.get(name, 1)


def mode_name(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return ''
    for name, v in MODES.items():
        if v == value:
            return name
    return ''


def vol_value(name):
    try:
        return max(0, min(100, int(name)))
    except (TypeError, ValueError):
        return 100


def vol_name(value):
    v = vol_value(value)
    return '' if v == 100 else str(v)


def mirror(soundskin, mode, volume):
    """{skin string: value} for Kodi's three settings"""
    return {SET: name_of(soundskin), MODE: mode_name(mode), VOL: vol_name(volume)}


def first_default(soundskin):
    """the first time the helper sees the skin: Glass, when Kodi still has its own set (Kodi's default); any other
    choice (another set, none) stays"""
    return addon_id('') if soundskin == KODI else None


def builtins(values):
    """Skin.SetString / Skin.Reset calls that write the mirror strings"""
    out = []
    for key in (SET, MODE, VOL):
        v = values.get(key, '')
        out.append('Skin.SetString(%s,%s)' % (key, v) if v else 'Skin.Reset(%s)' % key)
    return out


def sfx(name, sound='click'):
    """a set's sound file for PlaySFX (Kodi's own set lives with Kodi, the Aeon Fuse sets with the user's add-ons)"""
    root = 'special://xbmc/addons/' if name == 'kodi' else 'special://home/addons/'
    return '%s%s/resources/%s.wav' % (root, addon_id(name), sound)
