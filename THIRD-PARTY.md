# Third-party parts

The MIT licence in [LICENSE](LICENSE) covers this script, its tools and its game data. These parts are other
people's work and keep their own terms.

## Menu font

`vertical_menus/fbfont.py` holds a 6x11 bitmap font taken from the built-in default font of Pillow, with the
capitals made taller. Pillow's licence:

```
The Python Imaging Library (PIL) is

    Copyright © 1997-2011 by Secret Labs AB
    Copyright © 1995-2011 by Fredrik Lundh and contributors

Pillow is the friendly PIL fork. It is

    Copyright © 2010 by Jeffrey 'Alex' Clark and contributors

Like PIL, Pillow is licensed under the open source MIT-CMU License:

By obtaining, using, and/or copying this software and/or its associated
documentation, you agree that you have read, understood, and will comply
with the following terms and conditions:

Permission to use, copy, modify and distribute this software and its
documentation for any purpose and without fee is hereby granted,
provided that the above copyright notice appears in all copies, and that
both that copyright notice and this permission notice appear in supporting
documentation, and that the name of Secret Labs AB or the author not be
used in advertising or publicity pertaining to distribution of the software
without specific, written prior permission.

SECRET LABS AB AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS
SOFTWARE, INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS.
IN NO EVENT SHALL SECRET LABS AB OR THE AUTHOR BE LIABLE FOR ANY SPECIAL,
INDIRECT OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE
OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
PERFORMANCE OF THIS SOFTWARE.
```

## Modified cores

Each modified core (`RT-*.rbf`) is a separate work under the licence of the core it is built from. The table in
[CORES.md](CORES.md) names the author, the repository, the commit and the licence for each one, and the
complete source is published with the cores pack. Where an author's repository states no licence, the table
says so, and the author keeps all rights.

## TATE Arcade

`MiSTer_kiosk` is a modified build of the MiSTer main program
([Main_MiSTer](https://github.com/MiSTer-devel/Main_MiSTer), GPL-3.0). It keeps MiSTer's menu closed, leaves a game
when Start is held, shows the game list, and TATE Arcade's own page while a game's ROMs are copied, leaves games unrotated on
an HDMI screen turned on its side, notes when the controls were last used, can keep a game silent, sets a game's volume, and can put a coin in when Start is
pressed. MiSTer's menu opens by itself when the list doesn't start or hangs. Its complete source, the changes
and a note on how to build it are in
[MiSTer-TATE-cores, Main_MiSTer](https://github.com/rtype-cpu/MiSTer-TATE-cores/tree/main/Main_MiSTer).

The font of the list, and of the box that `MiSTer_kiosk` shows while Start is held, is Press Start 2P by CodeMan38, under the SIL Open Font License 1.1. The licence is in
`vertical_menus/tate_arcade/FONT_LICENSE.txt`.

The preview pictures are screenshots from the
[libretro-thumbnails MAME collection](https://github.com/libretro-thumbnails/MAME), and for some games from its
[FBNeo](https://github.com/libretro-thumbnails/FBNeo_-_Arcade_Games) and
[Atomiswave](https://github.com/libretro-thumbnails/Atomiswave) collections. They are not part of this repository
or its releases: each MiSTer downloads the ones it shows from there.

For games those collections don't have, the pictures come from this project's own collection,
[MiSTer-TATE-pictures](https://github.com/rtype-cpu/MiSTer-TATE-pictures). They were taken in emulators and on a MiSTer.

The rights to all of them stay with the owners of the games.

## MRA files and saved settings

The files in `vertical_menus/mra` and `vertical_menus/fixes/files` are edited copies of MRA files from the
MiSTer distribution and from the core authors, and keep their authors' terms. The files in `vertical_menus/nvram`
and `vertical_menus/switches` are game and core settings. No ROM data is included.

## Game list data

Year, maker, category and the adult tag in `games.csv` come from the MRA files, MAME's game list, catver.ini and
the Arcade Organizer data.
