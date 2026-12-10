# Body Decoded character library: the anatomy guy (owner, made with Gemini, 2026-12-11)

One character, black-and-white anime anatomy ink style, dark green shorts, dark navy background.
Use with visual style `anime_anatomy`. In a plan, `char_refs` can point one character at one picture
or at several by angle: {"default": ..., "back": ..., "lineup": ...}.

| file | what it shows | use it for |
|---|---|---|
| sheet.png | trained build, front + side + back in one picture | `lineup` (scenes that show him three times) |
| front.png / side.png / back.png | crops of sheet.png, one view each | `back` (back-view scenes), single-view scenes |
| trained.png | trained build, front, one figure | `default` for the trained character, "Day 30" / "after" |
| average.png | everyday build, a little soft belly | average starting point, "before" |
| skinny.png | thin beginner build | skinny starting point, "Day 1" |

Ideas: a 30-day video can use two characters (e.g. `day1` = skinny.png or average.png, `day30` = trained.png),
each with its own reference picture. Add new pictures here with a line in this table; never delete old ones.
