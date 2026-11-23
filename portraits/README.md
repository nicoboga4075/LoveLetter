# Character pictures

The game ships with a picture for every card: details of public-domain Renaissance and Baroque paintings, listed with their sources in [CREDITS.md](CREDITS.md). To use your own picture for a card, replace its file, or put an image file named after the card in this folder:

| Card | File name (without the extension) |
| --- | --- |
| Assassin | `assassin` |
| Baron | `baron` |
| Baroness | `baroness` |
| Bishop | `bishop` |
| Cardinal | `cardinal` |
| Chancellor | `chancellor` |
| Constable | `constable` |
| Count | `count` |
| Countess | `countess` |
| Dowager Queen | `dowager_queen` |
| Guard | `guard` |
| Handmaid | `handmaid` |
| Jester | `jester` |
| King | `king` |
| Priest | `priest` |
| Prince | `prince` |
| Princess | `princess` |
| Spy | `spy` |
| Sycophant | `sycophant` |

- When several files exist for a card, the first of `.png`, `.gif`, `.jpg`, `.jpeg`, `.webp` wins.
- Formats: PNG and GIF always work. JPEG and WebP need [Pillow](https://pypi.org/project/pillow/) (`pip install pillow`), which also gives a smoother resize.
- Any size or shape: the picture is cropped to the middle, a little above the center, where a face usually is.
- The emblem moves to the top right corner of the card, next to the value. A card without a picture, or with a file that cannot be read, keeps the usual layout.
- Pictures are read when the game starts and again on "Restart".
- Only the shipped pictures are tracked by git; any other image file in this folder is ignored (`.gitignore`). If you replace a shipped picture with one you do not have the right to share, do not commit it.
