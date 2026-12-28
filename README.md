# DolphinFilter Library

Shared movie plans for [DolphinFilter](https://a-hackers-guide.github.io/DolphinFilter-Releases/), the family filter that turns swears into dolphin chirps.

Each file in `plans/<title>/<hash>.pblp` is a **public bleep plan**: *when* to bleep and *what kind* of word it is, when to cover a scene, and the movie's length. It holds **no captions, no script, no audio and no video**, nothing copyrighted. Words are stored only starred out (`d***`) with an id from DolphinFilter's own word lists.

- **Getting plans:** in the DolphinFilter app, turn on **Online bleeping**. When you watch a title that's here, the app downloads its plan, lines it up, and your own engines still listen and bleep on top.
- **Adding plans:** turn on **Share my plans** (off by default) and connect your own GitHub account in the app. Finished plans arrive here as a pull request from your account; the automation checks them and merges them.
- **Disagreements:** if a new plan disagrees with one already here (same movie, same cut, under 90% of bleeps in common), both move to the `dev` branch and an issue opens for a person to review.
- **Strength changes:** each bleep lists the strengths it may safely be dropped at (`ok`). A bleep is only listed there when the exact word is known and every rule matching it is one that strength allows. Anything unclear stays bleeped.

`index.json` lists every plan. `tools/check.py` is the format check (the app and the automation use the same rules).
