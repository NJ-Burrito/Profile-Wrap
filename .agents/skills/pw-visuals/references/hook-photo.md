# Hook photo: one picture, one glance

For a post whose point is a joke, a contradiction or a mistake everybody makes. A clean poster explains; this stops the thumb. Use slides
when the reader must learn steps, and a GIF when the change over time is the point.

Status: one owner's first post in this style scored 9 of 10 with that owner. Its effect on comments is **not measured yet**, so
treat it as a style to test against yours, and judge it by comments from strangers after 48 hours.

## The recipe

1. **Find the creature or object everybody already has a joke about.** "An AI forgets the rule" became a goldfish. If it needs the caption to be
   understood, choose again.
2. **One huge face looking into the lens**, about 60 percent of the frame, blank and innocent while something goes wrong behind it.
3. **Put the irony inside the picture.** The rule it broke is stuck beside its face, and its fin is already on the red button.
4. **Photo-real and absurd.** Wide lens, hard flash, three loud colours. Not flat vector, not a tidy brand-coloured layout.
5. **8 words at most**, title and note together. The title ends like a meme ("Your agent, two hours in").
6. **Your name or signature only.** No footer bar, no logo wall.
7. **A new creature, scene and palette every time.** Keep the recipe, never the character.

## Make it

1. Write the picture brief. Ask the image generator for: portrait 4:5; the scene; a **blank** note or sign, flat to the camera; the top 22 percent
   plain and dark for the title; no text, letters, numbers, logos or watermarks. Profile-Wrap has no image generator: use your own, and check its licence.
2. Copy `brand-kit/templates/hook-photo.html` to `drafts/<slug>/slides.html` and save the picture beside it as `photo.png`.
3. Write the title and the note as real text, then move the note's four values until every word sits inside the blank note.
4. In `meta.json`: `"format": "image"`, `"assets": ["slide-01.png"]`. `image` must be in `posting.formats_enabled`
   (`profile-wrap config set posting.formats_enabled '["text","slides","gif","image"]'`).
5. `profile-wrap render <slug>`, then look at `out/slide-01.png` at 360 px: no word leaves the note, the title reads, the face is whole.

## Limits

- No real person's face or likeness, and nothing that could pass for a real event, screenshot or record. The absurdity keeps it honest.
- Another company's logo stays out unless the post is about it and the picture cannot be read as made or approved by it.
- A number or claim in the picture follows the same rule as the caption: a verified fact, cited in `meta.json`.
- `alt.txt` describes the joke, not only the objects: who, what it is doing, and what the note says.
