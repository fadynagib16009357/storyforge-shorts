# Body Decoded character library: the orange mascot (owner, made with fal.ai nano-banana, 2026-12-17)

One character: bald orange skin, dark navy visor with two white dots, black heartbeat line on the chest, navy shorts,
flat cartoon style, thick outlines, plain dark navy background. Use with visual style `mascot`. Two builds:
`skinny` (ids in profiles.MASCOT_CHARACTERS) and `muscular`. Landscape pictures (1344x768) fit the long video as they
are; portrait ones (768x1344) are fitted in the middle of the 16:9 frame.

In a plan a scene shows a picture as drawn with `"image_file": "assets/characters/mascot/<file>"`. If the pose you
need is not listed, use a NEW descriptive `.jpg` name in this folder plus `"new_image": "what to draw"` on that
scene: the app draws it by itself while making the video (fal.ai, about $0.04, at most $2 a video), adds it to
this table and keeps it, so every later video can reuse it. If it cannot be drawn, the closest picture here is used.

## 3D pictures (2026-12-19): DO NOT USE unless the owner asks

Owner 2026-12-20: no more videos in this look (too expensive, he does not like it). Kept here because they are paid
for. For every video use the flat pictures in the tables further down.

| file | what it shows | use for |
|---|---|---|
| muscular-3d-rooftop-confident.jpg | muscular, hands on hips, city rooftop at sunset, full body | result, confidence, ending |
| skinny-3d-confused-burger-or-salad.jpg | skinny, scratching his head between a big burger and a small salad, bright kitchen | food choices, confusion |
| skinny-3d-excited-jump.jpg | slim and fitter, jumping for joy in a living room, upper arms lit green | progress, good news |
| skinny-3d-frustrated-scale.jpg | skinny, sitting on a bathtub holding his head, scale on the floor | frustration with weight |
| skinny-3d-surprised-scale.jpg | skinny, jumping back from a scale in a bright bathroom, shocked | surprise, hook |
| anatomy-3d-arm-slice-soft.jpg | slice through an upper arm: thicker fat ring around the muscle (made from a Gray's Anatomy plate), empty left side | less muscle, more fat; simplified |
| anatomy-3d-arm-slice-strong.jpg | the same arm slice with more muscle and a thin fat ring (made from a Gray's Anatomy plate), empty left side | more muscle, less fat; simplified |
| anatomy-3d-torso-belly-fat.jpg | front of the torso with muscles and a glowing yellow belly area, empty left side | belly fat; simplified, not exact anatomy |
| skinny-3d-pinching-arm.jpg | skinny, pinching his own upper arm, dark bedroom | skinny arms, self-check |
| skinny-3d-awake-phone.jpg | skinny, in bed at night looking at a phone | bad sleep |
| skinny-3d-backpack-lift.jpg | skinny, bent over lifting a backpack full of books at home, thighs lit green | home weight; not a form demonstration |
| skinny-3d-building-brick-arm.jpg | skinny in a yellow helmet, building a giant arm out of bricks | muscle is built from protein and training |
| skinny-3d-chair-squat.jpg | skinny, sitting back onto a chair, arms forward, side view | chair / box squat |
| skinny-3d-crunch.jpg | skinny, crunch on the floor, belly lit red, side view | crunches, abs myths |
| skinny-3d-dumbbell-curl.jpg | slim, dumbbell curl, upper arms lit green, front view, waist up | biceps curl |
| skinny-3d-doctor-visit.jpg | skinny on an exam chair, a mascot doctor with a clipboard | see a doctor, study, evidence |
| muscular-3d-arms-crossed.jpg | muscular, arms crossed, smiling, dark gym, waist up | ending, confidence |
| muscular-3d-explaining.jpg | muscular, open hands, explaining, empty left side | explaining, text on the left |
| skinny-3d-good-meal.jpg | slim, eating chicken, rice and vegetables at a table | eating enough, protein |
| anatomy-3d-hand-dumbbell-grip.jpg | close-up: a hand gripping a dumbbell on the floor | grip, start of a lift |
| scene-3d-gym-empty.jpg | empty dark gym with orange and green lights, nobody in it | background for text |
| skinny-3d-treadmill-heart.jpg | skinny, running on a treadmill, heart lit green, side view | cardio, heart |
| anatomy-3d-heels-lifting.jpg | close-up: heels coming off the floor in a squat, red glow under the feet | squat MISTAKE: heels lift |
| muscular-3d-standing.jpg | muscular, standing, dark gym, front view, full body | strong body, intro |
| skinny-3d-hip-hinge.jpg | slim, dumbbell hip hinge, hips back, back of the thigh lit green, side view | Romanian deadlift / hip hinge |
| skinny-3d-mirror-sad.jpg | skinny with a soft belly, sad in front of a tall mirror | body image, hook |
| anatomy-3d-muscle-fibres-active.jpg | close-up of muscle fibres with a green signal running through | muscle working; simplified |
| muscular-3d-pointing.jpg | muscular, pointing at the viewer, waist up | call to action, "you" |
| scene-3d-protein-foods.jpg | eggs, chicken, salmon, beans and yogurt on a dark table, nobody in it | protein foods |
| skinny-3d-bench-pushup.jpg | skinny, push-up with the hands on a bench, side view | incline push-up |
| skinny-3d-pushup-lower-back-red.jpg | skinny, top of a push-up, lower back lit red | lower back strain in a push-up (the hips do not clearly sag) |
| skinny-3d-pushup.jpg | skinny, top of a push-up, chest lit green, side view | push-up |
| skinny-3d-dumbbell-row.jpg | slim, bent-over dumbbell row, back and shoulder lit green | dumbbell row |
| skinny-3d-running-night.jpg | skinny, running on a wet city street at night, full body | running, cardio |
| anatomy-3d-feet-on-scale.jpg | close-up: two feet stepping onto a scale | weight, scale |
| skinny-3d-scale-shrug.jpg | skinny with a soft belly, shrugging on a scale | the scale does not tell the whole story |
| muscular-3d-shirt-fits.jpg | stronger build in a fitted white T-shirt, looking down, smiling | clothes fit better |
| skinny-3d-tiny-salad.jpg | skinny, sad at a table with one lettuce leaf on a plate | eating too little |
| skinny-3d-thinking.jpg | skinny with a soft belly, hand on the chin, empty left side | question, hook |
| skinny-3d-tired-bench.jpg | skinny, sitting tired on a gym bench, dumbbell on the floor | tired, recovery, giving up |
| skinny-muscular-3d-two-scales.jpg | skinny and muscular side by side, each on a scale | same weight, different body |
| skinny-3d-walking-park.jpg | slim, walking in a sunny park, arms lightly lit green | walking, daily steps |
| skinny-3d-walking-night.jpg | slim, walking on a forest path at night | walking, evening walk |

## Moving clips (long videos only)

Silent 16:9 animations, 16 s, in `clips/`. On a long-video scene add `"clip": "assets/characters/mascot/clips/<file>"` next to the
usual `"image_file"` (the still is the fallback). Scenes without a clip are unchanged; Shorts use stills.

| clip | what it shows |
|---|---|
| shoulder-three-parts.mp4 | close-up, the 3 shoulder parts light up one by one, with labels |
| shoulder-zoom.mp4 | zoom into the shoulder muscle, label DELTOID |
| shoulder-front.mp4 | arm lifts forward, front part lit |
| shoulder-side.mp4 | arms lift out, side part lit |
| shoulder-rear.mp4 | arm pulls back, rear part lit |
| shoulder-back-view.mp4 | from behind, rear part glows, YOU CAN'T SEE IT |
| bench-bars.mp4 | bars: shoulder activity in the bench press (Campos 2020) |
| move1-overhead-press.mp4 | MOVE 1 overhead press |
| move2-side-raise.mp4 | MOVE 2 side raise |
| side-raise-wrong-right.mp4 | split screen: swinging vs controlled side raise |
| move3-wide-row.mp4 | MOVE 3 wide row from behind |
| move4-pull-apart.mp4 | MOVE 4 band pull-apart from behind (28 s) |
| teaser-number-three.mp4 | NUMBER 3 with a mystery silhouette and a question mark |
| sf-hook.mp4 | SKINNY ARMS / SOFT BELLY with arrows |
| sf-diet-trap.mp4 | eat less + more cardio = smaller, same shape |
| sf-same-weight.mp4 | two bodies, same weight |
| sf-inside-arm.mp4 | inside an arm: small muscle, thick fat |
| sf-diet-vs-lift.mp4 | what you lose: diet only vs diet + lifting (simplified) |
| sf-fix-lift.mp4 | FIX 1 build muscle, body changes |
| sf-move-squat.mp4 | MOVE 1 goblet squat |
| sf-move-pushup.mp4 | MOVE 2 push-up |
| sf-move-row.mp4 | MOVE 3 dumbbell row |
| sf-move-hinge.mp4 | MOVE 4 hip hinge |
| sf-crunch-wrong-right.mp4 | only crunches vs whole body |
| sf-fix-protein.mp4 | FIX 2 protein at every meal |
| sf-fix-sleep.mp4 | FIX 4 sleep, Nedeltcheva 2010 bars |
| sf-track.mp4 | three things to watch instead of the scale |
| sf-plan.mp4 | the 4-step plan card |
| sf-morph.mp4 | soft body turns muscular, same weight |
| recap-card.mp4 | the 4 shoulder moves on one card |

## Pictures

| file | what it shows | use it for |
|---|---|---|
| skinny-on-scale.jpg | skinny build standing on a scale, front, portrait | weigh-in / day 1 / starting point |
| skinny-thinking.jpg | skinny build, hand on chin, thinking, portrait | question / doubt scenes |
| skinny-pushup-from-above.jpg | skinny build, push-up seen from above, portrait | top-view push-up |
| skinny-pushup-front-wide.jpg | skinny build, push-up seen from the front, portrait | front-view push-up |
| skinny-pushup-struggle.jpg | skinny build, push-up with shaking arms and sweat, side view | struggling / failure / "can't do ten" |
| skinny-pushup-top-a.jpg, skinny-pushup-top-b.jpg, skinny-pushup-top-c.jpg | skinny build, top of a strict push-up, side view | good form, top position |
| skinny-pushup-bottom.jpg | skinny build, bottom of a push-up, chest just above the floor, side view | good form, bottom position |
| skinny-pushup-half-rep-wrong.jpg | push-up half rep with a red X | mistake: half reps |
| skinny-pushup-sagging-hips-wrong.jpg | push-up with sagging hips and a red X | mistake: sagging hips |
| skinny-pushup-flared-elbows-wrong.jpg | push-up from above, elbows flared like a T, red X | mistake: flared elbows |
| skinny-wall-pushup.jpg | wall push-up, side view | level 1 / easiest |
| skinny-incline-pushup-bench.jpg | incline push-up, hands on a bench, side view | level 1 / easier push-up |
| skinny-knee-pushup.jpg | knee push-up, side view | level 2 / easier push-up |
| skinny-negative-pushup.jpg | slow negative push-up with a down arrow, side view | slow lowering / negatives |
| skinny-resting-water-stopwatch.jpg | sitting, water bottle, stopwatch | rest between sets |
| skinny-eating-meal.jpg | at a table with chicken, eggs, rice, vegetables | food / protein |
| skinny-sleeping.jpg | asleep in a bed | sleep / recovery |
| muscular-standing.jpg | muscular build standing, hands on hips, front, portrait | "after" / goal / strong |
| muscular-pointing.jpg | muscular build pointing at the viewer, portrait | call to action / subscribe |
| muscular-flexing-red.jpg | muscular build flexing both arms on a red burst, portrait | big result / hook |
| muscular-thinking-closeup.jpg | muscular build, close-up, hand on chin, portrait | question / explanation |
| muscular-on-scale.jpg | muscular build standing on a scale, portrait | weight / body weight scenes |
| muscular-pushup-front.jpg | muscular build, push-up seen from the front, portrait | push-up, strong build |
| muscular-pushup-from-above.jpg | muscular build, push-up seen from above, portrait | push-up, top view |

| muscular-shoulder-three-parts.jpg | muscular build, shoulder close-up from the side: rear part pink, side part green, front part blue (drawn with code, simpler lines) | explain the 3 parts of the shoulder |
| muscular-shoulder-front-raise.jpg | muscular build, side view, arm raised forward, front shoulder part blue (drawn with code, simpler lines) | front part / front raise |
| muscular-shoulder-side-raise.jpg | muscular build, front view, both arms raised out, side shoulder part green (drawn with code, simpler lines) | side part / side raise |
| muscular-shoulder-rear-row.jpg | muscular build, side view, elbow pulled back, rear shoulder part pink (drawn with code, simpler lines) | rear part / row |
| muscular-shoulders-front-view.jpg | muscular build, front view, arms down, front shoulder part blue, side part green (drawn with code, simpler lines) | whole shoulder / recap |

| muscular-flexing-red-wide.jpg | muscular build flexing on a red burst, 16:9, empty left side | thumbnail: `"thumbnail": {"image_file": ...}` with text on the left |

| muscular-number-three-teaser.jpg | black silhouette with a big question mark, text NUMBER 3 / Almost nobody does it right, 16:9 | teasing move 3 in an intro |

| skinny-soft-belly.jpg | thin arms and a soft belly, front, portrait (drawn with code) | body shape, muscle and food topics |
| muscular-recomp-after.jpg | same mascot with muscle, front, portrait (drawn with code) | body shape, muscle and food topics |
| skinny-same-weight-split.jpg | split: soft body vs muscular body, portrait (drawn with code) | body shape, muscle and food topics |
| skinny-arm-slice-low-muscle.jpg | slice through an arm: small muscle (red), thick fat (yellow) (drawn with code) | body shape, muscle and food topics |
| muscular-arm-slice-more-muscle.jpg | slice through an arm: big muscle, thin fat (drawn with code) | body shape, muscle and food topics |
| skinny-protein-plates.jpg | three plates: eggs, chicken, beans and rice (drawn with code) | body shape, muscle and food topics |
| skinny-goblet-squat.jpg | bottom of a goblet squat, thighs lit (drawn with code) | body shape, muscle and food topics |
| skinny-dumbbell-row.jpg | top of a bent-over dumbbell row (drawn with code) | body shape, muscle and food topics |
| skinny-hip-hinge.jpg | bottom of a dumbbell hip hinge, hamstrings lit (drawn with code) | body shape, muscle and food topics |
| skinny-before-after-wide.jpg | before and after side by side, 16:9, empty left side (thumbnail) (drawn with code) | body shape, muscle and food topics |

<!-- new pictures are added below by storyforge/mascot.py -->
| two-mascots-couch-vs-squat.jpg | two skinny mascots side by side: the left one slumped on a plain couch looking stressed with a small dark storm cloud ab | made automatically, 2026-12-23 |
| skinny-brain-glowing.jpg | skinny build standing in profile, his brain drawn glowing bright green inside his head, small sparkles around the head,  | made automatically, 2026-12-23 |
| brain-green-sprouts.jpg | a simple cartoon brain in the same flat orange mascot art style, small green plant sprouts growing on top of it, soft gl | made automatically, 2026-12-23 |
| skinny-stressed-desk-cloud.jpg | skinny build sitting at a plain desk holding his head in both hands, a small dark storm cloud above him, side view, no t | made automatically, 2026-12-23 |
| skinny-calm-after-workout.jpg | skinny build sitting cross-legged on the floor after a workout, eyes closed, calm smile, relaxed shoulders, a towel arou | made automatically, 2026-12-23 |
| muscular-walking-brain-glow.jpg | very muscular build walking briskly, his brain drawn glowing bright green inside his head, side view, no text | made automatically, 2026-12-23 |

| two-mascots-one-year-later.jpg | two mascots standing side by side, front view: the left one now very muscular and proud, the right one still skinny and  | made automatically, 2026-12-23 |
| skinny-same-dumbbell-bored.jpg | skinny build curling the same small light dumbbell with a bored face, a few cobwebs on the dumbbell, side view, no text  | made automatically, 2026-12-23 |
| skinny-half-squat-wrong.jpg | skinny build doing a very shallow quarter squat, knees barely bent, a big red X next to him, side view, no text | made automatically, 2026-12-23 |
| skinny-notebook-writing.jpg | skinny build sitting on a gym bench writing in a small plain notebook with a pencil, focused, side view, the page shows  | made automatically, 2026-12-23 |

| two-mascots-same-workout.jpg | two mascots side by side doing the same push-up on the floor, the left one muscular and confident, the right one skinny, | made automatically, 2026-12-22 |

| mascot-repair-crew-arm.jpg | the skinny build asleep in bed, his upper arm muscle glowing green, three tiny mascots in yellow hard hats repairing the | made automatically, 2026-12-22 |
| skinny-awake-in-bed-night.jpg | skinny build lying in bed at night wide awake, staring at the ceiling, tired eyes, dark bedroom, side view, no text | made automatically, 2026-12-22 |
| skinny-massage-table.jpg | skinny build lying face down on a plain massage table, relaxed, a muscular mascot massaging his calf, side view, no text | made automatically, 2026-12-22 |
| skinny-foam-roller.jpg | skinny build rolling the back of his thigh on a plain foam roller on the floor, hands on the floor behind him, side view | made automatically, 2026-12-22 |
| skinny-ice-bath.jpg | skinny build sitting in a plain tub of ice water up to the chest, ice cubes floating, shivering, side view, no text | made automatically, 2026-12-22 |

| skinny-mirror-flexing.jpg | skinny build standing in front of a simple mirror flexing one arm and looking at his chest and shoulders, side view, no  | made automatically, 2026-12-18 |
| skinny-pike-pushup.jpg | pike push-up, hips high, side view, front shoulder part blue (drawn with code; the first fal picture showed a normal push-up) | overhead press at home |
| skinny-water-bottles.jpg | skinny build standing, holding one plain water bottle in each hand at his sides, front view, no labels on the bottles | made automatically, 2026-12-18 |
| skinny-slouched-desk.jpg | skinny build sitting at a plain desk with rounded shoulders, looking at a laptop, side view, no text on the screen | made automatically, 2026-12-18 |

| muscular-prison-cell-standing.jpg | very muscular build standing with arms crossed inside a small plain prison cell, simple vertical bars in front, front vi | made automatically, 2026-12-18 |
| skinny-small-bedroom.jpg | skinny build standing in a small empty bedroom looking at the free floor space, hands on hips, determined, front view | made automatically, 2026-12-18 |
| skinny-deck-of-cards.jpg | skinny build sitting on the floor holding one playing card, a small face-down stack of cards beside him, card shows only | made automatically, 2026-12-18 |
| skinny-prison-cell-bunk.jpg | skinny build sitting on a simple metal bunk bed inside a small plain prison cell, bored, side view | made automatically, 2026-12-18 |
| skinny-empty-weight-rack.jpg | skinny build shrugging with open palms next to a completely empty weight rack, confused face, front view | made automatically, 2026-12-18 |
| muscular-prison-cell-pushup.jpg | very muscular build doing a strict push-up on the floor of a small plain prison cell, bars behind, side view | made automatically, 2026-12-18 |
| skinny-feet-elevated-pushup.jpg | skinny build, push-up with both feet on a bench and hands on the floor, side view | harder push-up (corrected 2026-12-18) |
| muscular-squat.jpg | very muscular build at the bottom of a deep bodyweight squat, arms forward, side view | made automatically, 2026-12-18 |
| skinny-reverse-lunge.jpg | skinny build doing a reverse lunge, back knee close to the floor, torso upright, side view | made automatically, 2026-12-18 |
| skinny-split-squat.jpg | WRONG POSE, do not use: he kneels on the bench (not a split squat) | use skinny-reverse-lunge.jpg instead |
| skinny-mountain-climber.jpg | skinny build doing a mountain climber, hands on the floor, one knee driven to the chest, side view | made automatically, 2026-12-18 |
| skinny-hanging-bar.jpg | skinny build hanging from a simple straight pull-up bar with straight arms, front view | made automatically, 2026-12-18 |
| muscular-pullup-bar.jpg | very muscular build doing a pull-up on a simple straight bar, chin above the bar, front view | made automatically, 2026-12-18 |
| skinny-couch-phone.jpg | skinny build slumped on a couch staring at a phone, lazy posture, side view | made automatically, 2026-12-18 |
| skinny-calendar-checkmarks.jpg | skinny build pointing at a wall calendar with plain empty squares and red check marks, no numbers, no letters | made automatically, 2026-12-18 |

| skinny-gasping-hands-on-knees.jpg | skinny build bent over with hands on knees, out of breath, sweat drops flying, tired face, side view | made automatically, 2026-12-18 |
| skinny-stop-hand-worried.jpg | skinny build with one hand on the chest and the other hand raised in a stop gesture, worried face, front view | made automatically, 2026-12-18 |
| skinny-jogging-easy.jpg | skinny build jogging at an easy relaxed pace, side view, calm smile | made automatically, 2026-12-18 |
| skinny-heart-rate-watch.jpg | skinny build looking at a smartwatch on the wrist after exercise, small heart symbol above the watch, no numbers, no tex | made automatically, 2026-12-18 |
| muscular-jogging.jpg | very muscular build jogging steadily, side view, relaxed | made automatically, 2026-12-18 |
| skinny-brisk-walking.jpg | skinny build walking briskly, arms swinging, side view, confident stride | made automatically, 2026-12-18 |
| skinny-bodyweight-squat.jpg | skinny build doing a bodyweight squat, arms forward, side view | made automatically, 2026-12-18 |
| skinny-jogging-talking.jpg | skinny build jogging easily with mouth open as if chatting, relaxed, side view, no speech bubble, no text | made automatically, 2026-12-18 |
| skinny-cycling.jpg | skinny build riding a bicycle, side view, no text on the bike | made automatically, 2026-12-18 |
| skinny-stairs-climbing.jpg | skinny build climbing a flight of stairs, side view | made automatically, 2026-12-18 |
| skinny-sprinting.jpg | skinny build sprinting hard, leaning forward, speed lines behind, side view | made automatically, 2026-12-18 |
| skinny-plank.jpg | skinny build holding a plank on the forearms, straight line, side view | made automatically, 2026-12-18 |
| skinny-drinking-water.jpg | skinny build drinking from a water bottle after exercise, side view | made automatically, 2026-12-18 |

