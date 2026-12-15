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
| skinny-back.jpg | skinny build, back view, one figure | back-view scenes for the skinny / "Day 1" character |
| skinny-side.jpg | skinny build, side view facing right, one figure | side-view scenes for the skinny / "Day 1" character |
| average-back.jpg | everyday build, back view, one figure | back-view scenes for the average / "before" character |
| average-side.jpg | everyday build, side view facing right, a little soft belly | side-view scenes for the average / "before" character |
| trained-back.jpg | trained build, back view, one figure | back-view scenes for the trained / "Day 30" character |
| trained-side.jpg | trained build, side view facing right, one figure | side-view scenes for the trained / "Day 30" character |
| trained-plank.jpg | trained build, forearm plank, side view | plank / core exercise scenes |
| trained-pushup.jpg | trained build, top of a push-up, side view | push-up scenes |
| trained-squat.jpg | trained build, bottom of a bodyweight squat, side view | squat / leg exercise scenes |
| trained-pullup.jpg | trained build, hanging from a pull-up bar, back view | pull-up / back exercise scenes |
| trained-lunge.jpg | trained build, bottom of a forward lunge, hands on hips, side view facing right | lunge / single-leg / leg-day scenes |
| average-tired.jpg | everyday build, bent over with hands on knees, out of breath, side view | tired / day 1 scenes |
| fit-jog.jpg | a bit leaner (not bulky), jogging easily, side view | cardio / later-days scenes |
| average-sleeping.jpg | everyday build, lying flat on his back asleep, eyes closed, side view | sleep / rest / recovery scenes |
| trained-hamstring-stretch.jpg | trained build, seated hamstring stretch, legs straight, reaching for toes, side view facing right | stretching / hamstring / flexibility scenes |
| trained-quad-stretch.jpg | trained build, standing quad stretch, holding one foot behind him, side view facing right | stretching / quad / warm-up and cool-down scenes |
| trained-balance.jpg | trained build, balancing on one leg with the other knee raised, front view | balance / single-leg / warm-up and injury-prevention scenes |
| average-sitting.jpg | everyday build, sitting upright on a plain chair, side view facing right | sitting / desk / sedentary scenes |
| trained-barbell-squat.jpg | trained build, bottom of a barbell back squat, bar on his upper back, side view facing right | barbell squat / free-weight leg scenes |
| trained-leg-press.jpg | trained build, seated on a plain leg press machine, side view facing right (landscape picture) | leg press / machine training scenes |
| trained-dumbbell-curl.jpg | trained build, standing mid biceps curl with plain dumbbells, front view | dumbbell / free-weight arm scenes |
| trained-overhead-extension.jpg | trained build, bottom of an overhead triceps extension, one plain dumbbell held behind his head with both hands, side view facing right | overhead triceps extension / triceps scenes |
| trained-calf-raise.jpg | trained build, bottom of a calf raise, balls of the feet on a low wooden step, heels dropped, side view facing right | calf raise / calves scenes |
| skinny-knee-pushup.jpg | skinny build, top of a knee push-up, side view facing right (landscape picture) | knee push-up / beginner push-up scenes |
| skinny-incline-pushup.jpg | skinny build, incline push-up against a plain wall, side view facing right (landscape picture) | wall / incline push-up / level zero scenes |
| trained-farmers-walk.jpg | trained build, walking tall mid-stride, one plain dumbbell in each hand at his sides (farmer's walk), side view facing right | farmer's walk / loaded carry scenes (side) |
| trained-farmers-walk-front.jpg | trained build, standing tall with one plain dumbbell in each hand at his sides (farmer's walk), front view | farmer's walk / grip / traps scenes (front) |
| trained-suitcase-carry.jpg | trained build, standing upright holding one plain dumbbell in his right hand only, left hand empty, torso straight, front view | suitcase carry / one-hand carry / obliques scenes |
| trained-suitcase-carry-wrong.jpg | trained build, one plain dumbbell in his right hand, WRONG form: upper body bent sideways toward the weight, right shoulder low, head tilted, left hand empty, front view | wrong-form carry scenes (leaning toward the weight) |
| average-farmers-walk.jpg | everyday build, walking tall mid-stride, one plain dumbbell in each hand at his sides, side view facing right | beginner farmer's walk / Day 1 carry scenes |
| grip-closeup.jpg | close-up of his right hand and forearm gripping the handle of a plain dumbbell, knuckles and forearm muscles drawn (not a full-body picture) | grip / forearm close-up scenes |

Ideas: a 30-day video can use two characters (e.g. `day1` = skinny.png or average.png, `day30` = trained.png),
each with its own reference picture. Add new pictures here with a line in this table; never delete old ones.

## Adding a picture with Gemini (owner 2026-12-12)
Missing a pose? Add a request to `state/library/requests.json`:
`{"id": "trained-lunge", "file": "assets/characters/anatomy-guy/trained-lunge.jpg", "reference": "assets/characters/anatomy-guy/trained-side.jpg",
"prompt": "...", "use_for": "lunge / single-leg scenes", "status": "pending", "requested": "YYYY-MM-DD"}`
and start the "Gemini library pictures" scheduled task. The prompt always follows this pattern (attach the reference):

> Draw the SAME character as in the attached picture, in exactly the same style: black-and-white anime anatomy ink
> drawing with soft grey shading, the same face, hair and body build, plain dark green athletic shorts, barefoot, on a
> plain dark navy-black background. Pose: <one simple still pose, e.g. the bottom of a forward lunge>, <side / front /
> back> view, full body, one figure only, centered, nothing cropped. No glow, no colour except the green shorts, no text,
> no letters, no logo, no watermark.

(The purple muscle glow is added by the app, so library pictures stay plain.)
