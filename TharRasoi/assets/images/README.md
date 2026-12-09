# Photos for Thar Rasoi

The app works without any photo: every spot shows a warm pattern tile instead. Drop real photos in this
folder and they are picked up on the next start (no code change, no setting).

## Easiest way

1. Put your raw photos in one folder, named like the files below (extension and capital letters do not matter).
2. Run `python tools/prepare_images.py <that folder>`. It crops each photo to the right shape, shrinks it
   and writes optimised JPEGs (about 60-150 KB each) into this folder.

You can also copy ready JPEG/PNG/WebP files here by hand using the exact names below.

## Names

| Where it appears | File |
|---|---|
| Welcome screen, large photo | `hero.jpg` (landscape, 16:9) |
| Sign-in screen, inside the arch | `login.jpg` (portrait works best) |
| Welcome screen category cards | `breakfast.jpg`, `lunch.jpg`, `dinner.jpg` (landscape) |

Each dish on the menu pages uses its own photo (landscape, dish centred, nothing important near the edges).
Roti, Naan and Raita appear in both Lunch and Dinner and share one photo.

| Dish | File |
|---|---|
| Aloo Paratha | `dishes/aloo-paratha.jpg` |
| Lachha Paratha | `dishes/lachha-paratha.jpg` |
| Paneer Paratha | `dishes/paneer-paratha.jpg` |
| Vegetable Sandwich | `dishes/vegetable-sandwich.jpg` |
| Moong Dal Chilla | `dishes/moong-dal-chilla.jpg` |
| Halwa Puri | `dishes/halwa-puri.jpg` |
| Lassi | `dishes/lassi.jpg` |
| Chai | `dishes/chai.jpg` |
| Coffee | `dishes/coffee.jpg` |
| Roti | `dishes/roti.jpg` |
| Naan | `dishes/naan.jpg` |
| Bajra Roti | `dishes/bajra-roti.jpg` |
| Singhre Sabzi | `dishes/singhre-sabzi.jpg` |
| Chibher Sabzi | `dishes/chibher-sabzi.jpg` |
| Mix Sabzi | `dishes/mix-sabzi.jpg` |
| Dal | `dishes/dal.jpg` |
| Plain Rice | `dishes/plain-rice.jpg` |
| Raita | `dishes/raita.jpg` |
| Aloo Sabzi | `dishes/aloo-sabzi.jpg` |
| Bhindi Fry | `dishes/bhindi-fry.jpg` |
| Kofta Sabzi | `dishes/kofta-sabzi.jpg` |
| Paaper | `dishes/paaper.jpg` |
| Moong Dal Khichdi | `dishes/moong-dal-khichdi.jpg` |
| Thari Kuri | `dishes/thari-kuri.jpg` |

## Tips for photos that look right

- Real photographs of the actual dish, shot from above or at a slight angle, natural light, warm tones.
- Use photos you took, bought, or that carry a licence allowing commercial use (Unsplash, Pexels and
  Wikimedia Commons list the licence on every photo). Keep a note of the photographer where the licence asks for it.
- Bigger than 1000 px wide is enough. The app never loads more than 960 px of a photo into memory.
