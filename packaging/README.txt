AstroNatal
==========

AstroNatal shows the positions of the planets, the houses, the main
points, the aspects and a list of asteroids for a moment and place of
birth. Everything is computed on this
computer. Nothing is sent anywhere, and nothing you enter is saved unless
you download it yourself.


Starting
--------

1. Double-click Start.bat.
2. A black window opens. Leave it open while you use AstroNatal.
3. Your web browser opens the AstroNatal page.

If the browser does not open by itself, the black window shows an address
that starts with http://127.0.0.1. Copy it into your browser. Windows may
ask once whether you trust Start.bat; it only starts the program in this
folder.


Using
-----

- Enter the date, the time and the place of birth. Start typing the place
  and choose it from the list. Add a comma and a country to narrow the
  list down, for example "Lund, Sweden".
- The time is required. Without it nothing can be computed.
- On a night when the clocks were turned back, a time can occur twice.
  AstroNatal then asks which one you mean.
- Check the summary and click Confirm.
- The result has tabs: Positions, Houses, Aspects, Asteroids, Faktaark
  and Export. On the Export tab you can download the result as a web page,
  as text or as the fact sheet ("Faktaark (Markdown)", a .md file), or
  copy the text.
- Faktaark: a fact sheet in Swedish that applies fixed rules (R1-R15) to
  the chart and writes out every conclusion, factor by factor. The button
  on the tab copies it.
- Aspects: the angles between planets and points, with the orb (how far
  from exact) and whether the aspect is getting closer (Applying) or
  further apart (Separating).
- Asteroids: 196 rows in 14 groups. All the files they need are included
  in the data folder; nothing is downloaded. A row without a position
  says why: "not computed" means that there is no known asteroid for that
  name; "file missing" should not appear unless a file in the data folder
  was removed.
- "New chart" starts over. "Quit" stops AstroNatal.


Quitting
--------

Click Quit on the page, or close the black window. AstroNatal also stops
by itself after 15 minutes without use.


Privacy and safety
------------------

- AstroNatal only talks to your own browser on this computer. Other
  computers cannot reach it, and it never uses the internet.
- Each start uses a new secret address, so other web pages cannot use it.
- Nothing is written to disk except the files you download yourself.
- The program checks its own data files every time it starts and refuses
  to start if any of them has been changed.

The Python version inside this folder (3.11.9) no longer receives updates
from its makers. Because AstroNatal works only on this computer and never
connects to the internet, this does not put you at risk in normal use.


If something goes wrong
-----------------------

If the black window shows a line starting with "Note:", AstroNatal still
works; the note says which asteroid file is missing or could not be used.

If the black window says "AstroNatal could not start", the reason is shown
above that line. Do not change the files in the data folder; if they have
been changed, unpack the original folder again.


Sources and licences
--------------------

- Positions: Swiss Ephemeris by Astrodienst AG, via pyswisseph,
  including the ephemeris files in data\ephe, which come from
  Astrodienst AG. Licensed under the GNU Affero General Public License,
  version 3 (LICENSES\AGPL-3.0.txt). The
  complete source code of AstroNatal is in the folder app, readable as
  it is.
- Place data: GeoNames (www.geonames.org), licensed under Creative Commons
  Attribution 4.0 (LICENSES\GeoNames-CC-BY-4.0.txt).
- Time zones: the IANA time zone database, public domain, as packaged by
  Ubuntu (LICENSES\tzdata.txt).
- Python: Python Software Foundation licence (LICENSES\Python-LICENSE.txt).


Technical notes
---------------

- Started with python\python.exe -I (isolated mode); the module search
  path is fixed in python\python311._pth.
- The time zone catalogue in data\zoneinfo includes the history before
  1970, which the usual Python package for Windows lacks for Sweden,
  Norway and Denmark.
- Python 3.11 receives security fixes only as source code, and none after
  October 2027. Moving to a newer Python needs a pyswisseph build for that
  version; until then the folder stays on 3.11.9, the last version with a
  ready-made Windows package.
